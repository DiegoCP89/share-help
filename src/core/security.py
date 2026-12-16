import hmac
from typing import Annotated

from fastapi import Header, HTTPException, status

from src.core.config import settings


async def require_write_api_key(
    x_api_key: Annotated[
        str | None,
        Header(alias="X-API-Key", description="Operational API key for write endpoints"),
    ] = None,
) -> None:
    """Enforce X-API-Key authentication on write operations when settings.API_KEY is set."""
    configured_key = settings.API_KEY
    if not configured_key:
        return

    if x_api_key is None or not x_api_key.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-API-Key header.",
            headers={"WWW-Authenticate": "ApiKey"},
        )

    if not hmac.compare_digest(x_api_key.strip(), configured_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid X-API-Key credential.",
        )
