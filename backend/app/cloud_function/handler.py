"""Cloud Function entry point using the shared backend pipeline core."""

import logging
import time
from pathlib import PurePosixPath

import functions_framework
from cloudevents.http import CloudEvent

from app.config.settings import get_settings
from app.core.bigquery_writer import BigQueryWriter
from app.core.config import PipelineConfig
from app.core.field_extractor import extract_fields
from app.core.gcs_storage import GCSStorageClient
from app.core.processor import DocumentProcessor

logging.basicConfig(
    level=logging.INFO,
    format='{"severity":"%(levelname)s","message":"%(message)s","module":"%(name)s"}',
)
logger = logging.getLogger("docai-backend")


@functions_framework.cloud_event
def process_document(cloud_event: CloudEvent) -> None:
    """Event-driven handler for files uploaded to the input GCS bucket."""
    start_time = time.monotonic()
    payload = cloud_event.data
    bucket_name = payload["bucket"]
    file_name = payload["name"]
    file_extension = PurePosixPath(file_name).suffix.lower()

    settings = get_settings()
    config = PipelineConfig.from_settings(settings)
    missing = config.validate_for_event()
    if missing:
        raise EnvironmentError(f"Missing config: {missing}")

    storage = GCSStorageClient()
    if file_extension not in config.allowed_extensions:
        logger.info("Skipping non-document file: %s", file_name)
        return

    file_size_mb = storage.get_file_size_mb(bucket_name, file_name)
    if file_size_mb > config.max_file_size_mb:
        storage.copy_to_dead_letter(
            bucket_name,
            file_name,
            config.output_bucket,
            config.dead_letter_prefix,
            f"File too large: {file_size_mb:.1f} MB exceeds {config.max_file_size_mb} MB limit",
        )
        return

    try:
        content = storage.read_document(bucket_name, file_name)
        processor = DocumentProcessor(config)
        document = processor.process(content, file_extension)
        raw_output = DocumentProcessor.document_to_dict(document)
        raw_output["_metadata"] = {
            "source_bucket": bucket_name,
            "source_file": file_name,
            "processor_id": config.processor_id,
            "processor_version": config.processor_version,
        }

        output_blob = f"processed/{PurePosixPath(file_name).stem}.json"
        storage.write_json(config.output_bucket, output_blob, raw_output)

        fields = extract_fields(raw_output, file_name, bucket_name)
        writer = BigQueryWriter(config)
        writer.insert_row(fields)

        elapsed_ms = (time.monotonic() - start_time) * 1000
        logger.info(
            "Pipeline complete for %s in %.0f ms (pages=%d entities=%d)",
            file_name,
            elapsed_ms,
            len(raw_output.get("pages", [])),
            len(raw_output.get("entities", [])),
        )
    except Exception as exc:
        logger.exception("Pipeline failed for %s: %s", file_name, exc)
        try:
            storage.copy_to_dead_letter(
                bucket_name,
                file_name,
                config.output_bucket,
                config.dead_letter_prefix,
                str(exc),
            )
        except Exception as dead_letter_exc:
            logger.error("Dead-letter copy failed: %s", dead_letter_exc)
        raise
