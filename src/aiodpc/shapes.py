"""The shapes of the zones of a bulletin, kept to draw its maps at any time.

The zones are almost all the bytes of the DPC files, and change rarely (four
times from 2020 to 2026), while a day of a bulletin is only a level or a
precipitation for each zone (:mod:`aiodpc.compact`). Decoded, the GeoJSON of
the zones holds each position as Python objects: about 21 MB for the two days
of a criticality bulletin, 31 MB for the three days of a vigilance bulletin.

:class:`ZoneShapes` keeps the rings of each zone once, whatever the days
that repeat it, in Web Mercator radians, the projection of the maps, as
arrays of floats: about 2 MB for each bulletin, every position kept. The
maps of :mod:`aiodpc.drawing` project them to the pixels of their frame,
where they simplify the borders, as fine as the frame needs.
"""

from __future__ import annotations

import math
from array import array
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from .exceptions import DpcParseError
from .parsers import _features, _municipalities, _zone_name

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from .models import Location
    from .parsers import _Feature

type Point = tuple[float, float]
"""A position in the plane: in pixels, or in radians of Web Mercator."""

INVALID_GEOMETRY: Final = "DPC GeoJSON has an invalid zone geometry"
GEOMETRY_ERRORS: Final = (KeyError, IndexError, TypeError, ValueError)


def mercator(latitude: float, longitude: float) -> Point:
    """Return a position in Web Mercator, in radians, north up."""
    return math.radians(longitude), math.log(
        math.tan(math.pi / 4 + math.radians(latitude) / 2)
    )


def rings(geometry: Mapping[str, Any] | None) -> Iterator[Sequence[Sequence[float]]]:
    """Return the outer and inner rings of a Polygon or MultiPolygon."""
    if geometry is None:
        return
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    elif geometry["type"] != "MultiPolygon":
        raise ValueError(geometry["type"])
    for polygon in polygons:
        yield from polygon


@dataclass(frozen=True, slots=True)
class ZoneShape:
    """A zone of a bulletin: its name, municipalities and rings."""

    name: str
    """Name of the zone as DPC writes it."""
    municipalities: tuple[str, ...]
    """Municipalities of the zone as DPC writes them."""
    rings: tuple[array[float], ...]
    """The outer and inner rings of the zone, each the x and y of its
    positions one after the other, in radians of Web Mercator."""

    @classmethod
    def of(
        cls,
        name: str,
        municipalities: Sequence[str],
        geometry: Mapping[str, Any] | None,
    ) -> ZoneShape:
        """Return the shape of a zone from its GeoJSON geometry.

        Raises :class:`aiodpc.DpcParseError` for a geometry that is not an
        area.
        """
        try:
            projected = tuple(
                array(
                    "d",
                    (
                        coordinate
                        for longitude, latitude, *_ in ring
                        for coordinate in mercator(latitude, longitude)
                    ),
                )
                for ring in rings(geometry)
            )
        except GEOMETRY_ERRORS as err:
            raise DpcParseError(INVALID_GEOMETRY) from err
        return cls(name, tuple(municipalities), projected)

    def points(self) -> Iterator[list[Point]]:
        """Return the positions of each ring, in radians of Web Mercator."""
        for ring in self.rings:
            yield list(zip(ring[::2], ring[1::2], strict=True))

    def contains(self, location: Location) -> bool:
        """Return whether the zone contains a location.

        Even-odd over the rings, in Web Mercator: inside an outer ring and
        not inside one of its holes.
        """
        x, y = mercator(location.latitude, location.longitude)
        inside = False
        for ring in self.points():
            for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1], strict=True):
                if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                    inside = not inside
        return inside


@dataclass(frozen=True, slots=True)
class ZoneShapes:
    """The shapes of the zones of a bulletin, each once, by name."""

    zones: tuple[ZoneShape, ...]

    @classmethod
    def of(cls, files: Iterable[object]) -> ZoneShapes:
        """Return the shapes of the zones of the GeoJSON files of the days.

        ``files`` are the decoded GeoJSON of the zones of each day (or their
        :class:`aiodpc.parsers.GeoJsonFeatures`). A zone the days repeat,
        by its name, keeps its first shape. Raises
        :class:`aiodpc.DpcParseError` for a file of an unexpected shape.
        """
        return cls.indexed(files)[0]

    @classmethod
    def indexed(
        cls, files: Iterable[object]
    ) -> tuple[ZoneShapes, tuple[tuple[tuple[int, _Feature], ...], ...]]:
        """Return the shapes of the zones, and the shape of each feature.

        As :meth:`of`, with, for each file, each of its features in order
        with the position of its shape: what a day shows of each zone, in
        the order DPC draws them.
        """
        shapes: list[ZoneShape] = []
        positions: dict[str, int] = {}
        days = []
        for geojson in files:
            day = []
            for feature in _features(geojson):
                name = _zone_name(feature.properties)
                if not name or name not in positions:
                    shapes.append(
                        ZoneShape.of(
                            name, _municipalities(feature.properties), feature.geometry
                        )
                    )
                    if name:
                        positions[name] = len(shapes) - 1
                day.append((positions.get(name, len(shapes) - 1), feature))
            days.append(tuple(day))
        return cls(tuple(shapes)), tuple(days)

    def containing(self, location: Location) -> ZoneShape | None:
        """Return the zone that contains a location, if any."""
        return next((zone for zone in self.zones if zone.contains(location)), None)
