import json
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import SyncLog, Vehicle
from app.schemas import (
    HarExtractResult,
    SyncConfigOut,
    SyncConfigUpdate,
    SyncLogOut,
    VehicleOut,
)
from app.services.nio_sync import (
    extract_from_har,
    get_or_create_sync_config,
    mask_url,
    sync_journey_history_now,
    sync_orders_now,
    sync_vehicle_now,
    upsert_swap_orders,
    upsert_vehicle_profile,
)
from app.services.seed import clear_business_data, seed_demo_data

router = APIRouter(prefix="/sync", tags=["Sync & Admin"])


def _to_config_out(cfg) -> SyncConfigOut:
    return SyncConfigOut(
        vehicle_api_url_masked=mask_url(cfg.vehicle_api_url),
        has_vehicle_token=bool(cfg.vehicle_access_token),
        order_api_url_masked=mask_url(cfg.order_api_url),
        has_order_token=bool(cfg.order_access_token),
        poll_day_minutes=cfg.poll_day_minutes,
        poll_night_minutes=cfg.poll_night_minutes,
        order_poll_hours=cfg.order_poll_hours,
        enabled=cfg.enabled,
        updated_at=cfg.updated_at,
    )


@router.get("/vehicles", response_model=list[VehicleOut])
async def list_vehicles(db: AsyncSession = Depends(get_db)) -> list[VehicleOut]:
    vehicles = (await db.execute(select(Vehicle).order_by(Vehicle.id.asc()))).scalars().all()
    return [VehicleOut.model_validate(v) for v in vehicles]


@router.get("/config", response_model=SyncConfigOut)
async def get_sync_config(db: AsyncSession = Depends(get_db)) -> SyncConfigOut:
    cfg = await get_or_create_sync_config(db)
    return _to_config_out(cfg)


@router.put("/config", response_model=SyncConfigOut)
async def update_sync_config(
    payload: SyncConfigUpdate,
    db: AsyncSession = Depends(get_db),
) -> SyncConfigOut:
    cfg = await get_or_create_sync_config(db)
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if v is not None:
            setattr(cfg, k, v.strip() if isinstance(v, str) else v)
    cfg.updated_at = datetime.now()
    await db.commit()
    await db.refresh(cfg)
    return _to_config_out(cfg)


@router.post("/import-har", response_model=HarExtractResult)
async def import_har(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
) -> HarExtractResult:
    raw = await file.read()
    try:
        har_json = json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"无效的 HAR JSON 文件: {exc}")

    bundle = extract_from_har(har_json)
    creds = bundle.credentials
    result = HarExtractResult(
        found_vehicle_api=bundle.found_vehicle_api,
        found_order_api=bundle.found_order_api,
        vehicle_api_url_masked=mask_url(creds.vehicle_api_url),
        order_api_url_masked=mask_url(creds.order_api_url),
        message=bundle.message,
    )

    extracted_count = 0
    if bundle.found_vehicle_api or bundle.found_order_api:
        cfg = await get_or_create_sync_config(db)
        if creds.vehicle_api_url:
            cfg.vehicle_api_url = creds.vehicle_api_url
            extracted_count += 1
        if creds.access_token:
            cfg.vehicle_access_token = creds.access_token
            extracted_count += 1
        if creds.order_api_url:
            cfg.order_api_url = creds.order_api_url
            extracted_count += 1
        if creds.order_access_token:
            cfg.order_access_token = creds.order_access_token
            extracted_count += 1
        cfg.updated_at = datetime.now()

    if bundle.vehicle_profile:
        await upsert_vehicle_profile(db, bundle.vehicle_profile)

    imported_orders = 0
    if bundle.offline_orders:
        imported_orders = await upsert_swap_orders(db, bundle.offline_orders, source="har_import")
        result.message = f"{result.message} 并直接导入了 HAR 中的 {imported_orders} 笔换电订单。"

    synced_months = 0
    if bundle.found_journey_api and creds.access_token:
        try:
            synced_months, total_km = await sync_journey_history_now(
                db, creds.journey_api_url, creds.access_token
            )
            if synced_months > 0:
                result.message = f"{result.message} 同时回溯了 {synced_months} 个月历史行程（累计 {total_km:.1f} km）。"
        except Exception:
            pass

    if extracted_count > 0 or imported_orders > 0 or synced_months > 0:
        db.add(
            SyncLog(
                sync_type="har_import",
                status="success",
                message=result.message,
                records_affected=extracted_count + imported_orders + synced_months,
            )
        )
        await db.commit()
    return result


@router.post("/trigger/vehicle", response_model=SyncLogOut)
async def trigger_vehicle_sync(db: AsyncSession = Depends(get_db)) -> SyncLogOut:
    log = await sync_vehicle_now(db)
    return SyncLogOut.model_validate(log)


@router.post("/trigger/orders", response_model=SyncLogOut)
async def trigger_orders_sync(db: AsyncSession = Depends(get_db)) -> SyncLogOut:
    log = await sync_orders_now(db)
    return SyncLogOut.model_validate(log)


@router.get("/logs", response_model=list[SyncLogOut])
async def list_sync_logs(
    limit: int = Query(default=50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
) -> list[SyncLogOut]:
    logs = (
        await db.execute(select(SyncLog).order_by(SyncLog.created_at.desc()).limit(limit))
    ).scalars().all()
    return [SyncLogOut.model_validate(x) for x in logs]


@router.post("/demo/seed")
async def load_demo_data(db: AsyncSession = Depends(get_db)) -> dict:
    stats = await seed_demo_data(db, force=True)
    return {"status": "ok", **stats}


@router.post("/demo/clear")
async def clear_demo_data(db: AsyncSession = Depends(get_db)) -> dict:
    await clear_business_data(db)
    return {"status": "ok", "message": "已清空所有业务数据"}
