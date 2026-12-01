"""Application-layer sync orchestration bridging nio_sdk DTOs with SQLite persistence."""

import calendar
import json
from datetime import datetime
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    JourneyTrip,
    MonthlyVehicleReport,
    OdometerSnapshot,
    SwapOrder,
    SyncConfig,
    SyncLog,
    VehicleProfile,
)
from app.services.csv_import import get_or_create_default_vehicle, get_or_create_station_by_name
from nio_sdk import (
    CN_TZ,
    NioCredentials,
    NioDataProvider,
    NioPrivateClient,
    NioSDKError,
    SwapOrderDTO,
    VehicleProfileDTO,
    extract_from_har,
    mask_url,
)


def build_provider(cfg: SyncConfig, journey_api_url: str = "") -> NioDataProvider:
    """Factory creating the configured NioDataProvider from SyncConfig."""
    creds = NioCredentials(
        access_token=cfg.vehicle_access_token or "",
        order_access_token=cfg.order_access_token or "",
        vehicle_api_url=cfg.vehicle_api_url or "",
        order_api_url=cfg.order_api_url or "",
        journey_api_url=journey_api_url,
    )
    return NioPrivateClient(credentials=creds)


async def get_or_create_sync_config(db: AsyncSession) -> SyncConfig:
    cfg = (await db.execute(select(SyncConfig).limit(1))).scalar_one_or_none()
    if cfg is None:
        cfg = SyncConfig()
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


async def upsert_vehicle_profile(db: AsyncSession, profile: VehicleProfileDTO) -> None:
    vehicle = await get_or_create_default_vehicle(db)
    if profile.nio_vehicle_id:
        vehicle.nio_vehicle_id = profile.nio_vehicle_id
    if profile.display_name:
        vehicle.name = profile.display_name
    if profile.model_type:
        vehicle.model = profile.model_type

    existing = (
        await db.execute(select(VehicleProfile).where(VehicleProfile.vehicle_id == vehicle.id))
    ).scalar_one_or_none()
    if existing:
        existing.nio_vehicle_id = profile.nio_vehicle_id or existing.nio_vehicle_id
        existing.display_name = profile.display_name or existing.display_name
        existing.model_type = profile.model_type or existing.model_type
        existing.model_desc = profile.model_desc or existing.model_desc
        existing.platform = profile.platform or existing.platform
        existing.image_url = profile.image_url or existing.image_url
        existing.prod_date = profile.prod_date or existing.prod_date
        if profile.activated_at is not None:
            existing.activated_at = profile.activated_at
        existing.updated_at = datetime.now()
    else:
        db.add(
            VehicleProfile(
                vehicle_id=vehicle.id,
                nio_vehicle_id=profile.nio_vehicle_id,
                display_name=profile.display_name,
                model_type=profile.model_type,
                model_desc=profile.model_desc,
                platform=profile.platform,
                image_url=profile.image_url,
                prod_date=profile.prod_date,
                activated_at=profile.activated_at,
            )
        )


async def upsert_swap_orders(
    db: AsyncSession, items: list[SwapOrderDTO], source: str = "nio_api"
) -> int:
    vehicle = await get_or_create_default_vehicle(db)
    affected = 0
    for item in items:
        station = await get_or_create_station_by_name(db, item.station_name)
        existing = (
            await db.execute(select(SwapOrder).where(SwapOrder.order_no == item.order_no))
        ).scalar_one_or_none()
        if existing:
            incoming_has_detail = (
                item.energy_kwh > 0 or item.electricity_fee > 0 or item.service_fee > 0
            )
            existing_has_detail = (
                existing.energy_kwh > 0 or existing.electricity_fee > 0 or existing.service_fee > 0
            )
            if incoming_has_detail or not existing_has_detail:
                existing.swapped_at = item.swapped_at
                existing.energy_kwh = item.energy_kwh
                existing.original_amount = item.original_amount
                existing.actual_amount = item.actual_amount
                existing.discount_amount = item.discount_amount
                existing.electricity_fee = item.electricity_fee
                existing.service_fee = item.service_fee
                if item.notes:
                    existing.notes = item.notes
                existing.raw_payload = item.raw_payload
        else:
            db.add(
                SwapOrder(
                    order_no=item.order_no,
                    vehicle_id=vehicle.id,
                    station_id=station.id,
                    station_name_snapshot=station.name,
                    swapped_at=item.swapped_at,
                    energy_type=item.energy_type,
                    energy_kwh=item.energy_kwh,
                    odometer_km=item.odometer_km,
                    electricity_fee=item.electricity_fee,
                    service_fee=item.service_fee,
                    original_amount=item.original_amount,
                    discount_amount=item.discount_amount,
                    actual_amount=item.actual_amount,
                    source=source,
                    notes=item.notes,
                    raw_payload=item.raw_payload,
                )
            )
        affected += 1
    return affected


async def sync_vehicle_now(
    db: AsyncSession, provider: Optional[NioDataProvider] = None
) -> SyncLog:
    cfg = await get_or_create_sync_config(db)
    client = provider or build_provider(cfg)

    try:
        status = await client.fetch_vehicle_status()
        vehicle = await get_or_create_default_vehicle(db)
        db.add(
            OdometerSnapshot(
                vehicle_id=vehicle.id,
                recorded_at=status.recorded_at,
                odometer_km=status.odometer_km,
                soc_percent=status.soc_percent,
                remaining_range_km=status.remaining_range_km,
                source="nio_api",
                raw_payload=status.raw_payload,
            )
        )
        if status.odometer_km > vehicle.current_odometer_km:
            vehicle.current_odometer_km = status.odometer_km

        log = SyncLog(
            sync_type="vehicle",
            status="success",
            message=f"同步成功：当前总里程 {status.odometer_km:.1f} km，电量 {status.soc_percent or '-'}%",
            records_affected=1,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log
    except NioSDKError as exc:
        log = SyncLog(
            sync_type="vehicle",
            status="error",
            error_code=exc.code,
            message=exc.message,
            records_affected=0,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log
    except Exception as exc:
        log = SyncLog(
            sync_type="vehicle",
            status="error",
            error_code="network_error",
            message=f"同步车辆状态异常：{exc}",
            records_affected=0,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log


async def sync_orders_now(
    db: AsyncSession, provider: Optional[NioDataProvider] = None
) -> SyncLog:
    cfg = await get_or_create_sync_config(db)
    client = provider or build_provider(cfg)

    try:
        existing_order_nos = set(
            (await db.execute(select(SwapOrder.order_no))).scalars().all()
        )
        items = await client.fetch_swap_orders(known_order_nos=existing_order_nos)
        affected = await upsert_swap_orders(db, items, source="nio_api")

        log = SyncLog(
            sync_type="orders",
            status="success",
            message=f"换电订单同步成功，共同步/更新 {affected} 条记录。",
            records_affected=affected,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log
    except NioSDKError as exc:
        log = SyncLog(
            sync_type="orders",
            status="error",
            error_code=exc.code,
            message=exc.message,
            records_affected=0,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log
    except Exception as exc:
        log = SyncLog(
            sync_type="orders",
            status="error",
            error_code="network_error",
            message=f"同步换电订单异常：{exc}",
            records_affected=0,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log


async def sync_journey_history_now(
    db: AsyncSession,
    journey_api_url: str,
    token: str,
    max_months: int = 36,
) -> tuple[int, float]:
    """Fetch monthly journeys & uncached reports via nio_sdk and persist to SQLite."""
    if not journey_api_url or not token:
        return 0, 0.0

    vehicle = await get_or_create_default_vehicle(db)
    existing_report_months = set(
        (
            await db.execute(
                select(MonthlyVehicleReport.month).where(MonthlyVehicleReport.vehicle_id == vehicle.id)
            )
        ).scalars().all()
    )
    existing_trip_ids = set(
        (
            await db.execute(select(JourneyTrip.trip_id).where(JourneyTrip.vehicle_id == vehicle.id))
        ).scalars().all()
    )

    provider = NioPrivateClient(
        credentials=NioCredentials(access_token=token, journey_api_url=journey_api_url)
    )
    journeys_list, new_reports = await provider.fetch_journey_history(
        max_months=max_months,
        cached_report_months=existing_report_months,
    )
    if not journeys_list:
        return 0, 0.0

    # Persist new monthly reports
    for ym, rep in new_reports.items():
        db.add(
            MonthlyVehicleReport(
                vehicle_id=vehicle.id,
                month=ym,
                total_mileage=rep.total_mileage,
                total_energy=rep.total_energy,
                charge_energy=rep.charge_energy,
                avg_kilo_energy=rep.avg_kilo_energy,
                min_kilo_energy=rep.min_kilo_energy,
                avg_outside_temp=rep.avg_outside_temp,
                nop_mileage=rep.nop_mileage,
                nop_freeway_mileage=rep.nop_freeway_mileage,
                nop_urban_mileage=rep.nop_urban_mileage,
                nop_duration_sec=rep.nop_duration_sec,
                zero_touch_trip_count=rep.zero_touch_trip_count,
                rapid_acceleration=rep.rapid_acceleration,
                rapid_deceleration=rep.rapid_deceleration,
                rapid_swerve=rep.rapid_swerve,
                swap_count=rep.swap_count,
                charge_count=rep.charge_count,
                max_speed=rep.max_speed,
                total_driving_time_min=rep.total_driving_time_min,
            )
        )

    # Build energy lookup from both newly fetched and previously cached reports
    month_energy: dict[str, dict] = {
        ym: {
            "avg_kilo_energy": rep.avg_kilo_energy,
            "total_energy": rep.total_energy,
            "avg_outside_temp": rep.avg_outside_temp,
        }
        for ym, rep in new_reports.items()
    }
    if existing_report_months:
        cached = (
            await db.execute(
                select(MonthlyVehicleReport).where(MonthlyVehicleReport.vehicle_id == vehicle.id)
            )
        ).scalars().all()
        for r in cached:
            if r.month not in month_energy:
                month_energy[r.month] = {
                    "avg_kilo_energy": r.avg_kilo_energy,
                    "total_energy": r.total_energy,
                    "avg_outside_temp": r.avg_outside_temp,
                }

    # Persist new individual trips
    for mj in journeys_list:
        for t in mj.trips:
            if t.trip_id not in existing_trip_ids:
                db.add(
                    JourneyTrip(
                        vehicle_id=vehicle.id,
                        trip_id=t.trip_id,
                        month=t.month,
                        start_time=t.start_time,
                        end_time=t.end_time,
                        distance_km=t.distance_km,
                        duration_min=t.duration_min,
                        avg_speed=t.avg_speed,
                        max_speed=t.max_speed,
                        start_city=t.start_city,
                        start_address=t.start_address,
                        end_city=t.end_city,
                        end_address=t.end_address,
                        rapid_acceleration=t.rapid_acceleration,
                        rapid_deceleration=t.rapid_deceleration,
                        rapid_swerve=t.rapid_swerve,
                    )
                )
                existing_trip_ids.add(t.trip_id)

    # Reconstruct monthly odometer boundary snapshots
    total_km = round(sum(mj.total_km for mj in journeys_list), 2)
    running_odo = vehicle.current_odometer_km if vehicle.current_odometer_km > 0 else total_km

    await db.execute(
        delete(OdometerSnapshot).where(
            OdometerSnapshot.vehicle_id == vehicle.id,
            OdometerSnapshot.source == "nio_journey",
        )
    )

    now_cn = datetime.now(CN_TZ).replace(tzinfo=None)
    for idx, mj in enumerate(journeys_list):
        try:
            year, mon = map(int, mj.month.split("-"))
        except ValueError:
            continue
        last_day = calendar.monthrange(year, mon)[1]
        end_dt = now_cn if idx == 0 else datetime(year, mon, last_day, 23, 59, 0)
        start_dt = datetime(year, mon, 1, 0, 0, 0)

        end_odo = round(max(0.0, running_odo), 2)
        start_odo = round(max(0.0, running_odo - mj.total_km), 2)

        end_meta = {"month": mj.month, "month_km": mj.total_km, "point": "end"}
        if mj.month in month_energy:
            end_meta.update(month_energy[mj.month])

        db.add(
            OdometerSnapshot(
                vehicle_id=vehicle.id,
                recorded_at=end_dt,
                odometer_km=end_odo,
                source="nio_journey",
                raw_payload=json.dumps(end_meta, ensure_ascii=False),
            )
        )
        db.add(
            OdometerSnapshot(
                vehicle_id=vehicle.id,
                recorded_at=start_dt,
                odometer_km=start_odo,
                source="nio_journey",
                raw_payload=json.dumps({"month": mj.month, "month_km": mj.total_km, "point": "start"}),
            )
        )
        running_odo = start_odo

    return len(journeys_list), total_km


__all__ = [
    "build_provider",
    "extract_from_har",
    "get_or_create_sync_config",
    "mask_url",
    "sync_journey_history_now",
    "sync_orders_now",
    "sync_vehicle_now",
    "upsert_swap_orders",
    "upsert_vehicle_profile",
]
