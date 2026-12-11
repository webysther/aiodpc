"""Tests of the maps drawn as PNG."""

from __future__ import annotations

import datetime as dt
import struct
import sys

import pytest
from fontTools.ttLib import TTFont

from aiodpc import BulletinKind, CriticalityMap, ImageFormat, VigilanceMap
from aiodpc.drawing import (
    DARK_STYLE,
    ITALY_HEIGHT,
    WIDTH,
    draw_legend,
    legend_texts,
)
from aiodpc.raster import FONTS, SCALE, to_png

from . import CRIT_ID, VIGI_ID, load_json

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

TODAY = dt.date(2026, 11, 14)


def png_size(png: bytes) -> tuple[int, int]:
    """Return the width and height of a PNG, from its header."""
    assert png.startswith(PNG_SIGNATURE)
    width, height = struct.unpack(">II", png[16:24])
    return width, height


def test_to_png() -> None:
    """Test that a drawing is a PNG ``scale`` times its size."""
    svg = draw_legend(BulletinKind.CRITICALITY, width=300)
    height = int(svg.split('height="')[1].split('"')[0])

    assert png_size(to_png(svg)) == (300 * SCALE, height * SCALE)
    assert png_size(to_png(svg, scale=1)) == (300, height)


def test_to_png_needs_resvg(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test the advice to install resvg when it is missing."""
    monkeypatch.setitem(sys.modules, "resvg_py", None)

    with pytest.raises(ImportError, match=r"aiodpc\[png\]"):
        to_png(draw_legend(BulletinKind.CRITICALITY))


def test_fonts_have_every_text() -> None:
    """Test that each font draws every character of every legend."""
    characters = {ord(character) for text in legend_texts() for character in text}
    characters -= {ord(" ")}

    for style in ("Regular", "Bold"):
        font = TTFont(FONTS / f"NotoSans-{style}.ttf")
        missing = {chr(code) for code in characters - set(font.getBestCmap())}
        assert not missing, style


def test_maps_draw_as_png() -> None:
    """Test the image format of the maps of the bulletins."""
    criticality = CriticalityMap(CRIT_ID, [(0, load_json("criticality_today.json"))])
    vigilance = VigilanceMap(
        VIGI_ID,
        [(0, load_json("vigilance_oggi.json"), load_json("phenomena_oggi.json"))],
    )

    critical = criticality.draw(TODAY, legend=None, image_format=ImageFormat.PNG)
    weather = vigilance.draw(TODAY, legend=None, image_format=ImageFormat.PNG)

    assert critical is not None
    assert png_size(critical) == (WIDTH * SCALE, ITALY_HEIGHT * SCALE)
    assert weather is not None
    assert png_size(weather) == (WIDTH * SCALE, ITALY_HEIGHT * SCALE)
    assert isinstance(vigilance.draw(TODAY, image_format=ImageFormat.SVG), str)
    # Light as the previews: resvg leaves out the colors of a dark viewer
    svg = criticality.draw(TODAY, legend=None)
    assert isinstance(svg, str)
    assert critical == to_png(svg.replace(f"<style>{DARK_STYLE}</style>", ""))
