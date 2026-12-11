"""Draw the images of the maps of the README, from the bulletin of 14 November 2026.

``examples/vigilance-comparison.png``: the preview DPC publishes, a PNG, beside
the map aiodpc draws from the same bulletin, with a detail of each enlarged
four times: the pixels of the preview, the vectors of the map.

``examples/every-phenomenon.svg``: the zones of that day with one of each
pictogram, and their legend: a demonstration, not a bulletin. In vectors, as
aiodpc draws it, and as ``examples/every-phenomenon.png`` at twice its size,
for where SVG is not shown.

``examples/frames/<bulletin>-<frame>.svg``: the criticality and the vigilance
of that day around Lucca, framed on its region, its province and its zone,
each with the legend of what it shows.

Run it again with the drawing changed::

    pip install --editable ".[png]" pillow
    python examples/maps.py
"""

import asyncio
import io
from pathlib import Path

import aiohttp
from PIL import Image, ImageDraw, ImageFont

from aiodpc import BulletinKind, DpcClient, Location
from aiodpc.drawing import (
    ITALY_HEIGHT,
    WIDTH,
    MapFrame,
    draw_criticality,
    draw_vigilance,
)
from aiodpc.raster import FONTS, to_png
from aiodpc.urls import (
    criticality_geojson_url,
    phenomena_geojson_url,
    vigilance_geojson_url,
    vigilance_preview_url,
)

BULLETIN = "20261114"
EXAMPLES = Path(__file__).parent

CRITICALITY_BULLETIN = "20261113_1434"
"""The criticality bulletin published on 13 November 2026."""

CRITICALITY_DAY = 1
"""The offset of the 14th in the criticality bulletin: its second day."""

LUCCA = Location(43.8429, 10.5027, "Lucca")
"""The place of the maps of the frames: on the 14th, yellow alerts for its
rivers, moderate rain and showers along the coast of Tuscany."""

FRAMES = (MapFrame.REGION, MapFrame.PROVINCE, MapFrame.ZONE)

DETAIL = (150, 120, 330, 300)
"""The box of the detail, in pixels of the maps: Liguria and Tuscany."""

ZOOM = 4
GAP = 16
CAPTION = 40

EVERY_PHENOMENON = {
    1: (45.6, 9.6),
    2: (46.2, 13.0),
    3: (45.75, 7.35),
    4: (46.6, 11.3),
    5: (43.4, 11.2),
    6: (41.8, 13.0),
    7: (40.9, 14.8),
    10: (40.9, 9.2),
    11: (37.6, 14.2),
    12: (40.2, 18.1),
    13: (39.0, 16.4),
    20: (42.9, 12.6),
    21: (44.7, 11.0),
    30: (45.4, 11.9),
    31: (44.9, 8.0),
    40: (43.8, 9.0),
    41: (40.5, 11.8),
    42: (36.6, 12.5),
    50: (43.2, 14.6),
    51: (38.5, 17.8),
    60: (40.5, 16.0),
    61: (39.4, 8.9),
    62: (42.2, 13.9),
    63: (46.1, 11.1),
}
"""One phenomenon of each code, where it could be: snow on the Alps, the sea
at sea."""


def image(png: bytes) -> Image.Image:
    """Return a PNG as an image."""
    return Image.open(io.BytesIO(png)).convert("RGB")


def comparison(preview: bytes, svg: str) -> Image.Image:
    """Return the preview and the map side by side, and their details below."""
    font = ImageFont.truetype(FONTS / "NotoSans-Bold.ttf", 20)
    dpc = image(preview).crop((0, 0, WIDTH, ITALY_HEIGHT))
    ours = image(to_png(svg, scale=1))
    left, top, right, bottom = DETAIL
    size = ((right - left) * ZOOM, (bottom - top) * ZOOM)
    dpc_detail = dpc.crop(DETAIL).resize(size, Image.Resampling.NEAREST)
    ours_detail = image(to_png(svg, scale=ZOOM)).crop(
        (left * ZOOM, top * ZOOM, right * ZOOM, bottom * ZOOM)
    )
    width = 2 * WIDTH + GAP
    height = CAPTION + ITALY_HEIGHT + GAP + size[1]
    board = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(board)
    for column, (caption, whole, detail) in enumerate(
        (
            ("DPC preview, PNG", dpc, dpc_detail),
            ("aiodpc, drawn from the bulletin, SVG", ours, ours_detail),
        )
    ):
        x = column * (WIDTH + GAP)
        draw.text((x + 8, 8), caption, fill="#222", font=font)
        board.paste(whole, (x, CAPTION))
        board.paste(detail, (x + (WIDTH - size[0]) // 2, CAPTION + ITALY_HEIGHT + GAP))
        draw.rectangle(
            (x + left, CAPTION + top, x + right, CAPTION + bottom), outline="#d32f2f"
        )
    return board


async def main() -> None:
    """Download the bulletins and the preview, and write the images."""
    async with aiohttp.ClientSession() as session:

        async def fetch(url: str) -> object:
            async with session.get(url) as response:
                response.raise_for_status()
                return await response.json(content_type=None)

        criticality = await fetch(
            criticality_geojson_url(CRITICALITY_BULLETIN, CRITICALITY_DAY)
        )
        zones = await fetch(vigilance_geojson_url(BULLETIN, 0))
        phenomena = await fetch(phenomena_geojson_url(BULLETIN, 0))
        async with DpcClient(session) as dpc:
            preview = await dpc.get_preview(vigilance_preview_url(BULLETIN, 0) or "")
    if preview is None:
        msg = "The preview of the bulletin is blank"
        raise RuntimeError(msg)
    svg = draw_vigilance(zones, phenomena, legend=None)
    comparison(preview, svg).save(EXAMPLES / "vigilance-comparison.png", optimize=True)
    every = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"id_fenomeno": code},
                "geometry": {"type": "Point", "coordinates": [longitude, latitude]},
            }
            for code, (latitude, longitude) in EVERY_PHENOMENON.items()
        ],
    }
    every_svg = draw_vigilance(zones, every)
    (EXAMPLES / "every-phenomenon.svg").write_text(every_svg + "\n", encoding="utf-8")
    image(to_png(every_svg)).save(EXAMPLES / "every-phenomenon.png", optimize=True)
    frames = EXAMPLES / "frames"
    frames.mkdir(exist_ok=True)
    for frame in FRAMES:
        drawn = {
            BulletinKind.CRITICALITY: draw_criticality(
                criticality, location=LUCCA, frame=frame
            ),
            BulletinKind.VIGILANCE: draw_vigilance(
                zones, phenomena, location=LUCCA, frame=frame
            ),
        }
        for kind, svg in drawn.items():
            (frames / f"{kind}-{frame}.svg").write_text(svg + "\n", encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
