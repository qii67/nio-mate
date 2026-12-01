from contextlib import asynccontextmanager
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.config import settings
from app.database import async_session_factory, init_db
from app.services.nio_sync import get_or_create_sync_config, sync_orders_now, sync_vehicle_now
from app.services.seed import seed_demo_data

scheduler = AsyncIOScheduler()


async def _scheduled_vehicle_job() -> None:
    async with async_session_factory() as db:
        cfg = await get_or_create_sync_config(db)
        if not cfg.enabled or not cfg.vehicle_api_url:
            return
        # Respect daytime/nighttime throttle
        hour = datetime.now().hour
        is_day = 9 <= hour < 22
        interval = cfg.poll_day_minutes if is_day else cfg.poll_night_minutes
        if interval > 0:
            await sync_vehicle_now(db)


async def _scheduled_orders_job() -> None:
    async with async_session_factory() as db:
        cfg = await get_or_create_sync_config(db)
        if not cfg.enabled or not cfg.order_api_url:
            return
        await sync_orders_now(db)


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    if settings.auto_seed_demo:
        async with async_session_factory() as db:
            await seed_demo_data(db, force=False)

    if settings.enable_scheduler:
        scheduler.add_job(_scheduled_vehicle_job, "interval", minutes=30, id="nio_vehicle_poll", replace_existing=True)
        scheduler.add_job(_scheduled_orders_job, "interval", hours=12, id="nio_orders_poll", replace_existing=True)
        scheduler.start()

    yield

    if scheduler.running:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="nio-mate API",
    version="0.1.0",
    description="Self-hosted NIO cost-per-km and swap station price analytics service",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
