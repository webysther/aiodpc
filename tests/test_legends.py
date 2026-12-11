"""Tests of the layout of the legend of a map."""

from __future__ import annotations

from xml.etree import ElementTree as ET

import pytest

from aiodpc.legends import (
    AVERAGE_CHARACTER_WIDTH,
    FONT_SIZE,
    PADDING,
    SWATCH,
    TEXT_GAP,
    WIDTH_MARGIN,
    Entry,
    Section,
    _columns,
    _narrowest,
    lay_out,
    text_width,
    wrapped,
)

WIDTH = 700
"""As wide as the maps."""

LONG = "A text of the legend as long as the longest of DPC"
"""A text that no four columns hold on one line: about 340 pixels."""


def section(heading: str | None, count: int, label: str = "Entry") -> Section:
    """Return a section of ``count`` entries, named by number."""
    return Section(heading, tuple(Entry("", f"{label} {n}") for n in range(count)))


def columns(sections: list[Section]) -> list[list[str | None]]:
    """Return the texts of a legend laid out, by column, from left to right."""
    content = lay_out(sections, WIDTH).content
    root = ET.fromstring(f"<legend>{content}</legend>")  # noqa: S314 - laid out here
    found: dict[float, list[str | None]] = {}
    for block in root:
        x = float(block.get("transform", "").split("(")[1].split()[0])
        found.setdefault(x, []).extend(text.text for text in block.iter("text"))
    return [found[x] for x in sorted(found)]


def test_wrapped() -> None:
    """Test that a text is broken at spaces to fit, and only there."""
    width = text_width("Widespread ice on")

    assert wrapped("Widespread ice on the ground in the hills", width) == [
        "Widespread ice on",
        "the ground in the",
        "hills",
    ]
    assert wrapped("Supercalifragilistic", 10) == ["Supercalifragilistic"]
    assert wrapped("大范围持续的雾", 10) == ["大范围持续的雾"]


def test_text_width() -> None:
    """Test the widths of Noto Sans, of letters with a margin, bold wider."""
    assert text_width("雾") == FONT_SIZE  # as wide as the size in every font
    assert text_width("i") < text_width("m")
    assert text_width("Rain", bold=True) > text_width("Rain")


def test_text_width_of_a_character_without_font() -> None:
    """Test the estimate of the width of a character the fonts lack."""
    assert text_width("\U0001f600") == FONT_SIZE  # an emoji: wide
    assert text_width("\u16a0") == (  # a rune: as an average letter
        FONT_SIZE * WIDTH_MARGIN * AVERAGE_CHARACTER_WIDTH
    )


@pytest.mark.parametrize(
    ("heights", "count", "columns"),
    [
        ([4, 3], 3, [[0], [1]]),
        ([6, 3, 2, 3], 3, [[0], [1, 2], [3]]),
        ([6, 3, 2, 3], 2, [[0], [1, 2, 3]]),
        ([1, 1, 1], 1, [[0, 1, 2]]),
    ],
)
def test_columns(heights: list[float], count: int, columns: list[list[int]]) -> None:
    """Test that the sections are split into the least tall columns, in order."""
    assert _columns(heights, count) == columns


def test_short_texts_take_one_row() -> None:
    """Test that entries without a heading are one row, when they fit in it."""
    assert columns([section(None, 3), section(None, 2)]) == [
        ["Entry 0"],
        ["Entry 1"],
        ["Entry 2"],
        ["Entry 0"],
        ["Entry 1"],
    ]


def test_columns_as_wide_as_their_texts() -> None:
    """Test that a column is as wide as its texts, the room left shared."""
    sections = [Section(None, (Entry("", "No"), Entry("", "Hydrogeological risk")))]
    content = lay_out(sections, WIDTH).content
    root = ET.fromstring(f"<legend>{content}</legend>")  # noqa: S314 - laid out here
    starts = [
        float(block.get("transform", "").split("(")[1].split()[0]) for block in root
    ]

    first = SWATCH + TEXT_GAP + text_width("No")
    second = SWATCH + TEXT_GAP + text_width("Hydrogeological risk")
    share = (WIDTH - PADDING - first - second - 2 * PADDING) / 2

    assert starts == pytest.approx(
        [PADDING, PADDING + first + share + PADDING], abs=0.01
    )


def test_entries_take_the_fewest_rows() -> None:
    """Test that entries spread over the columns the fewest rows need."""
    assert columns([section(None, 6, "Hydrogeological risk")]) == [
        ["Hydrogeological risk 0", "Hydrogeological risk 1"],
        ["Hydrogeological risk 2", "Hydrogeological risk 3"],
        ["Hydrogeological risk 4", "Hydrogeological risk 5"],
    ]


def test_a_section_alone_spreads_under_its_heading() -> None:
    """Test that the only section of a legend has its heading above its columns."""
    assert columns([section("Rain", 6, "Hydrogeological risk")]) == [
        ["Rain", "Hydrogeological risk 0", "Hydrogeological risk 1"],
        ["Hydrogeological risk 2", "Hydrogeological risk 3"],
        ["Hydrogeological risk 4", "Hydrogeological risk 5"],
    ]


def test_a_section_spreads_beside_another() -> None:
    """Test that a section takes the columns another leaves, to be less tall."""
    assert columns([section("Rain", 4, "Hydrogeological risk"), section("Sea", 1)]) == [
        ["Rain", "Hydrogeological risk 0", "Hydrogeological risk 1"],
        ["Hydrogeological risk 2", "Hydrogeological risk 3"],
        ["Sea", "Entry 0"],
    ]


def test_long_texts_break_in_even_columns() -> None:
    """Test that texts too long for their own columns break in even ones."""
    laid_out = columns([section(None, 5, LONG)])

    # Three columns of two entries or one, each text on two lines
    assert [len(column) for column in laid_out] == [4, 4, 2]


def test_sections_stack_in_the_fewest_columns() -> None:
    """Test that sections stack whole in columns when spreading them is no lower."""
    laid_out = columns([section(name, 3, LONG) for name in "ABCD"])

    assert len(laid_out) == 2
    assert [text for column in laid_out for text in column if len(str(text)) == 1] == [
        *"ABCD"
    ]


def test_sections_never_go_past_the_last_column() -> None:
    """Test that many sections stay in the columns of the legend, all of them."""
    laid_out = columns([section(name, 6, LONG) for name in "ABCDEFG"])

    assert len(laid_out) == 3
    assert [text for column in laid_out for text in column if len(str(text)) == 1] == [
        *"ABCDEFG"
    ]


def test_a_section_without_entries() -> None:
    """Test that a heading without entries is laid out on its own."""
    assert columns([section("Rain", 0)]) == [["Rain"]]
    assert lay_out([section("Rain", 0)], WIDTH).height > 0


def test_narrowest_spread() -> None:
    """Test that the longest texts share a column, in as few rows."""
    heights = [30.0] * 5
    widths = [100.0, 50.0, 50.0, 200.0, 200.0]

    assert _narrowest(heights, widths, 3) == [[0], [1, 2], [3, 4]]
    assert _narrowest(heights[:2], widths[:2], 3) == [[0], [1]]


def test_columns_fill_from_the_left_when_they_fit() -> None:
    """Test that entries fill the columns from the left when that fits as well."""
    assert columns([section("Rain", 5, "Hydrogeological risk")]) == [
        ["Rain", "Hydrogeological risk 0", "Hydrogeological risk 1"],
        ["Hydrogeological risk 2", "Hydrogeological risk 3"],
        ["Hydrogeological risk 4"],
    ]
