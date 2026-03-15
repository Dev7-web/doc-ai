"""Health endpoint controller."""

from app.config.settings import Settings


def get_health_payload(settings: Settings) -> dict[str, str]:
    """Return a compact health payload for the frontend and infra checks."""
    return {
        "status": "ok",
        "environment": settings.app_env,
        "service": settings.app_name,
    }
