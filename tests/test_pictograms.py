"""Tests of the pictograms of the weather phenomena."""

from __future__ import annotations

from xml.etree import ElementTree as ET

import pytest

from aiodpc import PhenomenonType
from aiodpc.pictograms import (
    OUTLINE_COLOR,
    OUTLINE_WIDTH,
    PICTOGRAMS,
    UNKNOWN_PICTOGRAM,
    Shape,
    _number,
    pictogram,
)

SVG = "{http://www.w3.org/2000/svg}"


def parse(svg: str) -> ET.Element:
    """Return the root of an SVG document, checking that it is well formed."""
    return ET.fromstring(svg)  # noqa: S314 - the document is drawn by aiodpc


def test_every_phenomenon_has_a_pictogram() -> None:
    """Test that each type of phenomenon has its own pictogram."""
    assert set(PICTOGRAMS) == set(PhenomenonType)
    drawings = [item.content for item in PICTOGRAMS.values()]
    assert len(set(drawings)) == len(drawings)


@pytest.mark.parametrize("phenomenon_type", [*PhenomenonType, None])
def test_pictogram_as_a_document(phenomenon_type: PhenomenonType | None) -> None:
    """Test that a pictogram is a document of its size, with room for its outline."""
    root = parse(pictogram(phenomenon_type).svg(48))

    assert (root.get("width"), root.get("height")) == ("48", "48")
    assert root.get("viewBox") == "-1.5 -1.5 27 27"
    paths = list(root.iter(f"{SVG}path"))
    # The outline of each shape first, then the shapes
    half = len(paths) // 2
    assert all(path.get("stroke") == OUTLINE_COLOR for path in paths[:half])
    assert [path.get("d") for path in paths[:half]] == [
        path.get("d") for path in paths[half:]
    ]


def test_pictogram_of_an_unknown_code() -> None:
    """Test that a code aiodpc does not know is a gray disc."""
    assert pictogram(None) is UNKNOWN_PICTOGRAM
    assert pictogram(PhenomenonType.STORM) is PICTOGRAMS[PhenomenonType.STORM]


def test_symbol() -> None:
    """Test that a pictogram is a symbol to place, its outline beyond its box."""
    root = parse(
        '<svg xmlns="http://www.w3.org/2000/svg">'
        + PICTOGRAMS[PhenomenonType.HEAVY_SNOW].symbol("snow")
        + "</svg>"
    )
    symbol = root.find(f"{SVG}symbol")

    assert symbol is not None
    assert symbol.get("id") == "snow"
    assert symbol.get("viewBox") == "0 0 24 24"
    assert symbol.get("overflow") == "visible"


def test_shapes_and_their_outlines() -> None:
    """Test a filled shape and a stroked one, and their white outlines."""
    filled = Shape("M0 0h1", fill="#000")
    stroked = Shape("M0 0h1", stroke="#00f", width=2)

    assert filled.svg() == '<path d="M0 0h1" fill="#000" stroke="none"/>'
    assert stroked.svg() == (
        '<path d="M0 0h1" fill="none" stroke="#00f" stroke-width="2"/>'
    )
    assert filled.svg(outline=True) == (
        f'<path d="M0 0h1" fill="{OUTLINE_COLOR}" stroke="{OUTLINE_COLOR}"'
        f' stroke-width="{OUTLINE_WIDTH}"/>'
    )
    assert stroked.svg(outline=True) == (
        f'<path d="M0 0h1" fill="none" stroke="{OUTLINE_COLOR}"'
        f' stroke-width="{2 + OUTLINE_WIDTH}"/>'
    )


@pytest.mark.parametrize(
    ("value", "text"),
    [(1.0, "1"), (1.5, "1.5"), (1.234, "1.23"), (-0.001, "0"), (10.0, "10")],
)
def test_number(value: float, text: str) -> None:
    """Test that the coordinates are written as short as SVG reads them."""
    assert _number(value) == text
