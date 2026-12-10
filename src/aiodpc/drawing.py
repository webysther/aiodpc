"""The maps of the bulletins drawn as SVG, as DPC draws their previews.

DPC publishes a preview of each map (``image_url``), a PNG that is often
blank (:mod:`aiodpc.previews`), and none for the third day of the vigilance
bulletin. These maps are drawn from the bulletin itself, so they exist for
every day it covers, in the projection, colors and patterns of the previews,
measured on them: the criticality previews of ``20261114_1424`` and
``20260701_1821`` (the only red zone of 2026-Q3), the vigilance previews of
``20261114`` and ``20260820`` (heavy and very heavy precipitation).

A map shows the whole of Italy, in the pixels of the previews, or the alert
zone, the province or the region of a location (:class:`MapFrame`), and can
mark the location and, on the vigilance map, the radius of the phenomena
around it. The province and region come from the territory of ISTAT, which
aioistat bundles (:mod:`aiodpc.areas`), and their border is drawn over the
zones, which do not follow it. The phenomena are drawn
with the pictograms of :mod:`aiodpc.pictograms`, after those of DPC, which its
files do not carry: a phenomenon is only a code (``id_fenomeno``) and a
position.

Below the map, a legend tells its colors, marks and pictograms in any
:class:`aiodpc.Language`: the levels and the risks of the criticality map;
the precipitation and the phenomena on the vigilance map.
:func:`draw_legend` draws the whole legend of a bulletin on its own, to show
beside the previews of DPC, which have none.

Drawing is pure, without I/O but for the territory of aioistat, which the
province and region frames read once. Get the maps from
:meth:`aiodpc.CriticalityMap.draw` and :meth:`aiodpc.VigilanceMap.draw`, as
SVG or PNG; :mod:`aiodpc.raster` draws an SVG of this module as PNG.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Final

from .areas import outline_of, province_of
from .exceptions import DpcLocationError, DpcParseError
from .geo import EARTH_RADIUS_KM
from .i18n import Language, Translator
from .legends import SWATCH, TEXT_STYLE, Entry, Section, lay_out
from .models import (
    PHENOMENON_TYPE_CODES,
    AlertLevel,
    BulletinKind,
    PhenomenonCategory,
    PhenomenonType,
    Precipitation,
    RiskType,
)
from .parsers import (
    PHENOMENON_TYPES,
    SUMMARY_PROPERTY,
    _contains,
    _features,
    _municipalities,
    _position,
    _precipitation,
    parse_assessment,
)
from .pictograms import BOX, pictogram

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from aioistat import Outline

    from .models import Location
    from .parsers import _Feature

WIDTH: Final = 700
"""Width of the previews of DPC, in pixels: the widest a map is drawn."""

HEIGHT: Final = 900
"""Height of the previews of DPC, in pixels: the tallest a map is drawn."""

ITALY_HEIGHT: Final = 800
"""Height of the map of Italy, in pixels: the frame of the previews without
the empty sea at their bottom. Lampedusa, the southernmost zone, ends at 751
pixels; 800 leaves below it about the 47 pixels above the Alps."""

PIXELS_PER_RADIAN: Final = 2602.25
"""Scale of the Web Mercator projection of the previews: the pixels of one
radian of longitude. Fitted, with the two offsets below, on the zones of the
criticality bulletin ``20261114_1424``: 96% of the pixels of the zones are
those of the preview, the rest being the width of the borders; the vigilance
previews have the same frame."""

PRIME_MERIDIAN_X: Final = -194.98
"""Horizontal pixel of the longitude 0 in the previews."""

EQUATOR_Y: Final = 2477.66
"""Vertical pixel of the equator in the previews."""

ZONE_MARGIN: Final = 0.15
"""Room around an alert zone in its frame, as a share of its size: enough to
see the zones that border it."""

SIMPLIFY_TOLERANCE: Final = 0.35
"""How far a simplified border may stray from the one of DPC, in pixels: less
than the width of a border. The zones of a day of the criticality bulletin of
``20261114_1424`` have 137,195 points; about 15,000 are drawn for Italy."""

PATH_DECIMALS: Final = 1
"""Decimals of the positions of the drawing: a tenth of a pixel."""

FILL_OPACITY: Final = 0.6
"""Opacity of the colors of the zones of the criticality map: its green,
#90c985, is the (188, 223, 182) of the previews, drawn at 60% on white."""

LEVEL_COLORS: Final[Mapping[AlertLevel, str]] = {
    AlertLevel.GREEN: "#90c985",
    AlertLevel.YELLOW: "#f8f865",
    AlertLevel.ORANGE: "#f0bf01",
    AlertLevel.RED: "#fd6767",
}
"""Colors of the levels of the criticality map, drawn at ``FILL_OPACITY``:
the previews show (188, 223, 182), (251, 251, 163), (246, 217, 103) and
(254, 163, 163)."""

PRECIPITATION_COLORS: Final[Mapping[Precipitation, str]] = {
    Precipitation.NONE: "#ffffff",
    Precipitation.LIGHT: "#dbfffe",
    Precipitation.MODERATE: "#96ffff",
    Precipitation.HEAVY: "#96b9ff",
    Precipitation.VERY_HEAVY: "#c68cff",
}
"""Colors of the precipitation of the vigilance map, as the previews show them."""

BORDER_COLOR: Final = "#000"
BORDER_OPACITY: Final = 0.6
"""Opacity of the borders: (102, 102, 102) on white in the previews, black at
60%, and darker where two zones share a border, each drawing its own."""

BORDER_WIDTH: Final = 2
"""Width of the borders, in pixels: the criticality preview of
``20261114_1424`` has 26,679 pixels darker than 140, the map drawn with 2
pixels 27,199 (17,107 with 1.2, 32,015 with 2.4)."""

PATTERN_SIZE: Final = 9
"""Period of the stripes and of the dots, in pixels: in the previews, a stripe
where ``x - y`` is a multiple of 9, a dot where ``x`` and ``y`` both are."""

STRIPE_WIDTH: Final = 0.71
"""Width of a stripe across: one pixel along a row of the previews, at 45°."""

DOT_RADIUS: Final = 1.25
"""Radius of a dot: two pixels across in the previews, with a lighter edge."""

PATTERNS: Final[Mapping[RiskType, str]] = {
    RiskType.HYDROGEOLOGICAL: (
        f'<path d="M-1-1 10 10M8-1 10 1M-1 8 1 10" stroke="{BORDER_COLOR}"'
        f' stroke-opacity="{BORDER_OPACITY}" stroke-width="{STRIPE_WIDTH}"/>'
    ),
    RiskType.THUNDERSTORMS: (
        f'<circle cx="1" cy="1" r="{DOT_RADIUS}" fill="{BORDER_COLOR}"'
        f' fill-opacity="{BORDER_OPACITY}"/>'
    ),
}
"""The marks of a zone at the level of an alert, by the risk the map shows
there ("Ordinaria per rischio temporali / ALLERTA GIALLA"): stripes for the
hydrogeological risk, dots for thunderstorms, none for the hydraulic risk."""

PICTOGRAM_SIZE: Final = 28
"""Size of a pictogram in the drawing, in pixels: as those of DPC. The disc of
strong wind, 20 of the 24 units of its box, is 23 pixels across in the
vigilance preview of ``20261114``."""

MARKER_SYMBOL: Final = (
    "M12 2C8.1 2 5 5.1 5 9c0 5.3 7 13 7 13s7-7.7 7-13c0-3.9-3.1-7-7-7z"
    "m0 4.5a2.5 2.5 0 1 1 0 5a2.5 2.5 0 1 1 0-5z"
)
"""The marker of the location: a pin, whose point is the location."""

MARKER_SIZE: Final = 28
"""Size of the marker, in pixels: larger than a symbol, to find it first."""

MARKER_COLOR: Final = "#d32f2f"
"""Color of the marker: a red that no zone or pictogram has."""

MARKER_OUTLINE: Final = 2.4
"""Width of the white outline of the marker, in units of its box: 2.8 pixels,
half of them beyond its edge."""

RADIUS_COLOR: Final = "#1b41cc"
"""Color of the radius: the blue of the pictograms of the sea and the waves."""

RADIUS_WIDTH: Final = 2
"""Width of the line of the radius, in pixels."""

RADIUS_DASH: Final = "6 4"
"""Dashes of the line of the radius, in pixels: a limit, not a border."""

RADIUS_FILL_OPACITY: Final = 0.08

AREA_BORDER_COLOR: Final = "#000"
AREA_BORDER_WIDTH: Final = 3.5
"""Width of the border of the province or region of a frame, in pixels:
wider and darker than the borders of the zones, which cross it."""
"""Opacity of the blue within the radius: the zones still show through."""

_INVALID_GEOMETRY: Final = "DPC GeoJSON has an invalid zone geometry"
_GEOMETRY_ERRORS: Final = (KeyError, IndexError, TypeError, ValueError)

type Point = tuple[float, float]
"""A position in the plane: in pixels, or in radians of Web Mercator."""


class MapFrame(StrEnum):
    """What a map shows."""

    ITALY = "italy"
    """The whole of Italy, in the projection of the previews of DPC: their
    frame without the empty sea at their bottom (700 by 800 pixels)."""
    ZONE = "zone"
    """The alert zone of the location, of the bulletin of the map."""
    PROVINCE = "province"
    """The province of the location, as ISTAT counts them, with its border.
    Its minor islands, under 100 km², are framed only when the location is
    on one."""
    REGION = "region"
    """The region of the location, with its border, framed as the province."""


@dataclass(frozen=True, slots=True)
class _Canvas:
    """The pixels of a map: Web Mercator, scaled and moved to its frame."""

    scale: float
    """Pixels of one radian of longitude."""
    meridian_x: float
    """Horizontal pixel of the longitude 0."""
    equator_y: float
    """Vertical pixel of the equator."""
    width: int
    height: int

    def project(self, latitude: float, longitude: float) -> Point:
        """Return the pixel of a position."""
        x, y = _mercator(latitude, longitude)
        return self.meridian_x + self.scale * x, self.equator_y - self.scale * y

    def shows(self, pixels: Sequence[Point]) -> bool:
        """Return whether any part of the box of some pixels is on the map."""
        xs = [x for x, _ in pixels]
        ys = [y for _, y in pixels]
        return (
            max(xs) >= 0
            and min(xs) <= self.width
            and max(ys) >= 0
            and min(ys) <= self.height
        )

    @classmethod
    def around(cls, west: float, south: float, east: float, north: float) -> _Canvas:
        """Return the canvas of a box of Web Mercator, with a margin around it.

        As large as fits in the previews of DPC, keeping its proportions.
        """
        margin_x = (east - west) * ZONE_MARGIN
        margin_y = (north - south) * ZONE_MARGIN
        west, east = west - margin_x, east + margin_x
        south, north = south - margin_y, north + margin_y
        scale = min(WIDTH / (east - west), HEIGHT / (north - south))
        return cls(
            scale=scale,
            meridian_x=-west * scale,
            equator_y=north * scale,
            width=round((east - west) * scale),
            height=round((north - south) * scale),
        )


ITALY_CANVAS: Final = _Canvas(
    PIXELS_PER_RADIAN, PRIME_MERIDIAN_X, EQUATOR_Y, WIDTH, ITALY_HEIGHT
)
"""The canvas of the map of Italy: the pixels of the previews of DPC, to the
height of ``ITALY_HEIGHT``."""


def draw_criticality(
    geojson: object,
    *,
    location: Location | None = None,
    frame: MapFrame = MapFrame.ITALY,
    legend: Language | str | None = Language.ENGLISH,
) -> str:
    """Return the criticality map of a day as SVG, as DPC draws its preview.

    ``geojson`` is the decoded GeoJSON of the day, or its
    :class:`aiodpc.parsers.GeoJsonFeatures`. Each zone is in the color of its
    level, with the marks of the risk the map shows there. With a
    ``location``, a marker shows it; :attr:`MapFrame.ZONE` frames its alert
    zone, :attr:`MapFrame.PROVINCE` and :attr:`MapFrame.REGION` its province
    or region, and need it. Below the map, the legend of the levels and of the
    marks of the risks is in the language of ``legend``, a
    :class:`aiodpc.Language` or a tag such as ``"it"``; ``None`` leaves it out.

    Raises :class:`aiodpc.DpcLocationError` when the zone to frame contains
    no location, or the location is in no province of Italy,
    :class:`aiodpc.DpcParseError` for a file of an unexpected shape,
    ``ValueError`` for a frame without a location or a language aiodpc does
    not speak.
    """
    translate = None if legend is None else Translator(legend)
    features = _features(geojson)
    area = _area(features, location, frame)
    canvas = _canvas(features, location, frame, area=area)
    patterns: dict[str, str] = {}
    zones = []
    for feature in features:
        summary = parse_assessment(feature.properties.get(SUMMARY_PROPERTY))
        color = LEVEL_COLORS.get(summary.level)
        risk = RiskType.named_in(summary.description)
        if color is None:
            fill = 'fill="none"'
        elif summary.level.is_alert and risk is not None and risk in PATTERNS:
            fill = f'fill="url(#{_level_pattern(patterns, summary.level, risk)})"'
        else:
            fill = f'fill="{color}" fill-opacity="{FILL_OPACITY}"'
        if path_data := _path_data(canvas, feature.geometry):
            zones.append(f'<path d="{path_data}" {fill}/>')
    sections = () if translate is None else _criticality_legend(translate, patterns)
    return _svg(
        canvas,
        definitions=patterns.values(),
        zones=zones,
        overlays=[*_area_border(canvas, area), *_marker(canvas, location)],
        legend=sections,
    )


def draw_vigilance(
    zones: object,
    phenomena: object,
    *,
    location: Location | None = None,
    frame: MapFrame = MapFrame.ITALY,
    radius_km: float | None = None,
    legend: Language | str | None = Language.ENGLISH,
) -> str:
    """Return the vigilance map of a day as SVG, as DPC draws its preview.

    ``zones`` and ``phenomena`` are the decoded GeoJSON of the day, or their
    :class:`aiodpc.parsers.GeoJsonFeatures`. Each zone is in the color of its
    precipitation, and each phenomenon is its pictogram
    (:mod:`aiodpc.pictograms`); a gray disc for a code unknown to aiodpc.

    With a ``location``, a marker shows it, and ``radius_km`` draws the circle
    of that radius around it, such as the distance of the phenomena of
    :meth:`aiodpc.VigilanceMap.at`. :attr:`MapFrame.ZONE` frames the alert zone
    of the location and the circle, :attr:`MapFrame.PROVINCE` and
    :attr:`MapFrame.REGION` its province or region, and need the location.
    Below the map, the legend of the precipitation and of the phenomena on
    the map is in the language of ``legend``, a :class:`aiodpc.Language` or a
    tag such as ``"it"``; ``None`` leaves it out.

    Raises :class:`aiodpc.DpcLocationError` when the zone to frame contains
    no location, or the location is in no province of Italy,
    :class:`aiodpc.DpcParseError` for a file of an unexpected shape,
    ``ValueError`` for a radius without a location or not above 0, or
    for a language aiodpc does not speak.
    """
    if radius_km is not None and (location is None or not radius_km > 0):
        msg = f"A radius needs a location and more than 0 km, not {radius_km}"
        raise ValueError(msg)
    translate = None if legend is None else Translator(legend)
    features = _features(zones)
    circle = (
        (location.latitude, location.longitude, radius_km)
        if location is not None and radius_km is not None
        else None
    )
    area = _area(features, location, frame)
    canvas = _canvas(features, location, frame, area=area, circle=circle)
    drawn_zones = []
    for feature in features:
        color = PRECIPITATION_COLORS.get(_precipitation(feature.properties))
        fill = f'fill="{color}"' if color else 'fill="none"'
        if path_data := _path_data(canvas, feature.geometry):
            drawn_zones.append(f'<path d="{path_data}" {fill}/>')
    shown = _shown_phenomena(canvas, _features(phenomena))
    kinds = sorted({code for code, _point in shown})
    overlays = [
        *_area_border(canvas, area),
        *(() if circle is None else (_radius(canvas, *circle),)),
        *(_pictogram_use(code, x, y, PICTOGRAM_SIZE) for code, (x, y) in shown),
        *_marker(canvas, location),
    ]
    return _svg(
        canvas,
        definitions=[_pictogram_symbol(code) for code in kinds],
        zones=drawn_zones,
        overlays=overlays,
        legend=() if translate is None else _vigilance_legend(translate, kinds),
    )


def draw_legend(
    kind: BulletinKind,
    language: Language | str = Language.ENGLISH,
    *,
    width: int = WIDTH,
) -> str:
    """Return the whole legend of the map of a bulletin as SVG, on its own.

    The criticality map: its levels and the marks of its risks. The vigilance
    map: its precipitation and every phenomenon, by category, rather than
    those of a day. In columns across ``width`` pixels, in ``language``, a
    :class:`aiodpc.Language` or a tag such as ``"it"``: to show beside the
    previews of DPC, which have no legend.

    Raises ``ValueError`` for a language aiodpc does not speak.
    """
    translate = Translator(language)
    definitions: Iterable[str]
    if kind is BulletinKind.CRITICALITY:
        patterns: dict[str, str] = {}
        sections = _criticality_legend(translate, patterns)
        definitions = patterns.values()
    else:
        codes = sorted(PHENOMENON_TYPE_CODES)
        sections = _vigilance_legend(translate, codes)
        definitions = [_pictogram_symbol(code) for code in codes]
    laid_out = lay_out(sections, width)
    return _document(
        width,
        laid_out.height,
        definitions,
        f"<g {TEXT_STYLE}>{laid_out.content}</g>",
    )


def legend_texts() -> set[str]:
    """Return every text a legend can show, in every language of aiodpc.

    The fonts of the maps drawn as PNG have their characters
    (:mod:`aiodpc.raster`).
    """
    texts: set[str] = set()
    for language in Language:
        translate = Translator(language)
        for kind in BulletinKind:
            sections = (
                _criticality_legend(translate, {})
                if kind is BulletinKind.CRITICALITY
                # 0, a code aiodpc does not know, for the text of such codes
                else _vigilance_legend(translate, [*PHENOMENON_TYPE_CODES, 0])
            )
            for section in sections:
                texts.update(entry.label for entry in section.entries)
                if section.heading is not None:
                    texts.add(section.heading)
    texts.update("0123456789")  # the code of a phenomenon aiodpc does not know
    return texts


def simplify(points: Sequence[Point], tolerance: float) -> list[Point]:
    """Return the points of a line that stray more than ``tolerance`` from it.

    The Ramer-Douglas-Peucker algorithm, without recursion: a border of
    thousands of points would exceed the depth of the recursion of Python.
    The first and last points are always kept.
    """
    if len(points) < 3:  # noqa: PLR2004 - a line of two points has nothing to drop
        return list(points)
    kept = [False] * len(points)
    kept[0] = kept[-1] = True
    spans = [(0, len(points) - 1)]
    while spans:
        first, last = spans.pop()
        farthest, index = 0.0, first
        for middle in range(first + 1, last):
            distance = _distance_to_line(points[middle], points[first], points[last])
            if distance > farthest:
                farthest, index = distance, middle
        if farthest > tolerance:
            kept[index] = True
            spans += [(first, index), (index, last)]
    return [point for point, keep in zip(points, kept, strict=True) if keep]


def _mercator(latitude: float, longitude: float) -> Point:
    """Return a position in Web Mercator, in radians, north up."""
    return math.radians(longitude), math.log(
        math.tan(math.pi / 4 + math.radians(latitude) / 2)
    )


def _distance_to_line(point: Point, start: Point, end: Point) -> float:
    """Return the distance of a point to the line through two others."""
    (x, y), (x1, y1), (x2, y2) = point, start, end
    length = math.hypot(x2 - x1, y2 - y1)
    if not length:  # a closed ring starts and ends at the same point
        return math.hypot(x - x1, y - y1)
    return abs((y2 - y1) * (x - x1) - (x2 - x1) * (y - y1)) / length


def _area(
    features: Sequence[_Feature], location: Location | None, frame: MapFrame
) -> Outline | None:
    """Return the outline of the province or region of a frame; None for others.

    The other municipalities of the alert zone of the location choose among
    the homonyms of its municipality.
    """
    if frame not in {MapFrame.PROVINCE, MapFrame.REGION}:
        return None
    location = _needed(location, frame)
    zone = next((item for item in features if _contains(item, location)), None)
    province = province_of(
        location, () if zone is None else _municipalities(zone.properties)
    )
    return outline_of(province if frame is MapFrame.PROVINCE else province.region)


def _needed(location: Location | None, frame: MapFrame) -> Location:
    """Return the location a frame other than Italy needs."""
    if location is None:
        msg = f"A map of the {frame} of a location needs the location"
        raise ValueError(msg)
    return location


def _canvas(
    features: Sequence[_Feature],
    location: Location | None,
    frame: MapFrame,
    *,
    area: Outline | None = None,
    circle: tuple[float, float, float] | None = None,
) -> _Canvas:
    """Return the canvas of a frame: Italy, or the zone or area of the location.

    The area, a province or region, is framed without its minor islands, and
    with the location, which may be on one.
    """
    if frame is MapFrame.ITALY:
        return ITALY_CANVAS
    location = _needed(location, frame)
    if area is not None:
        extent = area.extent(minor_islands=False)
        corners = [
            _mercator(extent.south, extent.west),
            _mercator(extent.north, extent.east),
            _mercator(location.latitude, location.longitude),
        ]
    else:
        corners = _zone_corners(features, location)
    if circle is not None:
        corners += _circle_box(*circle)
    xs = [x for x, _ in corners]
    ys = [y for _, y in corners]
    return _Canvas.around(min(xs), min(ys), max(xs), max(ys))


def _zone_corners(features: Sequence[_Feature], location: Location) -> list[Point]:
    """Return the positions of the alert zone of a location, in Web Mercator."""
    zone = next((item for item in features if _contains(item, location)), None)
    if zone is None:
        msg = "The location is not inside any DPC alert zone"
        raise DpcLocationError(msg)
    try:
        return [
            _mercator(latitude, longitude)
            for longitude, latitude, *_ in (
                position for ring in _rings(zone.geometry) for position in ring
            )
        ]
    except _GEOMETRY_ERRORS as err:
        raise DpcParseError(_INVALID_GEOMETRY) from err


def _area_border(canvas: _Canvas, area: Outline | None) -> tuple[str, ...]:
    """Return the border of the province or region of a frame, if any."""
    if area is None:
        return ()
    path_data = _path_data(canvas, area.to_geojson())
    return (
        f'<path d="{path_data}" fill="none" stroke="{AREA_BORDER_COLOR}"'
        f' stroke-width="{AREA_BORDER_WIDTH}" stroke-linejoin="round"'
        ' stroke-linecap="round"/>',
    )


def _circle_box(latitude: float, longitude: float, radius_km: float) -> list[Point]:
    """Return two corners of the box of a circle, in Web Mercator."""
    x, y = _mercator(latitude, longitude)
    radius = _mercator_radius(latitude, radius_km)
    return [(x - radius, y - radius), (x + radius, y + radius)]


def _mercator_radius(latitude: float, radius_km: float) -> float:
    """Return a distance at a latitude in radians of Web Mercator.

    Web Mercator stretches distances by ``1 / cos(latitude)`` in every
    direction: a circle of up to a few hundred km stays a circle.
    """
    return radius_km / (EARTH_RADIUS_KM * math.cos(math.radians(latitude)))


def _path_data(canvas: _Canvas, geometry: Mapping[str, Any] | None) -> str:
    """Return the path data of the rings of a zone on the map, simplified.

    Relative moves in tenths of a pixel, computed from rounded positions so
    that no rounding error adds up along a border. Rings off the map are left
    out, before the costly simplification.
    """
    try:
        rings = [
            [canvas.project(latitude, longitude) for longitude, latitude, *_ in ring]
            for ring in _rings(geometry)
        ]
    except _GEOMETRY_ERRORS as err:
        raise DpcParseError(_INVALID_GEOMETRY) from err
    return "".join(_ring_data(ring) for ring in rings if ring and canvas.shows(ring))


def _rings(geometry: Mapping[str, Any] | None) -> Iterator[Sequence[Sequence[float]]]:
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


def _ring_data(pixels: Sequence[Point]) -> str:
    """Return the path data of a ring: a move, relative lines, and a close."""
    scale = 10**PATH_DECIMALS
    steps = [
        (round(x * scale), round(y * scale))
        for x, y in simplify(pixels, SIMPLIFY_TOLERANCE)
    ]
    (x, y), *rest = steps
    lines = []
    for next_x, next_y in rest:
        lines.append(f"{_decimal(next_x - x)} {_decimal(next_y - y)}")
        x, y = next_x, next_y
    first_x, first_y = steps[0]
    move = f"M{_decimal(first_x)} {_decimal(first_y)}"
    return move + ("l" + " ".join(lines) if lines else "") + "z"


def _decimal(tenths: int) -> str:
    """Return a number of tenths as short as SVG reads it: 15 as 1.5, -3 as -.3."""
    whole, tenth = divmod(abs(tenths), 10**PATH_DECIMALS)
    sign = "-" if tenths < 0 else ""
    if not tenth:
        return f"{sign}{whole}"
    return f"{sign}{whole or ''}.{tenth}"


def _level_pattern(patterns: dict[str, str], level: AlertLevel, risk: RiskType) -> str:
    """Return the name of the pattern of a level and a risk, adding it if new."""
    name = f"{level}-{risk}"
    if name not in patterns:
        patterns[name] = (
            f'<pattern id="{name}" width="{PATTERN_SIZE}" height="{PATTERN_SIZE}"'
            ' patternUnits="userSpaceOnUse">'
            f'<rect width="{PATTERN_SIZE}" height="{PATTERN_SIZE}"'
            f' fill="{LEVEL_COLORS[level]}" fill-opacity="{FILL_OPACITY}"/>'
            f"{PATTERNS[risk]}</pattern>"
        )
    return name


def _shown_phenomena(
    canvas: _Canvas, phenomena: Sequence[_Feature]
) -> list[tuple[int, Point]]:
    """Return the code and pixel of each phenomenon on the map."""
    shown = []
    for feature in phenomena:
        code = feature.properties.get("id_fenomeno")
        position = _position(feature)
        if isinstance(code, bool) or not isinstance(code, int) or position is None:
            continue
        pixel = canvas.project(*position)
        if canvas.shows([pixel]):
            shown.append((code, pixel))
    return shown


def _pictogram_id(code: int) -> str:
    """Return the identifier of the symbol of the pictogram of a code."""
    return f"phenomenon-{code}"


def _pictogram_symbol(code: int) -> str:
    """Return the pictogram of a code as a symbol, to place with ``use``."""
    return pictogram(PhenomenonType.of(code)).symbol(_pictogram_id(code))


def _pictogram_use(code: int, x: float, y: float, size: float) -> str:
    """Return the pictogram of a code, centered at a pixel."""
    return (
        f'<use href="#{_pictogram_id(code)}" x="{x - size / 2:.1f}"'
        f' y="{y - size / 2:.1f}" width="{size}" height="{size}"/>'
    )


def _marker(canvas: _Canvas, location: Location | None) -> tuple[str, ...]:
    """Return the marker of the location, its point on it; none without one."""
    if location is None:
        return ()
    x, y = canvas.project(location.latitude, location.longitude)
    # The point of the pin is at the bottom of its box (12, 22)
    scale = MARKER_SIZE / BOX
    return (
        f'<path fill="{MARKER_COLOR}" stroke="#fff" stroke-width="{MARKER_OUTLINE}"'
        ' stroke-linejoin="round" paint-order="stroke"'
        f' transform="translate({x - 12 * scale:.1f} {y - 22 * scale:.1f})'
        f' scale({scale:.4g})" d="{MARKER_SYMBOL}"/>',
    )


def _radius(
    canvas: _Canvas, latitude: float, longitude: float, radius_km: float
) -> str:
    """Return the circle of a radius around a position."""
    x, y = canvas.project(latitude, longitude)
    radius = canvas.scale * _mercator_radius(latitude, radius_km)
    return (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.1f}" fill="{RADIUS_COLOR}"'
        f' fill-opacity="{RADIUS_FILL_OPACITY}" stroke="{RADIUS_COLOR}"'
        f' stroke-width="{RADIUS_WIDTH}" stroke-dasharray="{RADIUS_DASH}"/>'
    )


def _color_swatch(fill: str) -> str:
    """Return the swatch of a color: a square with the border of the zones."""
    return (
        f'<rect x=".5" y=".5" width="{SWATCH - 1}"'
        f' height="{SWATCH - 1}" {fill} stroke="{BORDER_COLOR}"'
        f' stroke-opacity="{BORDER_OPACITY}"/>'
    )


def _criticality_legend(
    translate: Translator, patterns: dict[str, str]
) -> tuple[Section, ...]:
    """Return the legend of the criticality map: the levels, then the risks.

    A risk is shown with the marks the map draws on the zones at the level
    of an alert, on yellow.
    """
    levels = tuple(
        Entry(
            _color_swatch(f'fill="{color}" fill-opacity="{FILL_OPACITY}"'),
            translate(level),
        )
        for level, color in LEVEL_COLORS.items()
    )
    yellow = f'fill="{LEVEL_COLORS[AlertLevel.YELLOW]}" fill-opacity="{FILL_OPACITY}"'
    risks = tuple(
        Entry(
            _color_swatch(
                f'fill="url(#{_level_pattern(patterns, AlertLevel.YELLOW, risk)})"'
                if risk in PATTERNS
                else yellow
            ),
            translate(risk),
        )
        for risk in RiskType
    )
    return Section(None, levels), Section(None, risks)


def _vigilance_legend(
    translate: Translator, codes: Iterable[int]
) -> tuple[Section, ...]:
    """Return the legend of the vigilance map.

    The precipitation, with the pictograms of the precipitation on the map;
    then the other phenomena on the map, by category; then the codes aiodpc
    does not know.
    """
    entries: dict[PhenomenonCategory | None, list[Entry]] = {}
    for code in codes:
        kind = PhenomenonType.of(code)
        category = None if kind is None else PHENOMENON_TYPES[code][0]
        label = (
            translate.translation.unknown_phenomenon.format(code=code)
            if kind is None
            else translate(kind)
        )
        swatch = _pictogram_use(code, SWATCH / 2, SWATCH / 2, SWATCH)
        entries.setdefault(category, []).append(Entry(swatch, label))
    precipitation = tuple(
        Entry(_color_swatch(f'fill="{color}"'), translate(level))
        for level, color in PRECIPITATION_COLORS.items()
    )
    return (
        Section(
            translate(PhenomenonCategory.PRECIPITATION),
            precipitation + tuple(entries.pop(PhenomenonCategory.PRECIPITATION, ())),
        ),
        *(
            Section(translate(category), tuple(entries[category]))
            for category in PhenomenonCategory
            if category in entries
        ),
        *((Section(None, tuple(entries[None])),) if None in entries else ()),
    )


def _svg(
    canvas: _Canvas,
    *,
    definitions: Iterable[str],
    zones: Sequence[str],
    overlays: Sequence[str],
    legend: Sequence[Section],
) -> str:
    """Return the map: the zones, what is over them, then the legend below.

    The legend has its own white, over the zones of a zone frame that go on
    below the map, and a line along its top, as a border.
    """
    below = ""
    height = canvas.height
    if legend:
        laid_out = lay_out(legend, canvas.width)
        below = (
            f'<g transform="translate(0 {canvas.height})" {TEXT_STYLE}>'
            f'<rect width="{canvas.width}" height="{laid_out.height}" fill="#fff"/>'
            f'<path d="M0 .5H{canvas.width}" stroke="{BORDER_COLOR}"'
            f' stroke-opacity="{BORDER_OPACITY}"/>{laid_out.content}</g>'
        )
        height += laid_out.height
    return _document(
        canvas.width,
        height,
        definitions,
        f'<g stroke="{BORDER_COLOR}" stroke-opacity="{BORDER_OPACITY}"'
        f' stroke-width="{BORDER_WIDTH}" stroke-linejoin="round"'
        f' stroke-linecap="round" fill-rule="evenodd">{"".join(zones)}</g>'
        f"<g>{''.join(overlays)}</g>{below}",
    )


def _document(width: int, height: int, definitions: Iterable[str], body: str) -> str:
    """Return an SVG document, white as the previews."""
    defs = "".join(definitions)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg"'
        f' viewBox="0 0 {width} {height}" width="{width}" height="{height}">'
        + (f"<defs>{defs}</defs>" if defs else "")
        + f'<rect width="{width}" height="{height}" fill="#fff"/>{body}</svg>'
    )
