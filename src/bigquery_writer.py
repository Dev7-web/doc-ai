"""BigQuery writer — inserts extracted fields as rows."""

import logging
from typing import Any

from google.cloud import bigquery

from .config import Config

logger = logging.getLogger(__name__)


class BigQueryWriter:
    """Writes extracted document fields to BigQuery."""

    def __init__(self, config: Config):
        self.config = config
        self._client = bigquery.Client(project=config.project_id)

    def insert_row(self, row: dict[str, Any]) -> None:
        """
        Insert a single row into BigQuery using the streaming API.

        For idempotency, uses source_file + processed_at as a dedup key.
        BigQuery streaming has eventual consistency; for strict dedup,
        use a MERGE query or insert_rows_json with insert_id.

        Args:
            row: Dict matching the BigQuery table schema.

        Raises:
            RuntimeError: If the insert encounters errors.
        """
        # Use source_file as insert_id for best-effort dedup
        insert_id = f"{row.get('source_file', 'unknown')}_{row.get('processed_at', '')}"

        errors = self._client.insert_rows_json(
            self.config.bq_table_id,
            [row],
            row_ids=[insert_id],
        )

        if errors:
            error_msg = f"BigQuery insert errors: {errors}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

        logger.info(
            "Inserted row into %s for file=%s",
            self.config.bq_table_id,
            row.get("source_file"),
        )

    def ensure_table_exists(self) -> None:
        """
        Create the BigQuery dataset and table if they don't exist.
        Useful for initial setup and testing.
        """
        from .field_extractor import get_bigquery_schema

        # Create dataset
        dataset_ref = bigquery.DatasetReference(
            self.config.project_id, self.config.bq_dataset
        )
        dataset = bigquery.Dataset(dataset_ref)
        dataset.location = self.config.region
        self._client.create_dataset(dataset, exists_ok=True)
        logger.info("Ensured dataset %s exists", self.config.bq_dataset)

        # Create table
        schema = [
            bigquery.SchemaField(
                name=f["name"],
                field_type=f["type"],
                mode=f.get("mode", "NULLABLE"),
            )
            for f in get_bigquery_schema()
        ]
        table_ref = dataset_ref.table(self.config.bq_table)
        table = bigquery.Table(table_ref, schema=schema)
        self._client.create_table(table, exists_ok=True)
        logger.info("Ensured table %s exists", self.config.bq_table_id)
