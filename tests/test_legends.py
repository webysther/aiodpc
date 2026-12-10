"""Tests of the layout of the legend of a map."""

from __future__ import annotations

import pytest

from aiodpc.legends import FONT_SIZE, _columns, text_width, wrapped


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
    """Test that a wide character, such as Chinese, counts as wide as its size."""
    assert text_width("雾") == FONT_SIZE
    assert text_width("a") < FONT_SIZE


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
