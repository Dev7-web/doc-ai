"""Google Cloud Storage helpers used by the API and Cloud Function."""

import json
import logging
from datetime import datetime, timezone

from google.cloud import storage

logger = logging.getLogger(__name__)


class GCSStorageClient:
    """Small wrapper around the Google Cloud Storage client."""

    def __init__(self):
        self._client = storage.Client()

    def read_document(self, bucket_name: str, blob_name: str) -> bytes:
        """Download a document from GCS as bytes."""
        bucket = self._client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        logger.info("Downloading gs://%s/%s", bucket_name, blob_name)
        return blob.download_as_bytes()

    def get_file_size_mb(self, bucket_name: str, blob_name: str) -> float:
        """Get file size in MB without downloading the payload."""
        bucket = self._client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        blob.reload()
        return (blob.size or 0) / (1024 * 1024)

    def write_json(self, bucket_name: str, blob_name: str, data: dict) -> str:
        """Upload JSON content and return the gs:// URI."""
        bucket = self._client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        blob.upload_from_string(json.dumps(data, indent=2, default=str), content_type="application/json")
        uri = f"gs://{bucket_name}/{blob_name}"
        logger.info("Wrote JSON to %s", uri)
        return uri

    def copy_to_dead_letter(
        self,
        source_bucket: str,
        source_blob: str,
        dest_bucket: str,
        dead_letter_prefix: str,
        error_message: str,
    ) -> str:
        """Copy a failed document and an error manifest into a dead-letter prefix."""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest_blob_name = f"{dead_letter_prefix}/{timestamp}/{source_blob}"

        source_bucket_ref = self._client.bucket(source_bucket)
        dest_bucket_ref = self._client.bucket(dest_bucket)
        source_blob_ref = source_bucket_ref.blob(source_blob)
        source_bucket_ref.copy_blob(source_blob_ref, dest_bucket_ref, dest_blob_name)

        error_blob_name = f"{dead_letter_prefix}/{timestamp}/{source_blob}.error.json"
        self.write_json(
            dest_bucket,
            error_blob_name,
            {
                "source": f"gs://{source_bucket}/{source_blob}",
                "error": error_message,
                "timestamp": timestamp,
            },
        )

        uri = f"gs://{dest_bucket}/{dest_blob_name}"
        logger.warning("Moved failed document to dead letter: %s", uri)
        return uri
