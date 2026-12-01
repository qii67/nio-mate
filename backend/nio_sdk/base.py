"""Abstract interface for NIO vehicle data providers.

Any future implementation (e.g., official NIO Open API, mock provider for tests,
or another EV brand adapter) only needs to implement NioDataProvider.
"""

from abc import ABC, abstractmethod
from typing import AbstractSet, Optional

from nio_sdk.models import (
    MonthlyJourneysDTO,
    MonthlyMileageDTO,
    MonthlyReportDTO,
    PublicStationDTO,
    SwapOrderDTO,
    VehicleStatusDTO,
    VisitedCityDTO,
)


class NioDataProvider(ABC):
    """Abstract port for fetching read-only NIO vehicle telemetry, orders, and journeys."""

    @abstractmethod
    async def fetch_vehicle_status(self) -> VehicleStatusDTO:
        """Fetch latest real-time vehicle status (odometer, SOC, range, tyres, climate, locks)."""

    @abstractmethod
    async def fetch_swap_orders(
        self,
        known_order_nos: Optional[AbstractSet[str]] = None,
        max_pages: int = 25,
    ) -> list[SwapOrderDTO]:
        """Fetch swap/charge orders with optional incremental stop on known_order_nos."""

    @abstractmethod
    async def fetch_month_journeys(self, month: str) -> MonthlyJourneysDTO:
        """Fetch all individual trips for a given YYYY-MM month."""

    @abstractmethod
    async def fetch_month_report(self, month: str) -> Optional[MonthlyReportDTO]:
        """Fetch official monthly energy, temperature, and NOP+ driving report for YYYY-MM."""

    @abstractmethod
    async def fetch_journey_history(
        self,
        start_month: Optional[str] = None,
        max_months: int = 36,
        cached_report_months: Optional[AbstractSet[str]] = None,
    ) -> tuple[list[MonthlyJourneysDTO], dict[str, MonthlyReportDTO]]:
        """Walk backwards through monthly journeys and fetch uncached monthly reports."""

    @abstractmethod
    async def fetch_monthly_mileage(self, month: str) -> Optional[MonthlyMileageDTO]:
        """Fetch lightweight monthly total mileage & travel days summary."""

    @abstractmethod
    async def fetch_visited_cities(self) -> list[VisitedCityDTO]:
        """Fetch official visited city filter options and last visit dates."""

    @abstractmethod
    async def fetch_public_swap_station_detail(self, swap_id: str) -> Optional[PublicStationDTO]:
        """Fetch public swap station metadata (name, address, generation) without login."""
