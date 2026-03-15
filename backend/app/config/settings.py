"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
ENV_FILES = (
    str(REPO_ROOT / ".env"),
    str(BACKEND_DIR / ".env"),
)


class Settings(BaseSettings):
    """Centralized configuration for the API, local storage, and GCP services."""

    model_config = SettingsConfigDict(env_file=ENV_FILES, env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Document AI Workbench"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    api_prefix: str = "/api/v1"
    frontend_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"],
        alias="FRONTEND_ORIGINS",
    )

    project_id: str = Field(default="", alias="GCP_PROJECT_ID")
    region: str = Field(default="us-central1", alias="GCP_REGION")
    docai_location: str = Field(default="us", alias="DOCAI_LOCATION")
    docai_processor_id: str = Field(default="", alias="DOCAI_PROCESSOR_ID")
    docai_processor_version: str = Field(default="rc", alias="DOCAI_PROCESSOR_VERSION")

    input_bucket: str = Field(default="", alias="INPUT_BUCKET")
    output_bucket: str = Field(default="", alias="OUTPUT_BUCKET")
    bq_dataset: str = Field(default="document_ai", alias="BQ_DATASET")
    bq_table: str = Field(default="extracted_fields", alias="BQ_TABLE")

    enable_gcs_export: bool = Field(default=False, alias="ENABLE_GCS_EXPORT")
    enable_bigquery_export: bool = Field(default=False, alias="ENABLE_BIGQUERY_EXPORT")
    local_storage_dir: str = Field(default="storage/documents", alias="LOCAL_STORAGE_DIR")
    max_upload_size_mb: int = Field(default=20, alias="MAX_UPLOAD_SIZE_MB")

    @field_validator("frontend_origins", mode="before")
    @classmethod
    def parse_frontend_origins(cls, value):
        """Allow comma-separated origins in .env files."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def storage_root(self) -> Path:
        """Absolute root directory used for local document workspaces."""
        return Path(self.local_storage_dir).expanduser().resolve()

    @property
    def normalized_frontend_origins(self) -> list[str]:
        """Support comma-separated env values without custom parsing logic."""
        if isinstance(self.frontend_origins, list):
            return self.frontend_origins
        return [origin.strip() for origin in str(self.frontend_origins).split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached settings instance for dependency injection."""
    return Settings()
