"""Upload-driven processing service for the full-stack experience."""

import logging
from datetime import datetime, timezone
from pathlib import Path

from app.config.settings import Settings
from app.core.bigquery_writer import BigQueryWriter
from app.core.config import PipelineConfig
from app.core.field_extractor import extract_fields
from app.core.gcs_storage import GCSStorageClient
from app.core.processor import DocumentProcessor
from app.models.document import DocumentDetail
from app.services.document_query_service import DocumentQueryService
from app.services.local_storage_service import LocalStorageService

logger = logging.getLogger(__name__)


class DocumentPipelineService:
    """Process uploaded files and persist the local workspace artifacts."""

    def __init__(
        self,
        settings: Settings,
        storage_service: LocalStorageService,
        query_service: DocumentQueryService,
    ):
        self.settings = settings
        self.storage_service = storage_service
        self.query_service = query_service
        self.pipeline_config = PipelineConfig.from_settings(settings)

    def process_upload(self, *, file_name: str, content: bytes) -> DocumentDetail:
        """Run the full upload pipeline and return the saved document detail."""
        self._validate_processing_config()
        self._validate_upload(file_name=file_name, content=content)

        extension = Path(file_name).suffix.lower()
        workspace = self.storage_service.create_workspace(file_name)
        self.storage_service.save_uploaded_file(workspace, content)

        logger.info("Processing uploaded document %s", workspace.file_name)
        processor = DocumentProcessor(self.pipeline_config)
        document = processor.process(content, extension)
        raw_output = DocumentProcessor.document_to_dict(document)
        raw_output["_metadata"] = {
            "source_file": workspace.file_name,
            "source_bucket": "local-upload",
            "processor_id": self.pipeline_config.processor_id,
            "processor_version": self.pipeline_config.processor_version,
        }

        structured_fields = extract_fields(raw_output, workspace.file_name, "local-upload")
        gcs_output_uri = self._export_to_gcs(workspace, raw_output)
        self._export_to_bigquery(structured_fields)

        metadata = {
            "id": workspace.document_id,
            "file_name": workspace.file_name,
            "status": "completed",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "file_size_bytes": len(content),
            "page_count": len(raw_output.get("pages", [])),
            "entity_count": len(raw_output.get("entities", [])),
            "processor_id": self.pipeline_config.processor_id,
            "cloud_exports": {
                "gcs_output_uri": gcs_output_uri,
                "bigquery_table": (
                    self.pipeline_config.bq_table_id if self.settings.enable_bigquery_export else None
                ),
            },
            "artifact_locations": {
                "stored_pdf": str(workspace.stored_pdf_path.resolve()),
                "text_file": str(workspace.text_path.resolve()),
                "raw_json": str(workspace.raw_json_path.resolve()),
                "structured_fields": str(workspace.structured_fields_path.resolve()),
                "metadata_file": str(workspace.metadata_path.resolve()),
            },
        }

        self.storage_service.save_processing_result(
            workspace,
            raw_output=raw_output,
            structured_fields=structured_fields,
            metadata=metadata,
        )
        return self.query_service.get_document(workspace.document_id)

    def _validate_processing_config(self) -> None:
        missing = self.pipeline_config.validate_for_upload(
            require_gcs=self.settings.enable_gcs_export,
            require_bigquery=self.settings.enable_bigquery_export,
        )
        if missing:
            raise ValueError(f"Missing configuration: {', '.join(missing)}")

    def _validate_upload(self, *, file_name: str, content: bytes) -> None:
        extension = Path(file_name).suffix.lower()
        if extension not in self.pipeline_config.allowed_extensions:
            raise ValueError(f"Unsupported file type: {extension or 'unknown'}")
        max_size_bytes = self.settings.max_upload_size_mb * 1024 * 1024
        if len(content) > max_size_bytes:
            raise ValueError(
                f"File exceeds size limit: {len(content)} bytes > {max_size_bytes} bytes"
            )

    def _export_to_gcs(self, workspace, raw_output: dict) -> str | None:
        if not self.settings.enable_gcs_export:
            return None
        gcs_client = GCSStorageClient()
        output_blob = f"processed/ui/{workspace.document_id}/{Path(workspace.file_name).stem}.json"
        return gcs_client.write_json(self.pipeline_config.output_bucket, output_blob, raw_output)

    def _export_to_bigquery(self, structured_fields: dict) -> None:
        if not self.settings.enable_bigquery_export:
            return
        writer = BigQueryWriter(self.pipeline_config)
        writer.ensure_table_exists()
        writer.insert_row(structured_fields)
