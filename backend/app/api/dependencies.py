"""FastAPI dependency providers."""

from fastapi import Depends

from app.config.settings import Settings, get_settings
from app.services.document_pipeline_service import DocumentPipelineService
from app.services.document_query_service import DocumentQueryService
from app.services.local_storage_service import LocalStorageService


def get_local_storage_service(settings: Settings = Depends(get_settings)) -> LocalStorageService:
    """Return the local artifact storage service."""
    return LocalStorageService(settings)


def get_document_query_service(
    settings: Settings = Depends(get_settings),
    storage_service: LocalStorageService = Depends(get_local_storage_service),
) -> DocumentQueryService:
    """Return a document query service instance."""
    return DocumentQueryService(settings, storage_service)


def get_document_pipeline_service(
    settings: Settings = Depends(get_settings),
    storage_service: LocalStorageService = Depends(get_local_storage_service),
    query_service: DocumentQueryService = Depends(get_document_query_service),
) -> DocumentPipelineService:
    """Return the upload processing service."""
    return DocumentPipelineService(settings, storage_service, query_service)
