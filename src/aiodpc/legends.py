"""The layout of the legend of a map: swatches and texts, in columns.

What a legend shows is up to :mod:`aiodpc.drawing`, which builds its sections
from the colors, marks and pictograms of a map; here they are laid out in
columns as wide as the map, with the texts broken into lines that fit.
"""

from __future__ import annotations

import functools
import json
import math
import unicodedata
from dataclasses import dataclass
from itertools import combinations, pairwise
from pathlib import Path
from typing import TYPE_CHECKING, Final
from xml.sax.saxutils import escape

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

PADDING: Final = 12
"""Room around the legend and between its columns, in pixels."""

COLUMN_WIDTH: Final = 210
"""The narrowest column of a legend whose texts are too long for columns as
wide as they are, in pixels: three fit below Italy, the texts broken into
lines."""


SWATCH: Final = 24
"""Size of a color or a pictogram in the legend, in pixels: a pictogram at its
size in units, a little smaller than on the map, as a line of text."""

FONT_FAMILY: Final = "'Noto Sans', sans-serif"
"""The font of the texts: Noto Sans, which the legend is measured with and a
PNG draws with (:mod:`aiodpc.raster`), or else the sans-serif of the viewer."""

FONT_SIZE: Final = 13
"""Size of the texts of the legend, in pixels."""

LINE_HEIGHT: Final = 16
"""Height of a line of text of the legend, in pixels."""

ROW_GAP: Final = 6
"""Room below each line of the legend, in pixels."""

WORTHWHILE_GAIN: Final = SWATCH + ROW_GAP
"""How much less tall a legend must be to split a section under its heading
over several columns: a row of entries. Less is no gain worth the split."""

TEXT_GAP: Final = 8
"""Room between a swatch and its text, in pixels."""

TEXT_COLOR: Final = "#222"
"""Color of the texts of the legend: nearly black, as the borders."""

WIDTHS: Final = Path(__file__).parent / "fonts" / "widths.json"
"""The width of each character of Noto Sans, in em, for each weight, written
by ``scripts/widths.py``. SVG has no way to measure a text before it is drawn."""

WIDTH_MARGIN: Final = 1.1
"""How much wider than in Noto Sans a text is measured: DejaVu Sans, the
widest sans-serif a viewer without Noto draws with, is up to 11% wider on the
Latin and Cyrillic texts of the legends, 7% in the median."""

AVERAGE_CHARACTER_WIDTH: Final = 0.58
"""Width of a character Noto Sans lacks, as a share of the size: a little
more than the average of the Latin letters of Arial, DejaVu Sans or Noto
Sans."""

WIDE_CHARACTER_WIDTH: Final = 1.0
"""Width of a wide character Noto Sans lacks, such as those of Chinese, as a
share of the size."""

TEXT_STYLE: Final = (
    f'class="text" font-family="{FONT_FAMILY}" font-size="{FONT_SIZE}"'
    f' fill="{TEXT_COLOR}"'
)
"""The attributes of the group of a legend, which its texts inherit: of the
class ``text``, which the maps color otherwise where the viewer is dark."""


@dataclass(frozen=True, slots=True)
class Entry:
    """A line of the legend: a swatch and what it means."""

    swatch: str
    """SVG of a color or a pictogram, in a box of ``SWATCH`` at 0, 0."""
    label: str


@dataclass(frozen=True, slots=True)
class Section:
    """A group of the legend, under its heading, if any.

    It takes one column, with other sections above or below it, or several
    side by side, its heading above them and its entries spread over them:
    whichever makes the legend the least tall (:func:`lay_out`).
    """

    heading: str | None
    entries: tuple[Entry, ...]


@dataclass(frozen=True, slots=True)
class Legend:
    """A legend laid out: its elements from 0, 0, and its size in pixels."""

    content: str
    width: int
    height: int


@dataclass(frozen=True, slots=True)
class _Placed:
    """A section, or a heading alone, in a column of a group."""

    column: int
    """The column in its group."""
    top: float
    section: Section
    width: float
    """The room of its texts, in pixels."""


@dataclass(frozen=True, slots=True)
class _Group:
    """Sections stacked in one column, or one section spread over several.

    Its columns as wide as their texts, or as wide as the columns of the
    legend, and what is in them.
    """

    widths: tuple[float, ...]
    height: float
    placed: tuple[_Placed, ...]
    splits: bool = False
    """Whether it spreads a section with a heading over several columns."""
    narrow: bool = False
    """Whether its entries are spread the narrowest way, not from the left."""


def lay_out(sections: Sequence[Section], width: int) -> Legend:
    """Return the sections in columns across ``width``, the least tall they fit.

    The sections in order: each takes one column, with others above or below
    it, or several side by side, with its heading above them and its entries
    spread over them. Each column is as wide as its texts, without breaking
    them, and the room left is shared between the columns. When the texts
    are too long for that, the columns are as wide as each other, of at
    least ``COLUMN_WIDTH``, and the texts break into lines. Of every way, the
    least tall; but a section with a heading is split over several columns
    only when that saves a row of entries (``WORTHWHILE_GAIN``). Then the
    one of the fewest columns, then the one of columns as wide as their
    texts. Sections without a heading one after the other
    are one section. No sections take no room: a map shows nothing its
    legend names.
    """
    if not sections:
        return Legend("", width, 0)
    joined = tuple(_joined(sections))
    usual = max(1, (width - PADDING) // (COLUMN_WIDTH + PADDING))
    even = _column_width(width, usual)
    layouts = [
        *(
            (groups, 0)
            for groups in _arrangements(joined, room=width - PADDING, width=None)
        ),
        *(
            (groups, 1)
            for groups in _arrangements(
                joined, room=usual * (even + PADDING), width=even
            )
        ),
    ]
    least = min(_height(groups) for groups, _even in layouts)
    groups, _even = min(
        (layout for layout in layouts if _height(layout[0]) < least + WORTHWHILE_GAIN),
        key=lambda layout: (
            sum(group.splits for group in layout[0]),
            _height(layout[0]),
            sum(len(group.widths) for group in layout[0]),
            sum(group.narrow for group in layout[0]),
            layout[1],
        ),
    )
    return _drawn(groups, width)


def _height(groups: Sequence[_Group]) -> float:
    """Return the height of groups side by side: that of the tallest."""
    return max(group.height for group in groups)


def _column_width(width: int, count: int) -> float:
    """Return the width of each of ``count`` columns across ``width``."""
    return (width - PADDING) / count - PADDING


def _joined(sections: Sequence[Section]) -> list[Section]:
    """Return the sections, those without a heading one after the other as one."""
    joined: list[Section] = []
    for section in sections:
        if joined and section.heading is None and joined[-1].heading is None:
            joined[-1] = Section(None, joined[-1].entries + section.entries)
        else:
            joined.append(section)
    return joined


def _arrangements(
    sections: tuple[Section, ...], *, room: float, width: float | None
) -> Iterator[list[_Group]]:
    """Return every way of putting the sections, in order, in ``room`` pixels.

    Some sections one above the other in a column, or one section over
    several columns; each column with ``PADDING`` after it. Its columns are
    ``width`` pixels wide, or as wide as their texts when ``width`` is None.
    """
    if not sections:
        yield []
        return
    for size in range(1, len(sections) + 1):
        most = max(1, len(sections[0].entries)) if size == 1 else 1
        for columns in range(1, most + 1):
            # Columns as wide as their texts can also take the narrowest spread
            for narrow in (False, True) if columns > 1 and width is None else (False,):
                group = _group(sections[:size], columns, width, narrow=narrow)
                needs = sum(group.widths) + len(group.widths) * PADDING
                if needs > room and not math.isclose(needs, room):
                    continue
                for rest in _arrangements(
                    sections[size:], room=room - needs, width=width
                ):
                    yield [group, *rest]


@functools.lru_cache(maxsize=1024)
def _group(
    sections: tuple[Section, ...],
    columns: int,
    width: float | None,
    *,
    narrow: bool = False,
) -> _Group:
    """Return sections stacked in a column, or one over ``columns`` columns.

    Columns of ``width`` pixels, or as wide as their texts when None. The
    entries of a section over several columns fill them from the left, or,
    when ``narrow``, are spread the narrowest way.
    """
    # Columns as wide as their texts never break them
    room = math.inf if width is None else width
    if columns == 1:
        placed = []
        top = 0.0
        for section in sections:
            placed.append(_Placed(0, top, section, room))
            top += _section_rows(section, room)[0]
        column = (
            width
            if width is not None
            else max(_natural_width(section) for section in sections)
        )
        return _Group((column,), top, tuple(placed))
    (section,) = sections
    entries = [Section(None, (entry,)) for entry in section.entries]
    heights = [_section_rows(entry, room)[0] for entry in entries]
    spread = _columns(heights, columns)
    if width is None:
        naturals = [_natural_width(entry) for entry in entries]
        if narrow:
            spread = _narrowest(heights, naturals, columns)
        widths = [max(naturals[index] for index in indexes) for indexes in spread]
    else:
        widths = [width] * len(spread)
    placed = []
    top = 0.0
    if section.heading is not None:
        heading = Section(section.heading, ())
        span = sum(widths) + (len(widths) - 1) * PADDING
        if width is None and _natural_width(heading) > span:
            widths[-1] += _natural_width(heading) - span
            span = _natural_width(heading)
        placed.append(_Placed(0, 0, heading, span if width is not None else room))
        top = _section_rows(heading, span if width is not None else room)[0]
    tallest = top
    for column, indexes in enumerate(spread):
        bottom = top
        for index in indexes:
            placed.append(_Placed(column, bottom, entries[index], room))
            bottom += heights[index]
        tallest = max(tallest, bottom)
    return _Group(
        tuple(widths),
        tallest,
        tuple(placed),
        splits=section.heading is not None and len(widths) > 1,
        narrow=narrow,
    )


def _narrowest(
    heights: Sequence[float], widths: Sequence[float], count: int
) -> list[list[int]]:
    """Return the entries of each column, in order, as wide as their texts.

    Of every way to put them in ``count`` columns, or in one for each entry
    when they are fewer, the least tall, then the narrowest: the longest
    texts together in a column rather than widening two.
    """

    def size(spread: list[list[int]]) -> tuple[float, float]:
        return (
            max(sum(heights[index] for index in column) for column in spread),
            sum(max(widths[index] for index in column) for column in spread),
        )

    entries = len(heights)
    return min(
        (
            [list(range(first, last)) for first, last in pairwise((0, *cuts, entries))]
            for cuts in combinations(range(1, entries), min(count, entries) - 1)
        ),
        key=size,
    )


def _natural_width(section: Section) -> float:
    """Return the width of the widest text of a section, with its swatch."""
    return max(
        (
            *(
                (text_width(section.heading, bold=True),)
                if section.heading is not None
                else ()
            ),
            *(SWATCH + TEXT_GAP + text_width(entry.label) for entry in section.entries),
        ),
        default=0.0,
    )


def _drawn(groups: Sequence[_Group], width: int) -> Legend:
    """Return groups side by side across ``width``, sharing the room left."""
    widths = [column for group in groups for column in group.widths]
    left = width - PADDING - sum(widths) - len(widths) * PADDING
    share = max(0.0, left) / len(widths)
    parts = []
    x = float(PADDING)
    for group in groups:
        starts = []
        for column in group.widths:
            starts.append(x)
            x += column + share + PADDING
        for placed in group.placed:
            _height, rows = _section_rows(placed.section, placed.width)
            parts.append(_block(starts[placed.column], placed.top, rows))
    tallest = max(group.height for group in groups)
    return Legend("".join(parts), width, math.ceil(tallest + 2 * PADDING - ROW_GAP))


def _block(x: float, top: float, rows: Sequence[str]) -> str:
    """Return rows of the legend, from ``x`` and ``top`` below its padding."""
    return f'<g transform="translate({x:g} {PADDING + top:g})">{"".join(rows)}</g>'


def text_width(text: str, *, bold: bool = False) -> float:
    """Return about how wide a text of the legend is drawn, in pixels.

    With the widths of Noto Sans, those of the letters a little more
    (``WIDTH_MARGIN``), so that a text drawn with another font does not
    overflow its column.
    """
    widths = _widths()["bold" if bold else "regular"]
    return FONT_SIZE * sum(
        _width(character, widths.get(character)) for character in text
    )


def _width(character: str, measured: float | None) -> float:
    """Return the width of a character in em, with the margin of its kind.

    A wide character, such as those of Chinese, is as wide as the size in
    every font; the others are ``WIDTH_MARGIN`` wider than in Noto Sans. A
    character Noto Sans lacks is estimated.
    """
    if unicodedata.east_asian_width(character) in "WF":
        return WIDE_CHARACTER_WIDTH if measured is None else measured
    return WIDTH_MARGIN * (AVERAGE_CHARACTER_WIDTH if measured is None else measured)


@functools.cache
def _widths() -> dict[str, dict[str, float]]:
    """Return the width of each character of Noto Sans, in em, by weight."""
    table = json.loads(WIDTHS.read_text(encoding="utf-8"))
    return {
        weight: {
            character: float(width)
            for width, characters in by_width.items()
            for character in characters
        }
        for weight, by_width in table.items()
    }


def wrapped(text: str, width: float, *, bold: bool = False) -> list[str]:
    """Return the lines of a text no wider than ``width``, broken at spaces.

    A word wider than ``width`` is a line of its own; a text without spaces,
    such as Chinese, is one line.
    """
    lines: list[str] = []
    for word in text.split():
        if lines and text_width(f"{lines[-1]} {word}", bold=bold) <= width:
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
        lines = wrapped(section.heading, width, bold=True)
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
    """Return the blocks of each column, in order, the tallest the least tall.

    Tries each height a column can have, from the least, until the blocks
    fit in ``count`` columns. All the blocks always fit in one column.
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
    """Return the blocks of each column, each taking blocks while they fit."""
    columns: list[list[int]] = [[]]
    height = 0.0
    for index, section in enumerate(heights):
        if columns[-1] and height + section > tallest:
            columns.append([])
            height = 0.0
        columns[-1].append(index)
        height += section
    return columns
