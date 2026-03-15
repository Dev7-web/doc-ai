"""Extract structured fields from Document AI output for BigQuery insertion.

This module is the CUSTOMIZATION POINT for your specific document type.
Modify `extract_fields()` to match your Document AI processor output
and your BigQuery schema.
"""

import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


def extract_fields(
    dai_output: dict[str, Any],
    source_file: str,
    source_bucket: str,
) -> dict[str, Any]:
    """
    Transform Document AI JSON output into a flat dict for BigQuery.

    CUSTOMIZE THIS FUNCTION for your document type. The example below
    handles a generic form/invoice processor. Adapt entity types and
    field names to match your processor and BQ schema.

    Args:
        dai_output: The dict from DocumentProcessor.document_to_dict().
        source_file: Original filename in GCS.
        source_bucket: GCS bucket the file came from.

    Returns:
        A flat dict matching your BigQuery table schema.
    """
    now = datetime.now(timezone.utc).isoformat()

    row: dict[str, Any] = {
        # --- Metadata (always present) ---
        "source_file": source_file,
        "source_bucket": source_bucket,
        "processed_at": now,
        "page_count": len(dai_output.get("pages", [])),
        "full_text_length": len(dai_output.get("text", "")),

        # --- Extracted entities (customize per document type) ---
        # Invoice example fields:
        "invoice_number": None,
        "invoice_date": None,
        "due_date": None,
        "total_amount": None,
        "currency": None,
        "supplier_name": None,
        "receiver_name": None,

        # --- Confidence scores ---
        "min_entity_confidence": None,
        "avg_entity_confidence": None,
    }

    # Map Document AI entity types to our flat fields.
    # Adjust these type strings based on your processor output.
    ENTITY_MAP = {
        "invoice_id": "invoice_number",
        "invoice_date": "invoice_date",
        "due_date": "due_date",
        "total_amount": "total_amount",
        "currency": "currency",
        "supplier_name": "supplier_name",
        "receiver_name": "receiver_name",
    }

    entities = dai_output.get("entities", [])
    confidences: list[float] = []

    for entity in entities:
        etype = entity.get("type", "")
        target_field = ENTITY_MAP.get(etype)
        if target_field:
            # Prefer normalized value, fall back to mention text
            value = entity.get("mention_text", "")
            if entity.get("normalized_value") and entity["normalized_value"].get("text"):
                value = entity["normalized_value"]["text"]
            row[target_field] = value

        confidence = entity.get("confidence")
        if confidence is not None:
            confidences.append(confidence)

    # If no entities, try form fields (for generic form processors)
    if not entities:
        row = _extract_from_form_fields(dai_output, row)

    # Confidence stats
    if confidences:
        row["min_entity_confidence"] = round(min(confidences), 4)
        row["avg_entity_confidence"] = round(sum(confidences) / len(confidences), 4)

    logger.info(
        "Extracted %d fields from %s (entities=%d, form_fields=%d)",
        sum(1 for v in row.values() if v is not None) - 3,  # minus metadata fields
        source_file,
        len(entities),
        sum(len(p.get("form_fields", [])) for p in dai_output.get("pages", [])),
    )

    return row


def _extract_from_form_fields(
    dai_output: dict[str, Any], row: dict[str, Any]
) -> dict[str, Any]:
    """Fallback: extract from form fields when no entities are present."""
    for page in dai_output.get("pages", []):
        for field in page.get("form_fields", []):
            name = field.get("name", "").strip().lower().rstrip(":")
            value = field.get("value", "").strip()

            # Map common field names — customize these
            if "invoice" in name and ("number" in name or "no" in name or "id" in name):
                row["invoice_number"] = value
            elif "date" in name and "due" in name:
                row["due_date"] = value
            elif "date" in name and "invoice" in name:
                row["invoice_date"] = value
            elif "total" in name or "amount due" in name:
                row["total_amount"] = value
            elif "supplier" in name or "vendor" in name or "from" in name:
                row["supplier_name"] = value

    return row


def get_bigquery_schema() -> list[dict[str, str]]:
    """
    Return the BigQuery schema matching extract_fields() output.
    Use this to programmatically create the BQ table.
    """
    return [
        {"name": "source_file", "type": "STRING", "mode": "REQUIRED"},
        {"name": "source_bucket", "type": "STRING", "mode": "REQUIRED"},
        {"name": "processed_at", "type": "TIMESTAMP", "mode": "REQUIRED"},
        {"name": "page_count", "type": "INTEGER", "mode": "NULLABLE"},
        {"name": "full_text_length", "type": "INTEGER", "mode": "NULLABLE"},
        {"name": "invoice_number", "type": "STRING", "mode": "NULLABLE"},
        {"name": "invoice_date", "type": "STRING", "mode": "NULLABLE"},
        {"name": "due_date", "type": "STRING", "mode": "NULLABLE"},
        {"name": "total_amount", "type": "STRING", "mode": "NULLABLE"},
        {"name": "currency", "type": "STRING", "mode": "NULLABLE"},
        {"name": "supplier_name", "type": "STRING", "mode": "NULLABLE"},
        {"name": "receiver_name", "type": "STRING", "mode": "NULLABLE"},
        {"name": "min_entity_confidence", "type": "FLOAT", "mode": "NULLABLE"},
        {"name": "avg_entity_confidence", "type": "FLOAT", "mode": "NULLABLE"},
    ]
