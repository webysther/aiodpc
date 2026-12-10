"""Write the fonts of the maps drawn as PNG: Noto, cut to the texts of the legend.

The PNG of a map is drawn by resvg, which draws a text only with a font that
has its characters; a server, such as Home Assistant OS, often has no font at
all. aiodpc ships Noto Sans and its Chinese, Arabic, Bengali and Devanagari
families (SIL Open Font License 1.1), each cut to the characters of the legend
in every language of aiodpc, then merged into one font for each weight: a few
hundred kB rather than 22 MB.

One font, rather than one for each family: resvg draws the characters Noto
Sans lacks with the first font that has them, whatever its weight, so the
texts of the other scripts came out bold or their headings regular.

Download the variable fonts of Google Fonts (``ofl/notosans*`` of
https://github.com/google/fonts) into a folder, then::

    pip install fonttools
    python scripts/fonts.py FOLDER

Run it again when a text of a legend gains a character: ``tests/test_raster.py``
checks that the fonts have every one.
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from fontTools.merge import Merger
from fontTools.merge import Options as MergeOptions
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from aiodpc.drawing import legend_texts
from aiodpc.raster import FONTS

SOURCES = {
    "NotoSans": "NotoSans[wdth,wght].ttf",
    "NotoSansSC": "NotoSansSC[wght].ttf",
    "NotoSansArabic": "NotoSansArabic[wdth,wght].ttf",
    "NotoSansBengali": "NotoSansBengali[wdth,wght].ttf",
    "NotoSansDevanagari": "NotoSansDevanagari[wdth,wght].ttf",
}
"""The variable font of each family, as Google Fonts names it; Noto Sans first,
whose names the merged font keeps."""

SIMPLE_FEATURES = ["kern", "mark", "mkmk", "ccmp"]
"""The features of the fonts of the scripts that need no shaping: spacing and
accents. Their other features, such as fractions or the forms of a locale,
bring in alternate glyphs and make a font five times larger."""

SHAPED = {"NotoSansArabic", "NotoSansBengali", "NotoSansDevanagari"}
"""The families of the scripts shaped by their features: they keep the default
features of fontTools, which include the shaping of Arabic and Indic scripts."""

WEIGHTS = {"Regular": 400, "Bold": 700}
"""The weights the legend draws with: its texts, and its headings in bold."""

LICENSE_TEXT = "This Font Software is licensed under the SIL Open Font License"
"""Where the license of Noto Sans starts, after its copyright."""


def cut(source: Path, family: str, weight: int, characters: set[int]) -> TTFont:
    """Return a variable font at a weight, with only the glyphs of ``characters``."""
    font = TTFont(source)
    axes = {"wght": weight}
    if any(axis.axisTag == "wdth" for axis in font["fvar"].axes):
        axes["wdth"] = 100
    font = instantiateVariableFont(font, axes, updateFontNames=True)
    options = Options()
    options.hinting = False
    options.notdef_outline = True
    if family not in SHAPED:
        options.layout_features = SIMPLE_FEATURES
    subsetter = Subsetter(options)
    subsetter.populate(unicodes=characters & set(font.getBestCmap()))
    subsetter.subset(font)
    return font


def main(folder: Path) -> None:
    """Write the fonts and their license from the variable fonts in ``folder``."""
    characters = {ord(character) for text in legend_texts() for character in text}
    FONTS.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as cuts:
        for style, weight in WEIGHTS.items():
            paths = []
            for family, source in SOURCES.items():
                path = Path(cuts) / f"{family}-{style}.ttf"
                cut(folder / source, family, weight, characters).save(path)
                paths.append(str(path))
            # Their vertical metrics differ, and the legend is written across
            merger = Merger(options=MergeOptions(drop_tables=["vmtx", "vhea", "meta"]))
            merged = merger.merge(paths)
            target = FONTS / f"NotoSans-{style}.ttf"
            merged.save(target)
            covered = len(characters & set(merged.getBestCmap()))
            print(
                f"{target.name}: {covered} of {len(characters)} characters,"
                f" {target.stat().st_size // 1000} kB"
            )
    copyrights = [
        TTFont(folder / source)["name"].getDebugName(0) for source in SOURCES.values()
    ]
    license_text = (folder / "OFL.txt").read_text(encoding="utf-8")
    (FONTS / "OFL.txt").write_text(
        "\n".join(copyrights)
        + "\n\n"
        + license_text[license_text.index(LICENSE_TEXT) :],
        encoding="utf-8",
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
