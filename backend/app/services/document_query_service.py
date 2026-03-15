"""Read-only accessors for stored document workspaces."""

from pathlib import Path
from typing import Any

from app.config.settings import Settings
from app.models.document import ArtifactLocations, CloudExports, DocumentDetail, DocumentLinks, DocumentSummary
from app.services.local_storage_service import LocalStorageService


class DocumentQueryService:
    """Assemble API responses from local storage artifacts."""

    def __init__(self, settings: Settings, storage_service: LocalStorageService):
        self.settings = settings
        self.storage_service = storage_service

    def list_documents(self) -> list[DocumentSummary]:
        """Return all processed documents for the dashboard."""
        return [self._build_summary(metadata) for metadata in self.storage_service.list_metadata()]

    def get_document(self, document_id: str) -> DocumentDetail:
        """Return the complete document payload for a detail view."""
        metadata = self.storage_service.load_metadata(document_id)
        summary = self._build_summary(metadata)
        raw_output = self.storage_service.load_raw_output(document_id)
        structured_fields = self.storage_service.load_structured_fields(document_id)
        extracted_text = self.storage_service.load_text(document_id)
        artifact_locations = ArtifactLocations(**metadata["artifact_locations"])

        return DocumentDetail(
            **summary.model_dump(),
            extracted_text_preview=extracted_text[:600],
            extracted_text=extracted_text,
            structured_fields=structured_fields,
            raw_output=raw_output,
            artifact_locations=artifact_locations,
        )

    def get_document_text(self, document_id: str) -> str:
        """Return extracted text for direct text rendering."""
        return self.storage_service.load_text(document_id)

    def get_document_raw_json(self, document_id: str) -> dict[str, Any]:
        """Return raw JSON for API consumption."""
        return self.storage_service.load_raw_output(document_id)

    def get_document_file_path(self, document_id: str) -> Path:
        """Return the stored source file path."""
        return self.storage_service.resolve_source_file(document_id)

    def _build_summary(self, metadata: dict[str, Any]) -> DocumentSummary:
        document_id = metadata["id"]
        return DocumentSummary(
            id=document_id,
            file_name=metadata["file_name"],
            status=metadata["status"],
            created_at=metadata["created_at"],
            file_size_bytes=metadata["file_size_bytes"],
            page_count=metadata["page_count"],
            entity_count=metadata["entity_count"],
            processor_id=metadata["processor_id"],
            cloud_exports=CloudExports(**metadata.get("cloud_exports", {})),
            links=self._build_links(document_id),
        )

    def _build_links(self, document_id: str) -> DocumentLinks:
        base = f"{self.settings.api_prefix}/documents/{document_id}"
        return DocumentLinks(
            detail=base,
            file=f"{base}/file",
            text=f"{base}/text",
            raw_json=f"{base}/json",
        )
