import csv
import io
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SwapOrder, SwapStation, SyncLog, Vehicle
from app.schemas import CsvImportResult

CSV_TEMPLATE = """order_no,swapped_at,station_name,energy_kwh,odometer_km,electricity_fee,service_fee,original_amount,discount_amount,actual_amount,soc_before,soc_after,energy_type,notes
NIO-20261101-001,2026-11-01 07:30:00,蔚来换电站 | 上海张江科学城站,48.5,18200,26.68,14.55,41.23,0,41.23,22,92,swap,早间谷电换电
NIO-20261108-002,2026-11-08 19:15:00,蔚来换电站 | 上海陆家嘴中心站,52.0,18510,59.80,26.00,85.80,85.80,0,18,93,swap,使用免费换电券
"""


def _parse_float(raw: Optional[str], default: Optional[float] = 0.0) -> Optional[float]:
    if raw is None:
        return default
    text = raw.strip()
    if not text:
        return default
    return float(text)


def _parse_datetime(raw: str) -> datetime:
    text = raw.strip().replace("/", "-")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return datetime.fromisoformat(text)


async def get_or_create_default_vehicle(db: AsyncSession) -> Vehicle:
    vehicle = (await db.execute(select(Vehicle).limit(1))).scalar_one_or_none()
    if vehicle is None:
        vehicle = Vehicle(name="我的蔚来", model="ES6", battery_capacity_kwh=75.0, current_odometer_km=0.0)
        db.add(vehicle)
        await db.flush()
    return vehicle


async def get_or_create_station_by_name(db: AsyncSession, name: str) -> SwapStation:
    station = (
        await db.execute(select(SwapStation).where(SwapStation.name == name))
    ).scalar_one_or_none()
    if station is None:
        station = SwapStation(name=name)
        db.add(station)
        await db.flush()
    return station


async def import_orders_from_csv(db: AsyncSession, csv_text: str) -> CsvImportResult:
    cleaned = csv_text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(cleaned))

    vehicle = await get_or_create_default_vehicle(db)
    imported = 0
    updated = 0
    skipped = 0
    errors: list[str] = []

    for row_idx, row in enumerate(reader, start=2):
        try:
            station_name = (row.get("station_name") or row.get("换电站") or "").strip()
            swapped_raw = (row.get("swapped_at") or row.get("换电时间") or "").strip()
            if not station_name or not swapped_raw:
                skipped += 1
                errors.append(f"第 {row_idx} 行缺少 station_name 或 swapped_at，已跳过")
                continue

            swapped_at = _parse_datetime(swapped_raw)
            order_no = (row.get("order_no") or row.get("订单号") or "").strip()
            if not order_no:
                order_no = f"CSV-{swapped_at.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"

            energy_kwh = _parse_float(row.get("energy_kwh") or row.get("换入电量"), 0.0) or 0.0
            if energy_kwh <= 0:
                skipped += 1
                errors.append(f"第 {row_idx} 行 energy_kwh 必须大于 0，已跳过")
                continue

            odometer_km = _parse_float(row.get("odometer_km") or row.get("总里程"), None)
            elec_fee = _parse_float(row.get("electricity_fee") or row.get("电费"), 0.0) or 0.0
            serv_fee = _parse_float(row.get("service_fee") or row.get("服务费"), 0.0) or 0.0
            orig_raw = _parse_float(row.get("original_amount") or row.get("原价"), None)
            original_amount = orig_raw if orig_raw is not None else round(elec_fee + serv_fee, 2)
            discount_amount = _parse_float(row.get("discount_amount") or row.get("抵扣金额"), 0.0) or 0.0
            actual_raw = _parse_float(row.get("actual_amount") or row.get("实付金额"), None)
            actual_amount = (
                actual_raw if actual_raw is not None else round(max(0.0, original_amount - discount_amount), 2)
            )
            soc_before = _parse_float(row.get("soc_before"), None)
            soc_after = _parse_float(row.get("soc_after"), None)
            energy_type = (row.get("energy_type") or "swap").strip() or "swap"
            notes = (row.get("notes") or row.get("备注") or "").strip()

            station = await get_or_create_station_by_name(db, station_name)
            existing = (
                await db.execute(select(SwapOrder).where(SwapOrder.order_no == order_no))
            ).scalar_one_or_none()

            if existing:
                existing.station_id = station.id
                existing.station_name_snapshot = station.name
                existing.swapped_at = swapped_at
                existing.energy_type = energy_type
                existing.energy_kwh = energy_kwh
                existing.odometer_km = odometer_km
                existing.electricity_fee = elec_fee
                existing.service_fee = serv_fee
                existing.original_amount = original_amount
                existing.discount_amount = discount_amount
                existing.actual_amount = actual_amount
                existing.soc_before = soc_before
                existing.soc_after = soc_after
                existing.notes = notes
                updated += 1
            else:
                db.add(
                    SwapOrder(
                        order_no=order_no,
                        vehicle_id=vehicle.id,
                        station_id=station.id,
                        station_name_snapshot=station.name,
                        swapped_at=swapped_at,
                        energy_type=energy_type,
                        energy_kwh=energy_kwh,
                        odometer_km=odometer_km,
                        electricity_fee=elec_fee,
                        service_fee=serv_fee,
                        original_amount=original_amount,
                        discount_amount=discount_amount,
                        actual_amount=actual_amount,
                        soc_before=soc_before,
                        soc_after=soc_after,
                        source="csv",
                        notes=notes,
                    )
                )
                imported += 1

            if odometer_km is not None and odometer_km > vehicle.current_odometer_km:
                vehicle.current_odometer_km = odometer_km
        except Exception as exc:
            skipped += 1
            errors.append(f"第 {row_idx} 行解析失败: {exc}")

    db.add(
        SyncLog(
            sync_type="csv_import",
            status="success" if not errors else "error",
            message=f"CSV 导入完成：新增 {imported} 条，更新 {updated} 条，跳过 {skipped} 条",
            records_affected=imported + updated,
        )
    )
    await db.commit()
    return CsvImportResult(imported=imported, updated=updated, skipped=skipped, errors=errors)
