"""Concrete NIO private/gateway API implementation of NioDataProvider."""

import asyncio
import json
from datetime import datetime
from typing import AbstractSet, Optional
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

import httpx

from nio_sdk.base import NioDataProvider
from nio_sdk.exceptions import (
    NioAuthError,
    NioNetworkError,
    NioParseError,
    classify_http_error,
)
from nio_sdk.models import (
    MonthlyJourneysDTO,
    MonthlyMileageDTO,
    MonthlyReportDTO,
    NioCredentials,
    PublicStationDTO,
    SwapOrderDTO,
    VehicleStatusDTO,
    VisitedCityDTO,
)
from nio_sdk.parsers import (
    CN_TZ,
    normalize_bearer,
    parse_month_journeys_payload,
    parse_month_report_payload,
    parse_monthly_mileage_payload,
    parse_order_list_payload,
    parse_public_station_payload,
    parse_vehicle_status_payload,
    parse_visited_cities_payload,
)

DEFAULT_ORDER_TAB_URL = (
    "https://gateway-front-external.nio.com/moat/1100367/api/v1/otd/car/ext/general/"
    "serviceOrder/getTabOrder?hash_type=sha256&lang=zh&region=CN&tz_offset=28800"
    "&nioAppVersion=6.10.5&appVersion=5.31.0&orderConfVersion=5.31.0&app_ver=6.10.5"
    "&offset=0&limit=20&orderTypes=pe_shaman,pe_shaman_change,pe_charge"
    "&inProgressStatus=false&pagination_method=2"
)
PUBLIC_SWAP_DETAIL_URL = (
    "https://gateway-front-external.nio.com/moat/100119/pe/powermap/h5/charge-map/v2/power-swap/detail"
)


class NioPrivateClient(NioDataProvider):
    """Read-only client for NIO private/gateway APIs with incremental sync & concurrency caps."""

    def __init__(self, credentials: NioCredentials, timeout: float = 20.0) -> None:
        self.credentials = credentials
        self.timeout = timeout

    def _auth_headers(self, token: str, is_json: bool = False) -> dict[str, str]:
        headers = {
            "Authorization": normalize_bearer(token),
            "Accept": "application/json, text/plain, */*",
        }
        if is_json:
            headers["Content-Type"] = "application/json"
        return headers

    def _build_journey_base(self) -> tuple[str, dict[str, list[str]], str]:
        """Resolve base path, query params, and token for moat/1100461 journey APIs."""
        token = self.credentials.access_token or self.credentials.order_access_token
        if not token:
            raise NioAuthError("缺少 Bearer Token，无法调用蔚来行程接口。")

        if self.credentials.journey_api_url:
            p = urlparse(self.credentials.journey_api_url)
            qs = parse_qs(p.query, keep_blank_values=True)
            base_url = f"{p.scheme}://{p.netloc}"
            # Normalize to /moat/1100461/api/1/vehicle/{vid}
            prefix = p.path.split("/journey_merge/", 1)[0]
            return f"{base_url}{prefix}", qs, token

        if not self.credentials.vehicle_id or not self.credentials.account_id:
            raise NioAuthError("缺少 vehicle_id 或 account_id，请通过 HAR 导入或提供完整凭证。")

        base_prefix = (
            f"https://gateway-front-external.nio.com/moat/1100461/api/1/vehicle/{self.credentials.vehicle_id}"
        )
        qs = {
            "account_id": [self.credentials.account_id],
            "origin_app_id": ["10002"],
            "token_app_id": ["10002"],
            "language": ["zh-Hans"],
            "lang": ["zh-Hans"],
            "hash_type": ["sha256"],
            "app_ver": ["6.10.5"],
        }
        return base_prefix, qs, token

    async def fetch_vehicle_status(self) -> VehicleStatusDTO:
        if not self.credentials.vehicle_api_url or not self.credentials.access_token:
            raise NioAuthError("尚未配置车辆 API URL 或 Bearer Token。")

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(
                    self.credentials.vehicle_api_url,
                    headers=self._auth_headers(self.credentials.access_token),
                )
        except httpx.HTTPError as exc:
            raise NioNetworkError(f"同步车辆状态网络异常：{exc}") from exc

        if resp.status_code >= 400:
            raise classify_http_error(resp.status_code, resp.text)

        payload = resp.json()
        parsed = parse_vehicle_status_payload(payload)
        if parsed is None:
            raise NioParseError(
                "接口响应成功但未解析到总里程字段（mileage/odometer），请检查抓包 URL 是否包含完整 field 参数。"
            )
        return parsed

    async def fetch_swap_orders(
        self,
        known_order_nos: Optional[AbstractSet[str]] = None,
        max_pages: int = 25,
    ) -> list[SwapOrderDTO]:
        token = self.credentials.effective_order_token
        if not token:
            raise NioAuthError("尚未配置换电订单 Bearer Token。")

        order_url = self.credentials.order_api_url or DEFAULT_ORDER_TAB_URL
        headers = self._auth_headers(token, is_json=True)
        is_tab_order = "gettaborder" in order_url.lower()
        is_aggr_order = "aggr/orders" in order_url.lower()
        known = known_order_nos or set()
        all_items: list[SwapOrderDTO] = []

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                if is_tab_order:
                    p = urlparse(order_url)
                    base_qs = parse_qs(p.query, keep_blank_values=True)
                    page_size = 20 if known else 50
                    base_qs["limit"] = [str(page_size)]
                    base_qs["orderTypes"] = ["pe_shaman,pe_shaman_change,pe_charge"]
                    base_qs.pop("lastCursorCreateTime", None)
                    base_qs.pop("lastCursorId", None)

                    cursor_time: Optional[str] = None
                    cursor_id: Optional[str] = None
                    for page in range(max_pages):
                        q = dict(base_qs)
                        q["offset"] = [str(page * page_size)]
                        if cursor_time and cursor_id:
                            q["lastCursorCreateTime"] = [cursor_time]
                            q["lastCursorId"] = [cursor_id]
                        req_url = urlunparse(p._replace(query=urlencode(q, doseq=True)))
                        resp = await client.post(req_url, headers=headers, json={})
                        if resp.status_code >= 400:
                            raise classify_http_error(resp.status_code, resp.text)

                        payload = resp.json()
                        rc = payload.get("resultCode") if isinstance(payload, dict) else None
                        if rc is not None and str(rc) not in ("0000", "0"):
                            raise classify_http_error(
                                resp.status_code, json.dumps(payload, ensure_ascii=False)
                            )

                        page_items = parse_order_list_payload(payload)
                        all_items.extend(page_items)
                        if known and page_items and all(item.order_no in known for item in page_items):
                            break

                        rd = payload.get("resultData") if isinstance(payload, dict) else {}
                        if not isinstance(rd, dict) or not rd.get("hasMore") or not rd.get("data"):
                            break
                        cursor_time = str(rd.get("lastCursorCreateTime") or "")
                        cursor_id = str(rd.get("lastCursorId") or "")
                        if not cursor_time or not cursor_id:
                            break
                else:
                    post_body = {} if is_aggr_order else {"pageSize": 50, "pageNum": 1}
                    resp = await client.post(order_url, headers=headers, json=post_body)
                    if resp.status_code >= 400:
                        raise classify_http_error(resp.status_code, resp.text)

                    payload = resp.json()
                    if isinstance(payload, dict):
                        rc = payload.get("resultCode")
                        rc2 = payload.get("result_code")
                        if (rc is not None and str(rc) not in ("0000", "0")) or (
                            rc2 is not None and str(rc2).lower() != "success"
                        ):
                            raise classify_http_error(
                                resp.status_code, json.dumps(payload, ensure_ascii=False)
                            )
                    all_items = parse_order_list_payload(payload)
        except httpx.HTTPError as exc:
            raise NioNetworkError(f"同步换电订单网络异常：{exc}") from exc

        return all_items

    async def fetch_month_journeys(self, month: str) -> MonthlyJourneysDTO:
        prefix, base_qs, token = self._build_journey_base()
        q = dict(base_qs)
        q["month"] = [month]
        q["last_month"] = [""]
        q["next_month"] = [""]
        url = f"{prefix}/journey_merge/month_journeys?{urlencode(q, doseq=True)}"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, headers=self._auth_headers(token))
        except httpx.HTTPError as exc:
            raise NioNetworkError(f"获取 {month} 行程失败：{exc}") from exc

        if resp.status_code >= 400:
            raise classify_http_error(resp.status_code, resp.text)
        payload = resp.json()
        if payload.get("result_code") not in (None, "success"):
            raise classify_http_error(resp.status_code, json.dumps(payload, ensure_ascii=False))
        return parse_month_journeys_payload(month, payload)

    async def fetch_month_report(self, month: str) -> Optional[MonthlyReportDTO]:
        prefix, base_qs, token = self._build_journey_base()
        q = {k: v for k, v in base_qs.items() if k not in ("last_month", "next_month")}
        q["month"] = [month]
        url = f"{prefix}/month_detail?{urlencode(q, doseq=True)}"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, headers=self._auth_headers(token))
        except httpx.HTTPError as exc:
            raise NioNetworkError(f"获取 {month} 月度报告失败：{exc}") from exc

        if resp.status_code >= 400:
            raise classify_http_error(resp.status_code, resp.text)
        return parse_month_report_payload(month, resp.json())

    async def fetch_journey_history(
        self,
        start_month: Optional[str] = None,
        max_months: int = 36,
        cached_report_months: Optional[AbstractSet[str]] = None,
    ) -> tuple[list[MonthlyJourneysDTO], dict[str, MonthlyReportDTO]]:
        prefix, base_qs, token = self._build_journey_base()
        cur_month = (
            start_month
            or (base_qs.get("month") or [datetime.now(CN_TZ).strftime("%Y-%m")])[0]
        )
        headers = self._auth_headers(token)
        cached_reports = cached_report_months or set()

        journeys_list: list[MonthlyJourneysDTO] = []
        reports: dict[str, MonthlyReportDTO] = {}

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for _ in range(max_months):
                q = dict(base_qs)
                q["month"] = [cur_month]
                q["last_month"] = [""]
                q["next_month"] = [""]
                url = f"{prefix}/journey_merge/month_journeys?{urlencode(q, doseq=True)}"
                resp = await client.get(url, headers=headers)
                if resp.status_code >= 400:
                    break
                payload = resp.json()
                if payload.get("result_code") not in (None, "success"):
                    break
                mj = parse_month_journeys_payload(cur_month, payload)
                journeys_list.append(mj)
                if not mj.last_month or mj.last_month == cur_month:
                    break
                cur_month = mj.last_month

            # Fetch uncached month_detail reports with bounded concurrency (semaphore=4)
            months_to_fetch = [mj.month for mj in journeys_list if mj.month not in cached_reports]
            if months_to_fetch:
                sem = asyncio.Semaphore(4)
                detail_qs = {k: v for k, v in base_qs.items() if k not in ("last_month", "next_month")}

                async def _fetch_one(ym: str) -> None:
                    async with sem:
                        dq = dict(detail_qs)
                        dq["month"] = [ym]
                        d_url = f"{prefix}/month_detail?{urlencode(dq, doseq=True)}"
                        try:
                            r = await client.get(d_url, headers=headers)
                            if r.status_code >= 400:
                                return
                            rep = parse_month_report_payload(ym, r.json())
                            if rep is not None:
                                reports[ym] = rep
                        except Exception:
                            return

                await asyncio.gather(*[_fetch_one(ym) for ym in months_to_fetch])

        return journeys_list, reports

    async def fetch_monthly_mileage(self, month: str) -> Optional[MonthlyMileageDTO]:
        prefix, base_qs, token = self._build_journey_base()
        # /moat/1100461/api/1/vehicle/{vid} -> /moat/1100461/api/2/rvs/vehicle/{vid}/monthly_mileage
        v2_prefix = prefix.replace("/api/1/vehicle/", "/api/2/rvs/vehicle/")
        q = {k: v for k, v in base_qs.items() if k not in ("last_month", "next_month")}
        q["month"] = [month]
        url = f"{v2_prefix}/monthly_mileage?{urlencode(q, doseq=True)}"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, headers=self._auth_headers(token))
        except httpx.HTTPError as exc:
            raise NioNetworkError(f"获取 {month} 月度里程失败：{exc}") from exc

        if resp.status_code >= 400:
            raise classify_http_error(resp.status_code, resp.text)
        return parse_monthly_mileage_payload(month, resp.json())

    async def fetch_visited_cities(self) -> list[VisitedCityDTO]:
        prefix, base_qs, token = self._build_journey_base()
        q = {k: v for k, v in base_qs.items() if k not in ("month", "last_month", "next_month")}
        url = f"{prefix}/journey/city_filter_options?{urlencode(q, doseq=True)}"

        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, headers=self._auth_headers(token))
        except httpx.HTTPError as exc:
            raise NioNetworkError(f"获取城市足迹列表失败：{exc}") from exc

        if resp.status_code >= 400:
            raise classify_http_error(resp.status_code, resp.text)
        return parse_visited_cities_payload(resp.json())

    async def fetch_public_swap_station_detail(self, swap_id: str) -> Optional[PublicStationDTO]:
        """Unauthenticated public endpoint from chargermap.nio.com (no token needed)."""
        params = {
            "swap_id": swap_id,
            "app_id": "100119",
            "app_ver": "5.2.0",
            "brand": "nio",
            "client": "pc",
            "channel": "store",
            "hash_type": "sha256",
            "lang": "zh-cn",
        }
        headers = {
            "Origin": "https://chargermap.nio.com",
            "Referer": "https://chargermap.nio.com/",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(PUBLIC_SWAP_DETAIL_URL, params=params, headers=headers)
        except httpx.HTTPError as exc:
            raise NioNetworkError(f"获取公开换电站信息失败：{exc}") from exc

        if resp.status_code >= 400:
            raise classify_http_error(resp.status_code, resp.text)
        return parse_public_station_payload(resp.json())
