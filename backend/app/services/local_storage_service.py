"""Local workspace storage for processed documents."""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config.settings import Settings
from app.utils.file_utils import build_document_id, ensure_directory, read_json, safe_filename, write_json


@dataclass(frozen=True)
class DocumentWorkspace:
    """Filesystem layout for a single processed document."""

    document_id: str
    file_name: str
    root_dir: Path
    stored_pdf_path: Path
    text_path: Path
    raw_json_path: Path
    structured_fields_path: Path
    metadata_path: Path


class LocalStorageService:
    """Manage local files written by the upload-driven processing flow."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.root = ensure_directory(settings.storage_root)

    def create_workspace(self, original_file_name: str) -> DocumentWorkspace:
        """Create a new workspace with predictable artifact file names."""
        safe_name = safe_filename(original_file_name)
        document_id = build_document_id(safe_name)
        workspace_dir = ensure_directory(self.root / document_id)
        return DocumentWorkspace(
            document_id=document_id,
            file_name=safe_name,
            root_dir=workspace_dir,
            stored_pdf_path=workspace_dir / safe_name,
            text_path=workspace_dir / "extracted_text.txt",
            raw_json_path=workspace_dir / "document_ai_response.json",
            structured_fields_path=workspace_dir / "structured_fields.json",
            metadata_path=workspace_dir / "metadata.json",
        )

    def save_uploaded_file(self, workspace: DocumentWorkspace, content: bytes) -> None:
        """Persist the original upload so it can be previewed later."""
        workspace.stored_pdf_path.write_bytes(content)

    def save_processing_result(
        self,
        workspace: DocumentWorkspace,
        *,
        raw_output: dict[str, Any],
        structured_fields: dict[str, Any],
        metadata: dict[str, Any],
    ) -> None:
        """Write all generated artifacts for a processed document."""
        write_json(workspace.raw_json_path, raw_output)
        workspace.text_path.write_text(raw_output.get("text", ""), encoding="utf-8")
        write_json(workspace.structured_fields_path, structured_fields)
        write_json(workspace.metadata_path, metadata)

    def list_metadata(self) -> list[dict[str, Any]]:
        """Return metadata for all stored documents, newest first."""
        items: list[dict[str, Any]] = []
        for metadata_path in self.root.glob("*/metadata.json"):
            payload = read_json(metadata_path)
            items.append(payload)
        return sorted(items, key=lambda item: item.get("created_at", ""), reverse=True)

    def load_metadata(self, document_id: str) -> dict[str, Any]:
        """Load a single document metadata file."""
        metadata_path = self.root / document_id / "metadata.json"
        if not metadata_path.exists():
            raise FileNotFoundError(f"Document not found: {document_id}")
        return read_json(metadata_path)

    def load_raw_output(self, document_id: str) -> dict[str, Any]:
        """Load the raw Document AI response for a stored document."""
        raw_json_path = self.root / document_id / "document_ai_response.json"
        if not raw_json_path.exists():
            raise FileNotFoundError(f"Document not found: {document_id}")
        return read_json(raw_json_path)

    def load_structured_fields(self, document_id: str) -> dict[str, Any]:
        """Load the flattened structured fields artifact."""
        structured_fields_path = self.root / document_id / "structured_fields.json"
        if not structured_fields_path.exists():
            raise FileNotFoundError(f"Document not found: {document_id}")
        return read_json(structured_fields_path)

    def load_text(self, document_id: str) -> str:
        """Load the extracted plain text for a stored document."""
        text_path = self.root / document_id / "extracted_text.txt"
        if not text_path.exists():
            raise FileNotFoundError(f"Document not found: {document_id}")
        return text_path.read_text(encoding="utf-8")

    def resolve_source_file(self, document_id: str) -> Path:
        """Return the stored source file path for download/preview."""
        metadata = self.load_metadata(document_id)
        stored_path = Path(metadata["artifact_locations"]["stored_pdf"])
        if not stored_path.exists():
            raise FileNotFoundError(f"Stored file not found for document: {document_id}")
        return stored_path
