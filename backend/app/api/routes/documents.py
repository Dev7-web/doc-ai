"""Document routes."""

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from app.api.dependencies import get_document_pipeline_service, get_document_query_service
from app.controllers.document_controller import (
    get_document,
    get_document_file,
    get_document_json,
    get_document_text,
    list_documents,
    upload_document,
)
from app.models.document import DocumentDetail, DocumentSummary, UploadDocumentResponse
from app.services.document_pipeline_service import DocumentPipelineService
from app.services.document_query_service import DocumentQueryService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("", response_model=list[DocumentSummary])
def list_documents_route(
    query_service: DocumentQueryService = Depends(get_document_query_service),
) -> list[DocumentSummary]:
    """List all processed documents."""
    return list_documents(query_service)


@router.post("/upload", response_model=UploadDocumentResponse)
async def upload_document_route(
    document: UploadFile = File(...),
    pipeline_service: DocumentPipelineService = Depends(get_document_pipeline_service),
) -> UploadDocumentResponse:
    """Upload and process a document in a single API call."""
    return await upload_document(document, pipeline_service)


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document_route(
    document_id: str,
    query_service: DocumentQueryService = Depends(get_document_query_service),
) -> DocumentDetail:
    """Get a stored document by id."""
    return get_document(document_id, query_service)


@router.get("/{document_id}/text")
def get_document_text_route(
    document_id: str,
    query_service: DocumentQueryService = Depends(get_document_query_service),
) -> PlainTextResponse:
    """Return extracted text."""
    return get_document_text(document_id, query_service)


@router.get("/{document_id}/json")
def get_document_json_route(
    document_id: str,
    query_service: DocumentQueryService = Depends(get_document_query_service),
) -> JSONResponse:
    """Return raw JSON output."""
    return get_document_json(document_id, query_service)


@router.get("/{document_id}/file")
def get_document_file_route(
    document_id: str,
    query_service: DocumentQueryService = Depends(get_document_query_service),
) -> FileResponse:
    """Return the original file for preview/download."""
    return get_document_file(document_id, query_service)
