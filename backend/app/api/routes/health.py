"""Health routes."""

from fastapi import APIRouter, Depends

from app.config.settings import Settings, get_settings
from app.controllers.health_controller import get_health_payload

router = APIRouter(tags=["health"])


@router.get("/health")
def health(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    """Health check endpoint."""
    return get_health_payload(settings)
