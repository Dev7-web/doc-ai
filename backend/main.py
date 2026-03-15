"""Cloud Function entry point re-export for deployments sourced from backend/."""

from app.cloud_function.handler import process_document

__all__ = ["process_document"]
