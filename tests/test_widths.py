"""Tests of the widths of the characters the legends are measured with."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import TYPE_CHECKING

from aiodpc.drawing import legend_texts
from aiodpc.legends import WIDTHS, _widths

if TYPE_CHECKING:
    from types import ModuleType

SCRIPT = Path(__file__).parent.parent / "scripts" / "widths.py"


def load_script() -> ModuleType:
    """Return the script that writes the widths, as a module."""
    spec = importlib.util.spec_from_file_location("widths", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_widths_are_current() -> None:
    """Test that the widths are those of the fonts of aiodpc.

    When it fails, write them again: ``python scripts/widths.py``.
    """
    assert WIDTHS.read_text(encoding="utf-8") == load_script().table()


def test_widths_have_every_character_of_the_legends() -> None:
    """Test that every text of the legends is measured with its font."""
    characters = {character for text in legend_texts() for character in text}

    for weight in ("regular", "bold"):
        assert characters <= set(_widths()[weight]), weight
