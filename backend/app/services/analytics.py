from collections import defaultdict
from datetime import datetime
from typing import Literal, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import OdometerSnapshot, StationTariffRule, SwapOrder, SwapStation
from app.schemas import (
    CostPerKmSummary,
    MonthlyCostPoint,
    StationHistoryComparisonResponse,
    StationHistoryRankItem,
    StationTariffComparisonResponse,
    StationTariffRankItem,
)


def _time_to_minutes(hhmm: str) -> int:
    if hhmm == "24:00":
        return 1440
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _split_interval(start_min: int, end_min: int) -> list[tuple[int, int]]:
    """Split a time-of-day interval into non-wrapping segments within [0, 1440]."""
    if start_min == end_min:
        return [(0, 1440)]
    if start_min < end_min:
        return [(start_min, end_min)]
    # Overnight wrap (e.g., 23:00 -> 07:00)
    return [(start_min, 1440), (0, end_min)]


def _intervals_overlap_minutes(
    a_start: int, a_end: int, b_start: int, b_end: int
) -> int:
    total = 0
    for s1, e1 in _split_interval(a_start, a_end):
        for s2, e2 in _split_interval(b_start, b_end):
            overlap = min(e1, e2) - max(s1, s2)
            if overlap > 0:
                total += overlap
    return total


def _hour_in_window(hour: int, start_hour: int, end_hour: int) -> bool:
    """Check if hour (0..23) falls within [start_hour, end_hour). Supports overnight wrap."""
    if start_hour == end_hour or (start_hour == 0 and end_hour == 24):
        return True
    if start_hour < end_hour:
        return start_hour <= hour < end_hour
    return hour >= start_hour or hour < end_hour


async def get_cost_per_km_summary(
    db: AsyncSession,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    vehicle_id: Optional[int] = None,
    energy_type: Optional[str] = None,
) -> CostPerKmSummary:
    order_stmt = select(SwapOrder).order_by(SwapOrder.swapped_at.asc())
    snap_stmt = select(OdometerSnapshot).order_by(OdometerSnapshot.recorded_at.asc())

    if vehicle_id is not None:
        order_stmt = order_stmt.where(SwapOrder.vehicle_id == vehicle_id)
        snap_stmt = snap_stmt.where(OdometerSnapshot.vehicle_id == vehicle_id)
    if energy_type:
        order_stmt = order_stmt.where(SwapOrder.energy_type == energy_type)
    if start_date is not None:
        order_stmt = order_stmt.where(SwapOrder.swapped_at >= start_date)
        snap_stmt = snap_stmt.where(OdometerSnapshot.recorded_at >= start_date)
    if end_date is not None:
        order_stmt = order_stmt.where(SwapOrder.swapped_at <= end_date)
        snap_stmt = snap_stmt.where(OdometerSnapshot.recorded_at <= end_date)

    orders = list((await db.execute(order_stmt)).scalars().all())
    snapshots = list((await db.execute(snap_stmt)).scalars().all())

    # Combine odometer readings from both snapshots and swap orders
    all_odometers: list[tuple[datetime, float]] = [
        (s.recorded_at, s.odometer_km) for s in snapshots if s.odometer_km is not None
    ]
    for o in orders:
        if o.odometer_km is not None:
            all_odometers.append((o.swapped_at, o.odometer_km))

    if all_odometers:
        odo_values = [val for _, val in all_odometers]
        start_odo = min(odo_values)
        end_odo = max(odo_values)
        total_distance_km = round(max(0.0, end_odo - start_odo), 2)
    else:
        start_odo = None
        end_odo = None
        total_distance_km = 0.0

    total_energy_kwh = round(sum(o.energy_kwh for o in orders), 2)
    total_original = round(sum(o.original_amount for o in orders), 2)
    total_actual = round(sum(o.actual_amount for o in orders), 2)
    total_saved = round(max(0.0, total_original - total_actual), 2)

    orig_per_km = (
        round(total_original / total_distance_km, 4) if total_distance_km > 0 else None
    )
    actual_per_km = (
        round(total_actual / total_distance_km, 4) if total_distance_km > 0 else None
    )
    avg_kwh_100km = (
        round((total_energy_kwh / total_distance_km) * 100.0, 2)
        if total_distance_km > 0 and total_energy_kwh > 0
        else None
    )
    avg_orig_kwh = (
        round(total_original / total_energy_kwh, 3) if total_energy_kwh > 0 else None
    )
    avg_actual_kwh = (
        round(total_actual / total_energy_kwh, 3) if total_energy_kwh > 0 else None
    )

    # Monthly trend breakdown
    month_orders: dict[str, list[SwapOrder]] = defaultdict(list)
    month_odos: dict[str, list[float]] = defaultdict(list)

    for o in orders:
        key = o.swapped_at.strftime("%Y-%m")
        month_orders[key].append(o)
        if o.odometer_km is not None:
            month_odos[key].append(o.odometer_km)
    for dt, odo in all_odometers:
        key = dt.strftime("%Y-%m")
        month_odos[key].append(odo)

    all_months = sorted(set(month_orders.keys()) | set(month_odos.keys()))
    monthly_trend: list[MonthlyCostPoint] = []
    prev_month_max_odo: Optional[float] = None

    for month in all_months:
        m_orders = month_orders.get(month, [])
        m_odos = month_odos.get(month, [])

        m_dist = 0.0
        if m_odos:
            m_max = max(m_odos)
            m_min = min(m_odos)
            # Use previous month's ending odometer as baseline if available to avoid losing cross-month boundary km
            baseline = prev_month_max_odo if prev_month_max_odo is not None else m_min
            m_dist = round(max(0.0, m_max - baseline), 2)
            prev_month_max_odo = m_max

        m_energy = round(sum(o.energy_kwh for o in m_orders), 2)
        m_orig = round(sum(o.original_amount for o in m_orders), 2)
        m_actual = round(sum(o.actual_amount for o in m_orders), 2)
        m_saved = round(max(0.0, m_orig - m_actual), 2)

        monthly_trend.append(
            MonthlyCostPoint(
                month=month,
                distance_km=m_dist,
                order_count=len(m_orders),
                energy_kwh=m_energy,
                original_amount=m_orig,
                actual_amount=m_actual,
                saved_amount=m_saved,
                original_cost_per_km=round(m_orig / m_dist, 4) if m_dist > 0 else None,
                actual_cost_per_km=round(m_actual / m_dist, 4) if m_dist > 0 else None,
            )
        )

    return CostPerKmSummary(
        start_date=start_date,
        end_date=end_date,
        total_distance_km=total_distance_km,
        start_odometer_km=start_odo,
        end_odometer_km=end_odo,
        order_count=len(orders),
        total_energy_kwh=total_energy_kwh,
        total_original_amount=total_original,
        total_actual_amount=total_actual,
        total_saved_amount=total_saved,
        original_cost_per_km=orig_per_km,
        actual_cost_per_km=actual_per_km,
        avg_kwh_per_100km=avg_kwh_100km,
        avg_original_price_per_kwh=avg_orig_kwh,
        avg_actual_price_per_kwh=avg_actual_kwh,
        monthly_trend=monthly_trend,
    )


async def get_cheapest_stations_from_orders(
    db: AsyncSession,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    start_hour: int = 0,
    end_hour: int = 24,
    basis: Literal["actual", "original"] = "original",
) -> StationHistoryComparisonResponse:
    stmt = (
        select(SwapOrder)
        .options(selectinload(SwapOrder.station))
        .where(SwapOrder.energy_type == "swap")
        .order_by(SwapOrder.swapped_at.desc())
    )
    if start_date is not None:
        stmt = stmt.where(SwapOrder.swapped_at >= start_date)
    if end_date is not None:
        stmt = stmt.where(SwapOrder.swapped_at <= end_date)

    orders = list((await db.execute(stmt)).scalars().all())
    filtered = [
        o for o in orders if _hour_in_window(o.swapped_at.hour, start_hour, end_hour) and o.energy_kwh > 0
    ]

    grouped: dict[str, list[SwapOrder]] = defaultdict(list)
    for o in filtered:
        key = str(o.station_id) if o.station_id is not None else o.station_name_snapshot
        grouped[key].append(o)

    items: list[StationHistoryRankItem] = []
    for _, group in grouped.items():
        first = group[0]
        station: Optional[SwapStation] = first.station
        total_kwh = sum(o.energy_kwh for o in group)
        total_orig = sum(o.original_amount for o in group)
        total_act = sum(o.actual_amount for o in group)
        unit_origs = [o.original_amount / o.energy_kwh for o in group]
        unit_acts = [o.actual_amount / o.energy_kwh for o in group]
        count = len(group)

        items.append(
            StationHistoryRankItem(
                station_id=station.id if station else None,
                station_name=station.name if station else first.station_name_snapshot,
                city=station.city if station else "",
                generation=station.generation if station else "",
                order_count=count,
                total_energy_kwh=round(total_kwh, 2),
                total_original_amount=round(total_orig, 2),
                total_actual_amount=round(total_act, 2),
                avg_original_price_per_kwh=round(total_orig / total_kwh, 3),
                avg_actual_price_per_kwh=round(total_act / total_kwh, 3),
                min_original_price_per_kwh=round(min(unit_origs), 3),
                min_actual_price_per_kwh=round(min(unit_acts), 3),
                avg_order_original_amount=round(total_orig / count, 2),
                avg_order_actual_amount=round(total_act / count, 2),
            )
        )

    if basis == "actual":
        items.sort(key=lambda x: (x.avg_actual_price_per_kwh, x.avg_original_price_per_kwh))
    else:
        items.sort(key=lambda x: (x.avg_original_price_per_kwh, x.avg_actual_price_per_kwh))

    return StationHistoryComparisonResponse(
        start_date=start_date,
        end_date=end_date,
        start_hour=start_hour,
        end_hour=end_hour,
        basis=basis,
        cheapest=items[0] if items else None,
        stations=items,
    )


async def get_cheapest_stations_from_tariffs(
    db: AsyncSession,
    target_start: str = "00:00",
    target_end: str = "24:00",
    estimated_kwh: float = 50.0,
    favorite_only: bool = False,
    city: Optional[str] = None,
) -> StationTariffComparisonResponse:
    stmt = select(SwapStation).options(selectinload(SwapStation.tariff_rules))
    if favorite_only:
        stmt = stmt.where(SwapStation.is_favorite.is_(True))
    if city:
        stmt = stmt.where(SwapStation.city == city)

    stations = list((await db.execute(stmt)).scalars().all())
    t_start = _time_to_minutes(target_start)
    t_end = _time_to_minutes(target_end)

    candidates: list[tuple[SwapStation, StationTariffRule]] = []
    for st in stations:
        matching_rules: list[StationTariffRule] = []
        for rule in st.tariff_rules:
            r_start = _time_to_minutes(rule.start_time)
            r_end = _time_to_minutes(rule.end_time)
            if _intervals_overlap_minutes(t_start, t_end, r_start, r_end) > 0:
                matching_rules.append(rule)
        if matching_rules:
            # Pick the cheapest tariff rule active within the requested time window
            best_rule = min(matching_rules, key=lambda r: r.total_price)
            candidates.append((st, best_rule))

    candidates.sort(key=lambda pair: (pair[1].total_price, pair[0].name))
    max_price = max((r.total_price for _, r in candidates), default=0.0)

    items: list[StationTariffRankItem] = []
    for st, rule in candidates:
        est_cost = round(rule.total_price * estimated_kwh, 2)
        savings = round(max(0.0, (max_price - rule.total_price) * estimated_kwh), 2)
        items.append(
            StationTariffRankItem(
                station_id=st.id,
                station_name=st.name,
                city=st.city,
                district=st.district,
                generation=st.generation,
                is_favorite=st.is_favorite,
                matched_period_name=rule.period_name,
                matched_time_range=f"{rule.start_time}-{rule.end_time}",
                electricity_price=round(rule.electricity_price, 3),
                service_price=round(rule.service_price, 3),
                total_price=round(rule.total_price, 3),
                estimated_swap_cost=est_cost,
                savings_vs_most_expensive=savings,
            )
        )

    return StationTariffComparisonResponse(
        target_start=target_start,
        target_end=target_end,
        estimated_kwh=estimated_kwh,
        cheapest=items[0] if items else None,
        stations=items,
    )
