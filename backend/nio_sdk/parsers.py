"""Pure functions mapping raw NIO JSON payloads into standard nio_sdk DTOs."""

import json
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from nio_sdk.models import (
    MonthlyJourneysDTO,
    MonthlyMileageDTO,
    MonthlyReportDTO,
    PublicStationDTO,
    SwapOrderDTO,
    TripDTO,
    VehicleProfileDTO,
    VehicleStatusDTO,
    VisitedCityDTO,
)

CN_TZ = timezone(timedelta(hours=8))


def mask_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return url[:24] + "..." if len(url) > 24 else url
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}?***"


def normalize_bearer(token: str) -> str:
    t = (token or "").strip()
    if not t:
        return ""
    if t.lower().startswith("bearer "):
        return t
    return f"Bearer {t}"


def clean_order_api_url(url: str) -> str:
    """Strip cursor pagination params so future syncs start cleanly from offset=0."""
    p = urlparse(url)
    qs = parse_qs(p.query, keep_blank_values=True)
    for k in ("lastCursorCreateTime", "lastCursorId"):
        qs.pop(k, None)
    if "offset" in qs:
        qs["offset"] = ["0"]
    return urlunparse(p._replace(query=urlencode(qs, doseq=True)))


def parse_timestamp(ts_raw: Any, tz: timezone = CN_TZ) -> datetime:
    if isinstance(ts_raw, (int, float)) and ts_raw > 0:
        ts_sec = ts_raw / 1000.0 if ts_raw > 1e12 else float(ts_raw)
        return datetime.fromtimestamp(ts_sec, tz=tz).replace(tzinfo=None)
    if isinstance(ts_raw, str) and ts_raw.strip():
        s = ts_raw.strip()
        if s.isdigit():
            val = float(s)
            ts_sec = val / 1000.0 if val > 1e12 else val
            return datetime.fromtimestamp(ts_sec, tz=tz).replace(tzinfo=None)
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if dt.tzinfo is not None:
                return dt.astimezone(tz).replace(tzinfo=None)
            return dt
        except ValueError:
            pass
    return datetime.now(tz).replace(tzinfo=None)


def safe_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def parse_vehicle_status_payload(payload: dict[str, Any]) -> Optional[VehicleStatusDTO]:
    """Parse NIO RVS vehicle status payload into VehicleStatusDTO."""
    data = payload.get("data", payload)
    status = data.get("status", data) if isinstance(data, dict) else {}
    if not isinstance(status, dict):
        return None

    soc_s = status.get("soc_status") or {}
    ext_s = status.get("exterior_status") or {}
    veh_s = status.get("vehicle_status") or {}
    hvac = status.get("hvac_status") or {}
    tyre = status.get("tyre_status") or {}
    door = status.get("door_status") or {}
    win = status.get("window_status") or {}
    conn_s = status.get("connection_status") or {}
    offcar = status.get("offcar_mode_status") or {}
    fota = status.get("fota_status") or {}

    odometer = (
        ext_s.get("mileage")
        or veh_s.get("mileage")
        or status.get("mileage")
        or status.get("odometer")
        or (data.get("mileage") if isinstance(data, dict) else None)
    )
    if odometer is None:
        return None

    sample_ts = soc_s.get("sample_time") or ext_s.get("sample_time") or status.get("sample_time")
    recorded_at = (
        parse_timestamp(sample_ts)
        if isinstance(sample_ts, (int, float)) and sample_ts > 0
        else datetime.now(CN_TZ).replace(tzinfo=None)
    )

    door_keys = (
        "door_ajar_front_left_status",
        "door_ajar_front_right_status",
        "door_ajar_rear_left_status",
        "door_ajar_rear_right_status",
        "tailgate_ajar_status",
    )
    win_keys = (
        "win_front_left_posn",
        "win_front_right_posn",
        "win_rear_left_posn",
        "win_rear_right_posn",
        "sun_roof_posn",
    )
    cur_ver = str(fota.get("current_version") or "")
    fota_ver = (cur_ver.split("*")[-1] if "*" in cur_ver else cur_ver) or None

    return VehicleStatusDTO(
        odometer_km=float(odometer),
        recorded_at=recorded_at,
        soc_percent=float(soc_s["soc"]) if soc_s.get("soc") is not None else None,
        remaining_range_km=(
            float(soc_s["remaining_range"]) if soc_s.get("remaining_range") is not None else None
        ),
        remaining_actual_range_km=(
            float(soc_s["remaining_actual_range"])
            if soc_s.get("remaining_actual_range") is not None
            else None
        ),
        inside_temp=float(hvac["temperature"]) if hvac.get("temperature") is not None else None,
        outside_temp=(
            float(hvac["outside_temperature"]) if hvac.get("outside_temperature") is not None else None
        ),
        ac_on=bool(hvac["air_conditioner_on"]) if hvac.get("air_conditioner_on") is not None else None,
        locked=(
            int(door["vehicle_lock_status"]) == 1 if door.get("vehicle_lock_status") is not None else None
        ),
        all_doors_closed=(
            all(int(door.get(k, 1)) == 1 for k in door_keys) if any(k in door for k in door_keys) else None
        ),
        all_windows_closed=(
            all(int(win.get(k, 0)) == 0 for k in win_keys) if any(k in win for k in win_keys) else None
        ),
        connected=bool(conn_s["connected"]) if conn_s.get("connected") is not None else None,
        defender_mode=(
            int(offcar["defender_mode"]) == 1 if offcar.get("defender_mode") is not None else None
        ),
        fota_version=fota_ver,
        tyre_fl=round(float(tyre["front_left_wheel_press_bar"]), 1) if tyre.get("front_left_wheel_press_bar") is not None else None,
        tyre_fr=round(float(tyre["front_right_wheel_press_bar"]), 1) if tyre.get("front_right_wheel_press_bar") is not None else None,
        tyre_rl=round(float(tyre["rear_left_wheel_press_bar"]), 1) if tyre.get("rear_left_wheel_press_bar") is not None else None,
        tyre_rr=round(float(tyre["rear_right_wheel_press_bar"]), 1) if tyre.get("rear_right_wheel_press_bar") is not None else None,
        raw_payload=json.dumps(payload, ensure_ascii=False),
    )


def parse_swap_order_detail_payload(payload: dict[str, Any]) -> Optional[SwapOrderDTO]:
    """Parse /app/api/pe/v1/swap/order/{order_id} detail payload."""
    if not isinstance(payload, dict) or payload.get("result_code") not in (None, "success"):
        return None
    data = payload.get("data")
    if not isinstance(data, dict):
        return None
    order_no = str(data.get("order_id") or "").strip()
    if not order_no:
        return None

    status = str(data.get("status") or "").lower()
    status_desc = str(data.get("status_desc") or "")
    if status in ("cancel", "cancelled", "canceled") or "取消" in status_desc:
        return None

    station_name = str(data.get("resource_name") or data.get("swap_name") or "未知换电站").strip()
    energy_kwh = safe_float(data.get("energy"))
    elec_fee = safe_float(
        data.get("electricity_price")
        if data.get("electricity_price") is not None
        else data.get("origin_electricity_price")
    )
    serv_fee = safe_float(
        data.get("service_price")
        if data.get("service_price") is not None
        else data.get("origin_service_price")
    )
    orig_amount = safe_float(
        data.get("origin_price") if data.get("origin_price") is not None else (elec_fee + serv_fee)
    )
    actual_amount = safe_float(
        data.get("actual_price") if data.get("actual_price") is not None else orig_amount
    )
    discount_amount = max(0.0, orig_amount - actual_amount)
    ts_raw = data.get("finish_time") or data.get("start_time") or data.get("creation_time")
    coupon_info = data.get("coupon_info") or {}
    coupon_name = str(coupon_info.get("coupon_name") or "").strip() if isinstance(coupon_info, dict) else ""

    return SwapOrderDTO(
        order_no=order_no,
        station_name=station_name,
        swapped_at=parse_timestamp(ts_raw),
        energy_type="swap",
        energy_kwh=round(energy_kwh, 2),
        odometer_km=None,
        electricity_fee=round(elec_fee, 2),
        service_fee=round(serv_fee, 2),
        original_amount=round(orig_amount, 2),
        discount_amount=round(discount_amount, 2),
        actual_amount=round(actual_amount, 2),
        notes=coupon_name,
        raw_payload=json.dumps(data, ensure_ascii=False),
    )


def parse_order_list_payload(payload: dict[str, Any]) -> list[SwapOrderDTO]:
    """Parse getTabOrder / aggr/orders / legacy list payloads into SwapOrderDTO list."""
    if not isinstance(payload, dict):
        return []

    raw_list: list[Any] = []
    result_data = payload.get("resultData")
    if isinstance(result_data, dict):
        for key in ("data", "serviceOrders", "list", "orders", "records", "items"):
            if isinstance(result_data.get(key), list):
                raw_list = result_data[key]
                break

    if not raw_list:
        data = payload.get("data", payload)
        if isinstance(data, list):
            raw_list = data
        elif isinstance(data, dict):
            for key in ("serviceOrders", "list", "orders", "records", "items", "order_list"):
                if isinstance(data.get(key), list):
                    raw_list = data[key]
                    break

    normalized: list[SwapOrderDTO] = []
    for item in raw_list:
        if not isinstance(item, dict):
            continue

        order_type = str(item.get("orderType") or item.get("order_type") or "").strip()
        if order_type and order_type not in ("pe_shaman_change", "pe_shaman", "pe_charge"):
            if not any(k in order_type.lower() for k in ("swap", "change", "charge")):
                continue

        order_status = str(item.get("orderStatus") or item.get("status") or "").strip().lower()
        status_name = str(item.get("orderStatusName") or item.get("status_desc") or "")
        if order_status in ("255", "cancel", "cancelled", "canceled") or "取消" in status_name:
            continue

        order_no = str(
            item.get("orderNo")
            or item.get("order_no")
            or item.get("orderId")
            or item.get("order_id")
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
            or item.get("resourceAddress")
            or item.get("resource_name")
            or item.get("swap_name")
            or "未知换电站"
        ).strip()

        energy_kwh = safe_float(
            item.get("energyKwh")
            or item.get("energy_kwh")
            or item.get("swapPower")
            or item.get("chargeCapacity")
            or item.get("electricQuantity")
            or item.get("energy")
        )
        elec_fee = safe_float(
            item.get("electricityFee") or item.get("electricity_fee") or item.get("electricity_price")
        )
        serv_fee = safe_float(
            item.get("serviceFee") or item.get("service_fee") or item.get("service_price")
        )
        price_cash = safe_float(item.get("priceCash"))
        orig_amount = safe_float(
            item.get("originalAmount")
            or item.get("original_amount")
            or item.get("totalAmount")
            or item.get("origin_price")
            or price_cash
            or (elec_fee + serv_fee)
        )
        actual_amount = safe_float(
            item.get("actualAmount")
            if item.get("actualAmount") is not None
            else (
                item.get("actual_amount")
                if item.get("actual_amount") is not None
                else (
                    item.get("payAmount")
                    if item.get("payAmount") is not None
                    else (
                        item.get("realPayAmount")
                        if item.get("realPayAmount") is not None
                        else (
                            item.get("actual_price")
                            if item.get("actual_price") is not None
                            else orig_amount
                        )
                    )
                )
            )
        )
        is_right = bool(item.get("isRight"))
        if is_right and actual_amount == orig_amount:
            actual_amount = 0.0
        discount_amount = safe_float(
            item.get("discountAmount")
            if item.get("discountAmount") is not None
            else (
                item.get("discount_amount")
                if item.get("discount_amount") is not None
                else max(0.0, orig_amount - actual_amount)
            )
        )

        if energy_kwh <= 0 and orig_amount <= 0 and actual_amount <= 0 and not is_right:
            continue

        ts_raw = (
            item.get("swappedAt")
            or item.get("swapped_at")
            or item.get("finishTime")
            or item.get("finish_time")
            or item.get("createTime")
            or item.get("creation_time")
        )
        odometer_val = item.get("odometerKm") or item.get("odometer_km") or item.get("mileage")
        energy_type = "fast_charge" if order_type == "pe_charge" else "swap"

        normalized.append(
            SwapOrderDTO(
                order_no=order_no,
                station_name=station_name,
                swapped_at=parse_timestamp(ts_raw),
                energy_type=energy_type,
                energy_kwh=round(energy_kwh, 2),
                odometer_km=safe_float(odometer_val) if odometer_val is not None else None,
                electricity_fee=round(elec_fee, 2),
                service_fee=round(serv_fee, 2),
                original_amount=round(orig_amount, 2),
                discount_amount=round(discount_amount, 2),
                actual_amount=round(actual_amount, 2),
                notes="权益免单" if is_right else "",
                raw_payload=json.dumps(item, ensure_ascii=False),
            )
        )
    return normalized


def parse_month_journeys_payload(month: str, payload: dict[str, Any]) -> MonthlyJourneysDTO:
    data = (payload.get("data") if isinstance(payload, dict) else None) or {}
    detail = data.get("detail") or []
    trips: list[TripDTO] = []
    total_km = 0.0

    for t in detail:
        if not isinstance(t, dict):
            continue
        dist = round(safe_float(t.get("trip_odometer") or t.get("distance")), 2)
        total_km += dist
        tid = str(t.get("trip_id") or t.get("journey_id") or "").strip()
        if not tid:
            continue
        sl = t.get("start_location") or {}
        el = t.get("end_location") or {}
        start_city = str(sl.get("city") or sl.get("province") or "").replace("市", "").strip()
        end_city = str(el.get("city") or el.get("province") or "").replace("市", "").strip()
        start_addr = str(sl.get("poi") or sl.get("address") or "").strip()
        end_addr = str(el.get("poi") or el.get("address") or "").strip()
        trips.append(
            TripDTO(
                trip_id=tid,
                month=month,
                start_time=parse_timestamp(t.get("start_time")),
                end_time=parse_timestamp(t.get("end_time") or t.get("start_time")),
                distance_km=dist,
                duration_min=round(safe_float(t.get("journey_duration_by_minutes")), 1),
                avg_speed=round(safe_float(t.get("avg_speed")), 1),
                max_speed=round(safe_float(t.get("max_speed")), 1),
                start_city=start_city,
                start_address=start_addr,
                end_city=end_city,
                end_address=end_addr,
                rapid_acceleration=int(safe_float(t.get("rapid_acceleration"))),
                rapid_deceleration=int(safe_float(t.get("rapid_deceleration"))),
                rapid_swerve=int(safe_float(t.get("rapid_swerve"))),
            )
        )

    return MonthlyJourneysDTO(
        month=month,
        total_km=round(total_km, 2),
        last_month=str(data.get("last_month") or "").strip(),
        next_month=str(data.get("next_month") or "").strip(),
        trips=trips,
    )


def parse_month_report_payload(month: str, payload: dict[str, Any]) -> Optional[MonthlyReportDTO]:
    if not isinstance(payload, dict) or payload.get("result_code") not in (None, "success"):
        return None
    dd = payload.get("data") or {}
    if not isinstance(dd, dict) or (
        dd.get("avg_kilo_energy") is None and dd.get("total_energy") is None
    ):
        return None

    return MonthlyReportDTO(
        month=month,
        total_mileage=round(safe_float(dd.get("total_mileage")), 1),
        total_energy=round(safe_float(dd.get("total_energy")), 2) if dd.get("total_energy") is not None else None,
        charge_energy=round(safe_float(dd.get("charge_energy")), 2) if dd.get("charge_energy") is not None else None,
        avg_kilo_energy=round(safe_float(dd.get("avg_kilo_energy")), 2) if dd.get("avg_kilo_energy") is not None else None,
        min_kilo_energy=round(safe_float(dd.get("min_kilo_energy")), 2) if dd.get("min_kilo_energy") is not None else None,
        avg_outside_temp=round(safe_float(dd.get("avg_outside_temp")), 1) if dd.get("avg_outside_temp") is not None else None,
        nop_mileage=round(safe_float(dd.get("nop_mileage") or dd.get("np_mileage")), 1),
        nop_freeway_mileage=round(safe_float(dd.get("nop_freeway_odometer")), 1),
        nop_urban_mileage=round(safe_float(dd.get("nop_urban_odometer")), 1),
        nop_duration_sec=int(safe_float(dd.get("nop_duration") or dd.get("np_duration"))),
        zero_touch_trip_count=int(safe_float(dd.get("zero_touch_trip_count"))),
        rapid_acceleration=int(safe_float(dd.get("rapid_acceleration"))),
        rapid_deceleration=int(safe_float(dd.get("rapid_deceleration"))),
        rapid_swerve=int(safe_float(dd.get("rapid_swerve"))),
        swap_count=int(safe_float(dd.get("swap_count"))),
        charge_count=int(safe_float(dd.get("charge_count"))),
        max_speed=round(safe_float(dd.get("max_speed")), 1),
        total_driving_time_min=int(safe_float(dd.get("total_driving_time"))),
    )


def parse_monthly_mileage_payload(month: str, payload: dict[str, Any]) -> Optional[MonthlyMileageDTO]:
    if not isinstance(payload, dict) or payload.get("result_code") not in (None, "success"):
        return None
    d = payload.get("data") or {}
    if not isinstance(d, dict) or d.get("total_mileage") is None:
        return None
    return MonthlyMileageDTO(
        month=str(d.get("month") or month),
        total_mileage=round(safe_float(d.get("total_mileage")), 1),
        travel_days=int(safe_float(d.get("travel_days"))),
    )


def parse_visited_cities_payload(payload: dict[str, Any]) -> list[VisitedCityDTO]:
    if not isinstance(payload, dict) or payload.get("result_code") not in (None, "success"):
        return []
    citys = (payload.get("data") or {}).get("citys") or []
    result: list[VisitedCityDTO] = []
    for c in citys:
        if not isinstance(c, dict) or not c.get("city"):
            continue
        result.append(
            VisitedCityDTO(
                city=str(c.get("city")).strip(),
                city_code=str(c.get("city_code") or "").strip(),
                last_trip_date=str(c.get("last_trip_date") or "").strip(),
            )
        )
    return result


def parse_public_station_payload(payload: dict[str, Any]) -> Optional[PublicStationDTO]:
    if not isinstance(payload, dict) or payload.get("result_code") not in (None, "success"):
        return None
    d = payload.get("data") or {}
    if not isinstance(d, dict) or not d.get("id"):
        return None
    return PublicStationDTO(
        station_id=str(d.get("id")),
        name=str(d.get("name") or "").strip(),
        address=str(d.get("address") or "").strip(),
        model=str(d.get("model") or "").strip(),
        station_type=str(d.get("type") or "PowerSwap").strip(),
        image_url=str(d.get("image") or "").strip(),
        swap_support_status=int(safe_float(d.get("swap_support_status"))),
    )


def parse_vehicle_profile_from_switch_cars(
    payload: dict[str, Any], target_vehicle_id: str = ""
) -> Optional[VehicleProfileDTO]:
    cars = (payload.get("data") or {}).get("cars") or []
    if not isinstance(cars, list) or not cars:
        return None

    chosen = None
    if target_vehicle_id:
        for c in cars:
            vp = c.get("vehicle_profile") or {}
            if str(vp.get("vehicle_id") or "") == target_vehicle_id:
                chosen = c
                break
    if chosen is None:
        chosen = cars[0]

    vp = chosen.get("vehicle_profile") or {}
    model_type = str(chosen.get("model_type") or vp.get("car_model_desc") or "").strip()
    model_series = str(chosen.get("model_series") or "").strip()
    model_desc = model_type
    opt_raw = chosen.get("option_list")
    if isinstance(opt_raw, str) and opt_raw.strip().startswith("["):
        try:
            opts = json.loads(opt_raw)
            for opt in opts:
                if not isinstance(opt, dict):
                    continue
                code = str(opt.get("code") or "")
                desc = str(opt.get("desc") or "").strip()
                if desc and (code == model_series or (model_type and model_type in desc)):
                    model_desc = desc
                    break
        except Exception:
            pass

    act_ts = vp.get("last_activation_time")
    activated_at = parse_timestamp(act_ts) if isinstance(act_ts, (int, float)) and act_ts > 0 else None

    return VehicleProfileDTO(
        nio_vehicle_id=str(vp.get("vehicle_id") or target_vehicle_id or "").strip(),
        display_name=str(chosen.get("display_name") or vp.get("nick_name") or "").strip(),
        model_type=model_type,
        model_desc=model_desc,
        platform=str(vp.get("platform") or "").strip(),
        image_url=str(chosen.get("image") or "").strip(),
        prod_date=str(vp.get("prod_date") or "").strip(),
        activated_at=activated_at,
    )
