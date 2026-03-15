"""Pydantic schemas shared by the API and the frontend contract."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ArtifactLocations(BaseModel):
    """Absolute filesystem paths for the generated local artifacts."""

    stored_pdf: str
    text_file: str
    raw_json: str
    structured_fields: str
    metadata_file: str


class CloudExports(BaseModel):
    """Optional cloud export destinations for a processed document."""

    gcs_output_uri: str | None = None
    bigquery_table: str | None = None


class DocumentLinks(BaseModel):
    """API resource links used by the frontend viewer."""

    detail: str
    file: str
    text: str
    raw_json: str


class DocumentSummary(BaseModel):
    """Compact view returned for dashboard lists."""

    id: str
    file_name: str
    status: str
    created_at: datetime
    file_size_bytes: int
    page_count: int
    entity_count: int
    processor_id: str
    cloud_exports: CloudExports
    links: DocumentLinks


class DocumentDetail(DocumentSummary):
    """Full document payload used by the workspace panel."""

    extracted_text_preview: str
    extracted_text: str
    structured_fields: dict[str, Any]
    raw_output: dict[str, Any]
    artifact_locations: ArtifactLocations


class UploadDocumentResponse(BaseModel):
    """Upload endpoint response."""

    message: str
    document: DocumentDetail
