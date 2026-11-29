from fastapi import APIRouter

from app.api.v1 import analytics, orders, stations, sync

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(analytics.router)
api_router.include_router(orders.router)
api_router.include_router(stations.router)
api_router.include_router(sync.router)
