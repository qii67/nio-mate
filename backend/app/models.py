from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nio_vehicle_id: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, default="我的蔚来")
    model: Mapped[str] = mapped_column(String(64), nullable=False, default="ES6")
    battery_capacity_kwh: Mapped[float] = mapped_column(Float, nullable=False, default=75.0)
    current_odometer_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    odometer_snapshots: Mapped[list["OdometerSnapshot"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    swap_orders: Mapped[list["SwapOrder"]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )


class OdometerSnapshot(Base):
    __tablename__ = "odometer_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    odometer_km: Mapped[float] = mapped_column(Float, nullable=False)
    soc_percent: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    remaining_range_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    raw_payload: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="odometer_snapshots")


class SwapStation(Base):
    __tablename__ = "swap_stations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_station_id: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    district: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    address: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    generation: Mapped[str] = mapped_column(String(32), nullable=False, default="三代站")
    is_favorite: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    tariff_rules: Mapped[list["StationTariffRule"]] = relationship(
        back_populates="station", cascade="all, delete-orphan"
    )
    swap_orders: Mapped[list["SwapOrder"]] = relationship(back_populates="station")


class StationTariffRule(Base):
    __tablename__ = "station_tariff_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("swap_stations.id", ondelete="CASCADE"), index=True)
    period_name: Mapped[str] = mapped_column(String(32), nullable=False)  # 谷电 / 平电 / 峰电 / 尖峰
    start_time: Mapped[str] = mapped_column(String(5), nullable=False)    # "HH:MM", e.g. "23:00"
    end_time: Mapped[str] = mapped_column(String(5), nullable=False)      # "HH:MM", e.g. "07:00"
    electricity_price: Mapped[float] = mapped_column(Float, nullable=False)  # 元/kWh
    service_price: Mapped[float] = mapped_column(Float, nullable=False)      # 元/kWh
    total_price: Mapped[float] = mapped_column(Float, nullable=False)        # 元/kWh
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)

    station: Mapped["SwapStation"] = relationship(back_populates="tariff_rules")


class SwapOrder(Base):
    __tablename__ = "swap_orders"
    __table_args__ = (UniqueConstraint("order_no", name="uq_swap_orders_order_no"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_no: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    station_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("swap_stations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    station_name_snapshot: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    swapped_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    energy_type: Mapped[str] = mapped_column(String(32), nullable=False, default="swap")  # swap / home_charge / fast_charge
    energy_kwh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    soc_before: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    soc_after: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    odometer_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Dual-basis cost fields (CNY)
    electricity_fee: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    service_fee: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    original_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    discount_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    actual_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    notes: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    raw_payload: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="swap_orders")
    station: Mapped[Optional["SwapStation"]] = relationship(back_populates="swap_orders")


class SyncConfig(Base):
    __tablename__ = "sync_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_api_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    vehicle_access_token: Mapped[str] = mapped_column(Text, nullable=False, default="")
    order_api_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    order_access_token: Mapped[str] = mapped_column(Text, nullable=False, default="")
    poll_day_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    poll_night_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    order_poll_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class SyncLog(Base):
    __tablename__ = "sync_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sync_type: Mapped[str] = mapped_column(String(32), nullable=False)  # vehicle / orders / har_import / csv_import
    status: Mapped[str] = mapped_column(String(32), nullable=False)     # success / error
    error_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # token_expired / sign_expired / network_error
    message: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    records_affected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now, index=True)


class MonthlyVehicleReport(Base):
    __tablename__ = "monthly_vehicle_reports"
    __table_args__ = (UniqueConstraint("vehicle_id", "month", name="uq_monthly_report_vehicle_month"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    month: Mapped[str] = mapped_column(String(7), nullable=False, index=True)  # YYYY-MM
    total_mileage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_energy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    charge_energy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_kilo_energy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    min_kilo_energy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    avg_outside_temp: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nop_mileage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    nop_freeway_mileage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    nop_urban_mileage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    nop_duration_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    zero_touch_trip_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rapid_acceleration: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rapid_deceleration: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rapid_swerve: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    swap_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    charge_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_speed: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    total_driving_time_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class JourneyTrip(Base):
    __tablename__ = "journey_trips"
    __table_args__ = (UniqueConstraint("trip_id", name="uq_journey_trips_trip_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trip_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    month: Mapped[str] = mapped_column(String(7), nullable=False, index=True)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    duration_min: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    avg_speed: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    max_speed: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    start_city: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    start_address: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    end_city: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    end_address: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    rapid_acceleration: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rapid_deceleration: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rapid_swerve: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class VehicleProfile(Base):
    __tablename__ = "vehicle_profiles"
    __table_args__ = (UniqueConstraint("vehicle_id", name="uq_vehicle_profiles_vehicle_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    nio_vehicle_id: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    display_name: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    model_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    model_desc: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    platform: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    image_url: Mapped[str] = mapped_column(Text, nullable=False, default="")
    prod_date: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    activated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)
