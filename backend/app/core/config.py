"""Shared pipeline configuration used by the API and Cloud Function layers."""

from dataclasses import dataclass

from app.config.settings import Settings


@dataclass(frozen=True)
class PipelineConfig:
    """Normalized config object for Document AI processing."""

    project_id: str
    location: str
    region: str
    processor_id: str
    processor_version: str
    input_bucket: str
    output_bucket: str
    bq_dataset: str
    bq_table: str
    max_file_size_mb: int = 20
    dead_letter_prefix: str = "dead-letter"
    allowed_extensions: tuple[str, ...] = (
        ".pdf",
        ".tiff",
        ".tif",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".bmp",
        ".webp",
    )

    @classmethod
    def from_settings(cls, settings: Settings) -> "PipelineConfig":
        """Build config from the FastAPI settings object."""
        return cls(
            project_id=settings.project_id,
            location=settings.docai_location,
            region=settings.region,
            processor_id=settings.docai_processor_id,
            processor_version=settings.docai_processor_version,
            input_bucket=settings.input_bucket,
            output_bucket=settings.output_bucket,
            bq_dataset=settings.bq_dataset,
            bq_table=settings.bq_table,
            max_file_size_mb=settings.max_upload_size_mb,
        )

    @property
    def processor_name(self) -> str:
        """Fully qualified Document AI processor resource."""
        return (
            f"projects/{self.project_id}"
            f"/locations/{self.location}"
            f"/processors/{self.processor_id}"
            f"/processorVersions/{self.processor_version}"
        )

    @property
    def bq_table_id(self) -> str:
        """Fully qualified BigQuery target table."""
        return f"{self.project_id}.{self.bq_dataset}.{self.bq_table}"

    def validate_for_upload(self, *, require_gcs: bool, require_bigquery: bool) -> list[str]:
        """Validate only the fields needed for direct upload processing."""
        required = {
            "project_id": self.project_id,
            "processor_id": self.processor_id,
        }
        if require_gcs:
            required["output_bucket"] = self.output_bucket
        if require_bigquery:
            required["bq_dataset"] = self.bq_dataset
            required["bq_table"] = self.bq_table
        return [key for key, value in required.items() if not value]

    def validate_for_event(self) -> list[str]:
        """Validate the full event-driven pipeline contract."""
        required = {
            "project_id": self.project_id,
            "processor_id": self.processor_id,
            "input_bucket": self.input_bucket,
            "output_bucket": self.output_bucket,
        }
        return [key for key, value in required.items() if not value]
