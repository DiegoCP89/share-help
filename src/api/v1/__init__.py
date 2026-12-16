from fastapi import APIRouter

from src.api.v1.allocations import router as allocations_router
from src.api.v1.requests import router as requests_router
from src.api.v1.resources import router as resources_router
from src.api.v1.users import router as users_router

# Consolidated router for all v1 endpoints
api_router = APIRouter()

# Register domain vertical slices
api_router.include_router(users_router)
api_router.include_router(resources_router)
api_router.include_router(requests_router)
api_router.include_router(allocations_router)
