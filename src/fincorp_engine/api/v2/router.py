from fastapi import APIRouter

from fincorp_engine.api.v2.endpoints.batch import router as batch_router

v2_router = APIRouter()
v2_router.include_router(batch_router)
