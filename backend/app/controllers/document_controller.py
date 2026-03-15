"""Document endpoint controllers."""

import mimetypes

from fastapi import HTTPException, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from google.auth.exceptions import DefaultCredentialsError

from app.models.document import DocumentDetail, DocumentSummary, UploadDocumentResponse
from app.services.document_pipeline_service import DocumentPipelineService
from app.services.document_query_service import DocumentQueryService


async def upload_document(
    upload: UploadFile,
    pipeline_service: DocumentPipelineService,
) -> UploadDocumentResponse:
    """Validate and process an uploaded document."""
    if not upload.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A file is required")

    content = await upload.read()
    if not content:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The uploaded file is empty")

    try:
        document = pipeline_service.process_upload(file_name=upload.filename, content=content)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except DefaultCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Google Application Default Credentials were not found. "
                "Run 'gcloud auth application-default login', "
                "then 'gcloud config set project YOUR_PROJECT_ID', "
                "and restart the backend."
            ),
        ) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc

    return UploadDocumentResponse(message="Document processed successfully", document=document)


def list_documents(query_service: DocumentQueryService) -> list[DocumentSummary]:
    """Return processed documents for the dashboard list."""
    return query_service.list_documents()


def get_document(document_id: str, query_service: DocumentQueryService) -> DocumentDetail:
    """Return a document detail payload."""
    try:
        return query_service.get_document(document_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def get_document_text(document_id: str, query_service: DocumentQueryService) -> PlainTextResponse:
    """Return extracted text as plain text."""
    try:
        return PlainTextResponse(query_service.get_document_text(document_id))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def get_document_json(document_id: str, query_service: DocumentQueryService) -> JSONResponse:
    """Return the raw Document AI JSON response."""
    try:
        return JSONResponse(query_service.get_document_raw_json(document_id))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def get_document_file(document_id: str, query_service: DocumentQueryService) -> FileResponse:
    """Return the original uploaded file for preview or download."""
    try:
        file_path = query_service.get_document_file_path(document_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    media_type, _ = mimetypes.guess_type(file_path.name)
    return FileResponse(path=file_path, media_type=media_type or "application/octet-stream", filename=file_path.name)
