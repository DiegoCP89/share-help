from fastapi import FastAPI

from src.api.v1 import api_router
from src.core.config import settings

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Basic health check endpoint returning operational status and service metadata."""
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
    }


# Mount API v1 router under the standardized version prefix
app.include_router(api_router, prefix=settings.API_V1_STR)
