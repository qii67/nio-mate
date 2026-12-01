"""Framework-agnostic dataclasses (DTOs) for nio_sdk."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass(slots=True)
class NioCredentials:
    """Credentials & endpoints needed by NioPrivateClient.

    Note:
    - Gateway endpoints (orders, journeys, monthly reports, visited cities) only require
      access_token (+ vehicle_id / account_id).
    - Real-time vehicle status (icar.nio.com) requires the full captured signed URL.
    """

    access_token: str = ""
    order_access_token: str = ""
    vehicle_api_url: str = ""
    order_api_url: str = ""
    journey_api_url: str = ""
    vehicle_id: str = ""
    account_id: str = ""

    @property
    def effective_order_token(self) -> str:
        return self.order_access_token or self.access_token


@dataclass(slots=True)
class VehicleStatusDTO:
    odometer_km: float
    recorded_at: datetime
    soc_percent: Optional[float] = None
    remaining_range_km: Optional[float] = None
    remaining_actual_range_km: Optional[float] = None
    inside_temp: Optional[float] = None
    outside_temp: Optional[float] = None
    ac_on: Optional[bool] = None
    locked: Optional[bool] = None
    all_doors_closed: Optional[bool] = None
    all_windows_closed: Optional[bool] = None
    connected: Optional[bool] = None
    defender_mode: Optional[bool] = None
    fota_version: Optional[str] = None
    tyre_fl: Optional[float] = None
    tyre_fr: Optional[float] = None
    tyre_rl: Optional[float] = None
    tyre_rr: Optional[float] = None
    raw_payload: str = ""


@dataclass(slots=True)
class VehicleProfileDTO:
    nio_vehicle_id: str
    display_name: str = ""
    model_type: str = ""
    model_desc: str = ""
    platform: str = ""
    image_url: str = ""
    prod_date: str = ""
    activated_at: Optional[datetime] = None


@dataclass(slots=True)
class SwapOrderDTO:
    order_no: str
    station_name: str
    swapped_at: datetime
    energy_type: str = "swap"
    energy_kwh: float = 0.0
    odometer_km: Optional[float] = None
    electricity_fee: float = 0.0
    service_fee: float = 0.0
    original_amount: float = 0.0
    discount_amount: float = 0.0
    actual_amount: float = 0.0
    notes: str = ""
    raw_payload: str = ""


@dataclass(slots=True)
class TripDTO:
    trip_id: str
    month: str
    start_time: datetime
    end_time: datetime
    distance_km: float
    duration_min: float = 0.0
    avg_speed: float = 0.0
    max_speed: float = 0.0
    start_city: str = ""
    start_address: str = ""
    end_city: str = ""
    end_address: str = ""
    rapid_acceleration: int = 0
    rapid_deceleration: int = 0
    rapid_swerve: int = 0


@dataclass(slots=True)
class MonthlyJourneysDTO:
    month: str
    total_km: float
    last_month: str = ""
    next_month: str = ""
    trips: list[TripDTO] = field(default_factory=list)


@dataclass(slots=True)
class MonthlyReportDTO:
    month: str
    total_mileage: float = 0.0
    total_energy: Optional[float] = None
    charge_energy: Optional[float] = None
    avg_kilo_energy: Optional[float] = None
    min_kilo_energy: Optional[float] = None
    avg_outside_temp: Optional[float] = None
    nop_mileage: float = 0.0
    nop_freeway_mileage: float = 0.0
    nop_urban_mileage: float = 0.0
    nop_duration_sec: int = 0
    zero_touch_trip_count: int = 0
    rapid_acceleration: int = 0
    rapid_deceleration: int = 0
    rapid_swerve: int = 0
    swap_count: int = 0
    charge_count: int = 0
    max_speed: float = 0.0
    total_driving_time_min: int = 0


@dataclass(slots=True)
class MonthlyMileageDTO:
    month: str
    total_mileage: float
    travel_days: int = 0


@dataclass(slots=True)
class VisitedCityDTO:
    city: str
    city_code: str = ""
    last_trip_date: str = ""


@dataclass(slots=True)
class PublicStationDTO:
    station_id: str
    name: str
    address: str = ""
    model: str = ""
    station_type: str = "PowerSwap"
    image_url: str = ""
    swap_support_status: int = 0


@dataclass(slots=True)
class HarBundle:
    """All credentials & offline payloads extracted in-memory from a .har capture."""

    credentials: NioCredentials
    found_vehicle_api: bool = False
    found_order_api: bool = False
    found_journey_api: bool = False
    vehicle_profile: Optional[VehicleProfileDTO] = None
    offline_orders: list[SwapOrderDTO] = field(default_factory=list)
    message: str = ""
