"""Tests of the maps of the bulletins drawn as SVG."""

from __future__ import annotations

import dataclasses
import datetime as dt
import re
from xml.etree import ElementTree as ET

import pytest

from aiodpc import (
    BulletinKind,
    CriticalityMap,
    DpcLocationError,
    DpcParseError,
    Language,
    Location,
    PhenomenonType,
    VigilanceMap,
)
from aiodpc.drawing import (
    AREA_BORDER_WIDTH,
    BORDER_WIDTH,
    DARK_STYLE,
    HEIGHT,
    ITALY_CANVAS,
    ITALY_HEIGHT,
    LEGEND_WIDTH,
    MARKER_SYMBOL,
    PICTOGRAM_SIZE,
    SMALLEST_MAP_SHARE,
    WIDTH,
    MapFrame,
    _decimal,
    criticality_drawing,
    criticality_zones,
    draw_criticality,
    draw_legend,
    draw_vigilance,
    legend_texts,
    simplify,
)
from aiodpc.shapes import ZoneShapes

from . import CRIT_ID, PARIS, ROME, VIGI_ID, load_json

SVG = "{http://www.w3.org/2000/svg}"

TODAY = dt.date(2026, 11, 14)


def parse(svg: str) -> ET.Element:
    """Return the root of an SVG document, checking that it is well formed."""
    return ET.fromstring(svg)  # noqa: S314 - the document is drawn by the tests


def child(element: ET.Element, tag: str) -> ET.Element:
    """Return the first child of an element with a tag of SVG."""
    found = element.find(f"{SVG}{tag}")
    assert found is not None, tag
    return found


def map_group(root: ET.Element) -> ET.Element:
    """Return the group of the map: its zones, then what is over them."""
    return root.findall(f"{SVG}g")[0]


def legend_group(root: ET.Element) -> ET.Element:
    """Return the group of the legend, below the map."""
    groups = root.findall(f"{SVG}g")
    assert len(groups) == 2, "a map with a legend has its group, then the legend"
    return groups[1]


def zones_group(root: ET.Element) -> ET.Element:
    """Return the group of the zones of a map."""
    return map_group(root).findall(f"{SVG}g")[0]


def zone_fills(svg: str) -> list[str | None]:
    """Return the fill of each zone of a map, in the order of the file."""
    zones = zones_group(parse(svg))
    return [path.get("fill") for path in zones.findall(f"{SVG}path")]


def overlays(svg: str) -> ET.Element:
    """Return the group of what is drawn over the zones."""
    return map_group(parse(svg)).findall(f"{SVG}g")[1]


def legend_lines(svg: str) -> list[str | None]:
    """Return the lines of text of the legend, column by column."""
    return [text.text for text in legend_group(parse(svg)).iter(f"{SVG}text")]


def test_italy_is_in_the_frame_of_the_previews() -> None:
    """Test that a map of Italy has the size and projection of the previews."""
    root = parse(draw_criticality(load_json("criticality_today.json"), legend=None))

    # The pixels of the previews, without the empty sea below Lampedusa
    assert root.get("viewBox") == f"0 0 {WIDTH} {ITALY_HEIGHT}"
    assert (root.get("width"), root.get("height")) == ("700", "800")
    assert len(root.findall(f"{SVG}g")) == 1  # the map, no legend
    assert map_group(root).attrib == {}  # whole, neither shrunk nor clipped
    # Rome, where the zone "Bacini di Roma" is in the preview of 20261114_1424
    assert ITALY_CANVAS.project(41.9, 12.5) == pytest.approx((372.8, 378.1), abs=0.1)


def test_criticality_colors_and_patterns() -> None:
    """Test that each zone has the color of its level and the marks of its risk."""
    svg = draw_criticality(
        load_json("real/criticality_20261113_1434_today.json"), legend=None
    )
    patterns = {
        pattern.get("id"): pattern for pattern in parse(svg).iter(f"{SVG}pattern")
    }

    # Yellow for the hydrogeological risk, orange for it, yellow for the hydraulic
    assert zone_fills(svg) == [
        "url(#yellow-hydrogeological)",
        "url(#orange-hydrogeological)",
        "#f8f865",
    ]
    assert set(patterns) == {"yellow-hydrogeological", "orange-hydrogeological"}
    orange = patterns["orange-hydrogeological"]
    assert child(orange, "rect").get("fill") == "#f0bf01"
    assert orange.find(f"{SVG}path") is not None  # the stripes
    assert orange.get("width") == "9"


def test_thunderstorms_are_dots_and_hydraulic_plain() -> None:
    """Test the dots of thunderstorms, and a red zone of the hydraulic risk."""
    svg = draw_criticality(load_json("criticality_today.json"))
    pattern = next(parse(svg).iter(f"{SVG}pattern"))

    assert zone_fills(svg) == ["url(#yellow-thunderstorms)", "#fd6767"]
    assert pattern.find(f"{SVG}circle") is not None


def test_zone_without_level_or_geometry() -> None:
    """Test that an unknown level is not filled, and a zone without area not drawn."""
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"Rappresentata nella mappa": "?"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[12, 41], [13, 41], [13, 42], [12, 41]]],
                },
            },
            {"type": "Feature", "properties": {}, "geometry": None},
        ],
    }

    assert zone_fills(draw_criticality(geojson)) == ["none"]


def test_invalid_geometry() -> None:
    """Test that a zone that is not an area is an error of the file."""
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {"type": "Point", "coordinates": [12, 41]},
            }
        ],
    }

    with pytest.raises(DpcParseError, match="invalid zone geometry"):
        draw_criticality(geojson)


def test_vigilance_colors_and_pictograms() -> None:
    """Test the precipitation of each zone and the pictogram of each phenomenon."""
    phenomena = load_json("phenomena_oggi.json")
    assert isinstance(phenomena, dict)
    # A phenomenon unknown to aiodpc, one without position, one far from Italy
    phenomena["features"] += [
        {"type": "Feature", "properties": {"id_fenomeno": 999, "lat": 42, "lon": 12}},
        {"type": "Feature", "properties": {"id_fenomeno": 5}},
        {"type": "Feature", "properties": {"id_fenomeno": 1, "lat": 60, "lon": 12}},
    ]

    svg = draw_vigilance(load_json("vigilance_oggi.json"), phenomena)
    root = parse(svg)
    x, y = ITALY_CANVAS.project(42, 12)
    unknown = overlays(svg)[-1]

    # Light in Lazio, heavy in Lombardy
    assert zone_fills(svg) == ["#dbfffe", "#96b9ff"]
    # Thunderstorms (5), a rough sea (41) and the unknown code, each defined once
    assert [use.get("href") for use in overlays(svg)] == [
        "#phenomenon-5",
        "#phenomenon-41",
        "#phenomenon-999",
    ]
    assert [symbol.get("id") for symbol in root.iter(f"{SVG}symbol")] == [
        "phenomenon-5",
        "phenomenon-41",
        "phenomenon-999",
    ]
    # Centered on its position, at the size of the pictograms of DPC
    assert float(unknown.get("x", "")) == pytest.approx(x - PICTOGRAM_SIZE / 2, abs=0.1)
    assert float(unknown.get("y", "")) == pytest.approx(y - PICTOGRAM_SIZE / 2, abs=0.1)
    assert unknown.get("width") == str(PICTOGRAM_SIZE)


def test_marker_and_radius() -> None:
    """Test the marker of a location, and the circle of the phenomena around it."""
    svg = draw_vigilance(
        load_json("vigilance_oggi.json"),
        {"type": "FeatureCollection", "features": []},
        location=ROME,
        radius_km=50,
    )
    circle, marker = overlays(svg)
    x, y = ITALY_CANVAS.project(ROME.latitude, ROME.longitude)

    assert (float(circle.get("cx", "")), float(circle.get("cy", ""))) == pytest.approx(
        (x, y), abs=0.1
    )
    # 50 km at the latitude of Rome: about 27 pixels of the previews
    assert float(circle.get("r", "")) == pytest.approx(27.3, abs=0.1)
    assert marker.get("d") == MARKER_SYMBOL


@pytest.mark.parametrize(("location", "radius_km"), [(None, 50), (ROME, 0), (ROME, -1)])
def test_invalid_radius(location: Location | None, radius_km: float) -> None:
    """Test that a radius needs a location and more than 0 km."""
    with pytest.raises(ValueError, match="radius"):
        draw_vigilance(
            load_json("vigilance_oggi.json"),
            load_json("phenomena_oggi.json"),
            location=location,
            radius_km=radius_km,
        )


def test_frame_of_the_zone() -> None:
    """Test that a map of a zone shows it, and leaves out the zones far from it."""
    svg = draw_criticality(
        load_json("criticality_today.json"),
        location=ROME,
        frame=MapFrame.ZONE,
        legend=None,
    )
    root = parse(svg)
    width, height = int(root.get("width", "")), int(root.get("height", ""))

    # The rectangle of Rome, 1° by 0.8°, fills the width; Lombardy is out of it
    assert zone_fills(svg) == ["url(#yellow-thunderstorms)"]
    assert (width, height) == (WIDTH, 752)
    assert root.get("viewBox") == f"0 0 {width} {height}"
    # The border of the zone, then the marker
    border, _marker = overlays(svg)
    assert border.get("stroke-width") == str(AREA_BORDER_WIDTH)


def test_frame_of_the_zone_holds_the_radius() -> None:
    """Test that a map of a zone grows to show the circle of the phenomena."""
    zones = load_json("vigilance_oggi.json")
    phenomena = load_json("phenomena_oggi.json")
    zone = parse(draw_vigilance(zones, phenomena, location=ROME, frame=MapFrame.ZONE))
    wider = parse(
        draw_vigilance(
            zones, phenomena, location=ROME, frame=MapFrame.ZONE, radius_km=150
        )
    )

    # Drawn larger: the same pixels cover more ground
    assert zone.get("width") == wider.get("width") == str(WIDTH)
    circle = map_group(wider).findall(f"{SVG}g")[1].find(f"{SVG}circle")
    assert circle is not None
    assert float(circle.get("r", "")) < WIDTH / 2


def test_legend_paper_reaches_the_bottom() -> None:
    """Test that the paper of the legend covers the map to the bottom.

    The document rounds up the heights of the map and of the legend: the
    zones of a zone frame go on below the map, and a map that does not
    shrink is not clipped, so they would show in the pixels left below.
    """
    zones = load_json("vigilance_oggi.json")
    phenomena = load_json("phenomena_oggi.json")
    for svg in (
        draw_vigilance(zones, phenomena, legend="pt-BR"),
        draw_vigilance(zones, phenomena, location=ROME, frame=MapFrame.ZONE),
        draw_criticality(
            load_json("criticality_today.json"), location=ROME, frame=MapFrame.ZONE
        ),
    ):
        root = parse(svg)
        legend = legend_group(root)
        placed = re.fullmatch(
            r"translate\(0 ([\d.]+)\) scale\(([\d.]+)\)", legend.get("transform", "")
        )
        assert placed is not None
        top, scale = map(float, placed.groups())
        paper = float(child(legend, "rect").get("height", ""))

        assert top + paper * scale >= float(root.get("height", ""))
    # Among them, a map that does not shrink, without a clip
    assert "clip-path" not in map_group(parse(svg)).attrib


def test_frame_of_the_zone_needs_a_location_in_a_zone() -> None:
    """Test the errors of a map of the zone of a location."""
    geojson = load_json("criticality_today.json")

    with pytest.raises(ValueError, match="needs the location"):
        draw_criticality(geojson, frame=MapFrame.ZONE)
    with pytest.raises(DpcLocationError):
        draw_criticality(geojson, location=PARIS, frame=MapFrame.ZONE)


def test_frame_of_the_zone_with_invalid_geometry() -> None:
    """Test that the zone of a location with broken rings is an error of the file."""
    # Its first polygon contains Rome; a position of the second has a single
    # coordinate, read only to frame the zone
    polygons = [[[[12, 41], [13, 41], [13, 42], [12, 42], [12, 41]]], [[[12.5]]]]
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {},
                "geometry": {"type": "MultiPolygon", "coordinates": polygons},
            }
        ],
    }

    with pytest.raises(DpcParseError, match="invalid zone geometry"):
        draw_criticality(geojson, location=ROME, frame=MapFrame.ZONE)


def size(svg: str) -> tuple[int, int]:
    """Return the width and height of a map."""
    root = parse(svg)
    return int(root.get("width", "")), int(root.get("height", ""))


@pytest.mark.parametrize("frame", [MapFrame.PROVINCE, MapFrame.REGION])
def test_frame_of_the_province_and_region(frame: MapFrame) -> None:
    """Test that a map of a province or region frames it, with its border."""
    svg = draw_criticality(
        load_json("criticality_today.json"),
        location=Location(ROME.latitude, ROME.longitude, "Roma"),
        frame=frame,
        legend=None,
    )

    border, marker = overlays(svg)
    assert border.get("fill") == "none"
    assert border.get("stroke-width") == str(AREA_BORDER_WIDTH)
    assert marker.get("d") == MARKER_SYMBOL
    # As large as fits in the previews
    width, height = size(svg)
    assert width == WIDTH or height == HEIGHT


def test_frame_of_the_region_is_larger_than_its_province() -> None:
    """Test that the same pixels of a region frame cover more ground."""
    zones = load_json("vigilance_oggi.json")
    phenomena = load_json("phenomena_oggi.json")

    def radius(frame: MapFrame) -> float:
        svg = draw_vigilance(
            zones, phenomena, location=ROME, frame=frame, radius_km=10, legend=None
        )
        circle = overlays(svg).find(f"{SVG}circle")
        assert circle is not None
        return float(circle.get("r", ""))

    # 10 km: Lazio is larger than the province of Rome, which is larger than
    # the alert zone of Rome
    assert radius(MapFrame.REGION) < radius(MapFrame.PROVINCE) < radius(MapFrame.ZONE)


def test_frame_of_a_province_holds_its_location_on_a_minor_island() -> None:
    """Test that the minor islands of a province are framed for a location on one."""
    geojson = load_json("criticality_today.json")
    agrigento = draw_criticality(
        geojson,
        location=Location(37.3111, 13.5765, "Agrigento"),
        frame=MapFrame.PROVINCE,
        legend=None,
    )
    lampedusa = draw_criticality(
        geojson,
        location=Location(35.5070, 12.6050, "Lampedusa e Linosa"),
        frame=MapFrame.PROVINCE,
        legend=None,
    )

    # Without Lampedusa the province is wide; with it, tall
    assert size(agrigento)[0] == WIDTH
    assert size(agrigento)[1] < HEIGHT
    assert size(lampedusa)[1] == HEIGHT


def test_frame_of_the_region_holds_the_radius() -> None:
    """Test the border, the circle and the marker of a vigilance map of a region."""
    svg = draw_vigilance(
        load_json("vigilance_oggi.json"),
        load_json("phenomena_oggi.json"),
        location=ROME,
        frame=MapFrame.REGION,
        radius_km=50,
        legend=None,
    )

    drawn = overlays(svg)
    assert drawn[0].get("stroke-width") == str(AREA_BORDER_WIDTH)
    assert drawn[1].tag == f"{SVG}circle"
    assert drawn[-1].get("d") == MARKER_SYMBOL


@pytest.mark.parametrize("frame", [MapFrame.PROVINCE, MapFrame.REGION])
def test_frame_of_an_area_needs_a_location_in_italy(frame: MapFrame) -> None:
    """Test the errors of a map of the province or region of a location."""
    geojson = load_json("criticality_today.json")

    with pytest.raises(ValueError, match=f"map of the {frame} of a location needs"):
        draw_criticality(geojson, frame=frame)
    with pytest.raises(DpcLocationError, match="not inside any province"):
        draw_criticality(geojson, location=PARIS, frame=frame)


def test_simplify() -> None:
    """Test that a line keeps its ends and its turns, not its straight points."""
    assert simplify([(0, 0), (5, 0.1), (10, 0)], 0.35) == [(0, 0), (10, 0)]
    assert simplify([(0, 0), (5, 3), (10, 0)], 0.35) == [(0, 0), (5, 3), (10, 0)]
    assert simplify([(0, 0), (1, 1)], 0.35) == [(0, 0), (1, 1)]
    # A closed ring: its first and last points are the same
    ring = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
    assert simplify(ring, 0.35) == ring


def test_simplify_a_long_border() -> None:
    """Test that a border of many points needs no recursion."""
    zigzag = [(float(x), float(x % 2)) for x in range(3_000)]

    assert len(simplify(zigzag, 0.35)) == len(zigzag)


@pytest.mark.parametrize(
    ("tenths", "text"),
    [(15, "1.5"), (-3, "-.3"), (20, "2"), (0, "0"), (-20, "-2"), (3, ".3")],
)
def test_decimal(tenths: int, text: str) -> None:
    """Test that the positions are written as short as SVG reads them."""
    assert _decimal(tenths) == text


def test_borders() -> None:
    """Test that the zones share the style of the borders of the previews."""
    zones = zones_group(parse(draw_criticality(load_json("criticality_today.json"))))

    assert zones.get("stroke-width") == str(BORDER_WIDTH)
    assert zones.get("fill-rule") == "evenodd"


def test_criticality_map_draws_its_days() -> None:
    """Test that the map of a day is drawn, and none for a day not covered."""
    criticality = CriticalityMap(
        CRIT_ID,
        [
            (0, load_json("criticality_today.json")),
            (1, load_json("criticality_tomorrow.json")),
        ],
    )

    today = criticality.draw(TODAY)
    tomorrow = criticality.draw(TODAY + dt.timedelta(days=1), location=ROME)

    assert today == draw_criticality(load_json("criticality_today.json"))
    assert criticality.draw(TODAY, legend=None) == draw_criticality(
        load_json("criticality_today.json"), legend=None
    )
    assert tomorrow is not None
    assert len(overlays(tomorrow)) == 1
    assert criticality.draw(TODAY + dt.timedelta(days=2)) is None
    assert criticality.draw(TODAY - dt.timedelta(days=1)) is None


def test_vigilance_map_draws_its_days() -> None:
    """Test the third day, which has no preview, and a radius in the map."""
    days = ("oggi", "domani", "dopodomani")
    vigilance = VigilanceMap(
        VIGI_ID,
        [
            (
                offset,
                load_json(f"vigilance_{day}.json"),
                load_json(f"phenomena_{day}.json"),
            )
            for offset, day in enumerate(days)
        ],
    )

    third = vigilance.draw(
        TODAY + dt.timedelta(days=2),
        location=ROME,
        frame=MapFrame.ZONE,
        radius_km=50,
        legend="it",
    )

    assert third is not None
    assert overlays(third).find(f"{SVG}circle") is not None
    assert legend_lines(third)[0] == "Precipitazioni"
    assert vigilance.draw(TODAY + dt.timedelta(days=3)) is None
    with pytest.raises(ValueError, match="Invalid phenomena distance"):
        vigilance.draw(TODAY, location=ROME, radius_km=float("nan"))


def test_legend_of_the_criticality_map() -> None:
    """Test the levels and the marks of the risks on the map, below it."""
    svg = draw_criticality(load_json("criticality_today.json"))
    root = parse(svg)
    legend = legend_group(root)
    swatches = [rect.get("fill") for rect in legend.iter(f"{SVG}rect")][1:]

    # Only those of the map: a yellow zone of thunderstorms, a red hydraulic one
    assert legend_lines(svg) == [
        "Yellow alert",
        "Red alert",
        "Hydraulic risk",
        "Thunderstorm risk",
    ]
    # Laid out across two thirds of the map, drawn larger: read on a phone
    background = legend.find(f"{SVG}rect")
    assert background is not None
    scale = WIDTH / LEGEND_WIDTH
    # Its paper goes down to the bottom of the document, rounded up to the tenth
    legend_height = round(scale * float(background.get("height", "")))
    assert background.get("width") == str(LEGEND_WIDTH)
    # No taller than the previews: the map shrinks a little, centered, to
    # leave its legend room
    map_height = HEIGHT - legend_height
    shrink = map_height / ITALY_HEIGHT
    assert root.get("height") == str(HEIGHT)
    assert legend.get("transform") == f"translate(0 {map_height}) scale({scale:.4g})"
    assert map_group(root).get("transform") == (
        f"translate({_decimal(round(WIDTH * (1 - shrink) / 2 * 10))} 0)"
        f" scale({shrink:.4g})"
    )
    assert map_group(root).get("clip-path") == "url(#map-frame)"
    # The risks on yellow: plain and dots, patterns of the map
    assert swatches == ["#f8f865", "#fd6767", "#f8f865", "url(#yellow-thunderstorms)"]
    assert {pattern.get("id") for pattern in root.iter(f"{SVG}pattern")} == {
        "yellow-thunderstorms"
    }


def test_legend_of_the_vigilance_map() -> None:
    """Test the precipitation, then the phenomena on the map by category.

    Only those of the map: two levels of precipitation, and each kind of
    phenomenon once.
    """
    phenomena = load_json("phenomena_oggi.json")
    assert isinstance(phenomena, dict)
    phenomena["features"] += [
        {"type": "Feature", "properties": {"id_fenomeno": 999, "lat": 42, "lon": 12}},
        {"type": "Feature", "properties": {"id_fenomeno": 60, "lat": 45, "lon": 9}},
    ]

    svg = draw_vigilance(load_json("vigilance_oggi.json"), phenomena, legend="it")

    assert legend_lines(svg) == [
        "Precipitazioni",
        "Deboli",
        "Elevati",
        "Rovesci o temporali a",
        "carattere isolato",
        "Stato del mare",
        "Mare agitato o molto",
        "agitato",
        "Temperature",
        "Temperature elevate o in",
        "sensibile aumento",
        "Fenomeno 999",
    ]


def test_legend_language() -> None:
    """Test the language of the legend, as a tag or a language, or none."""
    geojson = load_json("criticality_today.json")

    assert legend_lines(draw_criticality(geojson, legend=Language.GERMAN))[0] == (
        "Gelbe Warnung"
    )
    with pytest.raises(ValueError, match="Unsupported language"):
        draw_criticality(geojson, legend="xx")


def test_legend_below_a_zone() -> None:
    """Test that the legend of a zone hides the zones going on below the map."""
    svg = draw_criticality(
        load_json("criticality_today.json"), location=ROME, frame=MapFrame.ZONE
    )
    legend = legend_group(parse(svg))
    background = child(legend, "rect")

    assert background.get("fill") == "#fff"
    # Across the whole map, once drawn larger
    assert background.get("width") == str(LEGEND_WIDTH)
    assert legend.get("transform", "").endswith(f"scale({WIDTH / LEGEND_WIDTH:.4g})")


def test_legend_of_a_narrower_map() -> None:
    """Test that a map narrower than the previews has the same legend, scaled.

    The legend of a region taller than wide, 682 pixels wide, laid out across
    two thirds of its own width, fell into a single column.
    """
    shapes, (day,) = ZoneShapes.indexed([load_json("criticality_today.json")])
    wide = criticality_drawing(shapes, criticality_zones(day))
    narrow = dataclasses.replace(wide, width=682)
    wide_legend, narrow_legend = (
        legend_group(parse(drawing.svg())) for drawing in (wide, narrow)
    )

    # The same columns, scaled to the width of each map
    assert len(narrow_legend)
    assert [ET.tostring(element) for element in narrow_legend] == [
        ET.tostring(element) for element in wide_legend
    ]
    assert narrow_legend.get("transform", "").endswith(
        f" scale({682 / LEGEND_WIDTH:.4g})"
    )


def test_map_shrinks_for_its_legend_down_to_a_share() -> None:
    """Test that a long legend makes the map taller once the map is small.

    The map of a region as tall as the previews leaves its legend room down
    to ``SMALLEST_MAP_SHARE`` of its height, then the image grows taller.
    """
    shapes, (day,) = ZoneShapes.indexed([load_json("criticality_today.json")])
    tall = dataclasses.replace(
        criticality_drawing(shapes, criticality_zones(day)), height=HEIGHT
    )
    root = parse(tall.svg())
    long = parse(
        dataclasses.replace(
            tall, kind=BulletinKind.VIGILANCE, phenomena=tuple(range(900, 914))
        ).svg()
    )

    # A short legend: the map shrinks to leave it room
    assert root.get("height") == str(HEIGHT)
    # A long one: the map stops shrinking, the legend goes on below
    assert (
        map_group(long)
        .get("transform", "")
        .endswith(f" scale({SMALLEST_MAP_SHARE:.4g})")
    )
    assert int(long.get("height", "")) > HEIGHT
    assert (
        legend_group(long)
        .get("transform", "")
        .startswith(f"translate(0 {HEIGHT * SMALLEST_MAP_SHARE:g}) ")
    )


def test_whole_legend_of_the_criticality_map() -> None:
    """Test the legend of the criticality map on its own, with its patterns."""
    root = parse(draw_legend(BulletinKind.CRITICALITY, "it"))
    texts = [text.text for text in root.iter(f"{SVG}text")]

    assert texts[0] == "Nessuna allerta"
    assert len(texts) == 7  # four levels and three risks
    assert root.get("width") == str(WIDTH)
    assert {pattern.get("id") for pattern in root.iter(f"{SVG}pattern")} == {
        "yellow-thunderstorms",
        "yellow-hydrogeological",
    }


def test_whole_legend_of_the_vigilance_map() -> None:
    """Test that the legend of the vigilance map has every phenomenon."""
    root = parse(draw_legend(BulletinKind.VIGILANCE, width=400))
    symbols = [symbol.get("id") for symbol in root.iter(f"{SVG}symbol")]
    headings = [
        text.text for text in root.iter(f"{SVG}text") if text.get("font-weight")
    ]

    assert len(symbols) == len(PhenomenonType)
    assert headings == [
        "Precipitation",
        "Wind",
        "Frost",
        "Fog",
        "Sea state",
        "Waves",
        "Temperature",
    ]
    assert root.get("width") == "400"


def test_legend_texts() -> None:
    """Test that the texts of the legends are those of every language."""
    texts = legend_texts()

    assert {"No alert", "Nessuna allerta", "Fenomeno 0", "Gale"} <= texts
    assert set("0123456789") <= texts


def test_map_shown_no_taller_than_asked() -> None:
    """Test that a map fits a height where it is shown, with its pixels kept."""
    shapes, (day,) = ZoneShapes.indexed([load_json("criticality_today.json")])
    drawing = criticality_drawing(shapes, criticality_zones(day))
    root = parse(drawing.svg(shown_height=600))
    unsized = parse(drawing.svg(legend=None, shown_height=HEIGHT))

    # As wide as its height leaves it, its pixels in its viewBox
    assert root.get("viewBox") == f"0 0 {WIDTH} {HEIGHT}"
    assert (root.get("width"), root.get("height")) == ("467", "600")
    # Shorter than asked: at its pixels
    assert (unsized.get("width"), unsized.get("height")) == (str(WIDTH), "800")


def test_dark_where_the_viewer_is() -> None:
    """Test that a map has the classes its dark colors are given by.

    The paper, the borders, the marks of the risks, the levels, the texts of
    the legend and the radius; the pictograms and the marker keep theirs.
    """
    criticality = parse(
        draw_criticality(load_json("criticality_today.json"), legend="it")
    )
    vigilance = parse(
        draw_vigilance(
            load_json("vigilance_oggi.json"),
            load_json("phenomena_oggi.json"),
            location=ROME,
            radius_km=50,
        )
    )

    def classes(root: ET.Element) -> set[str]:
        return {
            name for element in root.iter() for name in element.get("class", "").split()
        }

    for root in (criticality, vigilance):
        assert child(root, "style").text == DARK_STYLE
        assert child(root, "rect").get("class") == "paper"
        assert zones_group(root).get("class") == "border"
        assert "text" in legend_group(root).get("class", "")
    assert {"paper", "border", "level", "mark", "text"} <= classes(criticality)
    assert {"paper", "border", "radius", "text"} <= classes(vigilance)
    # No precipitation is the paper, as its swatch
    (none,) = (
        element
        for element in parse(draw_legend(BulletinKind.VIGILANCE)).iter(f"{SVG}rect")
        if element.get("fill") == "#ffffff"
    )
    assert none.get("class") == "border paper"
    assert not any(element.get("class") for element in vigilance.iter(f"{SVG}symbol"))
