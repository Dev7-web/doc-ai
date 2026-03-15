"""Cloud Run Function (2nd gen) entry point.

Receives CloudEvents from Eventarc when a file is uploaded to GCS.
Orchestrates: validate → process → store JSON → write to BigQuery.
"""

import json
import logging
import os
import time
from pathlib import PurePosixPath

import functions_framework
from cloudevents.http import CloudEvent

from .config import Config
from .processor import DocumentProcessor
from .storage import StorageClient
from .field_extractor import extract_fields
from .bigquery_writer import BigQueryWriter

# ── Structured JSON logging ──────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format='{"severity":"%(levelname)s","message":"%(message)s","module":"%(name)s"}',
)
logger = logging.getLogger("docai-pipeline")


@functions_framework.cloud_event
def process_document(cloud_event: CloudEvent) -> None:
    """
    Cloud Function entry point triggered by GCS object finalization.

    Event data schema (Eventarc / Cloud Audit Log):
        cloud_event.data = {
            "bucket": "my-input-bucket",
            "name": "invoices/sample.pdf",
            "size": "123456",
            ...
        }
    """
    start_time = time.monotonic()

    # ── Parse event ───────────────────────────────────────────────────
    data = cloud_event.data
    bucket_name = data["bucket"]
    file_name = data["name"]
    file_ext = PurePosixPath(file_name).suffix.lower()

    logger.info("Received event for gs://%s/%s", bucket_name, file_name)

    # ── Load config ───────────────────────────────────────────────────
    config = Config.from_env()
    missing = config.validate()
    if missing:
        logger.error("Missing required config: %s", missing)
        raise EnvironmentError(f"Missing config: {missing}")

    storage = StorageClient()

    # ── Validate input ────────────────────────────────────────────────
    if file_ext not in config.allowed_extensions:
        logger.info("Skipping non-document file: %s (ext=%s)", file_name, file_ext)
        return  # Exit silently — not an error

    file_size_mb = storage.get_file_size_mb(bucket_name, file_name)
    if file_size_mb > config.max_file_size_mb:
        logger.warning(
            "File too large: %s (%.1f MB > %d MB limit)",
            file_name,
            file_size_mb,
            config.max_file_size_mb,
        )
        storage.copy_to_dead_letter(
            bucket_name, file_name, config.output_bucket,
            config.dead_letter_prefix,
            f"File too large: {file_size_mb:.1f} MB exceeds {config.max_file_size_mb} MB limit",
        )
        return

    # ── Process ───────────────────────────────────────────────────────
    try:
        # 1. Download document
        content = storage.read_document(bucket_name, file_name)

        # 2. Call Document AI
        processor = DocumentProcessor(config)
        document = processor.process(content, file_ext)

        # 3. Convert to JSON-serializable dict
        dai_output = DocumentProcessor.document_to_dict(document)

        # 4. Add provenance metadata
        dai_output["_metadata"] = {
            "source_bucket": bucket_name,
            "source_file": file_name,
            "processor_id": config.processor_id,
            "processor_version": config.processor_version,
        }

        # 5. Write full JSON to GCS output bucket
        output_blob = f"processed/{PurePosixPath(file_name).stem}.json"
        storage.write_json(config.output_bucket, output_blob, dai_output)

        # 6. Extract structured fields and write to BigQuery
        fields = extract_fields(dai_output, file_name, bucket_name)
        bq_writer = BigQueryWriter(config)
        bq_writer.insert_row(fields)

        elapsed = (time.monotonic() - start_time) * 1000
        logger.info(
            "Pipeline complete for %s in %.0f ms "
            "(pages=%d, entities=%d, output=gs://%s/%s)",
            file_name,
            elapsed,
            len(dai_output.get("pages", [])),
            len(dai_output.get("entities", [])),
            config.output_bucket,
            output_blob,
        )

    except Exception as exc:
        elapsed = (time.monotonic() - start_time) * 1000
        logger.exception("Pipeline failed for %s after %.0f ms: %s", file_name, elapsed, exc)

        # Dead-letter the failed document
        try:
            storage.copy_to_dead_letter(
                bucket_name, file_name, config.output_bucket,
                config.dead_letter_prefix, str(exc),
            )
        except Exception as dl_exc:
            logger.error("Dead letter copy also failed: %s", dl_exc)

        raise  # Re-raise so Cloud Functions marks the invocation as failed
