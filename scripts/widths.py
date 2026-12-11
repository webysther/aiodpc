"""Write the width of each character of the fonts of aiodpc, for its legends.

SVG has no way to measure a text before it is drawn, so a legend measures its
texts with the widths of the characters in Noto Sans, the font aiodpc ships
for the PNG of its maps (``scripts/fonts.py``): in ``src/aiodpc/fonts/
widths.json``, for each weight, the characters of each width, in em, the
size of the font. Run it again after the fonts::

    pip install fonttools
    python scripts/widths.py

``tests/test_widths.py`` checks that the file is current.
"""

from __future__ import annotations

import json
from pathlib import Path

from fontTools.ttLib import TTFont

from aiodpc.legends import WIDTHS
from aiodpc.raster import FONTS

WEIGHTS = {"regular": "NotoSans-Regular.ttf", "bold": "NotoSans-Bold.ttf"}
"""The file of the font of each weight the legend draws with."""

PRECISION = 4
"""Decimals of a width in em: a thousandth of a pixel at the size of the texts."""


def widths(font: TTFont) -> dict[str, str]:
    """Return the characters of a font by width, in em, smallest first."""
    units = font["head"].unitsPerEm
    metrics = font["hmtx"]
    by_width: dict[float, list[str]] = {}
    for code, glyph in sorted(font.getBestCmap().items()):
        advance = round(metrics[glyph][0] / units, PRECISION)
        by_width.setdefault(advance, []).append(chr(code))
    return {f"{width:g}": "".join(by_width[width]) for width in sorted(by_width)}


def table() -> str:
    """Return the widths of the characters of each weight, as JSON."""
    return (
        json.dumps(
            {weight: widths(TTFont(FONTS / name)) for weight, name in WEIGHTS.items()},
            ensure_ascii=False,
            indent=1,
        )
        + "\n"
    )


def main() -> None:
    """Write the widths of the characters of the fonts."""
    Path(WIDTHS).write_text(table(), encoding="utf-8")
    print(f"Wrote {WIDTHS}")


if __name__ == "__main__":
    main()
