"""Tests of the shapes of the zones of a bulletin."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from aiodpc import DpcParseError, Location
from aiodpc.shapes import ZoneShape, ZoneShapes

from . import ROME, load_json

if TYPE_CHECKING:
    from collections.abc import Sequence

# A square of two degrees around 42° N 12° E, with a hole of one degree
SQUARE = [[11, 41], [13, 41], [13, 43], [11, 43], [11, 41]]
HOLE = [[11.5, 41.5], [12.5, 41.5], [12.5, 42.5], [11.5, 42.5], [11.5, 41.5]]


def feature(name: str | None, coordinates: Sequence[Sequence[float]]) -> object:
    """Return a GeoJSON feature of a zone with one ring."""
    properties = {} if name is None else {"Nome zona": name, "Comuni": [name]}
    return {
        "type": "Feature",
        "properties": properties,
        "geometry": {"type": "Polygon", "coordinates": [coordinates]},
    }


def collection(*features: object) -> object:
    """Return a GeoJSON feature collection."""
    return {"type": "FeatureCollection", "features": list(features)}


def test_shape_of_a_zone() -> None:
    """Test the name, the municipalities and the rings of a zone."""
    shape = ZoneShape.of(
        "Square", ["Uno", "Due"], {"type": "Polygon", "coordinates": [SQUARE, HOLE]}
    )

    assert shape.name == "Square"
    assert shape.municipalities == ("Uno", "Due")
    assert [len(ring) for ring in shape.points()] == [5, 5]


def test_a_zone_contains_a_location_outside_its_holes() -> None:
    """Test that a location in a hole of a zone is not in it."""
    shape = ZoneShape.of(
        "Square", [], {"type": "Polygon", "coordinates": [SQUARE, HOLE]}
    )

    assert shape.contains(Location(41.2, 12))
    assert not shape.contains(Location(42, 12))
    assert not shape.contains(Location(45, 9))


def test_invalid_geometry() -> None:
    """Test that a zone that is not an area is an error of the file."""
    with pytest.raises(DpcParseError, match="invalid zone geometry"):
        ZoneShape.of("Point", [], {"type": "Point", "coordinates": [12, 41]})


def test_zones_are_kept_once_by_name() -> None:
    """Test that the days share the shapes of the zones with the same name."""
    files = [
        load_json("criticality_today.json"),
        load_json("criticality_tomorrow.json"),
    ]

    shapes, days = ZoneShapes.indexed(files)

    assert [zone.name for zone in shapes.zones] == [
        "Bacini di Roma",
        "Lario e Prealpi occidentali",
    ]
    assert [[index for index, _ in day] for day in days] == [[0, 1], [0, 1]]
    assert ZoneShapes.of(files) == shapes


def test_zones_without_a_name_have_a_shape_each() -> None:
    """Test that zones without a name are never taken for one another."""
    first = collection(feature(None, SQUARE), feature("Named", HOLE))
    second = collection(feature(None, SQUARE), feature("Named", SQUARE))

    shapes, days = ZoneShapes.indexed([first, second])

    assert [zone.name for zone in shapes.zones] == ["", "Named", ""]
    assert [[index for index, _ in day] for day in days] == [[0, 1], [2, 1]]
    # The zone keeps the shape of its first day
    assert shapes.zones[1].contains(Location(42, 12))
    assert not shapes.zones[1].contains(Location(41.2, 12))


def test_zone_containing_a_location() -> None:
    """Test the zone of a location, and none outside every zone."""
    shapes = ZoneShapes.of([load_json("criticality_today.json")])

    zone = shapes.containing(ROME)

    assert zone is not None
    assert zone.name == "Bacini di Roma"
    assert "Roma" in zone.municipalities
    assert shapes.containing(Location(48.8566, 2.3522)) is None


def test_invalid_file() -> None:
    """Test that a file that is not GeoJSON of zones is an error."""
    with pytest.raises(DpcParseError):
        ZoneShapes.of([[1, 2, 3]])
