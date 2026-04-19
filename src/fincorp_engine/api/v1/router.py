from fastapi import APIRouter

from fincorp_engine.api.v1.endpoints.health import router as health_router
from fincorp_engine.api.v1.endpoints.valuate import router as valuate_router

v1_router = APIRouter()
v1_router.include_router(health_router)
v1_router.include_router(valuate_router)
