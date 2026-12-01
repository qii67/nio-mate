from datetime import datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    JourneyTrip,
    MonthlyVehicleReport,
    OdometerSnapshot,
    StationTariffRule,
    SwapOrder,
    SwapStation,
    SyncLog,
    Vehicle,
    VehicleProfile,
)


async def seed_demo_data(db: AsyncSession, force: bool = False) -> dict[str, int]:
    """Populate realistic 90-day NIO ES6 swap orders, odometer snapshots, and station tariffs."""
    existing_orders = (await db.execute(select(func.count(SwapOrder.id)))).scalar_one()
    if existing_orders > 0 and not force:
        return {"seeded": 0}

    if force:
        await clear_business_data(db)

    now = datetime.now().replace(minute=0, second=0, microsecond=0)

    vehicle = Vehicle(
        nio_vehicle_id="demo-es6-2025",
        name="我的蔚来 ES6",
        model="ES6 (75kWh)",
        battery_capacity_kwh=75.0,
        current_odometer_km=18640.0,
    )
    db.add(vehicle)
    await db.flush()

    stations_spec = [
        {
            "external_station_id": "PSS-SH-001",
            "name": "蔚来换电站 | 上海张江科学城站",
            "city": "上海",
            "district": "浦东新区",
            "address": "浦东新区张江高科纳贤路 800 号",
            "generation": "四代站",
            "is_favorite": True,
            "tariffs": [
                ("谷电", "22:00", "06:00", 0.42, 0.25),
                ("平电", "06:00", "10:00", 0.85, 0.35),
                ("峰电", "10:00", "15:00", 1.25, 0.45),
                ("平电", "15:00", "18:00", 0.85, 0.35),
                ("峰电", "18:00", "22:00", 1.28, 0.45),
            ],
        },
        {
            "external_station_id": "PSS-SH-002",
            "name": "蔚来换电站 | 上海金桥太茂站",
            "city": "上海",
            "district": "浦东新区",
            "address": "浦东新区金高路 1882 号",
            "generation": "三代站",
            "is_favorite": True,
            "tariffs": [
                ("谷电", "22:00", "06:00", 0.38, 0.20),
                ("平电", "06:00", "10:00", 0.78, 0.30),
                ("峰电", "10:00", "15:00", 1.15, 0.40),
                ("平电", "15:00", "18:00", 0.78, 0.30),
                ("峰电", "18:00", "22:00", 1.18, 0.40),
            ],
        },
        {
            "external_station_id": "PSS-SH-003",
            "name": "蔚来换电站 | 上海陆家嘴中心站",
            "city": "上海",
            "district": "浦东新区",
            "address": "浦东新区浦东南路 899 号地下 B2",
            "generation": "三代站",
            "is_favorite": False,
            "tariffs": [
                ("谷电", "22:00", "06:00", 0.52, 0.35),
                ("平电", "06:00", "10:00", 0.96, 0.48),
                ("峰电", "10:00", "15:00", 1.42, 0.55),
                ("平电", "15:00", "18:00", 0.96, 0.48),
                ("峰电", "18:00", "22:00", 1.48, 0.55),
            ],
        },
        {
            "external_station_id": "PSS-SH-004",
            "name": "蔚来换电站 | 上海徐汇滨江绿地站",
            "city": "上海",
            "district": "徐汇区",
            "address": "徐汇区东安路 562 号",
            "generation": "四代站",
            "is_favorite": True,
            "tariffs": [
                ("谷电", "22:00", "06:00", 0.45, 0.22),
                ("平电", "06:00", "10:00", 0.82, 0.32),
                ("峰电", "10:00", "15:00", 1.20, 0.42),
                ("平电", "15:00", "18:00", 0.82, 0.32),
                ("峰电", "18:00", "22:00", 1.22, 0.42),
            ],
        },
        {
            "external_station_id": "PSS-SH-005",
            "name": "蔚来换电站 | G2 京沪高速安亭服务区",
            "city": "上海",
            "district": "嘉定区",
            "address": "G2 京沪高速安亭服务区（出沪方向）",
            "generation": "三代站",
            "is_favorite": False,
            "tariffs": [
                ("全天统一", "00:00", "24:00", 1.05, 0.50),
            ],
        },
    ]

    station_objs: list[SwapStation] = []
    for spec in stations_spec:
        st = SwapStation(
            external_station_id=spec["external_station_id"],
            name=spec["name"],
            city=spec["city"],
            district=spec["district"],
            address=spec["address"],
            generation=spec["generation"],
            is_favorite=spec["is_favorite"],
        )
        db.add(st)
        await db.flush()
        for p_name, s_t, e_t, e_p, sv_p in spec["tariffs"]:
            db.add(
                StationTariffRule(
                    station_id=st.id,
                    period_name=p_name,
                    start_time=s_t,
                    end_time=e_t,
                    electricity_price=e_p,
                    service_price=sv_p,
                    total_price=round(e_p + sv_p, 3),
                    source="demo",
                )
            )
        station_objs.append(st)

    # 20 realistic swap orders over the last 85 days
    # Tuple: (days_ago, hour, station_idx, energy_kwh, odometer_km, unit_elec, unit_serv, discount_mode, note)
    orders_plan = [
        (84, 7, 1, 51.2, 14120, 0.78, 0.30, "none", "早高峰前平电换电"),
        (80, 23, 1, 48.0, 14380, 0.38, 0.20, "none", "夜间谷电超划算"),
        (75, 13, 2, 54.5, 14670, 1.42, 0.55, "free_coupon", "使用月度免费换电券"),
        (70, 8, 0, 49.0, 14925, 0.85, 0.35, "none", "上班顺路换电"),
        (65, 22, 3, 52.8, 15210, 0.45, 0.22, "none", "晚间谷电"),
        (60, 19, 0, 50.4, 15480, 1.28, 0.45, "voucher_20", "使用 20 元换电抵扣券"),
        (55, 14, 4, 56.0, 15810, 1.05, 0.50, "none", "周末跑高速补能"),
        (50, 5, 1, 47.6, 16060, 0.38, 0.20, "none", "凌晨谷电最低价"),
        (45, 20, 2, 53.2, 16340, 1.48, 0.55, "free_coupon", "使用免费换电券"),
        (40, 9, 3, 46.5, 16585, 0.82, 0.32, "none", "平电时段"),
        (35, 23, 0, 51.8, 16860, 0.42, 0.25, "none", "张江四代站谷电"),
        (30, 11, 1, 49.5, 17120, 1.15, 0.40, "voucher_15", "积分抵扣 15 元"),
        (26, 16, 3, 48.2, 17375, 0.82, 0.32, "none", "下午平电"),
        (22, 23, 1, 52.4, 17655, 0.38, 0.20, "none", "金桥谷电真香"),
        (17, 19, 2, 50.0, 17915, 1.48, 0.55, "free_coupon", "免费换电券抵扣"),
        (12, 7, 0, 47.8, 18160, 0.85, 0.35, "none", "早间平电"),
        (7, 22, 3, 51.0, 18415, 0.45, 0.22, "none", "滨江晚间谷电"),
        (2, 15, 4, 44.5, 18640, 1.05, 0.50, "voucher_20", "高速返程用券"),
    ]

    for idx, (days_ago, hr, st_idx, kwh, odo, u_e, u_s, d_mode, note) in enumerate(orders_plan, start=1):
        swapped_at = (now - timedelta(days=days_ago)).replace(hour=hr, minute=15)
        st = station_objs[st_idx]
        elec_fee = round(kwh * u_e, 2)
        serv_fee = round(kwh * u_s, 2)
        orig = round(elec_fee + serv_fee, 2)

        if d_mode == "free_coupon":
            disc = orig
        elif d_mode == "voucher_20":
            disc = min(20.0, orig)
        elif d_mode == "voucher_15":
            disc = min(15.0, orig)
        else:
            disc = 0.0
        actual = round(max(0.0, orig - disc), 2)

        db.add(
            SwapOrder(
                order_no=f"DEMO-{swapped_at.strftime('%Y%m%d')}-{idx:03d}",
                vehicle_id=vehicle.id,
                station_id=st.id,
                station_name_snapshot=st.name,
                swapped_at=swapped_at,
                energy_type="swap",
                energy_kwh=kwh,
                soc_before=20.0,
                soc_after=92.0,
                odometer_km=float(odo),
                electricity_fee=elec_fee,
                service_fee=serv_fee,
                original_amount=orig,
                discount_amount=disc,
                actual_amount=actual,
                source="demo",
                notes=note,
            )
        )
        db.add(
            OdometerSnapshot(
                vehicle_id=vehicle.id,
                recorded_at=swapped_at,
                odometer_km=float(odo),
                soc_percent=92.0,
                remaining_range_km=420.0,
                source="demo",
            )
        )

    db.add(
        SyncLog(
            sync_type="seed",
            status="success",
            message=f"已加载演示数据：{len(station_objs)} 座换电站、{len(orders_plan)} 笔近 90 天换电记录。",
            records_affected=len(orders_plan),
        )
    )
    await db.commit()
    return {"stations": len(station_objs), "orders": len(orders_plan)}


async def clear_business_data(db: AsyncSession) -> None:
    await db.execute(delete(JourneyTrip))
    await db.execute(delete(MonthlyVehicleReport))
    await db.execute(delete(VehicleProfile))
    await db.execute(delete(SwapOrder))
    await db.execute(delete(OdometerSnapshot))
    await db.execute(delete(StationTariffRule))
    await db.execute(delete(SwapStation))
    await db.execute(delete(Vehicle))
    await db.commit()
