"""BigQuery helpers used for optional structured field exports."""

import logging
from typing import Any

from google.cloud import bigquery

from app.core.config import PipelineConfig
from app.core.field_extractor import get_bigquery_schema

logger = logging.getLogger(__name__)


class BigQueryWriter:
    """Write extracted document fields into BigQuery."""

    def __init__(self, config: PipelineConfig):
        self.config = config
        self._client = bigquery.Client(project=config.project_id)

    def ensure_table_exists(self) -> None:
        """Create dataset and table on demand for local-first setups."""
        dataset_ref = bigquery.DatasetReference(self.config.project_id, self.config.bq_dataset)
        dataset = bigquery.Dataset(dataset_ref)
        dataset.location = self.config.region
        self._client.create_dataset(dataset, exists_ok=True)

        schema = [
            bigquery.SchemaField(field["name"], field["type"], mode=field.get("mode", "NULLABLE"))
            for field in get_bigquery_schema()
        ]
        table_ref = dataset_ref.table(self.config.bq_table)
        self._client.create_table(bigquery.Table(table_ref, schema=schema), exists_ok=True)
        logger.info("Ensured table exists: %s", self.config.bq_table_id)

    def insert_row(self, row: dict[str, Any]) -> None:
        """Insert a single flattened record using the streaming API."""
        insert_id = f"{row.get('source_file', 'unknown')}_{row.get('processed_at', '')}"
        errors = self._client.insert_rows_json(self.config.bq_table_id, [row], row_ids=[insert_id])
        if errors:
            raise RuntimeError(f"BigQuery insert errors: {errors}")
        logger.info("Inserted row into %s", self.config.bq_table_id)
