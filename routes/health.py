"""
routes/health.py
─────────────────
GET /health — lightweight liveness probe for load-balancers and monitoring.
"""

from datetime import datetime, timezone

from fastapi import APIRouter

from models.schemas import HealthResponse

router = APIRouter()

_VERSION = "1.0.0"


@router.get("/health", response_model=HealthResponse, status_code=200)
async def health_check() -> HealthResponse:
    """
    Returns a simple JSON payload confirming the service is alive.
    Suitable for use as a Render / Railway / Docker health-check endpoint.
    """
    return HealthResponse(
        status="healthy",
        service="Carl AI Counselling Bot",
        version=_VERSION,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
