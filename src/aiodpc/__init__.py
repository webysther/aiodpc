"""Async client for the Italian Civil Protection Department (DPC) bulletins.

It reads the national "Bollettino di criticità idrogeologica e idraulica"
(alert levels per risk) and "Bollettino di vigilanza meteorologica" (weather
vigilance and phenomena) published by DPC as open data.
"""

from .client import DpcClient
from .compact import CompactCriticality, CompactVigilance
from .const import (
    ATTRIBUTION,
    CRITICALITY_PAGE_URL,
    DEFAULT_PHENOMENA_RADIUS_KM,
    DEFAULT_REQUEST_TIMEOUT,
    ROME_TZ,
    VIGILANCE_PAGE_URL,
)
from .discovery import BulletinIdSource, MapPageIdSource, TextFetcher
from .drawing import MapDrawing, MapFrame
from .exceptions import (
    DpcConnectionError,
    DpcError,
    DpcLocationError,
    DpcNoDataError,
    DpcParseError,
)
from .i18n import Language, Translation, Translator
from .maps import CriticalityMap, VigilanceMap
from .models import (
    AlertLevel,
    AlertZone,
    BulletinKind,
    CompassPoint,
    Criticality,
    CriticalityBulletin,
    CriticalityDay,
    Day,
    Location,
    Phenomenon,
    PhenomenonCategory,
    PhenomenonType,
    Precipitation,
    Risk,
    RiskAssessment,
    RiskType,
    VigilanceBulletin,
    VigilanceDay,
    rome_date,
)
from .monitor import MonitoredLocation
from .raster import ImageFormat
from .sketches import CriticalitySketch, VigilanceSketch

__version__ = "0.12.0"

__all__ = [
    "ATTRIBUTION",
    "CRITICALITY_PAGE_URL",
    "DEFAULT_PHENOMENA_RADIUS_KM",
    "DEFAULT_REQUEST_TIMEOUT",
    "ROME_TZ",
    "VIGILANCE_PAGE_URL",
    "AlertLevel",
    "AlertZone",
    "BulletinIdSource",
    "BulletinKind",
    "CompactCriticality",
    "CompactVigilance",
    "CompassPoint",
    "Criticality",
    "CriticalityBulletin",
    "CriticalityDay",
    "CriticalityMap",
    "CriticalitySketch",
    "Day",
    "DpcClient",
    "DpcConnectionError",
    "DpcError",
    "DpcLocationError",
    "DpcNoDataError",
    "DpcParseError",
    "ImageFormat",
    "Language",
    "Location",
    "MapDrawing",
    "MapFrame",
    "MapPageIdSource",
    "MonitoredLocation",
    "Phenomenon",
    "PhenomenonCategory",
    "PhenomenonType",
    "Precipitation",
    "Risk",
    "RiskAssessment",
    "RiskType",
    "TextFetcher",
    "Translation",
    "Translator",
    "VigilanceBulletin",
    "VigilanceDay",
    "VigilanceMap",
    "VigilanceSketch",
    "__version__",
    "rome_date",
]
