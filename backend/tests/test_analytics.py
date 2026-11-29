from datetime import datetime

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OdometerSnapshot, StationTariffRule, SwapOrder, SwapStation, Vehicle
from app.services.analytics import (
    get_cheapest_stations_from_orders,
    get_cheapest_stations_from_tariffs,
    get_cost_per_km_summary,
)


@pytest.mark.asyncio
async def test_cost_per_km_dual_basis(db_session: AsyncSession):
    v = Vehicle(name="ES6", model="ES6", battery_capacity_kwh=75.0, current_odometer_km=11000.0)
    db_session.add(v)
    await db_session.flush()

    st = SwapStation(name="张江站", city="上海")
    db_session.add(st)
    await db_session.flush()

    # Distance: 10000 -> 11000 = 1000 km
    db_session.add(
        OdometerSnapshot(vehicle_id=v.id, recorded_at=datetime(2026, 10, 1, 8, 0), odometer_km=10000.0)
    )
    db_session.add(
        OdometerSnapshot(vehicle_id=v.id, recorded_at=datetime(2026, 10, 28, 20, 0), odometer_km=11000.0)
    )

    # Order 1: original 80, actual 80
    # Order 2: original 120, free coupon -> actual 0
    db_session.add_all(
        [
            SwapOrder(
                order_no="ORD-1",
                vehicle_id=v.id,
                station_id=st.id,
                station_name_snapshot=st.name,
                swapped_at=datetime(2026, 10, 10, 9, 0),
                energy_kwh=50.0,
                odometer_km=10400.0,
                electricity_fee=50.0,
                service_fee=30.0,
                original_amount=80.0,
                discount_amount=0.0,
                actual_amount=80.0,
            ),
            SwapOrder(
                order_no="ORD-2",
                vehicle_id=v.id,
                station_id=st.id,
                station_name_snapshot=st.name,
                swapped_at=datetime(2026, 10, 20, 19, 0),
                energy_kwh=60.0,
                odometer_km=10800.0,
                electricity_fee=80.0,
                service_fee=40.0,
                original_amount=120.0,
                discount_amount=120.0,
                actual_amount=0.0,
            ),
        ]
    )
    await db_session.commit()

    summary = await get_cost_per_km_summary(db_session)
    assert summary.total_distance_km == 1000.0
    assert summary.total_original_amount == 200.0
    assert summary.total_actual_amount == 80.0
    assert summary.total_saved_amount == 120.0
    assert summary.original_cost_per_km == 0.2
    assert summary.actual_cost_per_km == 0.08
    assert summary.avg_kwh_per_100km == 11.0


@pytest.mark.asyncio
async def test_cheapest_stations_history_time_window(db_session: AsyncSession):
    v = Vehicle(name="ES6", model="ES6")
    db_session.add(v)
    await db_session.flush()

    st_a = SwapStation(name="A站-谷电便宜", city="上海")
    st_b = SwapStation(name="B站-白天便宜", city="上海")
    db_session.add_all([st_a, st_b])
    await db_session.flush()

    db_session.add_all(
        [
            # Night swap at A: 0.60/kWh
            SwapOrder(
                order_no="H-1",
                vehicle_id=v.id,
                station_id=st_a.id,
                station_name_snapshot=st_a.name,
                swapped_at=datetime(2026, 11, 1, 23, 30),
                energy_kwh=50.0,
                original_amount=30.0,
                actual_amount=30.0,
            ),
            # Night swap at B: 0.90/kWh
            SwapOrder(
                order_no="H-2",
                vehicle_id=v.id,
                station_id=st_b.id,
                station_name_snapshot=st_b.name,
                swapped_at=datetime(2026, 11, 2, 1, 15),
                energy_kwh=50.0,
                original_amount=45.0,
                actual_amount=45.0,
            ),
            # Daytime swap at A: 1.80/kWh
            SwapOrder(
                order_no="H-3",
                vehicle_id=v.id,
                station_id=st_a.id,
                station_name_snapshot=st_a.name,
                swapped_at=datetime(2026, 11, 3, 14, 0),
                energy_kwh=50.0,
                original_amount=90.0,
                actual_amount=90.0,
            ),
            # Daytime swap at B: 1.20/kWh
            SwapOrder(
                order_no="H-4",
                vehicle_id=v.id,
                station_id=st_b.id,
                station_name_snapshot=st_b.name,
                swapped_at=datetime(2026, 11, 4, 14, 30),
                energy_kwh=50.0,
                original_amount=60.0,
                actual_amount=60.0,
            ),
        ]
    )
    await db_session.commit()

    # Overnight window 22:00 -> 06:00: A should be cheapest
    night_res = await get_cheapest_stations_from_orders(db_session, start_hour=22, end_hour=6, basis="original")
    assert night_res.cheapest is not None
    assert night_res.cheapest.station_name == "A站-谷电便宜"
    assert night_res.cheapest.avg_original_price_per_kwh == 0.6

    # Daytime window 10:00 -> 18:00: B should be cheapest
    day_res = await get_cheapest_stations_from_orders(db_session, start_hour=10, end_hour=18, basis="original")
    assert day_res.cheapest is not None
    assert day_res.cheapest.station_name == "B站-白天便宜"
    assert day_res.cheapest.avg_original_price_per_kwh == 1.2


@pytest.mark.asyncio
async def test_cheapest_stations_tariff_overnight(db_session: AsyncSession):
    st1 = SwapStation(name="金桥站", city="上海", is_favorite=True)
    st2 = SwapStation(name="陆家嘴站", city="上海", is_favorite=False)
    db_session.add_all([st1, st2])
    await db_session.flush()

    db_session.add_all(
        [
            StationTariffRule(
                station_id=st1.id,
                period_name="谷电",
                start_time="22:00",
                end_time="06:00",
                electricity_price=0.38,
                service_price=0.20,
                total_price=0.58,
            ),
            StationTariffRule(
                station_id=st2.id,
                period_name="谷电",
                start_time="22:00",
                end_time="06:00",
                electricity_price=0.52,
                service_price=0.35,
                total_price=0.87,
            ),
        ]
    )
    await db_session.commit()

    # Query 01:00 - 03:00 (must match overnight 22:00-06:00 rule)
    res = await get_cheapest_stations_from_tariffs(
        db_session, target_start="01:00", target_end="03:00", estimated_kwh=50.0
    )
    assert res.cheapest is not None
    assert res.cheapest.station_name == "金桥站"
    assert res.cheapest.estimated_swap_cost == 29.0
    assert res.cheapest.savings_vs_most_expensive == 14.5


@pytest.mark.asyncio
async def test_api_seed_and_analytics(client: AsyncClient):
    seed_resp = await client.post("/api/v1/sync/demo/seed")
    assert seed_resp.status_code == 200
    assert seed_resp.json()["orders"] > 0

    cost_resp = await client.get("/api/v1/analytics/cost-per-km")
    assert cost_resp.status_code == 200
    data = cost_resp.json()
    assert data["total_distance_km"] > 0
    assert data["original_cost_per_km"] > data["actual_cost_per_km"]
