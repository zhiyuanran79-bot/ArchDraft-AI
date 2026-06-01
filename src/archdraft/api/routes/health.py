"""Health check endpoint."""

from fastapi import APIRouter

from archdraft import __version__
from archdraft.api.models import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Return service health status."""
    return HealthResponse(status="ok", version=__version__, api_version="v1")
