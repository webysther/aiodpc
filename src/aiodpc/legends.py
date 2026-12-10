"""The layout of the legend of a map: swatches and texts, in columns.

What a legend shows is up to :mod:`aiodpc.drawing`, which builds its sections
from the colors, marks and pictograms of a map; here they are laid out in
columns as wide as the map, with the texts broken into lines that fit.
"""

from __future__ import annotations

import math
import unicodedata
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final
from xml.sax.saxutils import escape

if TYPE_CHECKING:
    from collections.abc import Sequence

PADDING: Final = 12
"""Room around the legend and between its columns, in pixels."""

COLUMN_WIDTH: Final = 210
"""The narrowest column of the legend, in pixels: three fit below Italy."""

SWATCH: Final = 24
"""Size of a color or a pictogram in the legend, in pixels: a pictogram at its
size in units, a little smaller than on the map, as a line of text."""

FONT_FAMILY: Final = "sans-serif"
"""The font of the texts: the one of the viewer; a PNG draws with Noto Sans,
which aiodpc ships (:mod:`aiodpc.raster`)."""

FONT_SIZE: Final = 13
"""Size of the texts of the legend, in pixels."""

LINE_HEIGHT: Final = 16
"""Height of a line of text of the legend, in pixels."""

ROW_GAP: Final = 6
"""Room below each line of the legend, in pixels."""

TEXT_GAP: Final = 8
"""Room between a swatch and its text, in pixels."""

TEXT_COLOR: Final = "#222"
"""Color of the texts of the legend: nearly black, as the borders."""

AVERAGE_CHARACTER_WIDTH: Final = 0.58
"""Width of a character of a sans-serif font, as a share of its size: a
little more than the average of the Latin letters of Arial, DejaVu Sans or
Noto Sans, so that a measured text does not overflow its column. SVG has no
way to measure a text before it is drawn."""

WIDE_CHARACTER_WIDTH: Final = 1.0
"""Width of a wide character, such as those of Chinese, as a share of the size."""

TEXT_STYLE: Final = (
    f'font-family="{FONT_FAMILY}" font-size="{FONT_SIZE}" fill="{TEXT_COLOR}"'
)
"""The attributes of the group of a legend, which its texts inherit."""


@dataclass(frozen=True, slots=True)
class Entry:
    """A line of the legend: a swatch and what it means."""

    swatch: str
    """SVG of a color or a pictogram, in a box of ``SWATCH`` at 0, 0."""
    label: str


@dataclass(frozen=True, slots=True)
class Section:
    """A group of the legend, under its heading, kept in one column."""

    heading: str | None
    entries: tuple[Entry, ...]


@dataclass(frozen=True, slots=True)
class Legend:
    """A legend laid out: its elements from 0, 0, and its size in pixels."""

    content: str
    width: int
    height: int


def lay_out(sections: Sequence[Section], width: int) -> Legend:
    """Return the sections in columns across ``width``, the least tall they fit.

    As many columns of at least ``COLUMN_WIDTH`` as fit, each section whole
    in one of them, in order.
    """
    count = max(1, (width - PADDING) // (COLUMN_WIDTH + PADDING))
    column_width = (width - PADDING) / count - PADDING
    laid_out = [_section_rows(section, column_width) for section in sections]
    parts = []
    tallest = 0.0
    columns = _columns([height for height, _rows in laid_out], count)
    for column, indexes in enumerate(columns):
        x = PADDING + column * (column_width + PADDING)
        top = 0.0
        for index in indexes:
            height, rows = laid_out[index]
            parts.append(
                f'<g transform="translate({x:g} {PADDING + top:g})">'
                + "".join(rows)
                + "</g>"
            )
            top += height
        tallest = max(tallest, top)
    height = math.ceil(tallest + 2 * PADDING - ROW_GAP)
    return Legend("".join(parts), width, height)


def text_width(text: str) -> float:
    """Return about how wide a text of the legend is drawn, in pixels."""
    return FONT_SIZE * sum(
        WIDE_CHARACTER_WIDTH
        if unicodedata.east_asian_width(character) in "WF"
        else AVERAGE_CHARACTER_WIDTH
        for character in text
    )


def wrapped(text: str, width: float) -> list[str]:
    """Return the lines of a text no wider than ``width``, broken at spaces.

    A word wider than ``width`` is a line of its own; a text without spaces,
    such as Chinese, is one line.
    """
    lines: list[str] = []
    for word in text.split():
        if lines and text_width(f"{lines[-1]} {word}") <= width:
            lines[-1] = f"{lines[-1]} {word}"
        else:
            lines.append(word)
    return lines


def _text(lines: Sequence[str], x: float, top: float, *, bold: bool = False) -> str:
    """Return lines of text, the first in the line starting at ``top``."""
    weight = ' font-weight="bold"' if bold else ""
    # The baseline of a line is about a third of the size below its middle
    middle = LINE_HEIGHT / 2 + FONT_SIZE / 3
    return "".join(
        f'<text x="{x:g}" y="{top + middle + index * LINE_HEIGHT:g}"{weight}>'
        f"{escape(line)}</text>"
        for index, line in enumerate(lines)
    )


def _section_rows(section: Section, width: float) -> tuple[float, list[str]]:
    """Return the height of a section in a column and its rows, from 0, 0."""
    label_x = SWATCH + TEXT_GAP
    rows = []
    top = 0.0
    if section.heading is not None:
        lines = wrapped(section.heading, width)
        rows.append(_text(lines, 0, top, bold=True))
        top += len(lines) * LINE_HEIGHT + ROW_GAP
    for entry in section.entries:
        lines = wrapped(entry.label, width - label_x)
        text_height = len(lines) * LINE_HEIGHT
        # One line is centered on its swatch; more start at its top
        offset = (SWATCH - text_height) / 2 if len(lines) == 1 else 0
        rows.append(
            f'<g transform="translate(0 {top:g})">{entry.swatch}'
            f"{_text(lines, label_x, offset)}</g>"
        )
        top += max(SWATCH, text_height) + ROW_GAP
    return top, rows


def _columns(heights: Sequence[float], count: int) -> list[list[int]]:
    """Return the sections of each column, in order, the tallest the least tall.

    Tries each height a column can have, from the least, until the sections
    fit in ``count`` columns. All the sections always fit in one column.
    """
    spans = {
        sum(heights[first:last])
        for first in range(len(heights))
        for last in range(first + 1, len(heights) + 1)
    }
    return next(
        columns
        for columns in (
            _packed(heights, tallest)
            for tallest in sorted(spans)
            if tallest >= max(heights)
        )
        if len(columns) <= count
    )


def _packed(heights: Sequence[float], tallest: float) -> list[list[int]]:
    """Return the sections of each column, each taking sections while they fit."""
    columns: list[list[int]] = [[]]
    height = 0.0
    for index, section in enumerate(heights):
        if columns[-1] and height + section > tallest:
            columns.append([])
            height = 0.0
        columns[-1].append(index)
        height += section
    return columns
