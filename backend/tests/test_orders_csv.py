import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_order_crud_and_csv_idempotent_import(client: AsyncClient):
    # Create manual order
    create_resp = await client.post(
        "/api/v1/orders",
        json={
            "order_no": "MAN-001",
            "station_name": "蔚来换电站 | 测试站",
            "swapped_at": "2026-11-10T22:30:00",
            "energy_kwh": 50.0,
            "odometer_km": 12000.0,
            "electricity_fee": 20.0,
            "service_fee": 10.0,
            "discount_amount": 5.0,
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["original_amount"] == 30.0
    assert created["actual_amount"] == 25.0
    assert created["unit_original_price"] == 0.6

    # CSV import
    csv_body = (
        "order_no,swapped_at,station_name,energy_kwh,odometer_km,electricity_fee,service_fee,discount_amount\n"
        "CSV-001,2026-11-12 07:30:00,蔚来换电站 | 张江站,40,12300,20,12,0\n"
    )
    imp1 = await client.post(
        "/api/v1/orders/import-csv",
        files={"file": ("orders.csv", csv_body.encode("utf-8"), "text/csv")},
    )
    assert imp1.status_code == 200
    assert imp1.json()["imported"] == 1
    assert imp1.json()["updated"] == 0

    # Re-import same order_no -> should update, not duplicate
    imp2 = await client.post(
        "/api/v1/orders/import-csv",
        files={"file": ("orders.csv", csv_body.encode("utf-8"), "text/csv")},
    )
    assert imp2.status_code == 200
    assert imp2.json()["imported"] == 0
    assert imp2.json()["updated"] == 1

    list_resp = await client.get("/api/v1/orders")
    assert len(list_resp.json()) == 2
