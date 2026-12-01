from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models import StationTariffRule, SwapStation
from app.schemas import StationCreate, StationOut, StationUpdate, TariffRuleCreate, TariffRuleOut

router = APIRouter(prefix="/stations", tags=["Stations"])


@router.get("", response_model=list[StationOut])
async def list_stations(db: AsyncSession = Depends(get_db)) -> list[StationOut]:
    stmt = (
        select(SwapStation)
        .options(selectinload(SwapStation.tariff_rules))
        .order_by(SwapStation.is_favorite.desc(), SwapStation.name.asc())
    )
    stations = (await db.execute(stmt)).scalars().all()
    return [StationOut.model_validate(s) for s in stations]


@router.post("", response_model=StationOut, status_code=201)
async def create_station(
    payload: StationCreate,
    db: AsyncSession = Depends(get_db),
) -> StationOut:
    station = SwapStation(
        name=payload.name.strip(),
        city=payload.city.strip(),
        district=payload.district.strip(),
        address=payload.address.strip(),
        generation=payload.generation.strip(),
        is_favorite=payload.is_favorite,
    )
    db.add(station)
    await db.flush()

    for rule in payload.tariff_rules:
        db.add(
            StationTariffRule(
                station_id=station.id,
                period_name=rule.period_name,
                start_time=rule.start_time,
                end_time=rule.end_time,
                electricity_price=rule.electricity_price,
                service_price=rule.service_price,
                total_price=round(rule.electricity_price + rule.service_price, 3),
                source=rule.source,
                updated_at=datetime.now(),
            )
        )

    await db.commit()
    stmt = select(SwapStation).options(selectinload(SwapStation.tariff_rules)).where(SwapStation.id == station.id)
    loaded = (await db.execute(stmt)).scalar_one()
    return StationOut.model_validate(loaded)


@router.patch("/{station_id}", response_model=StationOut)
async def update_station(
    station_id: int,
    payload: StationUpdate,
    db: AsyncSession = Depends(get_db),
) -> StationOut:
    stmt = select(SwapStation).options(selectinload(SwapStation.tariff_rules)).where(SwapStation.id == station_id)
    station = (await db.execute(stmt)).scalar_one_or_none()
    if station is None:
        raise HTTPException(status_code=404, detail="换电站不存在")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(station, k, v)
    await db.commit()
    await db.refresh(station)
    return StationOut.model_validate(station)


@router.post("/{station_id}/tariffs", response_model=TariffRuleOut, status_code=201)
async def add_tariff_rule(
    station_id: int,
    payload: TariffRuleCreate,
    db: AsyncSession = Depends(get_db),
) -> TariffRuleOut:
    station = await db.get(SwapStation, station_id)
    if station is None:
        raise HTTPException(status_code=404, detail="换电站不存在")

    rule = StationTariffRule(
        station_id=station_id,
        period_name=payload.period_name,
        start_time=payload.start_time,
        end_time=payload.end_time,
        electricity_price=payload.electricity_price,
        service_price=payload.service_price,
        total_price=round(payload.electricity_price + payload.service_price, 3),
        source=payload.source,
        updated_at=datetime.now(),
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return TariffRuleOut.model_validate(rule)


@router.delete("/tariffs/{rule_id}", status_code=204)
async def delete_tariff_rule(rule_id: int, db: AsyncSession = Depends(get_db)) -> None:
    rule = await db.get(StationTariffRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="分时电价规则不存在")
    await db.delete(rule)
    await db.commit()
