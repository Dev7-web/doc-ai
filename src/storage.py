"""Google Cloud Storage read/write helpers."""

import json
import logging
from datetime import datetime, timezone

from google.cloud import storage

logger = logging.getLogger(__name__)


class StorageClient:
    """Thin wrapper around GCS for pipeline I/O."""

    def __init__(self):
        self._client = storage.Client()

    def read_document(self, bucket_name: str, blob_name: str) -> bytes:
        """Download a document from GCS as bytes."""
        bucket = self._client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        logger.info("Downloading gs://%s/%s (%s bytes)", bucket_name, blob_name, blob.size)
        return blob.download_as_bytes()

    def get_file_size_mb(self, bucket_name: str, blob_name: str) -> float:
        """Get file size in MB without downloading."""
        bucket = self._client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        blob.reload()
        return (blob.size or 0) / (1024 * 1024)

    def get_content_type(self, bucket_name: str, blob_name: str) -> str:
        """Get the content type of a blob."""
        bucket = self._client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        blob.reload()
        return blob.content_type or "application/octet-stream"

    def write_json(self, bucket_name: str, blob_name: str, data: dict) -> str:
        """Write a JSON object to GCS. Returns the gs:// URI."""
        bucket = self._client.bucket(bucket_name)
        blob = bucket.blob(blob_name)
        blob.upload_from_string(
            json.dumps(data, indent=2, default=str),
            content_type="application/json",
        )
        uri = f"gs://{bucket_name}/{blob_name}"
        logger.info("Wrote JSON output to %s", uri)
        return uri

    def copy_to_dead_letter(
        self,
        source_bucket: str,
        source_blob: str,
        dest_bucket: str,
        dead_letter_prefix: str,
        error_message: str,
    ) -> str:
        """Copy a failed document to the dead-letter prefix with error metadata."""
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest_blob_name = f"{dead_letter_prefix}/{timestamp}/{source_blob}"

        # Copy the original file
        src_bucket_obj = self._client.bucket(source_bucket)
        dst_bucket_obj = self._client.bucket(dest_bucket)
        src_blob_obj = src_bucket_obj.blob(source_blob)
        src_bucket_obj.copy_blob(src_blob_obj, dst_bucket_obj, dest_blob_name)

        # Write error metadata alongside it
        error_meta = {
            "source": f"gs://{source_bucket}/{source_blob}",
            "error": error_message,
            "timestamp": timestamp,
        }
        error_blob_name = f"{dead_letter_prefix}/{timestamp}/{source_blob}.error.json"
        self.write_json(dest_bucket, error_blob_name, error_meta)

        uri = f"gs://{dest_bucket}/{dest_blob_name}"
        logger.warning("Moved failed document to dead letter: %s", uri)
        return uri
