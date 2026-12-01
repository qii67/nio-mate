from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------- Vehicle & Odometer ----------

class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nio_vehicle_id: Optional[str] = None
    name: str
    model: str
    battery_capacity_kwh: float
    current_odometer_km: float


class OdometerSnapshotCreate(BaseModel):
    vehicle_id: Optional[int] = None
    recorded_at: datetime
    odometer_km: float = Field(gt=0)
    soc_percent: Optional[float] = Field(default=None, ge=0, le=100)
    remaining_range_km: Optional[float] = Field(default=None, ge=0)
    source: str = "manual"


class OdometerSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vehicle_id: int
    recorded_at: datetime
    odometer_km: float
    soc_percent: Optional[float] = None
    remaining_range_km: Optional[float] = None
    source: str


# ---------- Station & Tariff ----------

class TariffRuleCreate(BaseModel):
    period_name: str = Field(min_length=1, max_length=32)
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$")
    electricity_price: float = Field(ge=0)
    service_price: float = Field(ge=0)
    source: str = "manual"


class TariffRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    station_id: int
    period_name: str
    start_time: str
    end_time: str
    electricity_price: float
    service_price: float
    total_price: float
    source: str
    updated_at: datetime


class StationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    city: str = ""
    district: str = ""
    address: str = ""
    generation: str = "三代站"
    is_favorite: bool = False
    tariff_rules: list[TariffRuleCreate] = Field(default_factory=list)


class StationUpdate(BaseModel):
    name: Optional[str] = None
    city: Optional[str] = None
    district: Optional[str] = None
    address: Optional[str] = None
    generation: Optional[str] = None
    is_favorite: Optional[bool] = None


class StationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    external_station_id: Optional[str] = None
    name: str
    city: str
    district: str
    address: str
    generation: str
    is_favorite: bool
    tariff_rules: list[TariffRuleOut] = Field(default_factory=list)


# ---------- Swap Orders ----------

class SwapOrderCreate(BaseModel):
    order_no: Optional[str] = None
    vehicle_id: Optional[int] = None
    station_id: Optional[int] = None
    station_name: str = Field(min_length=1, max_length=200)
    swapped_at: datetime
    energy_type: Literal["swap", "home_charge", "fast_charge"] = "swap"
    energy_kwh: float = Field(gt=0)
    soc_before: Optional[float] = Field(default=None, ge=0, le=100)
    soc_after: Optional[float] = Field(default=None, ge=0, le=100)
    odometer_km: Optional[float] = Field(default=None, ge=0)
    electricity_fee: float = Field(default=0.0, ge=0)
    service_fee: float = Field(default=0.0, ge=0)
    original_amount: Optional[float] = Field(default=None, ge=0)
    discount_amount: float = Field(default=0.0, ge=0)
    actual_amount: Optional[float] = Field(default=None, ge=0)
    notes: str = ""


class SwapOrderUpdate(BaseModel):
    station_id: Optional[int] = None
    station_name: Optional[str] = None
    swapped_at: Optional[datetime] = None
    energy_type: Optional[Literal["swap", "home_charge", "fast_charge"]] = None
    energy_kwh: Optional[float] = Field(default=None, gt=0)
    soc_before: Optional[float] = Field(default=None, ge=0, le=100)
    soc_after: Optional[float] = Field(default=None, ge=0, le=100)
    odometer_km: Optional[float] = Field(default=None, ge=0)
    electricity_fee: Optional[float] = Field(default=None, ge=0)
    service_fee: Optional[float] = Field(default=None, ge=0)
    original_amount: Optional[float] = Field(default=None, ge=0)
    discount_amount: Optional[float] = Field(default=None, ge=0)
    actual_amount: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = None


class SwapOrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_no: str
    vehicle_id: int
    station_id: Optional[int] = None
    station_name_snapshot: str
    swapped_at: datetime
    energy_type: str
    energy_kwh: float
    soc_before: Optional[float] = None
    soc_after: Optional[float] = None
    odometer_km: Optional[float] = None
    electricity_fee: float
    service_fee: float
    original_amount: float
    discount_amount: float
    actual_amount: float
    unit_original_price: float = 0.0
    unit_actual_price: float = 0.0
    source: str
    notes: str


# ---------- Analytics ----------

class MonthlyCostPoint(BaseModel):
    month: str  # YYYY-MM
    distance_km: float
    order_count: int
    energy_kwh: float
    original_amount: float
    actual_amount: float
    saved_amount: float
    original_cost_per_km: Optional[float] = None
    actual_cost_per_km: Optional[float] = None
    avg_kwh_per_100km: Optional[float] = None
    avg_outside_temp: Optional[float] = None


class CostPerKmSummary(BaseModel):
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    total_distance_km: float
    start_odometer_km: Optional[float] = None
    end_odometer_km: Optional[float] = None
    order_count: int
    total_energy_kwh: float
    total_original_amount: float
    total_actual_amount: float
    total_saved_amount: float
    original_cost_per_km: Optional[float] = None
    actual_cost_per_km: Optional[float] = None
    avg_kwh_per_100km: Optional[float] = None
    avg_original_price_per_kwh: Optional[float] = None
    avg_actual_price_per_kwh: Optional[float] = None
    monthly_trend: list[MonthlyCostPoint] = Field(default_factory=list)


class StationHistoryRankItem(BaseModel):
    station_id: Optional[int] = None
    station_name: str
    city: str = ""
    generation: str = ""
    order_count: int
    total_energy_kwh: float
    total_original_amount: float
    total_actual_amount: float
    avg_original_price_per_kwh: float
    avg_actual_price_per_kwh: float
    min_original_price_per_kwh: float
    min_actual_price_per_kwh: float
    avg_order_original_amount: float
    avg_order_actual_amount: float


class StationHistoryComparisonResponse(BaseModel):
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    start_hour: int
    end_hour: int
    basis: Literal["actual", "original"]
    cheapest: Optional[StationHistoryRankItem] = None
    stations: list[StationHistoryRankItem] = Field(default_factory=list)


class StationTariffRankItem(BaseModel):
    station_id: int
    station_name: str
    city: str
    district: str
    generation: str
    is_favorite: bool
    matched_period_name: str
    matched_time_range: str
    electricity_price: float
    service_price: float
    total_price: float
    estimated_swap_cost: float
    savings_vs_most_expensive: float


class StationTariffComparisonResponse(BaseModel):
    target_start: str
    target_end: str
    estimated_kwh: float
    cheapest: Optional[StationTariffRankItem] = None
    stations: list[StationTariffRankItem] = Field(default_factory=list)


class VehicleLiveStatusOut(BaseModel):
    vehicle_name: Optional[str] = None
    vehicle_model: Optional[str] = None
    vehicle_platform: Optional[str] = None
    vehicle_image_url: Optional[str] = None
    ownership_days: Optional[int] = None
    odometer_km: float
    soc_percent: Optional[float] = None
    remaining_range_km: Optional[float] = None
    remaining_actual_range_km: Optional[float] = None
    last_synced_at: Optional[datetime] = None
    vampire_drain_pct_per_day: Optional[float] = None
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
    cached_journey_months: int = 0
    cached_report_months: int = 0
    total_trips: int = 0
    total_orders: int = 0


class TopSwapStationItem(BaseModel):
    station_name: str
    order_count: int
    total_amount: float
    avg_amount: float


class HourlySwapBucket(BaseModel):
    hour: int
    label: str
    count: int
    total_amount: float


class SwapHabitsResponse(BaseModel):
    total_orders: int
    avg_km_per_swap: Optional[float] = None
    top_stations: list[TopSwapStationItem] = Field(default_factory=list)
    hourly_distribution: list[HourlySwapBucket] = Field(default_factory=list)


class MonthlyNopPoint(BaseModel):
    month: str
    total_mileage: float
    nop_mileage: float
    nop_freeway_mileage: float
    nop_urban_mileage: float
    nop_ratio_pct: float
    zero_touch_trip_count: int
    rapid_acceleration: int
    rapid_deceleration: int
    rapid_swerve: int
    avg_kilo_energy: Optional[float] = None
    avg_outside_temp: Optional[float] = None


class NopDrivingResponse(BaseModel):
    total_mileage: float
    total_nop_mileage: float
    nop_ratio_pct: float
    nop_freeway_mileage: float
    nop_urban_mileage: float
    zero_touch_trips: int
    rapid_events_total: int
    monthly: list[MonthlyNopPoint] = Field(default_factory=list)


class VisitedCityItem(BaseModel):
    city: str
    trip_count: int
    total_km: float
    last_visited: datetime


class JourneyTripOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: str
    month: str
    start_time: datetime
    end_time: datetime
    distance_km: float
    duration_min: float
    avg_speed: float
    max_speed: float
    start_city: str
    start_address: str
    end_city: str
    end_address: str
    rapid_acceleration: int
    rapid_deceleration: int
    rapid_swerve: int


class TripsSummaryResponse(BaseModel):
    total_trips: int
    total_cities: int
    available_months: list[str] = Field(default_factory=list)
    cities: list[VisitedCityItem] = Field(default_factory=list)
    trips: list[JourneyTripOut] = Field(default_factory=list)


# ---------- Sync & Import ----------

class SyncConfigUpdate(BaseModel):
    vehicle_api_url: Optional[str] = None
    vehicle_access_token: Optional[str] = None
    order_api_url: Optional[str] = None
    order_access_token: Optional[str] = None
    poll_day_minutes: Optional[int] = Field(default=None, ge=5, le=1440)
    poll_night_minutes: Optional[int] = Field(default=None, ge=10, le=1440)
    order_poll_hours: Optional[int] = Field(default=None, ge=1, le=168)
    enabled: Optional[bool] = None


class SyncConfigOut(BaseModel):
    vehicle_api_url_masked: str
    has_vehicle_token: bool
    order_api_url_masked: str
    has_order_token: bool
    poll_day_minutes: int
    poll_night_minutes: int
    order_poll_hours: int
    enabled: bool
    updated_at: Optional[datetime] = None


class SyncLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sync_type: str
    status: str
    error_code: Optional[str] = None
    message: str
    records_affected: int
    created_at: datetime


class HarExtractResult(BaseModel):
    found_vehicle_api: bool
    found_order_api: bool
    vehicle_api_url_masked: str = ""
    order_api_url_masked: str = ""
    message: str


class CsvImportResult(BaseModel):
    imported: int
    updated: int
    skipped: int
    errors: list[str] = Field(default_factory=list)
