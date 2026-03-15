"""Centralized configuration loaded from environment variables."""

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Config:
    """Pipeline configuration. All values come from env vars with sensible defaults."""

    # GCP Core
    project_id: str = ""
    location: str = "us"  # Document AI location (us or eu)
    region: str = "us-central1"  # Compute region

    # Document AI
    processor_id: str = ""
    processor_version: str = "rc"  # "rc" = latest release candidate

    # Cloud Storage
    input_bucket: str = ""
    output_bucket: str = ""
    dead_letter_prefix: str = "dead-letter"

    # BigQuery
    bq_dataset: str = "document_ai"
    bq_table: str = "extracted_fields"

    # Processing
    allowed_extensions: tuple = (".pdf", ".tiff", ".tif", ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
    max_file_size_mb: int = 20
    sync_page_limit: int = 15  # Use sync processing for docs with ≤ this many pages

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables."""
        return cls(
            project_id=os.environ.get("GCP_PROJECT_ID", ""),
            location=os.environ.get("DOCAI_LOCATION", "us"),
            region=os.environ.get("GCP_REGION", "us-central1"),
            processor_id=os.environ.get("DOCAI_PROCESSOR_ID", ""),
            processor_version=os.environ.get("DOCAI_PROCESSOR_VERSION", "rc"),
            input_bucket=os.environ.get("INPUT_BUCKET", ""),
            output_bucket=os.environ.get("OUTPUT_BUCKET", ""),
            dead_letter_prefix=os.environ.get("DEAD_LETTER_PREFIX", "dead-letter"),
            bq_dataset=os.environ.get("BQ_DATASET", "document_ai"),
            bq_table=os.environ.get("BQ_TABLE", "extracted_fields"),
        )

    def validate(self) -> list[str]:
        """Return list of missing required config fields."""
        required = {
            "project_id": self.project_id,
            "processor_id": self.processor_id,
            "input_bucket": self.input_bucket,
            "output_bucket": self.output_bucket,
        }
        return [k for k, v in required.items() if not v]

    @property
    def processor_name(self) -> str:
        """Full Document AI processor resource name."""
        return (
            f"projects/{self.project_id}"
            f"/locations/{self.location}"
            f"/processors/{self.processor_id}"
            f"/processorVersions/{self.processor_version}"
        )

    @property
    def bq_table_id(self) -> str:
        """Fully qualified BigQuery table ID."""
        return f"{self.project_id}.{self.bq_dataset}.{self.bq_table}"
