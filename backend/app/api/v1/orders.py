import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import OdometerSnapshot, SwapOrder, SwapStation
from app.schemas import (
    CsvImportResult,
    OdometerSnapshotCreate,
    OdometerSnapshotOut,
    SwapOrderCreate,
    SwapOrderOut,
    SwapOrderUpdate,
)
from app.services.csv_import import (
    CSV_TEMPLATE,
    get_or_create_default_vehicle,
    get_or_create_station_by_name,
    import_orders_from_csv,
)

router = APIRouter(prefix="/orders", tags=["Orders"])


def _to_order_out(o: SwapOrder) -> SwapOrderOut:
    unit_orig = round(o.original_amount / o.energy_kwh, 3) if o.energy_kwh > 0 else 0.0
    unit_act = round(o.actual_amount / o.energy_kwh, 3) if o.energy_kwh > 0 else 0.0
    return SwapOrderOut(
        id=o.id,
        order_no=o.order_no,
        vehicle_id=o.vehicle_id,
        station_id=o.station_id,
        station_name_snapshot=o.station_name_snapshot,
        swapped_at=o.swapped_at,
        energy_type=o.energy_type,
        energy_kwh=o.energy_kwh,
        soc_before=o.soc_before,
        soc_after=o.soc_after,
        odometer_km=o.odometer_km,
        electricity_fee=o.electricity_fee,
        service_fee=o.service_fee,
        original_amount=o.original_amount,
        discount_amount=o.discount_amount,
        actual_amount=o.actual_amount,
        unit_original_price=unit_orig,
        unit_actual_price=unit_act,
        source=o.source,
        notes=o.notes,
    )


@router.get("", response_model=list[SwapOrderOut])
async def list_orders(
    limit: int = Query(default=200, ge=1, le=1000),
    station_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[SwapOrderOut]:
    stmt = select(SwapOrder).order_by(SwapOrder.swapped_at.desc()).limit(limit)
    if station_id is not None:
        stmt = stmt.where(SwapOrder.station_id == station_id)
    orders = (await db.execute(stmt)).scalars().all()
    return [_to_order_out(o) for o in orders]


@router.post("", response_model=SwapOrderOut, status_code=201)
async def create_order(
    payload: SwapOrderCreate,
    db: AsyncSession = Depends(get_db),
) -> SwapOrderOut:
    vehicle = await get_or_create_default_vehicle(db)
    station: Optional[SwapStation] = None
    if payload.station_id is not None:
        station = await db.get(SwapStation, payload.station_id)
    if station is None:
        station = await get_or_create_station_by_name(db, payload.station_name.strip())

    order_no = (payload.order_no or "").strip() or f"MAN-{payload.swapped_at.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    existing = (
        await db.execute(select(SwapOrder).where(SwapOrder.order_no == order_no))
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail=f"订单号 {order_no} 已存在")

    orig = (
        payload.original_amount
        if payload.original_amount is not None
        else round(payload.electricity_fee + payload.service_fee, 2)
    )
    actual = (
        payload.actual_amount
        if payload.actual_amount is not None
        else round(max(0.0, orig - payload.discount_amount), 2)
    )

    order = SwapOrder(
        order_no=order_no,
        vehicle_id=payload.vehicle_id or vehicle.id,
        station_id=station.id,
        station_name_snapshot=station.name,
        swapped_at=payload.swapped_at.replace(tzinfo=None),
        energy_type=payload.energy_type,
        energy_kwh=payload.energy_kwh,
        soc_before=payload.soc_before,
        soc_after=payload.soc_after,
        odometer_km=payload.odometer_km,
        electricity_fee=payload.electricity_fee,
        service_fee=payload.service_fee,
        original_amount=orig,
        discount_amount=payload.discount_amount,
        actual_amount=actual,
        source="manual",
        notes=payload.notes,
    )
    db.add(order)

    if payload.odometer_km is not None and payload.odometer_km > vehicle.current_odometer_km:
        vehicle.current_odometer_km = payload.odometer_km

    await db.commit()
    await db.refresh(order)
    return _to_order_out(order)


@router.patch("/{order_id}", response_model=SwapOrderOut)
async def update_order(
    order_id: int,
    payload: SwapOrderUpdate,
    db: AsyncSession = Depends(get_db),
) -> SwapOrderOut:
    order = await db.get(SwapOrder, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="订单不存在")

    data = payload.model_dump(exclude_unset=True)
    if "station_name" in data and data["station_name"]:
        st = await get_or_create_station_by_name(db, data.pop("station_name").strip())
        order.station_id = st.id
        order.station_name_snapshot = st.name
    if "swapped_at" in data and data["swapped_at"] is not None:
        data["swapped_at"] = data["swapped_at"].replace(tzinfo=None)

    for k, v in data.items():
        setattr(order, k, v)

    await db.commit()
    await db.refresh(order)
    return _to_order_out(order)


@router.delete("/{order_id}", status_code=204)
async def delete_order(order_id: int, db: AsyncSession = Depends(get_db)) -> None:
    order = await db.get(SwapOrder, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="订单不存在")
    await db.delete(order)
    await db.commit()


@router.get("/csv-template", response_class=PlainTextResponse)
async def download_csv_template() -> PlainTextResponse:
    return PlainTextResponse(
        content=CSV_TEMPLATE,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="nio_mate_orders_template.csv"'},
    )


@router.post("/import-csv", response_model=CsvImportResult)
async def import_csv(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> CsvImportResult:
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("gb18030", errors="replace")
    return await import_orders_from_csv(db, text)


@router.post("/odometer-snapshots", response_model=OdometerSnapshotOut, status_code=201)
async def add_odometer_snapshot(
    payload: OdometerSnapshotCreate,
    db: AsyncSession = Depends(get_db),
) -> OdometerSnapshotOut:
    vehicle = await get_or_create_default_vehicle(db)
    snap = OdometerSnapshot(
        vehicle_id=payload.vehicle_id or vehicle.id,
        recorded_at=payload.recorded_at.replace(tzinfo=None),
        odometer_km=payload.odometer_km,
        soc_percent=payload.soc_percent,
        remaining_range_km=payload.remaining_range_km,
        source=payload.source,
    )
    db.add(snap)
    if payload.odometer_km > vehicle.current_odometer_km:
        vehicle.current_odometer_km = payload.odometer_km
    await db.commit()
    await db.refresh(snap)
    return OdometerSnapshotOut.model_validate(snap)
