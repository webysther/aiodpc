"""Tests of the region and province of a location, from the territory of ISTAT."""

from __future__ import annotations

from typing import Final

import pytest

from aiodpc import DpcLocationError, Location
from aiodpc.areas import outline_of, province_of

from . import PARIS, ROME

VATICAN: Final = Location(41.9029, 12.4534)
"""Inside Rome, but not in Italy: a hole in the outline of its province."""


PALERMO: Final = (38.1157, 13.3615)
"""Coordinates far from the municipalities named below: the name decides."""


@pytest.mark.parametrize(
    ("municipality", "province"),
    [
        ("Roma", "Roma"),
        # A name in the other language of the municipality
        ("Bozen", "Bolzano/Bozen"),
        # As DPC writes it
        ("Bolzano/Bozen", "Bolzano/Bozen"),
        # The misspelling of the vigilance bulletin: aiodpc knows it, ISTAT not
        ("Lein", "Torino"),
        # A former province of Friuli-Venezia Giulia, which ISTAT still counts
        ("Udine", "Udine"),
    ],
)
def test_province_by_name(municipality: str, province: str) -> None:
    """Test the province of the municipality of a location."""
    assert province_of(Location(*PALERMO, municipality)).name == province


def test_homonyms_by_their_neighbours() -> None:
    """Test that the municipalities of the alert zone choose among homonyms."""
    castro = Location(*PALERMO, "Castro")

    assert province_of(castro, ["Otranto", "Andrano"]).name == "Lecce"
    assert province_of(castro, ["Lovere", "Pisogne"]).name == "Bergamo"


@pytest.mark.parametrize(
    "location",
    [ROME, Location(ROME.latitude, ROME.longitude, "Not a municipality")],
)
def test_province_by_coordinates(location: Location) -> None:
    """Test the province of coordinates, without a municipality ISTAT knows."""
    province = province_of(location)

    assert (province.name, province.region.name) == ("Roma", "Lazio")


@pytest.mark.parametrize("location", [PARIS, VATICAN])
def test_outside_italy(location: Location) -> None:
    """Test a location in no province: abroad, or in a hole of one."""
    with pytest.raises(DpcLocationError, match="not inside any province"):
        province_of(location)


def test_outline_of_a_province_and_its_region() -> None:
    """Test the outlines of a province and of its region."""
    province = province_of(ROME)
    lazio = outline_of(province.region).extent()
    roma = outline_of(province).extent()

    assert lazio.west < roma.west < roma.east < lazio.east
    assert lazio.south < roma.south < roma.north < lazio.north
