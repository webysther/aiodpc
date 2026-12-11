"""Tests of the sketches: the bulletins as their maps need them."""

from __future__ import annotations

import datetime as dt
from xml.etree import ElementTree as ET

import pytest

from aiodpc import (
    BulletinKind,
    CriticalityMap,
    CriticalitySketch,
    ImageFormat,
    Language,
    MapDrawing,
    VigilanceMap,
    VigilanceSketch,
)
from aiodpc.drawing import (
    WIDTH,
    MapFrame,
    draw_criticality,
    draw_vigilance,
)
from aiodpc.models import AlertLevel, Precipitation, RiskType

from . import CRIT_ID, ROME, VIGI_ID, load_json

SVG = "{http://www.w3.org/2000/svg}"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

TODAY = dt.date(2026, 11, 14)
TOMORROW = TODAY + dt.timedelta(days=1)

VIGILANCE_DAYS = ("oggi", "domani", "dopodomani")


def criticality_files() -> list[tuple[int, object]]:
    """Return the files of the criticality bulletin of the fixtures."""
    return [
        (0, load_json("criticality_today.json")),
        (1, load_json("criticality_tomorrow.json")),
    ]


def vigilance_files() -> list[tuple[int, object, object]]:
    """Return the files of the vigilance bulletin of the fixtures."""
    return [
        (offset, load_json(f"vigilance_{day}.json"), load_json(f"phenomena_{day}.json"))
        for offset, day in enumerate(VIGILANCE_DAYS)
    ]


def texts(svg: str) -> list[str | None]:
    """Return the lines of text of a drawing."""
    root = ET.fromstring(svg)  # noqa: S314 - the document is drawn by the tests
    return [text.text for text in root.iter(f"{SVG}text")]


def test_criticality_sketch() -> None:
    """Test the days of the sketch and its maps, those of the bulletin."""
    sketch = CriticalitySketch.of(CRIT_ID, iter(criticality_files()))

    assert sketch.id == CRIT_ID
    assert sketch.dates == (TODAY, TOMORROW)
    assert len(sketch.shapes.zones) == 2
    assert sketch.draw(TODAY) == draw_criticality(load_json("criticality_today.json"))
    assert sketch.draw(TOMORROW, legend=None) == draw_criticality(
        load_json("criticality_tomorrow.json"), legend=None
    )
    assert sketch.draw(TODAY + dt.timedelta(days=2)) is None
    assert sketch.drawing(TODAY - dt.timedelta(days=1)) is None


def test_criticality_sketch_as_png() -> None:
    """Test a map of the sketch as PNG."""
    sketch = CriticalitySketch.of(CRIT_ID, criticality_files())

    png = sketch.draw(TODAY, image_format=ImageFormat.PNG)

    assert png is not None
    assert png.startswith(PNG_SIGNATURE)


def test_criticality_sketch_checks_the_language_first() -> None:
    """Test that an unknown language fails even for a day not covered."""
    sketch = CriticalitySketch.of(CRIT_ID, criticality_files())

    with pytest.raises(ValueError, match="Unsupported language"):
        sketch.draw(TODAY + dt.timedelta(days=5), legend="xx")


def test_vigilance_sketch() -> None:
    """Test the days of the sketch and its maps, those of the bulletin."""
    sketch = VigilanceSketch.of(VIGI_ID, iter(vigilance_files()))

    assert sketch.id == VIGI_ID
    assert sketch.dates == (TODAY, TOMORROW, TODAY + dt.timedelta(days=2))
    assert sketch.draw(TODAY, legend="it") == draw_vigilance(
        load_json("vigilance_oggi.json"), load_json("phenomena_oggi.json"), legend="it"
    )
    assert sketch.draw(
        TOMORROW, location=ROME, frame=MapFrame.ZONE, radius_km=50
    ) == draw_vigilance(
        load_json("vigilance_domani.json"),
        load_json("phenomena_domani.json"),
        location=ROME,
        frame=MapFrame.ZONE,
        radius_km=50,
    )
    assert sketch.draw(TODAY + dt.timedelta(days=3)) is None


def test_vigilance_sketch_as_png() -> None:
    """Test a map of the sketch as PNG."""
    sketch = VigilanceSketch.of(VIGI_ID, vigilance_files())

    png = sketch.draw(TODAY, legend=None, image_format=ImageFormat.PNG)

    assert png is not None
    assert png.startswith(PNG_SIGNATURE)


def test_vigilance_sketch_checks_its_arguments_first() -> None:
    """Test that a radius or a language is checked even for a day not covered."""
    sketch = VigilanceSketch.of(VIGI_ID, vigilance_files())
    later = TODAY + dt.timedelta(days=5)

    with pytest.raises(ValueError, match="Invalid phenomena distance"):
        sketch.drawing(later, location=ROME, radius_km=-1)
    with pytest.raises(ValueError, match="Unsupported language"):
        sketch.draw(later, legend="xx")


def test_maps_keep_their_sketch() -> None:
    """Test that a map builds its sketch once."""
    criticality = CriticalityMap(CRIT_ID, criticality_files())
    vigilance = VigilanceMap(VIGI_ID, vigilance_files())

    assert criticality.sketch() is criticality.sketch()
    assert criticality.sketch().dates == (TODAY, TOMORROW)
    assert vigilance.sketch() is vigilance.sketch()
    assert vigilance.sketch().id == VIGI_ID


def test_drawing_records_what_it_shows() -> None:
    """Test the levels, risks and precipitation a drawing records for its legend."""
    criticality = CriticalitySketch.of(CRIT_ID, criticality_files()).drawing(TODAY)
    vigilance = VigilanceSketch.of(VIGI_ID, vigilance_files()).drawing(
        TODAY + dt.timedelta(days=2)
    )

    assert isinstance(criticality, MapDrawing)
    assert criticality.kind is BulletinKind.CRITICALITY
    assert set(criticality.levels) == {AlertLevel.YELLOW, AlertLevel.RED}
    assert set(criticality.risks) == {RiskType.HYDRAULIC, RiskType.THUNDERSTORMS}
    assert vigilance is not None
    assert vigilance.kind is BulletinKind.VIGILANCE
    assert set(vigilance.precipitation) == {Precipitation.NONE, Precipitation.HEAVY}


def test_legend_alone() -> None:
    """Test the legend of a drawing on its own, as wide as asked."""
    drawing = CriticalitySketch.of(CRIT_ID, criticality_files()).drawing(TODAY)
    assert drawing is not None

    legend = drawing.legend_svg(Language.ITALIAN, width=300)
    root = ET.fromstring(legend)  # noqa: S314 - the document is drawn by the tests

    assert root.get("width") == "300"
    assert texts(legend) == [
        "Allerta gialla",
        "Allerta rossa",
        "Rischio idraulico",
        "Rischio temporali",
    ]
    assert {pattern.get("id") for pattern in root.iter(f"{SVG}pattern")} == {
        "yellow-thunderstorms"
    }
    assert ET.fromstring(drawing.legend_svg()).get("width") == str(WIDTH)  # noqa: S314


def test_legend_alone_keeps_the_pictograms() -> None:
    """Test that the legend of the phenomena draws their pictograms."""
    drawing = VigilanceSketch.of(VIGI_ID, vigilance_files()).drawing(TODAY)
    assert drawing is not None

    legend = drawing.legend_svg()
    root = ET.fromstring(legend)  # noqa: S314 - the document is drawn by the tests
    pictograms = {
        identifier
        for element in root.iter()
        if (identifier := element.get("id")) is not None
    }

    assert texts(legend)[0] == "Precipitation"
    assert pictograms
    assert all(name.startswith("phenomenon-") for name in pictograms)


def test_legend_of_a_green_zone() -> None:
    """Test that a zone without alert shows its level, and no risk."""
    geojson = load_json("criticality_today.json")
    assert isinstance(geojson, dict)
    for properties in (feature["properties"] for feature in geojson["features"]):
        properties["Rappresentata nella mappa"] = (
            "Assenza di fenomeni / NESSUNA ALLERTA"
        )
    drawing = CriticalitySketch.of(CRIT_ID, [(0, geojson)]).drawing(TODAY)

    assert drawing is not None
    assert drawing.levels == (AlertLevel.GREEN,)
    assert drawing.risks == ()
    assert texts(drawing.legend_svg()) == ["No alert"]


def test_legend_of_an_unknown_precipitation() -> None:
    """Test that a zone of unknown precipitation is not in the legend."""
    geojson = load_json("vigilance_oggi.json")
    assert isinstance(geojson, dict)
    for properties in (feature["properties"] for feature in geojson["features"]):
        properties["id_classificazione"] = None
        properties.pop("Quantitativi_previsti", None)
    drawing = VigilanceSketch.of(
        VIGI_ID, [(0, geojson, {"type": "FeatureCollection", "features": []})]
    ).drawing(TODAY)

    assert drawing is not None
    assert drawing.precipitation == ()
    assert texts(drawing.legend_svg()) == []
    assert ET.fromstring(drawing.legend_svg()).get("height") == "0"  # noqa: S314
    assert drawing.svg() == drawing.svg(legend=None)
