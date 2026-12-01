"""In-memory HAR capture parser for nio_sdk."""

import json
from typing import Any
from urllib.parse import parse_qs, urlparse

from nio_sdk.models import HarBundle, NioCredentials, SwapOrderDTO
from nio_sdk.parsers import (
    clean_order_api_url,
    parse_order_list_payload,
    parse_swap_order_detail_payload,
    parse_vehicle_profile_from_switch_cars,
)


def extract_from_har(har_json: dict[str, Any]) -> HarBundle:
    """Scan a HAR capture in memory and return credentials, vehicle profile, and offline orders."""
    entries = har_json.get("log", {}).get("entries", [])
    creds = NioCredentials()
    by_order_no: dict[str, SwapOrderDTO] = {}
    switch_cars_payload: dict[str, Any] | None = None

    for entry in entries:
        req = entry.get("request", {})
        resp = entry.get("response", {})
        method = str(req.get("method", "")).upper()
        if method == "OPTIONS":
            continue
        status = int(resp.get("status", 0) or 0)
        if status and status >= 400:
            continue

        url = str(req.get("url", ""))
        if not url:
            continue

        headers = {
            str(h.get("name", "")).lower(): str(h.get("value", ""))
            for h in req.get("headers", [])
            if isinstance(h, dict)
        }
        auth = headers.get("authorization", "")
        parsed = urlparse(url)
        url_path = parsed.path.lower()

        # 1. Vehicle real-time status API (icar.nio.com/.../status)
        if "icar.nio.com" in url and "/status" in url_path and auth:
            if not creds.vehicle_api_url or (
                "exterior_status" in url and "exterior_status" not in creds.vehicle_api_url
            ):
                creds.vehicle_api_url = url
                creds.access_token = auth
                if "/vehicle/" in parsed.path:
                    creds.vehicle_id = parsed.path.split("/vehicle/", 1)[1].split("/", 1)[0]

        # 2. Swap/service order API (prefer paginated serviceOrder/getTabOrder)
        if (
            "gateway-front-external.nio.com" in url
            and any(k in url_path for k in ("order", "swap", "power", "change"))
            and "getorderbyorderno" not in url_path
            and "csd-config" not in url_path
            and auth
        ):
            is_tab = "gettaborder" in url_path
            existing_is_tab = "gettaborder" in creds.order_api_url.lower()
            if not creds.order_api_url or (is_tab and not existing_is_tab):
                creds.order_api_url = clean_order_api_url(url)
                creds.order_access_token = auth
                if not creds.access_token:
                    creds.access_token = auth

        # 3. Monthly journeys API (gateway-front-external.nio.com/.../month_journeys)
        if (
            method == "GET"
            and status == 200
            and "gateway-front-external.nio.com" in url
            and "journey_merge/month_journeys" in url_path
            and auth
            and not creds.journey_api_url
        ):
            creds.journey_api_url = url
            if not creds.access_token:
                creds.access_token = auth
            qs = parse_qs(parsed.query)
            if qs.get("account_id"):
                creds.account_id = qs["account_id"][0]
            if not creds.vehicle_id and "/vehicle/" in parsed.path:
                creds.vehicle_id = parsed.path.split("/vehicle/", 1)[1].split("/", 1)[0]

        # 4. Offline response payloads (HTTP 200 JSON)
        if status != 200:
            continue
        text = (resp.get("content") or {}).get("text") or ""
        if not text or not text.lstrip().startswith("{"):
            continue

        is_order_list = "gateway-front-external.nio.com" in url and (
            "orders" in url_path or "gettaborder" in url_path
        )
        is_swap_detail = "/pe/v1/swap/order/" in url_path
        is_switch_cars = "/icar/v2/switch/cars" in url_path
        if not (is_order_list or is_swap_detail or is_switch_cars):
            continue

        try:
            payload = json.loads(text)
        except Exception:
            continue

        if is_order_list:
            for item in parse_order_list_payload(payload):
                existing = by_order_no.get(item.order_no)
                if not existing or (existing.energy_kwh <= 0 and item.energy_kwh > 0):
                    by_order_no[item.order_no] = item
        elif is_swap_detail:
            detail = parse_swap_order_detail_payload(payload)
            if detail:
                by_order_no[detail.order_no] = detail
        elif is_switch_cars and switch_cars_payload is None:
            switch_cars_payload = payload

    profile = (
        parse_vehicle_profile_from_switch_cars(switch_cars_payload, target_vehicle_id=creds.vehicle_id)
        if switch_cars_payload
        else None
    )

    found_v = bool(creds.vehicle_api_url)
    found_o = bool(creds.order_api_url)
    found_j = bool(creds.journey_api_url)
    if found_v and found_o:
        msg = "成功从 HAR 中提取到车辆状态接口与换电订单接口配置！"
    elif found_v:
        msg = "成功提取到车辆状态接口（icar.nio.com），未发现换电订单接口。"
    elif found_o:
        msg = "成功提取到换电订单接口（gateway-front-external.nio.com），未发现车辆状态接口。"
    else:
        msg = "未在 HAR 文件中找到 NIO 车辆状态（icar.nio.com）或换电订单接口，请确认已开启 HTTPS 解密并刷新蔚来 App。"

    return HarBundle(
        credentials=creds,
        found_vehicle_api=found_v,
        found_order_api=found_o,
        found_journey_api=found_j,
        vehicle_profile=profile,
        offline_orders=list(by_order_no.values()),
        message=msg,
    )
