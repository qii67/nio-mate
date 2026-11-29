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
    extract_nio_credentials_from_har,
    get_or_create_sync_config,
    mask_url,
    sync_orders_now,
    sync_vehicle_now,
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

    extracted, result = extract_nio_credentials_from_har(har_json)
    if extracted:
        cfg = await get_or_create_sync_config(db)
        for k, v in extracted.items():
            setattr(cfg, k, v)
        cfg.updated_at = datetime.now()
        db.add(
            SyncLog(
                sync_type="har_import",
                status="success",
                message=result.message,
                records_affected=len(extracted),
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
