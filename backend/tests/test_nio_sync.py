import json

import pytest
from httpx import AsyncClient

from app.services.nio_sync import (
    classify_nio_error,
    extract_nio_credentials_from_har,
    parse_order_items_payload,
    parse_rvs_vehicle_payload,
)


def test_parse_rvs_vehicle_payload():
    sample = {
        "data": {
            "status": {
                "soc_status": {"soc": 78, "remaining_range": 385, "sample_time": 1730000000000},
                "exterior_status": {"mileage": 19234.5},
            }
        }
    }
    parsed = parse_rvs_vehicle_payload(sample)
    assert parsed["odometer_km"] == 19234.5
    assert parsed["soc_percent"] == 78.0
    assert parsed["remaining_range_km"] == 385.0


def test_parse_order_items_payload():
    sample = {
        "data": {
            "list": [
                {
                    "orderNo": "NIO-999",
                    "stationName": "蔚来换电站 | 上海张江站",
                    "swapPower": 51.2,
                    "electricityFee": 25.6,
                    "serviceFee": 15.0,
                    "totalAmount": 40.6,
                    "realPayAmount": 20.6,
                    "finishTime": 1730000000000,
                }
            ]
        }
    }
    items = parse_order_items_payload(sample)
    assert len(items) == 1
    assert items[0]["order_no"] == "NIO-999"
    assert items[0]["original_amount"] == 40.6
    assert items[0]["actual_amount"] == 20.6
    assert items[0]["discount_amount"] == 20.0


def test_classify_nio_error():
    code1, _ = classify_nio_error(401, '{"msg": "invalid token"}')
    assert code1 == "token_expired"
    code2, _ = classify_nio_error(400, '{"result_code": "invalid_sign"}')
    assert code2 == "sign_expired"


@pytest.mark.asyncio
async def test_har_import_endpoint(client: AsyncClient):
    har = {
        "log": {
            "entries": [
                {
                    "request": {
                        "url": "https://icar.nio.com/api/2/rvs/vehicle/v123/status?app_id=10001&sign=abc",
                        "headers": [{"name": "Authorization", "value": "Bearer secret_token_123"}],
                    }
                },
                {
                    "request": {
                        "url": "https://gateway-front-external.nio.com/pe/order/swap/list?sign=xyz",
                        "headers": [{"name": "Authorization", "value": "Bearer secret_token_123"}],
                    }
                },
            ]
        }
    }
    resp = await client.post(
        "/api/v1/sync/import-har",
        files={"file": ("capture.har", json.dumps(har).encode("utf-8"), "application/json")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["found_vehicle_api"] is True
    assert body["found_order_api"] is True

    # Ensure token is NOT leaked in GET /sync/config
    cfg_resp = await client.get("/api/v1/sync/config")
    assert cfg_resp.status_code == 200
    cfg = cfg_resp.json()
    assert cfg["has_vehicle_token"] is True
    assert "secret_token_123" not in json.dumps(cfg)
