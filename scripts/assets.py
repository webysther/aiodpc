"""Write the pictograms and the legends of aiodpc as SVG files, in ``assets/``.

``assets/pictograms/<type>.svg`` is the pictogram of each phenomenon
(:mod:`aiodpc.pictograms`), and ``assets/legends/<bulletin>.<language>.svg``
the whole legend of the map of each bulletin in each language
(:func:`aiodpc.drawing.draw_legend`): vectors, sharp at any size, for those
who show them without Python, such as a dashboard. The release workflow
attaches them to each release; ``tests/test_assets.py`` checks that they are
those aiodpc draws. Write them again after changing a pictogram or a text::

    python scripts/assets.py
"""

from __future__ import annotations

from pathlib import Path

from aiodpc import BulletinKind, Language, PhenomenonType
from aiodpc.drawing import draw_legend
from aiodpc.pictograms import pictogram

ASSETS = Path(__file__).parent.parent / "assets"
"""Where the repository keeps the files."""

PICTOGRAM_SIZE = 48
"""Size of a pictogram file, in pixels: twice an icon of Material Design."""


def assets() -> dict[Path, str]:
    """Return each file of ``assets/`` and its content."""
    files = {
        ASSETS / "pictograms" / f"{kind}.svg": pictogram(kind).svg(PICTOGRAM_SIZE)
        for kind in PhenomenonType
    }
    files.update(
        {
            ASSETS / "legends" / f"{kind}.{language}.svg": draw_legend(kind, language)
            for kind in BulletinKind
            for language in Language
        }
    )
    return files


def main() -> None:
    """Write the files, and remove those aiodpc no longer draws."""
    files = assets()
    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content + "\n", encoding="utf-8")
    for path in ASSETS.glob("*/*.svg"):
        if path not in files:
            path.unlink()
    print(f"{len(files)} files in {ASSETS}")


if __name__ == "__main__":
    main()
