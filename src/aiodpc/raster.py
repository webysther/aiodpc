"""The maps drawn as PNG: their SVG, drawn by resvg with the fonts of aiodpc.

The maps of :mod:`aiodpc.drawing` are vectors (SVG), which a browser draws
at any size. Where a picture is needed instead, such as a notification of a
phone, :func:`to_png` draws one with `resvg <https://github.com/linebender/resvg>`_
(``pip install "aiodpc[png]"``), which has wheels for every platform of Home
Assistant.

resvg draws a text only with a font that has its characters, and a server
often has none: aiodpc ships Noto Sans and its Chinese, Arabic, Bengali and
Devanagari families (SIL Open Font License 1.1, ``fonts/OFL.txt``), cut to the
characters of the legend in every language of aiodpc (``scripts/fonts.py``),
and draws with them only, so that a PNG is the same on every machine.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import Final

FONTS: Final = Path(__file__).parent / "fonts"
"""The fonts of aiodpc, one file for each family and weight."""

FONT_FAMILY: Final = "Noto Sans"
"""The font of ``sans-serif``; its Chinese, Arabic, Bengali and Devanagari
families draw the characters it lacks."""

SCALE: Final = 2
"""Pixels of a PNG for each pixel of a map: sharp on the screens of phones,
which have two or three for each pixel of a page."""


class ImageFormat(StrEnum):
    """The format of a map drawn by aiodpc."""

    SVG = "svg"
    """Vectors, as text: sharp at any size, drawn by the viewer."""
    PNG = "png"
    """A picture, as bytes, ``SCALE`` times the size of the map; needs
    ``aiodpc[png]``."""


def to_png(svg: str, *, scale: float = SCALE) -> bytes:
    """Return a map of :mod:`aiodpc.drawing` drawn as PNG, ``scale`` times its size.

    Raises ``ImportError`` without resvg (``pip install "aiodpc[png]"``),
    ``ValueError`` for a document resvg cannot draw.
    """
    try:
        import resvg_py  # noqa: PLC0415 - an optional dependency, loaded when used
    except ImportError as err:
        msg = 'Drawing a PNG needs resvg: pip install "aiodpc[png]"'
        raise ImportError(msg) from err
    fonts = sorted(str(path) for path in FONTS.glob("*.ttf"))
    return bytes(
        resvg_py.svg_to_bytes(
            svg_string=svg,
            zoom=scale,
            skip_system_fonts=True,
            font_files=fonts,
            sans_serif_family=FONT_FAMILY,
        )
    )
