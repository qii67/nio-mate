from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas import (
    CostPerKmSummary,
    StationHistoryComparisonResponse,
    StationTariffComparisonResponse,
)
from app.services.analytics import (
    get_cheapest_stations_from_orders,
    get_cheapest_stations_from_tariffs,
    get_cost_per_km_summary,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/cost-per-km", response_model=CostPerKmSummary)
async def cost_per_km(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    vehicle_id: Optional[int] = Query(default=None),
    energy_type: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> CostPerKmSummary:
    return await get_cost_per_km_summary(
        db=db,
        start_date=start_date,
        end_date=end_date,
        vehicle_id=vehicle_id,
        energy_type=energy_type,
    )


@router.get("/cheapest-stations/history", response_model=StationHistoryComparisonResponse)
async def cheapest_stations_history(
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    start_hour: int = Query(default=0, ge=0, le=23),
    end_hour: int = Query(default=24, ge=1, le=24),
    basis: Literal["actual", "original"] = Query(default="original"),
    db: AsyncSession = Depends(get_db),
) -> StationHistoryComparisonResponse:
    return await get_cheapest_stations_from_orders(
        db=db,
        start_date=start_date,
        end_date=end_date,
        start_hour=start_hour,
        end_hour=end_hour,
        basis=basis,
    )


@router.get("/cheapest-stations/tariffs", response_model=StationTariffComparisonResponse)
async def cheapest_stations_tariffs(
    target_start: str = Query(default="00:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$"),
    target_end: str = Query(default="24:00", pattern=r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$"),
    estimated_kwh: float = Query(default=50.0, gt=0, le=200),
    favorite_only: bool = Query(default=False),
    city: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> StationTariffComparisonResponse:
    return await get_cheapest_stations_from_tariffs(
        db=db,
        target_start=target_start,
        target_end=target_end,
        estimated_kwh=estimated_kwh,
        favorite_only=favorite_only,
        city=city,
    )
