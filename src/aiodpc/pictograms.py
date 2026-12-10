"""The pictograms of the weather phenomena of the vigilance bulletin, as SVG.

DPC draws each phenomenon of its vigilance map with a pictogram, which its
legend lists (``legenda_bv_verticale.jpg``, linked as ``global_legend`` by the
daily file of the bulletin); its files carry only the code of a phenomenon
(``id_fenomeno``) and its position. These are those pictograms drawn again as
vectors, in their shapes and colors: a drop of rain, a snowflake, the bolt of
a thunderstorm, a windsock, the curls of the sea, the arrow of the waves, a
thermometer, a frozen hill, the bars of fog.

Each pictogram is drawn in a box of 24 by 24, as Material Design Icons, with
a white outline that keeps it readable on any color. Use one as an icon with
:meth:`Pictogram.svg`; :func:`aiodpc.drawing.draw_vigilance` draws them on
the map, and in its legend.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from .models import PhenomenonType

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

BOX: Final = 24
"""Size of the box of a pictogram, as Material Design Icons."""

OUTLINE_WIDTH: Final = 3
"""Width of the white outline around each shape, in units of the box: 1.25
pixels beyond each edge of a pictogram 20 pixels wide."""

OUTLINE_COLOR: Final = "#fff"

RAIN_COLOR: Final = "#000"
"""Black, as the drops of the legend of DPC."""

SNOW_COLOR: Final = "#2f4fe8"
"""The blue of the snowflakes of the legend, (64, 96, 240) at their center."""

THUNDERSTORM_COLOR: Final = "#e81000"
"""The red of the bolts of the legend, (240, 16, 0)."""

WIND_COLOR: Final = "#0090f0"
"""The light blue of the disc of strong wind in the legend, (0, 144, 240)."""

POLE_COLOR: Final = "#404040"
"""The gray of the pole of the windsocks and of the gusts in the legend."""

WINDSOCK_COLOR: Final = "#d01010"
"""The red of the windsocks of gale and storm in the legend, (208, 16, 16)."""

FROST_COLOR: Final = "#203080"
"""The navy of the frozen hills of the legend, (32, 48, 128)."""

FOG_COLOR: Final = "#000"
"""Black, as the bars of fog of the legend."""

SEA_COLOR: Final = "#0018c0"
"""The deep blue of the curls of the sea in the legend, (0, 16, 192)."""

WAVES_COLOR: Final = "#0000e0"
"""The blue of the arrows of the waves in the legend, (0, 0, 224)."""

TEMPERATURE_COLOR: Final = "#f0c070"
"""The orange of the box of the temperatures in the legend, (240, 192, 112)."""

TEMPERATURE_BORDER: Final = "#908070"
"""The brown of the border of that box, (144, 128, 112)."""

HOT_COLOR: Final = "#e02010"
"""The red of the thermometers of high temperatures."""

COLD_COLOR: Final = "#1040e0"
"""The blue of the thermometers of low temperatures."""

UNKNOWN_COLOR: Final = "#666"
"""Gray, for a code aiodpc does not know: no color of DPC."""


@dataclass(frozen=True, slots=True)
class Shape:
    """One shape of a pictogram: path data in the box, filled or stroked."""

    path: str
    """Path data in the box of 24 by 24."""
    fill: str | None = None
    """Color inside the shape, ``None`` for none."""
    stroke: str | None = None
    """Color of its line, ``None`` for none."""
    width: float = 0
    """Width of its line, in units of the box."""

    def svg(self, *, outline: bool = False) -> str:
        """Return the shape as a ``path`` element, or its white outline."""
        if outline:
            fill = OUTLINE_COLOR if self.fill else "none"
            width = self.width + OUTLINE_WIDTH
            stroke = f'stroke="{OUTLINE_COLOR}" stroke-width="{width:g}"'
        else:
            fill = self.fill or "none"
            stroke = (
                f'stroke="{self.stroke}" stroke-width="{self.width:g}"'
                if self.stroke
                else 'stroke="none"'
            )
        return f'<path d="{self.path}" fill="{fill}" {stroke}/>'


@dataclass(frozen=True, slots=True)
class Pictogram:
    """The pictogram of a phenomenon: shapes drawn in order, in a box of 24."""

    shapes: tuple[Shape, ...]

    @property
    def content(self) -> str:
        """Return the elements of the pictogram: its outline, then its shapes."""
        outline = "".join(shape.svg(outline=True) for shape in self.shapes)
        shapes = "".join(shape.svg() for shape in self.shapes)
        return (
            f'<g stroke-linecap="round" stroke-linejoin="round">{outline}{shapes}</g>'
        )

    def symbol(self, identifier: str) -> str:
        """Return the pictogram as a ``symbol``, to place with ``use``."""
        return (
            f'<symbol id="{identifier}" viewBox="0 0 {BOX} {BOX}"'
            f' overflow="visible">{self.content}</symbol>'
        )

    def svg(self, size: float = BOX) -> str:
        """Return the pictogram as an SVG document of ``size`` pixels.

        The document has room for the outline around the box.
        """
        start, end = -OUTLINE_WIDTH / 2, BOX + OUTLINE_WIDTH
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{start:g} {start:g}'
            f' {end:g} {end:g}"'
            f' width="{size:g}" height="{size:g}">{self.content}</svg>'
        )


def _number(value: float) -> str:
    """Return a coordinate with at most two decimals, as short as SVG reads it."""
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def _point(x: float, y: float) -> str:
    """Return a point of path data."""
    return f"{_number(x)} {_number(y)}"


def _placed(
    points: Iterable[tuple[float, float]],
    *,
    x: float,
    y: float,
    scale: float,
    degrees: float = 0,
) -> list[tuple[float, float]]:
    """Return points of a unit drawing rotated, scaled and moved to ``(x, y)``."""
    cos, sin = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [
        (x + scale * (px * cos - py * sin), y + scale * (px * sin + py * cos))
        for px, py in points
    ]


def _polygon(points: Sequence[tuple[float, float]]) -> str:
    """Return the path data of a closed polygon."""
    first, *rest = points
    return f"M{_point(*first)}L" + " ".join(_point(*point) for point in rest) + "z"


def _lines(*lines: Sequence[tuple[float, float]]) -> str:
    """Return the path data of open polylines."""
    return "".join(
        f"M{_point(*first)}L" + " ".join(_point(*point) for point in rest)
        for first, *rest in lines
    )


def _circle(x: float, y: float, radius: float) -> str:
    """Return the path data of a circle."""
    r = _number(radius)
    return (
        f"M{_point(x - radius, y)}a{r} {r} 0 1 0 {_number(2 * radius)} 0"
        f"a{r} {r} 0 1 0 {_number(-2 * radius)} 0z"
    )


def _rectangle(left: float, top: float, width: float, height: float) -> str:
    """Return the path data of a rectangle."""
    return f"M{_point(left, top)}h{_number(width)}v{_number(height)}h{_number(-width)}z"


_DROP: Final = (
    (0, -1),
    (0.15, -0.7),
    (0.55, -0.15),
    (0.55, 0.35),
    (0.55, 0.65),
    (0.3, 0.9),
    (0, 0.9),
    (-0.3, 0.9),
    (-0.55, 0.65),
    (-0.55, 0.35),
    (-0.55, -0.15),
    (-0.15, -0.7),
    (0, -1),
)
"""A drop, tip up, in a box from -1 to 1: its four curves, start to end."""


def _drop(x: float, y: float, size: float) -> str:
    """Return a drop of ``size`` at ``(x, y)``, leaning left as those of DPC."""
    first, *rest = _placed(_DROP, x=x, y=y, scale=size / 2, degrees=-35)
    curves = [rest[index : index + 3] for index in range(0, len(rest), 3)]
    return (
        f"M{_point(*first)}"
        + "".join("C" + " ".join(_point(*point) for point in curve) for curve in curves)
        + "z"
    )


def _snowflake(x: float, y: float, radius: float) -> str:
    """Return the six arms of a snowflake, each with a V of two branches."""
    lines: list[Sequence[tuple[float, float]]] = []
    for arm in range(6):
        degrees = 90 + 60 * arm
        tip, fork = _placed(
            ((1, 0), (0.55, 0)), x=x, y=y, scale=radius, degrees=degrees
        )
        left, right = (
            _placed(
                ((0.35, 0),), x=fork[0], y=fork[1], scale=radius, degrees=degrees + side
            )[0]
            for side in (-50, 50)
        )
        lines += [((x, y), tip), (left, fork, right)]
    return _lines(*lines)


_BOLT: Final = (
    (0.45, -1),
    (-0.42, 0.1),
    (0.05, 0.15),
    (-0.45, 1),
    (0.52, -0.2),
    (0.05, -0.25),
)
"""A bolt of lightning in a box from -1 to 1, leaning right as those of DPC."""


def _bolt(x: float, y: float, size: float) -> str:
    """Return a bolt of lightning of ``size`` at ``(x, y)``."""
    return _polygon(_placed(_BOLT, x=x, y=y, scale=size / 2))


def _windsock(length: float, droop: float, bands: int) -> tuple[Shape, ...]:
    """Return a pole with a windsock: ``bands`` red and white, red first.

    ``droop`` tilts the sock down, in degrees: a gale lifts it less than a
    storm, which holds it straight.
    """
    shapes = [Shape(_lines(((4, 22.5), (4, 2))), stroke=POLE_COLOR, width=1.8)]
    for band in range(bands):
        start, end = band / bands, (band + 1) / bands
        corners = [
            (start * length, -3.5 + 1.9 * start),
            (end * length, -3.5 + 1.9 * end),
            (end * length, 3.5 - 1.9 * end),
            (start * length, 3.5 - 1.9 * start),
        ]
        color = WINDSOCK_COLOR if band % 2 == 0 else OUTLINE_COLOR
        placed = _placed(corners, x=5, y=6.5, scale=1, degrees=droop)
        shapes.append(Shape(_polygon(placed), fill=color))
    outline = _placed(
        [(0, -3.5), (length, -1.6), (length, 1.6), (0, 3.5)],
        x=5,
        y=6.5,
        scale=1,
        degrees=droop,
    )
    shapes.append(Shape(_polygon(outline), stroke=WINDSOCK_COLOR, width=0.8))
    return tuple(shapes)


def _spiral(x: float, y: float, step: float, turns: int) -> str:
    """Return a spiral of half circles, each ``step`` wider than the last."""
    arcs = []
    for half in range(1, 2 * turns + 1):
        radius = _number(step * half / 2)
        direction = 1 if half % 2 else -1
        arcs.append(f"a{radius} {radius} 0 0 1 {_number(direction * step * half)} 0")
    return f"M{_point(x, y)}" + "".join(arcs)


CURL_SPACING: Final = 6.5
"""Distance between the curls of the sea, in units of the box: three fit."""


def _sea(curls: int) -> tuple[Shape, ...]:
    """Return the line of the sea with ``curls`` curls of waves on it.

    A curl is a "c" standing on the line, open to the right, as in the
    legend of DPC.
    """
    first = 12 - CURL_SPACING * (curls - 1) / 2 + 2
    crests = "".join(
        f"M{_point(first + CURL_SPACING * curl, 12)}a2.5 2.5 0 0 0 0 5"
        for curl in range(curls)
    )
    return (Shape(_lines(((2, 17), (22, 17))) + crests, stroke=SEA_COLOR, width=2),)


def _arrow(*, up: bool) -> tuple[Shape, ...]:
    """Return the arrow of rising or falling waves."""
    sign = -1 if up else 1
    head = _polygon([(6, 12 + 1 * sign), (12, 12 + 9 * sign), (18, 12 + 1 * sign)])
    stem = _lines(((12, 12 - 9 * sign), (12, 12 + 3 * sign)))
    return (
        Shape(stem, stroke=WAVES_COLOR, width=3),
        Shape(head, fill=WAVES_COLOR, stroke=WAVES_COLOR, width=1),
    )


def _thermometer(*, hot: bool, marked: bool) -> tuple[Shape, ...]:
    """Return a thermometer in its box, with an arrow: two heads when marked."""
    color = HOT_COLOR if hot else COLD_COLOR
    mercury_top = 7 if hot else 13
    tip, tail, back = (5, 19, 1) if hot else (19, 5, -1)
    heads = [
        (
            (15, tip + offset + 2.5 * back),
            (17.5, tip + offset),
            (20, tip + offset + 2.5 * back),
        )
        for offset in ((0, 3.5 * back) if marked else (0,))
    ]
    return (
        Shape(
            _rectangle(3, 2, 18, 20),
            fill=TEMPERATURE_COLOR,
            stroke=TEMPERATURE_BORDER,
            width=1,
        ),
        Shape(
            _rectangle(7.5, 4.5, 3.4, 12.5),
            fill=OUTLINE_COLOR,
            stroke=POLE_COLOR,
            width=0.8,
        ),
        Shape(_circle(9.2, 17.8, 2.6), fill=color, stroke=POLE_COLOR, width=0.8),
        Shape(_rectangle(8.4, mercury_top, 1.6, 17.8 - mercury_top), fill=color),
        Shape(_lines(((17.5, tail), (17.5, tip)), *heads), stroke=color, width=1.6),
    )


def _frozen_hill(
    outline: Sequence[tuple[float, float]], flake: float
) -> tuple[Shape, ...]:
    """Return a navy hill with a white snowflake on it."""
    return (
        Shape(_polygon(outline), fill=FROST_COLOR, stroke=FROST_COLOR, width=1),
        Shape(_snowflake(12, 15.5, flake), stroke=OUTLINE_COLOR, width=1.1),
    )


def _fog(*, broken: bool) -> tuple[Shape, ...]:
    """Return three bars of fog; the top one broken for fog at night."""
    top = (
        (((4, 6.5), (9.5, 6.5)), ((14.5, 6.5), (20, 6.5)))
        if broken
        else (((4, 6.5), (20, 6.5)),)
    )
    return (
        Shape(
            _lines(*top, ((4, 12), (20, 12)), ((4, 17.5), (20, 17.5))),
            stroke=FOG_COLOR,
            width=3,
        ),
    )


PICTOGRAMS: Final[Mapping[PhenomenonType, Pictogram]] = {
    PhenomenonType.SCATTERED_RAIN: Pictogram(
        (Shape(_drop(12, 12.5, 12), fill=RAIN_COLOR),)
    ),
    PhenomenonType.WIDESPREAD_RAIN: Pictogram(
        (Shape(_drop(12, 12.5, 16), fill=RAIN_COLOR),)
    ),
    PhenomenonType.LIGHT_SNOW: Pictogram(
        (Shape(_snowflake(12, 12, 8), stroke=SNOW_COLOR, width=1.7),)
    ),
    PhenomenonType.HEAVY_SNOW: Pictogram(
        (Shape(_snowflake(12, 12, 10), stroke=SNOW_COLOR, width=2.2),)
    ),
    PhenomenonType.ISOLATED_THUNDERSTORMS: Pictogram(
        (
            Shape(
                _polygon([(4, 9), (20, 9), (12, 22)]),
                fill=OUTLINE_COLOR,
                stroke=THUNDERSTORM_COLOR,
                width=1.6,
            ),
            Shape(_bolt(12, 14.2, 8.5), fill=THUNDERSTORM_COLOR),
            Shape(_drop(12, 4.5, 6), fill=RAIN_COLOR),
        )
    ),
    PhenomenonType.SCATTERED_THUNDERSTORMS: Pictogram(
        (Shape(_bolt(12, 12, 18), fill=THUNDERSTORM_COLOR),)
    ),
    PhenomenonType.WIDESPREAD_THUNDERSTORMS: Pictogram(
        (Shape(_bolt(12, 12, 22), fill=THUNDERSTORM_COLOR),)
    ),
    PhenomenonType.STRONG_WIND: Pictogram(
        (
            Shape(_circle(12, 12, 10), fill=WIND_COLOR),
            Shape(
                "M5.5 9.5h8a2.2 2.2 0 1 0-2.2-2.2M5.5 13h11a2.4 2.4 0 1 1-2.4 2.4"
                "M5.5 16.5h4",
                stroke=OUTLINE_COLOR,
                width=1.7,
            ),
        )
    ),
    PhenomenonType.GALE: Pictogram(_windsock(length=14, droop=18, bands=4)),
    PhenomenonType.STORM: Pictogram(_windsock(length=17, droop=0, bands=5)),
    PhenomenonType.FREQUENT_GUSTS: Pictogram(
        (
            Shape(_spiral(12, 11, 2.2, 2), stroke=POLE_COLOR, width=1.8),
            Shape(
                _lines(((3, 21), (8, 16.5)), ((7, 22), (11, 18.5))),
                stroke=POLE_COLOR,
                width=1.8,
            ),
        )
    ),
    PhenomenonType.ICE_ON_HILLS: Pictogram(
        _frozen_hill([(4, 21.5), (9.5, 6), (12, 3.5), (14.5, 6), (20, 21.5)], flake=4)
    ),
    PhenomenonType.ICE_ON_PLAINS: Pictogram(
        _frozen_hill(
            [
                (1.5, 21.5),
                (1.5, 15),
                (5.5, 9.5),
                (8.5, 11),
                (12, 5),
                (15.5, 11),
                (18.5, 9.5),
                (22.5, 15),
                (22.5, 21.5),
            ],
            flake=5,
        )
    ),
    PhenomenonType.NIGHT_FOG: Pictogram(_fog(broken=True)),
    PhenomenonType.PERSISTENT_FOG: Pictogram(_fog(broken=False)),
    PhenomenonType.MODERATE_SEA: Pictogram(_sea(1)),
    PhenomenonType.ROUGH_SEA: Pictogram(_sea(2)),
    PhenomenonType.HIGH_SEA: Pictogram(_sea(3)),
    PhenomenonType.RISING_WAVES: Pictogram(_arrow(up=True)),
    PhenomenonType.FALLING_WAVES: Pictogram(_arrow(up=False)),
    PhenomenonType.HIGH_TEMPERATURES: Pictogram(_thermometer(hot=True, marked=False)),
    PhenomenonType.VERY_HIGH_TEMPERATURES: Pictogram(
        _thermometer(hot=True, marked=True)
    ),
    PhenomenonType.LOW_TEMPERATURES: Pictogram(_thermometer(hot=False, marked=False)),
    PhenomenonType.VERY_LOW_TEMPERATURES: Pictogram(
        _thermometer(hot=False, marked=True)
    ),
}
"""The pictogram of each phenomenon, after the legend of DPC."""

UNKNOWN_PICTOGRAM: Final = Pictogram((Shape(_circle(12, 12, 7), fill=UNKNOWN_COLOR),))
"""The pictogram of a code aiodpc does not know: a gray disc."""


def pictogram(phenomenon_type: PhenomenonType | None) -> Pictogram:
    """Return the pictogram of a type of phenomenon; a gray disc for ``None``.

    ``None`` is the type of a code aiodpc does not know
    (:attr:`aiodpc.Phenomenon.type`).
    """
    return UNKNOWN_PICTOGRAM if phenomenon_type is None else PICTOGRAMS[phenomenon_type]
