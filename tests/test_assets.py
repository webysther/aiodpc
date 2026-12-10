"""Tests that the files of ``assets/`` are the pictograms and legends aiodpc draws."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from types import ModuleType

SCRIPT = Path(__file__).parent.parent / "scripts" / "assets.py"


def load_script() -> ModuleType:
    """Return the script that writes the files, as a module."""
    spec = importlib.util.spec_from_file_location("assets", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_assets_are_current() -> None:
    """Test that every file is written, and as aiodpc draws it now.

    When it fails, write them again: ``python scripts/assets.py``.
    """
    script = load_script()
    files = script.assets()

    assert set(script.ASSETS.glob("*/*.svg")) == set(files)
    for path, content in files.items():
        assert path.read_text(encoding="utf-8") == content + "\n", path.name
