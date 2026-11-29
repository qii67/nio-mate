import json
from datetime import datetime
from typing import Any, Optional
from urllib.parse import urlparse

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OdometerSnapshot, SwapOrder, SyncConfig, SyncLog
from app.schemas import HarExtractResult
from app.services.csv_import import get_or_create_default_vehicle, get_or_create_station_by_name


def mask_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return url[:24] + "..." if len(url) > 24 else url
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}?***"


def normalize_bearer(token: str) -> str:
    t = token.strip()
    if not t:
        return ""
    if t.lower().startswith("bearer "):
        return t
    return f"Bearer {t}"


def classify_nio_error(status_code: Optional[int], body_text: str) -> tuple[str, str]:
    lower = body_text.lower()
    if status_code in (401, 403) or "token" in lower or "unauthorized" in lower:
        return (
            "token_expired",
            "Bearer Token 已过期或被拒绝，请重新抓包或在设置页上传最新 .har 文件更新 Token。",
        )
    if "sign" in lower or "signature" in lower or "invalid_sign" in lower:
        return (
            "sign_expired",
            "请求签名 sign 校验失败（可能因蔚来 App 升级），请重新抓包并原样粘贴完整 URL。",
        )
    return (
        "network_error",
        f"请求蔚来接口失败 (HTTP {status_code or 'N/A'})：{body_text[:180]}",
    )


def parse_rvs_vehicle_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize NIO RVS vehicle status payload across known App versions."""
    data = payload.get("data", payload)
    status = data.get("status", data) if isinstance(data, dict) else {}

    soc_status = status.get("soc_status", {}) if isinstance(status, dict) else {}
    ext_status = status.get("exterior_status", {}) if isinstance(status, dict) else {}
    veh_status = status.get("vehicle_status", {}) if isinstance(status, dict) else {}

    odometer = (
        ext_status.get("mileage")
        or veh_status.get("mileage")
        or status.get("mileage")
        or status.get("odometer")
        or data.get("mileage")
    )
    soc = soc_status.get("soc") if isinstance(soc_status, dict) else status.get("soc")
    rem_range = (
        soc_status.get("remaining_range")
        or soc_status.get("remaining_actual_range")
        or status.get("remaining_range")
    )
    sample_ts = soc_status.get("sample_time") or status.get("sample_time")

    recorded_at = datetime.now()
    if isinstance(sample_ts, (int, float)) and sample_ts > 0:
        ts_sec = sample_ts / 1000.0 if sample_ts > 1e12 else float(sample_ts)
        recorded_at = datetime.fromtimestamp(ts_sec)

    return {
        "odometer_km": float(odometer) if odometer is not None else None,
        "soc_percent": float(soc) if soc is not None else None,
        "remaining_range_km": float(rem_range) if rem_range is not None else None,
        "recorded_at": recorded_at,
    }


def parse_order_items_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize NIO swap/service order list payload into standard dicts."""
    data = payload.get("data", payload)
    raw_list: list[Any] = []
    if isinstance(data, list):
        raw_list = data
    elif isinstance(data, dict):
        for key in ("list", "orders", "records", "items", "order_list"):
            if isinstance(data.get(key), list):
                raw_list = data[key]
                break

    normalized: list[dict[str, Any]] = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue
        order_no = str(
            item.get("orderNo")
            or item.get("order_no")
            or item.get("orderId")
            or item.get("id")
            or ""
        ).strip()
        if not order_no:
            continue

        station_name = str(
            item.get("stationName")
            or item.get("station_name")
            or item.get("powerSwapStationName")
            or item.get("siteName")
            or "未知换电站"
        ).strip()

        energy_kwh = float(
            item.get("energyKwh")
            or item.get("energy_kwh")
            or item.get("swapPower")
            or item.get("chargeCapacity")
            or item.get("electricQuantity")
            or 0.0
        )
        if energy_kwh <= 0:
            continue

        elec_fee = float(item.get("electricityFee") or item.get("electricity_fee") or 0.0)
        serv_fee = float(item.get("serviceFee") or item.get("service_fee") or 0.0)
        orig_amount = float(
            item.get("originalAmount")
            or item.get("original_amount")
            or item.get("totalAmount")
            or (elec_fee + serv_fee)
        )
        actual_amount = float(
            item.get("actualAmount")
            or item.get("actual_amount")
            or item.get("payAmount")
            or item.get("realPayAmount")
            or orig_amount
        )
        discount_amount = float(
            item.get("discountAmount")
            or item.get("discount_amount")
            or max(0.0, orig_amount - actual_amount)
        )

        ts_raw = (
            item.get("swappedAt")
            or item.get("swapped_at")
            or item.get("finishTime")
            or item.get("createTime")
        )
        swapped_at = datetime.now()
        if isinstance(ts_raw, (int, float)) and ts_raw > 0:
            ts_sec = ts_raw / 1000.0 if ts_raw > 1e12 else float(ts_raw)
            swapped_at = datetime.fromtimestamp(ts_sec)
        elif isinstance(ts_raw, str) and ts_raw.strip():
            try:
                swapped_at = datetime.fromisoformat(ts_raw.strip().replace("Z", "+00:00")).replace(tzinfo=None)
            except ValueError:
                pass

        odometer_val = item.get("odometerKm") or item.get("odometer_km") or item.get("mileage")
        normalized.append(
            {
                "order_no": order_no,
                "station_name": station_name,
                "swapped_at": swapped_at,
                "energy_kwh": energy_kwh,
                "odometer_km": float(odometer_val) if odometer_val is not None else None,
                "electricity_fee": round(elec_fee, 2),
                "service_fee": round(serv_fee, 2),
                "original_amount": round(orig_amount, 2),
                "discount_amount": round(discount_amount, 2),
                "actual_amount": round(actual_amount, 2),
                "raw_payload": json.dumps(item, ensure_ascii=False),
            }
        )
    return normalized


def extract_nio_credentials_from_har(har_json: dict[str, Any]) -> tuple[dict[str, str], HarExtractResult]:
    """Scan a HAR capture in memory for NIO vehicle RVS and swap order API requests."""
    entries = har_json.get("log", {}).get("entries", [])
    extracted: dict[str, str] = {}

    for entry in entries:
        req = entry.get("request", {})
        url = str(req.get("url", ""))
        if not url:
            continue

        headers = {
            str(h.get("name", "")).lower(): str(h.get("value", ""))
            for h in req.get("headers", [])
            if isinstance(h, dict)
        }
        auth = headers.get("authorization", "")

        if "icar.nio.com" in url and "/status" in url and "vehicle_api_url" not in extracted:
            extracted["vehicle_api_url"] = url
            if auth:
                extracted["vehicle_access_token"] = auth

        if (
            "gateway-front-external.nio.com" in url
            and any(k in url.lower() for k in ("order", "swap", "power", "change"))
            and "order_api_url" not in extracted
        ):
            extracted["order_api_url"] = url
            if auth:
                extracted["order_access_token"] = auth

    found_v = "vehicle_api_url" in extracted
    found_o = "order_api_url" in extracted
    if found_v and found_o:
        msg = "成功从 HAR 中提取到车辆状态接口与换电订单接口配置！"
    elif found_v:
        msg = "成功提取到车辆状态接口（icar.nio.com），未发现换电订单接口。"
    elif found_o:
        msg = "成功提取到换电订单接口（gateway-front-external.nio.com），未发现车辆状态接口。"
    else:
        msg = "未在 HAR 文件中找到 NIO 车辆状态（icar.nio.com）或换电订单接口，请确认已开启 HTTPS 解密并刷新蔚来 App。"

    return extracted, HarExtractResult(
        found_vehicle_api=found_v,
        found_order_api=found_o,
        vehicle_api_url_masked=mask_url(extracted.get("vehicle_api_url", "")),
        order_api_url_masked=mask_url(extracted.get("order_api_url", "")),
        message=msg,
    )


async def get_or_create_sync_config(db: AsyncSession) -> SyncConfig:
    cfg = (await db.execute(select(SyncConfig).limit(1))).scalar_one_or_none()
    if cfg is None:
        cfg = SyncConfig()
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


async def sync_vehicle_now(db: AsyncSession) -> SyncLog:
    cfg = await get_or_create_sync_config(db)
    if not cfg.vehicle_api_url or not cfg.vehicle_access_token:
        log = SyncLog(
            sync_type="vehicle",
            status="error",
            error_code="missing_config",
            message="尚未配置车辆 API URL 或 Bearer Token。",
            records_affected=0,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                cfg.vehicle_api_url,
                headers={"Authorization": normalize_bearer(cfg.vehicle_access_token)},
            )
        if resp.status_code >= 400:
            code, msg = classify_nio_error(resp.status_code, resp.text)
            log = SyncLog(sync_type="vehicle", status="error", error_code=code, message=msg, records_affected=0)
            db.add(log)
            await db.commit()
            await db.refresh(log)
            return log

        payload = resp.json()
        parsed = parse_rvs_vehicle_payload(payload)
        if parsed["odometer_km"] is None:
            log = SyncLog(
                sync_type="vehicle",
                status="error",
                error_code="parse_error",
                message="接口响应成功但未解析到总里程字段（mileage/odometer），请检查抓包 URL 是否包含完整 field 参数。",
                records_affected=0,
            )
            db.add(log)
            await db.commit()
            await db.refresh(log)
            return log

        vehicle = await get_or_create_default_vehicle(db)
        db.add(
            OdometerSnapshot(
                vehicle_id=vehicle.id,
                recorded_at=parsed["recorded_at"],
                odometer_km=parsed["odometer_km"],
                soc_percent=parsed["soc_percent"],
                remaining_range_km=parsed["remaining_range_km"],
                source="nio_api",
                raw_payload=json.dumps(payload, ensure_ascii=False),
            )
        )
        if parsed["odometer_km"] > vehicle.current_odometer_km:
            vehicle.current_odometer_km = parsed["odometer_km"]

        log = SyncLog(
            sync_type="vehicle",
            status="success",
            message=f"同步成功：当前总里程 {parsed['odometer_km']:.1f} km，电量 {parsed['soc_percent'] or '-'}%",
            records_affected=1,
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


async def sync_orders_now(db: AsyncSession) -> SyncLog:
    cfg = await get_or_create_sync_config(db)
    token = cfg.order_access_token or cfg.vehicle_access_token
    if not cfg.order_api_url or not token:
        log = SyncLog(
            sync_type="orders",
            status="error",
            error_code="missing_config",
            message="尚未配置换电订单 API URL 或 Bearer Token。",
            records_affected=0,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                cfg.order_api_url,
                headers={"Authorization": normalize_bearer(token)},
                json={"pageSize": 50, "pageNum": 1},
            )
        if resp.status_code >= 400:
            code, msg = classify_nio_error(resp.status_code, resp.text)
            log = SyncLog(sync_type="orders", status="error", error_code=code, message=msg, records_affected=0)
            db.add(log)
            await db.commit()
            await db.refresh(log)
            return log

        items = parse_order_items_payload(resp.json())
        vehicle = await get_or_create_default_vehicle(db)
        affected = 0
        for item in items:
            station = await get_or_create_station_by_name(db, item["station_name"])
            existing = (
                await db.execute(select(SwapOrder).where(SwapOrder.order_no == item["order_no"]))
            ).scalar_one_or_none()
            if existing:
                existing.original_amount = item["original_amount"]
                existing.actual_amount = item["actual_amount"]
                existing.discount_amount = item["discount_amount"]
                existing.electricity_fee = item["electricity_fee"]
                existing.service_fee = item["service_fee"]
                existing.raw_payload = item["raw_payload"]
            else:
                db.add(
                    SwapOrder(
                        order_no=item["order_no"],
                        vehicle_id=vehicle.id,
                        station_id=station.id,
                        station_name_snapshot=station.name,
                        swapped_at=item["swapped_at"],
                        energy_type="swap",
                        energy_kwh=item["energy_kwh"],
                        odometer_km=item["odometer_km"],
                        electricity_fee=item["electricity_fee"],
                        service_fee=item["service_fee"],
                        original_amount=item["original_amount"],
                        discount_amount=item["discount_amount"],
                        actual_amount=item["actual_amount"],
                        source="nio_api",
                        raw_payload=item["raw_payload"],
                    )
                )
            affected += 1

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
