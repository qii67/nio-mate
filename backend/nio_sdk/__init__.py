"""Standalone, framework-agnostic NIO vehicle data SDK.

Contains:
- Abstract interface: NioDataProvider
- Concrete private/gateway implementation: NioPrivateClient
- Standard DTOs & typed exceptions
- In-memory HAR capture extractor: extract_from_har
"""

from nio_sdk.base import NioDataProvider
from nio_sdk.exceptions import (
    NioAuthError,
    NioNetworkError,
    NioParseError,
    NioSDKError,
    NioSignError,
)
from nio_sdk.har import extract_from_har
from nio_sdk.models import (
    HarBundle,
    MonthlyJourneysDTO,
    MonthlyMileageDTO,
    MonthlyReportDTO,
    NioCredentials,
    PublicStationDTO,
    SwapOrderDTO,
    TripDTO,
    VehicleProfileDTO,
    VehicleStatusDTO,
    VisitedCityDTO,
)
from nio_sdk.parsers import (
    CN_TZ,
    clean_order_api_url,
    mask_url,
    normalize_bearer,
)
from nio_sdk.private_client import NioPrivateClient

__all__ = [
    "CN_TZ",
    "HarBundle",
    "MonthlyJourneysDTO",
    "MonthlyMileageDTO",
    "MonthlyReportDTO",
    "NioAuthError",
    "NioCredentials",
    "NioDataProvider",
    "NioNetworkError",
    "NioParseError",
    "NioPrivateClient",
    "NioSDKError",
    "NioSignError",
    "PublicStationDTO",
    "SwapOrderDTO",
    "TripDTO",
    "VehicleProfileDTO",
    "VehicleStatusDTO",
    "VisitedCityDTO",
    "clean_order_api_url",
    "extract_from_har",
    "mask_url",
    "normalize_bearer",
]
