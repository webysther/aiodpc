# aiodpc

Async Python client for the open data of the Italian Civil Protection
Department (Dipartimento della Protezione Civile, DPC): the national alert
bulletins.

- **Bollettino di criticità idrogeologica e idraulica**: the alert level
  (green, yellow, orange, red) of each alert zone for today and tomorrow, for
  the hydraulic, thunderstorm and hydrogeological risks.
- **Bollettino di vigilanza meteorologica**: the expected precipitation of each
  vigilance zone for today, tomorrow and the day after, and the significant
  weather phenomena (heavy rain, wind, sea storms, frost, fog, temperatures).

Given a location (coordinates, optionally a municipality), aiodpc tells
whether it has a risk and which one, or returns the bulletins of its zone, day
by day. It is built on `asyncio` and `aiohttp`, has no Home Assistant
dependency and is fully typed.

## Installation

```bash
pip install aiodpc
```

Python 3.13 or later is required.

## Tutorial: from one question to the whole country

This tutorial grows like a math class: it starts with a yes or no about one
place and ends with every zone of Italy. It follows a practical story: a
network of **community kitchens** in several Italian cities that wants to warn
its volunteers and guests the day before an alert. The same steps serve a
school, a sports club, a parish, a farm or a town hall.

Every example is a complete script: copy, paste and run it. The outputs shown
are real, run on the afternoon of 15 November 2026.

The [tutorial notebook](https://github.com/webysther/aiodpc/blob/main/examples/tutorial.ipynb)
tells the same story with the maps of the alerts and the weather phenomena,
drawn from the data.

### 1. One place, one question

The simplest question has a yes or no answer: is there an alert in Rome
today? An alert is any level from yellow up.

```python
import asyncio

from aiodpc import DpcClient


async def main() -> None:
    async with DpcClient() as dpc:
        rome = dpc.location(41.9, 12.5)
        print(await rome.has_risk())


asyncio.run(main())
```

```text
False
```

### 2. Which risk, and until when

A yes needs more: which level, which risk and until when. The bulletin is
published in the afternoon and also covers tomorrow, which leaves time to warn
people. From midnight until the next bulletin, tomorrow is not published yet:
`risk()` then raises `DpcNoDataError`.

```python
import asyncio

from aiodpc import Day, DpcClient, DpcNoDataError


async def main() -> None:
    async with DpcClient() as dpc:
        rome = dpc.location(41.9, 12.5)
        for day in (Day.TODAY, Day.TOMORROW):
            try:
                risk = await rome.risk(day)
            except DpcNoDataError:  # after midnight, until DPC publishes
                print(f"{day.date()}: not published yet")
                continue
            print(f"{day.date()}: {risk}")
            print(f"  DPC says: {risk.description}")
            print(f"  valid until {risk.valid_until:%Y-%m-%d %H:%M}")


asyncio.run(main())
```

```text
2026-11-15: green
  DPC says: Assenza di fenomeni significativi prevedibili
  valid until 2026-11-16 00:00
2026-11-16: yellow (hydrogeological)
  DPC says: Ordinaria per rischio idrogeologico
  valid until 2026-11-17 00:00
```

A risk has:

- `level`: an `AlertLevel`, `green`, `yellow`, `orange` or `red`. Levels are
  ordered (`risk.level >= AlertLevel.ORANGE`); yellow and higher are alerts
  (`risk.is_alert`).
- `types`: the `RiskType`s at that level: `HYDRAULIC`, `THUNDERSTORMS`,
  `HYDROGEOLOGICAL`.
- `description`: the DPC summary, in Italian; `valid_until`: the midnight
  (Europe/Rome) that ends the day; `day`: the complete assessment of the day.

The location keeps its bulletin: it checks for a new one at most once a
minute and downloads it only when DPC publishes one, so `has_risk()` and
`risk()` can be called as often as needed.

### 3. The whole day: three risks and the weather

One level per day sums up three assessments: hydraulic (the main rivers),
thunderstorms and hydrogeological (landslides and the minor streams). The
second bulletin, the weather vigilance, adds the expected precipitation of the
next three days and the significant phenomena near the place.

```python
import asyncio

from aiodpc import DpcClient, Location

ROME = Location(41.9, 12.5)


async def main() -> None:
    async with DpcClient() as dpc:
        alerts = await dpc.get_criticality(ROME)
        weather = await dpc.get_vigilance(ROME, phenomena_within_km=30)

    for day in alerts:
        print(f"{day.date} {day.zone}: {day.level}")
        for risk in day.risks:
            print(f"  {risk.type:<16} {risk.level:<7} {risk.description}")

    for day in weather:
        print(f"{day.date} {day.zone}: {day.precipitation} precipitation")
        for phenomenon in day.phenomena:
            print(f"  {phenomenon.type}, {phenomenon.distance_km} km {phenomenon.direction}")


asyncio.run(main())
```

```text
2026-11-15 Bacini di Roma: green
  hydraulic        green   Assenza di fenomeni significativi prevedibili
  thunderstorms    green   Assenza di fenomeni significativi prevedibili
  hydrogeological  green   Assenza di fenomeni significativi prevedibili
2026-11-16 Bacini di Roma: yellow
  hydraulic        green   Assenza di fenomeni significativi prevedibili
  thunderstorms    green   Assenza di fenomeni significativi prevedibili
  hydrogeological  yellow  Ordinaria
2026-11-15 Comune di Roma: light precipitation
  scattered_rain, 25.2 km SW
2026-11-16 Comune di Roma: light precipitation
  scattered_rain, 20.2 km WNW
2026-11-17 Comune di Roma: light precipitation
  scattered_rain, 27.3 km SE
```

A criticality day has the `level` of its zone and the assessment of each risk
type: `day.hydraulic`, `day.thunderstorms`, `day.hydrogeological` (all of them
in `day.risks`). A vigilance day has the expected `precipitation` (a
`Precipitation`, from `none` to `very_heavy`) and the significant `phenomena`
near the location. A phenomenon's `type` (a `PhenomenonType`, such as
`light_snow`) says in English what its Italian `description` says, and its
`key`, its code and position, identifies it among those of its day, from one
bulletin to the next.

### 4. Many places, one download

Now the whole network of kitchens. Each bulletin is a single file for all of
Italy (about 18 MB a day for both), so download it once with
`get_criticality_map()` or `get_vigilance_map()` and read it at each place with
`at()`, which makes no request. A municipality makes the answer more precise,
since large cities span several zones, and a place outside Italy has no zone.

```python
import asyncio

from aiodpc import DpcClient, DpcLocationError, Location

KITCHENS = {
    "Turin": Location(45.07, 7.69, municipality="Torino"),
    "Milan": Location(45.46, 9.19, municipality="Milano"),
    "Bologna": Location(44.49, 11.34, municipality="Bologna"),
    "Florence": Location(43.77, 11.25, municipality="Firenze"),
    "Rome": Location(41.9, 12.5, municipality="Roma"),
    "Naples": Location(40.85, 14.27, municipality="Napoli"),
    "Palermo": Location(38.12, 13.36, municipality="Palermo"),
    "Lugano": Location(46.0, 8.95),  # Switzerland: no DPC zone
}


async def main() -> None:
    async with DpcClient() as dpc:
        criticality = await dpc.get_criticality_map()  # one download for all

    for city, place in KITCHENS.items():
        try:
            tomorrow = criticality.at(place).tomorrow
        except DpcLocationError:
            print(f"{city:<9} not covered by DPC")
            continue
        if tomorrow is None:  # after midnight, until DPC publishes
            print(f"{city:<9} not published yet")
            continue
        notice = "send a notice" if tomorrow.is_alert else "-"
        print(f"{city:<9} {tomorrow.level:<7} {notice:<14} {tomorrow.zone}")


asyncio.run(main())
```

```text
Turin     green   -              Pianura Torinese e Colline
Milan     green   -              Nodo Idraulico di Milano
Bologna   green   -              Collina bolognese
Florence  green   -              Arno-Firenze
Rome      yellow  send a notice  Bacini di Roma
Naples    yellow  send a notice  Piana campana, Napoli, Isole e Area vesuviana
Palermo   green   -              Nord-Occidentale e isole Egadi e Ustica
Lugano    not covered by DPC
```

`at()` raises `DpcLocationError` for a place outside every zone without
affecting the others. A map holds the decoded files (tens of MB): keep it only
while reading it. `at()` does no I/O, so it can also run in an executor.

### 5. The whole country

From a list of places to every zone of Italy, one level down: the DPC files
themselves, as typed objects with each zone, its municipalities and its shape.
They need the `schema` extra:

```bash
pip install "aiodpc[schema]"
```

```python
import asyncio
from collections import Counter

from aiodpc import DpcClient
from aiodpc.parsers import parse_assessment


async def main() -> None:
    async with DpcClient() as dpc:
        files = await asyncio.gather(
            dpc.get_criticality_file(offset=0), dpc.get_criticality_file(offset=1)
        )

    for day, file in enumerate(files, start=1):
        levels = Counter(
            parse_assessment(zone.properties.summary).level for zone in file.features
        )
        counts = ", ".join(f"{count} {level}" for level, count in sorted(levels.items()))
        print(f"day {day}: {len(file.features)} zones, {counts}")


asyncio.run(main())
```

```text
day 1: 187 zones, 157 green, 30 yellow
day 2: 187 zones, 151 green, 36 yellow
```

The shapes of the zones turn these numbers into a map: the
[tutorial notebook](https://github.com/webysther/aiodpc/blob/main/examples/tutorial.ipynb)
draws it with matplotlib.

![Alert level of each zone on 15 and 16 November 2026](https://raw.githubusercontent.com/webysther/aiodpc/main/examples/alert-map.png)

### 6. Keeping watch

Back to one place, with everything learned: a script that runs all the time
and writes the notice to share as soon as DPC announces an alert for tomorrow.

```python
import asyncio

from aiodpc import Day, DpcClient, DpcNoDataError

CHECK_EVERY_SECONDS = 30 * 60


async def main() -> None:
    async with DpcClient() as dpc:
        rome = dpc.location(41.9, 12.5, municipality="Roma")
        announced = None
        while True:
            try:
                risk = await rome.risk(Day.TOMORROW)
            except DpcNoDataError:  # after midnight, until DPC publishes
                risk = None
            if risk is not None and risk.is_alert and risk.day != announced:
                announced = risk.day
                print(
                    f"Notice for {risk.day.date:%A %d %B}: {risk.level} alert "
                    f"in {risk.day.zone} for {', '.join(risk.types)} risk.\n"
                    f"DPC: {risk.description}. Follow the official channels."
                )
            await asyncio.sleep(CHECK_EVERY_SECONDS)


asyncio.run(main())
```

```text
Notice for Monday 16 November: yellow alert in Bacini di Roma for hydrogeological risk.
DPC: Ordinaria per rischio idrogeologico. Follow the official channels.
```

Asking every 30 minutes costs little: `rome` downloads the bulletin only when
DPC publishes a new one. The criticality bulletin is published every day by
16:00 (Europe/Rome) and may be re-issued later the same day
("Aggiornamento"); the vigilance bulletin by 15:00.

### 7. Every language

DPC writes in Italian, but the kitchens' volunteers and guests speak many
languages. Every value of the bulletins has a text in thirteen of them:
English, Italian, Brazilian Portuguese, French, German, Spanish, Simplified
Chinese, Romanian, Arabic, Ukrainian, Albanian, Bengali and Hindi. So the same
notice can be written in each of them, the DPC description included.

```python
import asyncio

from aiodpc import Day, DpcClient, DpcNoDataError, Language, Translator


async def main() -> None:
    async with DpcClient() as dpc:
        rome = dpc.location(41.9, 12.5, municipality="Roma")
        try:
            risk = await rome.risk(Day.TOMORROW)
        except DpcNoDataError:  # after midnight, until DPC publishes
            print("Tomorrow is not published yet")
            return

    for language in Language:
        tell = Translator(language)
        print(f"{language:<7} {tell(Day.TOMORROW)}: {tell.risk(risk)}.")
        print(f"        DPC: {tell.description(risk)}.")


asyncio.run(main())
```

```text
en      Tomorrow: Yellow alert for hydrogeological risk.
        DPC: Ordinary criticality for hydrogeological risk.
it      Domani: Allerta gialla per rischio idrogeologico.
        DPC: Ordinaria per rischio idrogeologico.
pt-BR   Amanhã: Alerta amarelo para risco hidrogeológico.
        DPC: Criticidade ordinária para risco hidrogeológico.
fr      Demain: Alerte jaune pour risque hydrogéologique.
        DPC: Criticité ordinaire pour risque hydrogéologique.
de      Morgen: Gelbe Warnung für hydrogeologisches Risiko.
        DPC: Geringes Gefährdungspotenzial für hydrogeologisches Risiko.
es      Mañana: Alerta amarilla por riesgo hidrogeológico.
        DPC: Criticidad ordinaria por riesgo hidrogeológico.
zh-Hans 明天: 水文地质风险黄色预警.
        DPC: 水文地质风险一般危急程度.
ro      Mâine: Alertă galbenă pentru risc hidrogeologic.
        DPC: Criticitate ordinară pentru risc hidrogeologic.
ar      غداً: إنذار أصفر — الخطر الهيدروجيولوجي.
        DPC: خطورة عادية — الخطر الهيدروجيولوجي.
uk      Завтра: Жовте попередження — гідрогеологічний ризик.
        DPC: Звичайна критичність — гідрогеологічний ризик.
sq      Nesër: Paralajmërim i verdhë për rrezik hidrogjeologjik.
        DPC: Kritikalitet i zakonshëm për rrezik hidrogjeologjik.
bn      আগামীকাল: হলুদ সতর্কতা — জলভূতাত্ত্বিক ঝুঁকি.
        DPC: সাধারণ সংকটমাত্রা — জলভূতাত্ত্বিক ঝুঁকি.
hi      कल: जल-भूवैज्ञानिक जोखिम के लिए पीली चेतावनी.
        DPC: जल-भूवैज्ञानिक जोखिम के लिए सामान्य गंभीरता.
```

`Translator("pt-BR")` also takes tags such as `"pt_BR"` or `"it-IT"`. See
[Translations](#translations) for what it covers.

## Reference

### Days and validity

Each day carries its calendar `date` and `valid_until`, the midnight
(Europe/Rome) that ends it. Look days up by date rather than by position:
`bulletin.today`, `bulletin.tomorrow`, `bulletin.after_tomorrow` (vigilance
only) or `bulletin.on(date)`. After midnight the bulletin published the day
before still answers `today` with its second day until DPC publishes a new
one.

By default, days that are already over are not downloaded
(`skip_expired=False` to get them all, e.g. for a past `bulletin_id`).

### Polling the bulletins

`dpc.location()` polls efficiently for you. With the bulletins of
`get_criticality()` and `get_vigilance()`, check the latest ID and fetch the
bulletin only when it changed.

<details>
<summary>Example</summary>

```python
import asyncio

from aiodpc import BulletinKind, DpcClient, Location

ROME = Location(41.9, 12.5)
CHECK_EVERY_SECONDS = 30 * 60


async def main() -> None:
    async with DpcClient() as dpc:
        alerts = await dpc.get_criticality(ROME)
        print(f"Bulletin {alerts.id}")
        while True:
            await asyncio.sleep(CHECK_EVERY_SECONDS)
            latest = await dpc.latest_bulletin_id(BulletinKind.CRITICALITY)
            if latest != alerts.id:
                alerts = await dpc.get_criticality(ROME, bulletin_id=latest)
                print(f"New bulletin {alerts.id}")


asyncio.run(main())
```

</details>

Pass your own session with `DpcClient(session)`; the client never closes a
session it did not create.

### Raw DPC files

With `aiodpc[schema]`, the DPC files are available as typed DTOs, with clean
names for the DPC fields (`zone_name` for `"Nome zona"`), as in step 5. The
DTOs are strict, which is their purpose: when DPC changes its format they
raise `DpcParseError` saying where, e.g. ``Object missing required field `Nome
zona` - at `$.features[1].properties` ``. New fields are ignored. The rest of
aiodpc does not use them and keeps working when the data is incomplete.
`get_criticality_file()`, `get_vigilance_file()` and `get_phenomena_file()`
cover the three files; `aiodpc.schema` decodes files fetched by other means.

### Map previews

Each day of a bulletin has `image_url`, the preview of the national map: a PNG
of 700 × 900 pixels (DPC publishes none for the vigilance of the day after
tomorrow). DPC often publishes it blank, a single white color, and sometimes
replaces it later at the same address: from August to mid-November 2026, 88
of the 220 criticality previews were published blank, and only 33 were
replaced, after 7 to 227 minutes; 10 of the 214 vigilance previews.
`get_preview()` downloads a preview and returns `None` while it is blank, to
ask again later; `aiodpc.previews.is_blank_preview()` checks one downloaded
by other means, without an imaging library.

```python
import asyncio

from aiodpc import DpcClient, Location


async def main() -> None:
    async with DpcClient() as dpc:
        bulletin = await dpc.get_criticality(Location(41.9, 12.5))
        for day in bulletin:
            preview = await dpc.get_preview(day.image_url)
            if preview is None:  # blank: DPC may replace it later
                print(f"{day.date}: blank, ask again later")
            else:
                print(f"{day.date}: a PNG of {len(preview)} bytes")


asyncio.run(main())
```

```text
2026-11-16: blank, ask again later
2026-11-17: blank, ask again later
```

### Drawn maps

`CriticalityMap.draw()` and `VigilanceMap.draw()` draw the map of a day from
the bulletin itself, so it exists even while the preview is blank, and for the
vigilance of the day after tomorrow, which has no preview. The preview is a
picture, made of pixels; the drawn map is made of vectors (SVG), in the
projection, colors and pictograms of the preview, measured on it, and stays
sharp at any size:

![The vigilance preview of DPC for 14 November 2026 beside the map aiodpc draws from the same bulletin, with a detail of each enlarged four times](https://raw.githubusercontent.com/webysther/aiodpc/main/examples/vigilance-comparison.png)

The map of Italy is the frame of the previews without their empty sea at the
bottom, 700 × 800 pixels; `MapFrame.ZONE` frames the alert zone of a location
instead, and `MapFrame.PROVINCE` and `MapFrame.REGION` its province or region.
Each frame draws the border of what it frames; that of a province or region
crosses the zones, which do not follow it. The province is found by the
municipality of the location, or by its coordinates, in the territory of
ISTAT that [aioistat](https://pypi.org/project/aioistat/) bundles: offline,
read once. A `location` adds a marker, and `radius_km` the circle of the
phenomena around it. Below the map, a legend tells the levels and the risks,
or the precipitation and the phenomena, in the language of `legend` (English
by default, `None` for no legend): only those the map shows, so the legend of
a zone is a line or two, and a map with nothing to name has none. The map is SVG text by
default, or PNG bytes with `image_format=ImageFormat.PNG`. `None` when the
bulletin does not cover the day. Shown where the viewer is dark, such as a
page in a dark theme, the SVG is dark too: its paper, borders and legend,
with the colors of DPC for the levels, the precipitation and the phenomena.
A PNG is light, as the previews.

```python
import asyncio
from pathlib import Path

from aiodpc import Day, DpcClient, ImageFormat, Location, MapFrame


async def main() -> None:
    rome = Location(41.9, 12.5)
    async with DpcClient() as dpc:
        criticality = await dpc.get_criticality_map()
        vigilance = await dpc.get_vigilance_map()
    maps = {
        "criticality.svg": criticality.draw(Day.TODAY),
        "vigilance-rome.svg": vigilance.draw(
            Day.AFTER_TOMORROW,
            location=rome,
            frame=MapFrame.ZONE,
            radius_km=50,
            legend="it",
        ),
        "criticality-lazio.svg": criticality.draw(
            Day.TODAY,
            location=Location(41.9, 12.5, "Roma"),
            frame=MapFrame.REGION,
        ),
        "criticality.png": criticality.draw(
            Day.TODAY, image_format=ImageFormat.PNG
        ),
    }
    for name, drawn in maps.items():
        if drawn is None:
            print(f"{name}: the bulletin does not cover the day")
        elif isinstance(drawn, str):
            Path(name).write_text(drawn, encoding="utf-8")
            print(f"{name}: {len(drawn) // 1000} kB")
        else:
            Path(name).write_bytes(drawn)
            print(f"{name}: {len(drawn) // 1000} kB")


asyncio.run(main())
```

```text
criticality.svg: 132 kB
vigilance-rome.svg: 63 kB
criticality-lazio.svg: 87 kB
criticality.png: 432 kB
```

Here are the maps of 14 November 2026 around Lucca, framed on its region,
province and zone. Each legend lists only what its map shows: the orange alert
of Emilia-Romagna appears only in the frame of the region, and the sea state
only in the frame of the vigilance zone, the one that takes in a pictogram at
sea.

|  | `MapFrame.REGION` | `MapFrame.PROVINCE` | `MapFrame.ZONE` |
| --- | :-: | :-: | :-: |
| **Criticality** | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/examples/frames/criticality-region.svg" width="260" alt="Criticality map of 14 November 2026 framed on the region of Lucca, with its legend"> | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/examples/frames/criticality-province.svg" width="260" alt="Criticality map of 14 November 2026 framed on the province of Lucca, with its legend"> | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/examples/frames/criticality-zone.svg" width="260" alt="Criticality map of 14 November 2026 framed on the zone of Lucca, with its legend"> |
| **Vigilance** | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/examples/frames/vigilance-region.svg" width="260" alt="Vigilance map of 14 November 2026 framed on the region of Lucca, with its legend"> | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/examples/frames/vigilance-province.svg" width="260" alt="Vigilance map of 14 November 2026 framed on the province of Lucca, with its legend"> | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/examples/frames/vigilance-zone.svg" width="260" alt="Vigilance map of 14 November 2026 framed on the zone of Lucca, with its legend"> |

Drawing Italy takes under a second: draw it once and share it, as the
bulletin, rather than once per location. To draw later, keep the sketch of
the bulletin, not the bulletin (below).

A PNG needs `pip install "aiodpc[png]"`: it is drawn by
[resvg](https://github.com/linebender/resvg), which has wheels for every
platform of Home Assistant, twice the size of the map, sharp on the screens of
phones. resvg draws a text only with a font that has its characters, and a
server often has none, so aiodpc ships its own: Noto Sans with its Chinese,
Arabic, Bengali and Devanagari families
([SIL Open Font License](src/aiodpc/fonts/OFL.txt)), cut to the characters
of the legends, about 600 kB. `aiodpc.raster.to_png()` draws any SVG of
`aiodpc.drawing` as PNG.

#### Keeping a bulletin to draw it later

A `CriticalityMap` or `VigilanceMap` holds the decoded files of the bulletin,
which take tens of MB in memory. Its `sketch()` keeps only what the maps need:
the shape of each zone, stored once for all the days, and the level or the
precipitation of each zone and the phenomena of each day. That is about 2 MB,
and it draws any day, frame or legend later, after the map is gone. A sketch
takes under a second to build, and `draw()` builds it once. `drawing()` gives
the map of a day in no language, as a `MapDrawing`: `svg(legend)` is the map,
with its legend below it or without one, and `legend_svg(language, width=...)`
is the legend alone, with the levels, risks, precipitation and phenomena that
the drawing records:

```python
import asyncio

from aiodpc import Day, DpcClient, Location, MapFrame


async def main() -> None:
    rome = Location(41.9, 12.5, "Roma")
    async with DpcClient() as dpc:
        vigilance = await dpc.get_vigilance_map()
    sketch = vigilance.sketch()
    del vigilance  # the files of the bulletin are no longer needed
    for frame in (MapFrame.ITALY, MapFrame.REGION, MapFrame.ZONE):
        drawing = sketch.drawing(Day.TODAY, location=rome, frame=frame)
        if drawing is None:
            print("The bulletin does not cover the day")
            return
        legend = drawing.legend_svg("it")
        print(
            f"{frame}: {len(drawing.svg(legend=None)) // 1000} kB,"
            f" legend {len(legend) // 1000} kB,"
            f" {len(drawing.precipitation)} levels of precipitation,"
            f" {len(drawing.phenomena)} kinds of phenomena"
        )


asyncio.run(main())
```

```text
italy: 96 kB, legend 9 kB, 2 levels of precipitation, 10 kinds of phenomena
region: 76 kB, legend 2 kB, 2 levels of precipitation, 2 kinds of phenomena
zone: 50 kB, legend 1 kB, 1 levels of precipitation, 1 kinds of phenomena
```

Measured on the bulletins of 10 December 2026, the criticality map takes
21.3 MB in memory and its sketch 2.4 MB; the vigilance map takes 31.4 MB and
its sketch 1.8 MB.

#### Pictograms and legends

DPC draws the phenomena with pictograms that its files do not carry: a
phenomenon is only a code and a position. aiodpc draws them again as vectors,
after the [legend of DPC](https://raw.githubusercontent.com/pcm-dpc/DPC-Bollettini-Vigilanza-Meteorologica/master/files/legenda_bv_verticale.jpg),
each outlined in white so that it reads on any color:

|  | Code | Phenomenon |  | Code | Phenomenon |
| :-: | --: | --- | :-: | --: | --- |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/scattered_rain.svg" width="32" alt=""> | 1 | Scattered or intermittent rain | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/ice_on_plains.svg" width="32" alt=""> | 21 | Widespread ice on the ground in the plains |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/widespread_rain.svg" width="32" alt=""> | 2 | Widespread and continuous rain | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/night_fog.svg" width="32" alt=""> | 30 | Widespread fog at night and early morning |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/light_snow.svg" width="32" alt=""> | 3 | Light or moderate snowfall | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/persistent_fog.svg" width="32" alt=""> | 31 | Widespread fog, persisting in the daytime |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/heavy_snow.svg" width="32" alt=""> | 4 | Heavy snowfall | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/moderate_sea.svg" width="32" alt=""> | 40 | Moderate sea |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/isolated_thunderstorms.svg" width="32" alt=""> | 5 | Isolated showers or thunderstorms | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/rough_sea.svg" width="32" alt=""> | 41 | Rough or very rough sea |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/scattered_thunderstorms.svg" width="32" alt=""> | 6 | Scattered showers or thunderstorms | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/high_sea.svg" width="32" alt=""> | 42 | High or very high sea |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/widespread_thunderstorms.svg" width="32" alt=""> | 7 | Widespread showers or thunderstorms | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/rising_waves.svg" width="32" alt=""> | 50 | Rising waves |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/strong_wind.svg" width="32" alt=""> | 10 | Strong wind | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/falling_waves.svg" width="32" alt=""> | 51 | Falling waves |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/gale.svg" width="32" alt=""> | 11 | Gale | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/high_temperatures.svg" width="32" alt=""> | 60 | High or noticeably rising temperatures |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/storm.svg" width="32" alt=""> | 12 | Storm | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/very_high_temperatures.svg" width="32" alt=""> | 61 | Very high or sharply rising temperatures |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/frequent_gusts.svg" width="32" alt=""> | 13 | Frequent gusts | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/low_temperatures.svg" width="32" alt=""> | 62 | Low or noticeably falling temperatures |
| <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/ice_on_hills.svg" width="32" alt=""> | 20 | Widespread ice on the ground in the hills | <img src="https://raw.githubusercontent.com/webysther/aiodpc/main/assets/pictograms/very_low_temperatures.svg" width="32" alt=""> | 63 | Very low or sharply falling temperatures |

Here every one of them is on the zones of 14 November 2026, with its legend:
a demonstration, not a bulletin.

<img src="https://raw.githubusercontent.com/webysther/aiodpc/main/examples/every-phenomenon.svg" width="100%" alt="Every pictogram on the zones of the vigilance of 14 November 2026, with the legend in English">

`aiodpc.pictograms.pictogram(type)` gives the pictogram of a
`PhenomenonType` (a gray disc for `None`, the type of a code aiodpc does not
know), and its `svg(size)` a document of `size` pixels.
`aiodpc.drawing.draw_legend(kind, language)` draws the whole legend of the map
of a bulletin on its own, every phenomenon included, such as to show beside
the previews of DPC, which have none:

```python
from pathlib import Path

from aiodpc import BulletinKind, PhenomenonType
from aiodpc.drawing import draw_legend
from aiodpc.pictograms import pictogram

for phenomenon_type in PhenomenonType:
    Path(f"{phenomenon_type}.svg").write_text(
        pictogram(phenomenon_type).svg(48), encoding="utf-8"
    )
for kind in BulletinKind:
    Path(f"{kind}-legend.svg").write_text(draw_legend(kind, "it"), encoding="utf-8")
print(f"{len(PhenomenonType)} pictograms and {len(BulletinKind)} legends")
```

```text
24 pictograms and 2 legends
```

The same files, for every language, are in
[`assets/`](https://github.com/webysther/aiodpc/tree/main/assets) and attached
to each release: `aiodpc-assets-vX.Y.Z.zip`, with
`pictograms/<type>.svg` and `legends/<bulletin>.<language>.svg`.

### Municipality

With `dpc.location(41.9, 12.5, municipality="Roma")` or
`Location(41.9, 12.5, municipality="Roma")`, the zones that list the
municipality within 60 km of the coordinates are considered and the one with
the highest level is used; `zone` is the zone containing the coordinates.
Large municipalities span several zones.

DPC lists the municipalities by name, and a few names belong to two
municipalities far apart, such as Peglio, in Lombardy and in the Marche: the
zones far from the coordinates list the other one. When no zone near the
coordinates lists the municipality, the zone containing them is used, with a
warning.

In South Tyrol either the Italian or the German name works (`"Bolzano"` or
`"Bozen"`), although DPC writes them as `"Bolzano/Bozen"` in the criticality
bulletin and as `"Bolzano"` in the vigilance bulletin.

### Coverage check

`await dpc.is_location_covered(Location(lat, lon))` returns whether the
coordinates are inside a DPC alert zone, for example to validate a
configuration.

`await dpc.get_alert_zone(Location(lat, lon))` returns the alert zone of the
coordinates with its municipalities (`zone.name`, `zone.municipalities`), for
example to let a user pick a municipality, and raises `DpcLocationError` when
the coordinates are in no zone.

### Errors

All errors derive from `DpcError`:

- `DpcConnectionError`: network error, HTTP error status or timeout.
- `DpcParseError`: invalid JSON or unexpected data format.
- `DpcLocationError`: the location is not inside any zone of the bulletin.
- `DpcNoDataError`: no published bulletin covers the requested day.

Invalid arguments (coordinates, bulletin IDs) raise `ValueError`.

### Translations

Every value of the models is an enum: `AlertLevel`, `Criticality`,
`RiskType`, `Precipitation`, `PhenomenonCategory`, `PhenomenonType`,
`CompassPoint`, `Day` and `BulletinKind`. They print as English codes
(`orange`, `ordinary`, `hydrogeological`, `very_heavy`, `light_snow`, `WNW`),
ready to be used as translation keys. The texts DPC writes are kept in
Italian (`description`), and read into enums: `criticality` (`"Ordinaria"` is
`Criticality.ORDINARY`) and `mapped_risk`, the one risk the summary of a zone
names, the one the DPC map shows.

`aiodpc.i18n` has a text for every value in English, Italian, Brazilian
Portuguese, French, German, Spanish, Simplified Chinese, Romanian, Arabic,
Ukrainian, Albanian, Bengali and Hindi; the tests check that none is missing.
A `Translator` tells them in one language:

- `tell(value)`: the label of any value, e.g. `tell(AlertLevel.YELLOW)` is
  "Alerta amarelo" in Brazilian Portuguese.
- `tell.risk(risk)`: the alert and its risk types, "Alerta amarelo para risco
  hidrogeológico".
- `tell.description(risk)`, also of a `CriticalityDay` or `RiskAssessment`:
  the DPC text, "Criticidade ordinária para risco hidrogeológico". In
  Italian it is the text DPC wrote; a text aiodpc does not recognise is
  returned as DPC wrote it rather than lost.
- `tell.phenomenon(phenomenon)`: "Chuvas esparsas ou intermitentes, 20,2 km
  ONO", with the decimal separator and compass points of the language.

The names of the zones and municipalities are proper names and are not
translated. `Language.of(tag)` returns the language of a tag, or `None` when
aiodpc does not speak it; `aiodpc.i18n.TRANSLATIONS` holds every text.

The [data dictionary](https://github.com/webysther/aiodpc/blob/main/docs/data-dictionary.xlsx)
lists every field of the DPC files and every value they take, with a numeric
code, the text DPC writes and its translations, as a proposal of data model.

### Numeric codes and compact bulletins

Every value has a numeric `code`, and `from_code()` gives it back:
`AlertLevel.YELLOW.code` is 2, `RiskType.from_code(3)` is
`RiskType.HYDROGEOLOGICAL`. Where DPC publishes a code it is that code
(`id_fenomeno` for `PhenomenonType`, `id_classificazione` for
`Precipitation`); the others are aiodpc's, listed in the
[data dictionary](https://github.com/webysther/aiodpc/blob/main/docs/data-dictionary.xlsx).
Codes never change once released.

`CriticalityMap.compact()` and `VigilanceMap.compact()` give a whole bulletin
as numbers: one record of codes per zone and day, and the zones in a table of
their own (`ZoneTable`), coded by their position in name order. The zones are
almost all the bytes of the DPC files and change rarely; the table's
`fingerprint` changes when they do, so a consumer keeps the table and fetches
it again only then. `to_json()` writes a bulletin as one JSON document on a
single line, with the records and, for the vigilance bulletin, the
phenomena: the bulletins of a period are a JSON Lines file, one per line. The
zone table has `to_json()` and `to_geojson()` (the shapes, to publish once
per fingerprint).

```python
import asyncio
import json

from aiodpc import AlertLevel, DpcClient, RiskType, Translator


async def main() -> None:
    async with DpcClient() as dpc:
        criticality = (await dpc.get_criticality_map()).compact()
        vigilance = (await dpc.get_vigilance_map()).compact()

    documents = {
        "criticality": criticality.to_json(),
        "vigilance": vigilance.to_json(),
        "zones": criticality.zones.to_json(),
    }
    for name, text in documents.items():
        print(f"{name:<12} {len(text.encode()):>7,} bytes")
    print(json.loads(documents["criticality"])["columns"])

    # One bulletin per line: the history of the bulletins as JSON Lines
    with open("criticality.jsonl", "a", encoding="utf-8") as file:
        file.write(documents["criticality"] + "\n")

    # The codes give the values back, in any language
    tell = Translator("pt-BR")
    rome = criticality.zones.code_of("Bacini di Roma")
    for record in criticality.records:
        if record.zone == rome:
            risk = RiskType.from_code(record.mapped_risk)
            print(record, tell(AlertLevel(record.level)), risk and tell(risk))


asyncio.run(main())
```

Run on 16 November 2026, when the criticality bulletin of the day before
still covered its second day:

```text
criticality    3,822 bytes
vigilance      5,742 bytes
zones        123,624 bytes
['day', 'zone', 'level', 'criticality', 'mapped_risk', 'hydraulic', 'thunderstorms', 'hydrogeological']
CriticalityRecord(day=1, zone=30, level=2, criticality=2, mapped_risk=3, hydraulic=1, thunderstorms=1, hydrogeological=2) Alerta amarelo Risco hidrogeológico
```

A full day of both bulletins is about 15 kB of JSON instead of 19 MB of
GeoJSON. The [study](https://github.com/webysther/aiodpc/blob/main/docs/study/en.md)
measures it and proposes this model to DPC.

The bulletins of a whole quarter in this form, one JSON document per line,
are in [`data`](https://github.com/webysther/aiodpc/tree/main/data), with
examples in pandas and DuckDB: 1.1 MB for the 1.8 GB that DPC published in
the third quarter of 2026.

### Low-level API

- `aiodpc.parsers`: pure parsing functions taking the decoded GeoJSON, to parse
  one download for several locations or to test without network.
- `aiodpc.urls`: URLs of the bulletin files.
- `aiodpc.previews`: `is_blank_preview()`, whether a preview of a map,
  downloaded by other means, is blank.
- `aiodpc.drawing`: `draw_criticality()` and `draw_vigilance()`, the maps of
  a day from its decoded GeoJSON; `criticality_drawing()` and
  `vigilance_drawing()`, the same as a `MapDrawing` from the shapes of the
  zones; and the measured constants they draw with.
- `aiodpc.shapes`: `ZoneShapes`, the shape of each zone of a bulletin, once
  for all its days, and the zone that contains a location.
- `aiodpc.pictograms`: the pictogram of each `PhenomenonType`, as SVG.
- `aiodpc.raster`: `to_png()`, an SVG of `aiodpc.drawing` as PNG
  (`aiodpc[png]`).
- `aiodpc.discovery`: the latest bulletin ID is read from the DPC map pages by
  default (`MapPageIdSource`); implement `BulletinIdSource` to use another
  source.

## Data source and attribution

The data is published by the Dipartimento della Protezione Civile on
[mappe.protezionecivile.gov.it](https://mappe.protezionecivile.gov.it/) and
GitHub
([pcm-dpc/DPC-Bollettini-Criticita-Idrogeologica-Idraulica](https://github.com/pcm-dpc/DPC-Bollettini-Criticita-Idrogeologica-Idraulica),
[pcm-dpc/DPC-Bollettini-Vigilanza-Meteorologica](https://github.com/pcm-dpc/DPC-Bollettini-Vigilanza-Meteorologica))
under the [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
license. Applications showing the data must credit:

> Dipartimento della Protezione Civile – Presidenza del Consiglio dei Ministri

The text is available as `aiodpc.ATTRIBUTION`. The maps of a province or
region also show the boundaries of ISTAT, also under CC BY 4.0, which must be
credited as `aioistat.BOUNDARIES_ATTRIBUTION`:

> ISTAT - Istituto Nazionale di Statistica, Confini delle unità amministrative a fini statistici

This project is not affiliated with or endorsed by DPC. The bulletins are
official, but this library is not: for safety decisions, always refer to
the official DPC and regional channels.

## Development

```bash
python -m venv .venv && . .venv/bin/activate
pip install --editable . --group dev   # pip >= 25.1
ruff format --check . && ruff check .
mypy
pytest --cov
```

To write the data dictionary again from the tables of aiodpc:

```bash
pip install --editable . --group docs
python docs/data_dictionary.py
```

To run the tutorial notebook again with today's bulletins (it also writes
`examples/alert-map.png`, the map of the README):

```bash
pip install --editable . --group notebook
jupyter nbconvert --to notebook --execute --inplace examples/tutorial.ipynb
```

To draw the other images of the README again, from the archive of DPC, and
the files of `assets/` from the drawing of aiodpc (`tests/test_assets.py`
fails until they are):

```bash
pip install --editable ".[png]" pillow
python examples/maps.py
python scripts/assets.py
```

The fonts of the PNG are cut from the variable fonts of
[Google Fonts](https://github.com/google/fonts) (`ofl/notosans*`); cut them
again when a legend gains a character (`tests/test_raster.py` fails until
then):

```bash
pip install fonttools
python scripts/fonts.py FOLDER_OF_THE_FONTS
```

The tests never reach DPC: a local HTTPS server answers for the DPC hosts.
`tests/fixtures/real` holds unmodified excerpts of real bulletins to guard the
data format.

The live data is watched instead: four times a day, the
[watch workflow](https://github.com/webysther/aiodpc/blob/main/.github/workflows/watch.yml)
reads every day of the latest bulletins and opens an issue, labeled `watch`,
for what aiodpc does not expect: a file it cannot download or read, a format
change, a text or a code it does not know, a name damaged by an encoding
error, or zones the census of the study has not seen. To run it by hand:

```bash
pip install --editable ".[schema]"
python data/watch.py   # prints the problems; --issues opens them with gh
```

To release, set `__version__` in `src/aiodpc/__init__.py`, describe the
changes in a `## [X.Y.Z] - Unreleased` section of [CHANGELOG.md](CHANGELOG.md),
commit, then run `./publish.sh X.Y.Z` (`--dry-run` first to preview). It
creates the GitHub release with the changelog notes, and the release workflow
publishes to PyPI.

## Credits

aiodpc is written by Webysther Sperandio. It derives from the
[DPC Alert](https://github.com/caiosweet/Home-Assistant-custom-components-DPC-Alert)
Home Assistant integration by caiosweet (MIT license).

## Citation

To cite aiodpc or its [study of the DPC data](https://github.com/webysther/aiodpc/blob/main/docs/study/en.md),
use [`CITATION.cff`](https://github.com/webysther/aiodpc/blob/main/CITATION.cff)
("Cite this repository" on GitHub) or the "How to cite" section of the study.

## License

MIT, see [LICENSE](LICENSE).
