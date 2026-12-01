import json
from collections import defaultdict
from datetime import datetime
from typing import Literal, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import (
    JourneyTrip,
    MonthlyVehicleReport,
    OdometerSnapshot,
    StationTariffRule,
    SwapOrder,
    SwapStation,
    Vehicle,
    VehicleProfile,
)
from app.schemas import (
    CostPerKmSummary,
    HourlySwapBucket,
    JourneyTripOut,
    MonthlyCostPoint,
    MonthlyNopPoint,
    NopDrivingResponse,
    StationHistoryComparisonResponse,
    StationHistoryRankItem,
    StationTariffComparisonResponse,
    StationTariffRankItem,
    SwapHabitsResponse,
    TopSwapStationItem,
    TripsSummaryResponse,
    VehicleLiveStatusOut,
    VisitedCityItem,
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


def _interpolate_odometer(
    points: list[tuple[datetime, float]], target: datetime
) -> Optional[float]:
    """Return exact or linearly interpolated odometer at target timestamp."""
    if not points:
        return None
    before: Optional[tuple[datetime, float]] = None
    after: Optional[tuple[datetime, float]] = None
    for dt, val in points:
        if dt == target:
            return val
        if dt < target:
            before = (dt, val)
        elif dt > target:
            after = (dt, val)
            break
    if before and after:
        span = (after[0] - before[0]).total_seconds()
        if span <= 0:
            return before[1]
        ratio = (target - before[0]).total_seconds() / span
        return round(before[1] + (after[1] - before[1]) * ratio, 2)
    return None


async def get_cost_per_km_summary(
    db: AsyncSession,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    vehicle_id: Optional[int] = None,
    energy_type: Optional[str] = None,
) -> CostPerKmSummary:
    order_stmt = select(SwapOrder).order_by(SwapOrder.swapped_at.asc())
    all_snap_stmt = select(OdometerSnapshot).order_by(OdometerSnapshot.recorded_at.asc())

    if vehicle_id is not None:
        order_stmt = order_stmt.where(SwapOrder.vehicle_id == vehicle_id)
        all_snap_stmt = all_snap_stmt.where(OdometerSnapshot.vehicle_id == vehicle_id)
    if energy_type:
        order_stmt = order_stmt.where(SwapOrder.energy_type == energy_type)
    if start_date is not None:
        order_stmt = order_stmt.where(SwapOrder.swapped_at >= start_date)
    if end_date is not None:
        order_stmt = order_stmt.where(SwapOrder.swapped_at <= end_date)

    orders = list((await db.execute(order_stmt)).scalars().all())
    all_snapshots = list((await db.execute(all_snap_stmt)).scalars().all())
    all_snap_points = sorted(
        [(s.recorded_at, s.odometer_km) for s in all_snapshots if s.odometer_km is not None],
        key=lambda x: x[0],
    )

    # Filter snapshots within [start_date, end_date]
    snapshots = [
        s
        for s in all_snapshots
        if (start_date is None or s.recorded_at >= start_date)
        and (end_date is None or s.recorded_at <= end_date)
    ]

    # Combine odometer readings from both snapshots and swap orders
    all_odometers: list[tuple[datetime, float]] = [
        (s.recorded_at, s.odometer_km) for s in snapshots if s.odometer_km is not None
    ]
    for o in orders:
        if o.odometer_km is not None:
            all_odometers.append((o.swapped_at, o.odometer_km))

    # Add interpolated boundary readings when custom start/end falls between snapshots
    if start_date is not None:
        interp_start = _interpolate_odometer(all_snap_points, start_date)
        if interp_start is not None:
            all_odometers.append((start_date, interp_start))
    if end_date is not None:
        interp_end = _interpolate_odometer(all_snap_points, end_date)
        if interp_end is not None:
            all_odometers.append((end_date, interp_end))

    all_odometers.sort(key=lambda x: x[0])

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

    # Extract official monthly energy stats stored in nio_journey snapshots
    month_energy_meta: dict[str, dict] = {}
    for s in snapshots:
        if s.source == "nio_journey" and s.raw_payload:
            try:
                meta = json.loads(s.raw_payload)
                ym = meta.get("month")
                if ym and meta.get("point") == "end" and (
                    meta.get("avg_kilo_energy") is not None or meta.get("total_energy") is not None
                ):
                    month_energy_meta[ym] = meta
            except Exception:
                pass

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
    weighted_energy_num = 0.0
    weighted_energy_den = 0.0
    official_total_energy = 0.0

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

        meta = month_energy_meta.get(month, {})
        m_avg_kwh_100 = meta.get("avg_kilo_energy")
        m_total_energy_official = meta.get("total_energy")
        m_outside_temp = meta.get("avg_outside_temp")

        m_energy_orders = round(sum(o.energy_kwh for o in m_orders), 2)
        m_energy = round(m_total_energy_official, 2) if m_total_energy_official is not None else m_energy_orders
        if m_total_energy_official is not None:
            official_total_energy += float(m_total_energy_official)
        if m_avg_kwh_100 is not None and m_dist > 0:
            weighted_energy_num += float(m_avg_kwh_100) * m_dist
            weighted_energy_den += m_dist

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
                avg_kwh_per_100km=round(float(m_avg_kwh_100), 2) if m_avg_kwh_100 is not None else None,
                avg_outside_temp=round(float(m_outside_temp), 1) if m_outside_temp is not None else None,
            )
        )

    if weighted_energy_den > 0:
        avg_kwh_100km = round(weighted_energy_num / weighted_energy_den, 2)
    if official_total_energy > 0:
        total_energy_kwh = round(official_total_energy, 1)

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


async def get_vehicle_live_status(db: AsyncSession) -> VehicleLiveStatusOut:
    vehicle = (await db.execute(select(Vehicle).limit(1))).scalar_one_or_none()
    profile = (
        (await db.execute(select(VehicleProfile).where(VehicleProfile.vehicle_id == vehicle.id))).scalar_one_or_none()
        if vehicle
        else None
    )
    api_snaps = list(
        (
            await db.execute(
                select(OdometerSnapshot)
                .where(OdometerSnapshot.source == "nio_api")
                .order_by(OdometerSnapshot.recorded_at.desc())
                .limit(20)
            )
        ).scalars().all()
    )
    latest = api_snaps[0] if api_snaps else None

    # Estimate vampire drain from consecutive stationary snapshots (>= 2 hours apart, delta_km == 0)
    drain_rates: list[float] = []
    for i in range(len(api_snaps) - 1):
        newer = api_snaps[i]
        older = api_snaps[i + 1]
        if (
            newer.soc_percent is not None
            and older.soc_percent is not None
            and abs(newer.odometer_km - older.odometer_km) < 0.5
        ):
            hours = (newer.recorded_at - older.recorded_at).total_seconds() / 3600.0
            soc_drop = older.soc_percent - newer.soc_percent
            if hours >= 2.0 and soc_drop >= 0:
                drain_rates.append(soc_drop / (hours / 24.0))

    vampire_drain = round(sum(drain_rates) / len(drain_rates), 2) if drain_rates else None

    cached_journey_months = int(
        (await db.execute(select(func.count(func.distinct(JourneyTrip.month))))).scalar() or 0
    )
    cached_report_months = int(
        (await db.execute(select(func.count(MonthlyVehicleReport.id)))).scalar() or 0
    )
    total_trips = int((await db.execute(select(func.count(JourneyTrip.id)))).scalar() or 0)
    total_orders = int((await db.execute(select(func.count(SwapOrder.id)))).scalar() or 0)

    # Parse rich telemetry from latest raw_payload (zero extra API calls)
    extra: dict = {}
    if latest and latest.raw_payload:
        try:
            d = json.loads(latest.raw_payload).get("data", {})
            soc_s = d.get("soc_status") or {}
            hvac = d.get("hvac_status") or {}
            tyre = d.get("tyre_status") or {}
            door = d.get("door_status") or {}
            win = d.get("window_status") or {}
            conn_s = d.get("connection_status") or {}
            offcar = d.get("offcar_mode_status") or {}
            fota = d.get("fota_status") or {}

            if soc_s.get("remaining_actual_range") is not None:
                extra["remaining_actual_range_km"] = float(soc_s["remaining_actual_range"])
            if hvac.get("temperature") is not None:
                extra["inside_temp"] = float(hvac["temperature"])
            if hvac.get("outside_temperature") is not None:
                extra["outside_temp"] = float(hvac["outside_temperature"])
            if hvac.get("air_conditioner_on") is not None:
                extra["ac_on"] = bool(hvac["air_conditioner_on"])
            if door.get("vehicle_lock_status") is not None:
                extra["locked"] = int(door["vehicle_lock_status"]) == 1
            door_keys = [
                "door_ajar_front_left_status",
                "door_ajar_front_right_status",
                "door_ajar_rear_left_status",
                "door_ajar_rear_right_status",
                "tailgate_ajar_status",
            ]
            if any(k in door for k in door_keys):
                extra["all_doors_closed"] = all(int(door.get(k, 1)) == 1 for k in door_keys)
            win_keys = [
                "win_front_left_posn",
                "win_front_right_posn",
                "win_rear_left_posn",
                "win_rear_right_posn",
                "sun_roof_posn",
            ]
            if any(k in win for k in win_keys):
                extra["all_windows_closed"] = all(int(win.get(k, 0)) == 0 for k in win_keys)
            if conn_s.get("connected") is not None:
                extra["connected"] = bool(conn_s["connected"])
            if offcar.get("defender_mode") is not None:
                extra["defender_mode"] = int(offcar["defender_mode"]) == 1
            cur_ver = str(fota.get("current_version") or "")
            if cur_ver:
                extra["fota_version"] = cur_ver.split("*")[-1] if "*" in cur_ver else cur_ver
            for tk, ek in [
                ("front_left_wheel_press_bar", "tyre_fl"),
                ("front_right_wheel_press_bar", "tyre_fr"),
                ("rear_left_wheel_press_bar", "tyre_rl"),
                ("rear_right_wheel_press_bar", "tyre_rr"),
            ]:
                if tyre.get(tk) is not None:
                    extra[ek] = round(float(tyre[tk]), 1)
        except Exception:
            pass

    ownership_days: Optional[int] = None
    if profile and profile.activated_at:
        ownership_days = max(1, (datetime.now() - profile.activated_at).days)

    return VehicleLiveStatusOut(
        vehicle_name=(profile.display_name if profile and profile.display_name else (vehicle.name if vehicle else None)),
        vehicle_model=(profile.model_desc if profile and profile.model_desc else (vehicle.model if vehicle else None)),
        vehicle_platform=(profile.platform if profile and profile.platform else None),
        vehicle_image_url=(profile.image_url if profile and profile.image_url else None),
        ownership_days=ownership_days,
        odometer_km=latest.odometer_km if latest else (vehicle.current_odometer_km if vehicle else 0.0),
        soc_percent=latest.soc_percent if latest else None,
        remaining_range_km=latest.remaining_range_km if latest else None,
        last_synced_at=latest.recorded_at if latest else None,
        vampire_drain_pct_per_day=vampire_drain,
        cached_journey_months=cached_journey_months,
        cached_report_months=cached_report_months,
        total_trips=total_trips,
        total_orders=total_orders,
        **extra,
    )


async def get_swap_habits(db: AsyncSession) -> SwapHabitsResponse:
    orders = list(
        (await db.execute(select(SwapOrder).order_by(SwapOrder.swapped_at.asc()))).scalars().all()
    )
    if not orders:
        return SwapHabitsResponse(
            total_orders=0,
            avg_km_per_swap=None,
            top_stations=[],
            hourly_distribution=[
                HourlySwapBucket(hour=h, label=f"{h:02d}:00", count=0, total_amount=0.0)
                for h in range(24)
            ],
        )

    # Calculate avg km per swap across the exact date span of orders
    first_dt = orders[0].swapped_at
    last_dt = orders[-1].swapped_at
    summary = await get_cost_per_km_summary(db, start_date=first_dt, end_date=last_dt)
    avg_km_per_swap = (
        round(summary.total_distance_km / len(orders), 1)
        if summary.total_distance_km > 0 and len(orders) > 0
        else None
    )

    station_stats: dict[str, dict] = defaultdict(lambda: {"count": 0, "amount": 0.0})
    hour_stats: dict[int, dict] = {h: {"count": 0, "amount": 0.0} for h in range(24)}

    for o in orders:
        st_name = o.station_name_snapshot or "未知换电站"
        station_stats[st_name]["count"] += 1
        station_stats[st_name]["amount"] += o.original_amount
        hr = o.swapped_at.hour
        hour_stats[hr]["count"] += 1
        hour_stats[hr]["amount"] += o.original_amount

    top_stations = sorted(
        [
            TopSwapStationItem(
                station_name=name,
                order_count=st["count"],
                total_amount=round(st["amount"], 2),
                avg_amount=round(st["amount"] / st["count"], 2),
            )
            for name, st in station_stats.items()
        ],
        key=lambda x: (-x.order_count, -x.total_amount),
    )[:8]

    hourly_distribution = [
        HourlySwapBucket(
            hour=h,
            label=f"{h:02d}时",
            count=hour_stats[h]["count"],
            total_amount=round(hour_stats[h]["amount"], 2),
        )
        for h in range(24)
    ]

    return SwapHabitsResponse(
        total_orders=len(orders),
        avg_km_per_swap=avg_km_per_swap,
        top_stations=top_stations,
        hourly_distribution=hourly_distribution,
    )


async def get_nop_and_driving(
    db: AsyncSession,
    start_month: Optional[str] = None,
    end_month: Optional[str] = None,
) -> NopDrivingResponse:
    stmt = select(MonthlyVehicleReport).order_by(MonthlyVehicleReport.month.asc())
    if start_month:
        stmt = stmt.where(MonthlyVehicleReport.month >= start_month)
    if end_month:
        stmt = stmt.where(MonthlyVehicleReport.month <= end_month)
    reports = list((await db.execute(stmt)).scalars().all())

    monthly: list[MonthlyNopPoint] = []
    tot_km = 0.0
    tot_nop = 0.0
    tot_freeway = 0.0
    tot_urban = 0.0
    tot_zero = 0
    tot_rapid = 0

    for r in reports:
        tot_km += r.total_mileage
        tot_nop += r.nop_mileage
        tot_freeway += r.nop_freeway_mileage
        tot_urban += r.nop_urban_mileage
        tot_zero += r.zero_touch_trip_count
        tot_rapid += r.rapid_acceleration + r.rapid_deceleration + r.rapid_swerve
        ratio = round((r.nop_mileage / r.total_mileage) * 100.0, 1) if r.total_mileage > 0 else 0.0
        monthly.append(
            MonthlyNopPoint(
                month=r.month,
                total_mileage=round(r.total_mileage, 1),
                nop_mileage=round(r.nop_mileage, 1),
                nop_freeway_mileage=round(r.nop_freeway_mileage, 1),
                nop_urban_mileage=round(r.nop_urban_mileage, 1),
                nop_ratio_pct=ratio,
                zero_touch_trip_count=r.zero_touch_trip_count,
                rapid_acceleration=r.rapid_acceleration,
                rapid_deceleration=r.rapid_deceleration,
                rapid_swerve=r.rapid_swerve,
                avg_kilo_energy=r.avg_kilo_energy,
                avg_outside_temp=r.avg_outside_temp,
            )
        )

    return NopDrivingResponse(
        total_mileage=round(tot_km, 1),
        total_nop_mileage=round(tot_nop, 1),
        nop_ratio_pct=round((tot_nop / tot_km) * 100.0, 1) if tot_km > 0 else 0.0,
        nop_freeway_mileage=round(tot_freeway, 1),
        nop_urban_mileage=round(tot_urban, 1),
        zero_touch_trips=tot_zero,
        rapid_events_total=tot_rapid,
        monthly=monthly,
    )


async def get_trips_summary(
    db: AsyncSession,
    month: Optional[str] = None,
    city: Optional[str] = None,
    min_distance_km: float = 0.0,
    limit: int = 100,
) -> TripsSummaryResponse:
    all_trips = list(
        (await db.execute(select(JourneyTrip).order_by(JourneyTrip.start_time.desc()))).scalars().all()
    )
    available_months = sorted({t.month for t in all_trips}, reverse=True)

    # Aggregate visited cities across all trips
    city_map: dict[str, dict] = {}
    for t in all_trips:
        c = t.end_city or t.start_city
        if not c:
            continue
        if c not in city_map:
            city_map[c] = {"count": 0, "km": 0.0, "last": t.start_time}
        city_map[c]["count"] += 1
        city_map[c]["km"] += t.distance_km
        if t.start_time > city_map[c]["last"]:
            city_map[c]["last"] = t.start_time

    cities = sorted(
        [
            VisitedCityItem(
                city=c,
                trip_count=info["count"],
                total_km=round(info["km"], 1),
                last_visited=info["last"],
            )
            for c, info in city_map.items()
        ],
        key=lambda x: (-x.trip_count, -x.total_km),
    )

    filtered = []
    for t in all_trips:
        if month and t.month != month:
            continue
        if city and (t.start_city != city and t.end_city != city):
            continue
        if min_distance_km > 0 and t.distance_km < min_distance_km:
            continue
        filtered.append(t)

    return TripsSummaryResponse(
        total_trips=len(all_trips),
        total_cities=len(cities),
        available_months=available_months,
        cities=cities,
        trips=[JourneyTripOut.model_validate(t) for t in filtered[:limit]],
    )
