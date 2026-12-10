"""The region and province of a location, from the territory of ISTAT.

DPC files name the municipalities of each alert zone, but not their province
or region, and the zones do not follow the provinces. aioistat bundles the
territory of ISTAT (regions, provinces, municipalities, former names) and the
outlines of the regions and provinces, which aiodpc reads offline: nothing
leaves the machine. Each is read once, on the first call (about 0.2 s): from
an event loop, call it in an executor.

A location is found by the name of its municipality, as DPC writes it, the
other municipalities of its alert zone choosing among homonyms; then, without
a municipality or when ISTAT does not know its name, by the outline of the
province its coordinates are in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aioistat import Boundaries, IstatError, Territory
from aioistat.geometry import contains

from .exceptions import DpcLocationError
from .municipalities import municipality_names

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aioistat import Outline, Province, Region

    from .models import Location


def province_of(location: Location, neighbours: Iterable[str] = ()) -> Province:
    """Return the province of a location, as ISTAT counts them.

    ``neighbours`` are the names of the municipalities of its alert zone.
    The former provinces of Friuli-Venezia Giulia, which ISTAT keeps for its
    statistics, count (``Province.is_historical``). Raises
    :class:`aiodpc.DpcLocationError` for a location in no province of Italy.
    """
    territory = Territory.bundled()
    if location.municipality is not None:
        neighbours = tuple(neighbours)
        for name in sorted(municipality_names(location.municipality)):
            try:
                return territory.municipality(name, neighbours=neighbours).province
            except IstatError:
                continue
    point = (location.longitude, location.latitude)
    for code, outline in Boundaries.bundled().provinces.items():
        if _inside(outline, point):
            return territory.province(code)
    msg = "The location is not inside any province of Italy"
    raise DpcLocationError(msg)


def outline_of(area: Region | Province) -> Outline:
    """Return the outline of a region or province, from the boundaries of ISTAT."""
    return Territory.bundled().outline(area)


def _inside(outline: Outline, point: tuple[float, float]) -> bool:
    """Return whether a point is inside an outline, and not in one of its holes."""
    return any(
        contains(outer, point) and not any(contains(hole, point) for hole in holes)
        for outer, *holes in outline.polygons
    )
