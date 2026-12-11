"""The bulletins as their maps need them, to draw them at any time.

A :class:`aiodpc.CriticalityMap` or :class:`aiodpc.VigilanceMap` holds the
decoded files of a bulletin, tens of MB, to read it anywhere. Its sketch
keeps only what its maps need: the shapes of its zones, once for all the days
(:mod:`aiodpc.shapes`), and, for each day, the level or the precipitation of
each zone and the phenomena: about 2 MB, to keep after the map and draw any
day, frame or legend when asked::

    criticality = await dpc.get_criticality_map()
    sketch = criticality.sketch()
    del criticality  # the files are no longer needed
    svg = sketch.draw(Day.TODAY, location=home, frame=MapFrame.ZONE)

:meth:`CriticalitySketch.drawing` gives the map in no language, as a
:class:`aiodpc.drawing.MapDrawing`, with its legend on its own too.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, overload

from .drawing import (
    CriticalityZone,
    MapDrawing,
    MapFrame,
    PhenomenonMark,
    VigilanceZone,
    criticality_drawing,
    criticality_zones,
    phenomenon_marks,
    vigilance_drawing,
    vigilance_zones,
)
from .i18n import Language, Translator
from .models import calendar_date
from .parsers import check_phenomena_distance, parse_criticality_id, parse_vigilance_id
from .raster import ImageFormat, to_png
from .shapes import ZoneShapes

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .models import Day, Location


@dataclass(frozen=True, slots=True)
class CriticalitySketch:
    """The criticality bulletin as its maps need it: shapes and levels.

    Get it from :meth:`aiodpc.CriticalityMap.sketch`.
    """

    id: str
    """Bulletin ID, e.g. ``"20261114_1430"``."""
    published: dt.datetime
    """Publication time in the ID (Europe/Rome)."""
    shapes: ZoneShapes
    """The shapes of the zones of every day."""
    days: tuple[tuple[int, tuple[CriticalityZone, ...]], ...]
    """The offset of each day and its zones, in the order to draw them."""

    @classmethod
    def of(
        cls, bulletin_id: str, files: Iterable[tuple[int, object]]
    ) -> CriticalitySketch:
        """Return the sketch of the decoded GeoJSON of each day, by offset.

        Raises :class:`aiodpc.DpcParseError` when a file has an unexpected
        shape, ``ValueError`` for an invalid bulletin ID.
        """
        files = tuple(files)
        shapes, days = ZoneShapes.indexed(geojson for _, geojson in files)
        return cls(
            id=bulletin_id,
            published=parse_criticality_id(bulletin_id),
            shapes=shapes,
            days=tuple(
                (offset, criticality_zones(day))
                for (offset, _), day in zip(files, days, strict=True)
            ),
        )

    @property
    def dates(self) -> tuple[dt.date, ...]:
        """Return the days the bulletin covers."""
        return tuple(_after(self.published.date(), offset) for offset, _ in self.days)

    def drawing(
        self,
        day: Day | dt.date,
        *,
        location: Location | None = None,
        frame: MapFrame = MapFrame.ITALY,
    ) -> MapDrawing | None:
        """Return the map of a day in no language; None when not covered.

        See :func:`aiodpc.drawing.criticality_drawing`.
        """
        offset = (calendar_date(day) - self.published.date()).days
        zones = next((zones for number, zones in self.days if number == offset), None)
        if zones is None:
            return None
        return criticality_drawing(self.shapes, zones, location=location, frame=frame)

    @overload
    def draw(
        self,
        day: Day | dt.date,
        *,
        location: Location | None = ...,
        frame: MapFrame = ...,
        legend: Language | str | None = ...,
        image_format: Literal[ImageFormat.SVG] = ...,
    ) -> str | None: ...

    @overload
    def draw(
        self,
        day: Day | dt.date,
        *,
        location: Location | None = ...,
        frame: MapFrame = ...,
        legend: Language | str | None = ...,
        image_format: Literal[ImageFormat.PNG],
    ) -> bytes | None: ...

    def draw(
        self,
        day: Day | dt.date,
        *,
        location: Location | None = None,
        frame: MapFrame = MapFrame.ITALY,
        legend: Language | str | None = Language.ENGLISH,
        image_format: ImageFormat = ImageFormat.SVG,
    ) -> str | bytes | None:
        """Return the map of a day; None when the bulletin does not cover it.

        As :meth:`aiodpc.CriticalityMap.draw`.
        """
        if legend is not None:
            Translator(legend)
        drawing = self.drawing(day, location=location, frame=frame)
        return None if drawing is None else render(drawing, legend, image_format)


@dataclass(frozen=True, slots=True)
class VigilanceSketch:
    """The vigilance bulletin as its maps need it: shapes, precipitation, phenomena.

    Get it from :meth:`aiodpc.VigilanceMap.sketch`.
    """

    id: str
    """Bulletin ID, e.g. ``"20261114"``."""
    date: dt.date
    """Publication day in the ID."""
    shapes: ZoneShapes
    """The shapes of the zones of every day."""
    days: tuple[tuple[int, tuple[VigilanceZone, ...], tuple[PhenomenonMark, ...]], ...]
    """The offset of each day, its zones in the order to draw them, and its
    phenomena."""

    @classmethod
    def of(
        cls, bulletin_id: str, files: Iterable[tuple[int, object, object]]
    ) -> VigilanceSketch:
        """Return the sketch of the decoded GeoJSON of each day.

        ``files`` holds the offset of each day, the GeoJSON of its zones and
        that of its phenomena. Raises :class:`aiodpc.DpcParseError` when a
        file has an unexpected shape, ``ValueError`` for an invalid
        bulletin ID.
        """
        files = tuple(files)
        shapes, days = ZoneShapes.indexed(zones for _, zones, _ in files)
        return cls(
            id=bulletin_id,
            date=parse_vigilance_id(bulletin_id),
            shapes=shapes,
            days=tuple(
                (offset, vigilance_zones(day), phenomenon_marks(phenomena))
                for (offset, _, phenomena), day in zip(files, days, strict=True)
            ),
        )

    @property
    def dates(self) -> tuple[dt.date, ...]:
        """Return the days the bulletin covers."""
        return tuple(_after(self.date, offset) for offset, _, _ in self.days)

    def drawing(
        self,
        day: Day | dt.date,
        *,
        location: Location | None = None,
        frame: MapFrame = MapFrame.ITALY,
        radius_km: float | None = None,
    ) -> MapDrawing | None:
        """Return the map of a day in no language; None when not covered.

        See :func:`aiodpc.drawing.vigilance_drawing`. Raises ``ValueError``
        for an invalid radius.
        """
        if radius_km is not None:
            radius_km = check_phenomena_distance(radius_km)
        offset = (calendar_date(day) - self.date).days
        found = next(
            (
                (zones, phenomena)
                for number, zones, phenomena in self.days
                if number == offset
            ),
            None,
        )
        if found is None:
            return None
        zones, phenomena = found
        return vigilance_drawing(
            self.shapes,
            zones,
            phenomena,
            location=location,
            frame=frame,
            radius_km=radius_km,
        )

    @overload
    def draw(
        self,
        day: Day | dt.date,
        *,
        location: Location | None = ...,
        frame: MapFrame = ...,
        radius_km: float | None = ...,
        legend: Language | str | None = ...,
        image_format: Literal[ImageFormat.SVG] = ...,
    ) -> str | None: ...

    @overload
    def draw(
        self,
        day: Day | dt.date,
        *,
        location: Location | None = ...,
        frame: MapFrame = ...,
        radius_km: float | None = ...,
        legend: Language | str | None = ...,
        image_format: Literal[ImageFormat.PNG],
    ) -> bytes | None: ...

    def draw(
        self,
        day: Day | dt.date,
        *,
        location: Location | None = None,
        frame: MapFrame = MapFrame.ITALY,
        radius_km: float | None = None,
        legend: Language | str | None = Language.ENGLISH,
        image_format: ImageFormat = ImageFormat.SVG,
    ) -> str | bytes | None:
        """Return the map of a day; None when the bulletin does not cover it.

        As :meth:`aiodpc.VigilanceMap.draw`.
        """
        if legend is not None:
            Translator(legend)
        drawing = self.drawing(day, location=location, frame=frame, radius_km=radius_km)
        return None if drawing is None else render(drawing, legend, image_format)


def _after(day: dt.date, offset: int) -> dt.date:
    """Return the day ``offset`` days after another."""
    return day.fromordinal(day.toordinal() + offset)


def render(
    drawing: MapDrawing, legend: Language | str | None, image_format: ImageFormat
) -> str | bytes:
    """Return a drawing with its legend, as SVG text or PNG bytes."""
    svg = drawing.svg(legend)
    return to_png(svg) if image_format is ImageFormat.PNG else svg
