"""Tests for field_extractor module."""

import json
from pathlib import Path

import pytest

from src.field_extractor import extract_fields, get_bigquery_schema

FIXTURE_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_dai_output() -> dict:
    """Load the sample Document AI response fixture."""
    with open(FIXTURE_DIR / "sample_dai_response.json") as f:
        return json.load(f)


class TestExtractFields:
    def test_extracts_metadata(self, sample_dai_output):
        result = extract_fields(sample_dai_output, "test.pdf", "input-bucket")
        assert result["source_file"] == "test.pdf"
        assert result["source_bucket"] == "input-bucket"
        assert result["processed_at"] is not None
        assert result["page_count"] == 1

    def test_extracts_entities(self, sample_dai_output):
        result = extract_fields(sample_dai_output, "test.pdf", "input-bucket")
        assert result["invoice_number"] == "12345"
        assert result["invoice_date"] == "2025-01-15"
        assert result["due_date"] == "2025-02-15"
        assert result["total_amount"] == "110.00"  # Uses normalized_value
        assert result["supplier_name"] == "Acme Corp"
        assert result["receiver_name"] == "Widget Inc"

    def test_prefers_normalized_value(self, sample_dai_output):
        result = extract_fields(sample_dai_output, "test.pdf", "input-bucket")
        # total_amount should use normalized "110.00" not mention_text "$110.00"
        assert result["total_amount"] == "110.00"

    def test_calculates_confidence_stats(self, sample_dai_output):
        result = extract_fields(sample_dai_output, "test.pdf", "input-bucket")
        assert result["min_entity_confidence"] is not None
        assert result["avg_entity_confidence"] is not None
        assert 0 < result["min_entity_confidence"] <= 1
        assert 0 < result["avg_entity_confidence"] <= 1

    def test_handles_empty_entities(self):
        """When entities are empty, falls back to form fields."""
        dai_output = {
            "text": "some text",
            "pages": [
                {
                    "form_fields": [
                        {"name": "Invoice No:", "value": "99999", "name_confidence": 0.9, "value_confidence": 0.8},
                    ]
                }
            ],
            "entities": [],
        }
        result = extract_fields(dai_output, "test.pdf", "bucket")
        assert result["invoice_number"] == "99999"

    def test_handles_completely_empty_output(self):
        """Gracefully handles a document with no usable data."""
        dai_output = {"text": "", "pages": [], "entities": []}
        result = extract_fields(dai_output, "empty.pdf", "bucket")
        assert result["source_file"] == "empty.pdf"
        assert result["page_count"] == 0
        assert result["invoice_number"] is None


class TestBigQuerySchema:
    def test_schema_has_required_fields(self):
        schema = get_bigquery_schema()
        names = {f["name"] for f in schema}
        assert "source_file" in names
        assert "processed_at" in names
        assert "invoice_number" in names

    def test_schema_fields_have_valid_types(self):
        valid_types = {"STRING", "INTEGER", "FLOAT", "TIMESTAMP", "BOOLEAN", "RECORD"}
        for field in get_bigquery_schema():
            assert field["type"] in valid_types, f"Invalid type for {field['name']}: {field['type']}"
