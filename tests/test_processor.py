"""Tests for processor and bigquery_writer modules."""

from unittest.mock import MagicMock, patch

import pytest

from src.config import Config
from src.processor import DocumentProcessor, MIME_TYPES


class TestDocumentProcessor:
    @pytest.fixture
    def config(self):
        return Config(
            project_id="test-project",
            location="us",
            processor_id="abc123",
            processor_version="rc",
            input_bucket="in",
            output_bucket="out",
        )

    def test_mime_type_mapping(self):
        assert MIME_TYPES[".pdf"] == "application/pdf"
        assert MIME_TYPES[".png"] == "image/png"
        assert MIME_TYPES[".tiff"] == "image/tiff"

    def test_rejects_unsupported_extension(self, config):
        with patch("src.processor.documentai.DocumentProcessorServiceClient"):
            processor = DocumentProcessor(config)
            with pytest.raises(ValueError, match="Unsupported file extension"):
                processor.process(b"fake", ".docx")

    @patch("src.processor.documentai.DocumentProcessorServiceClient")
    def test_process_calls_api(self, mock_client_cls, config):
        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client
        mock_doc = MagicMock()
        mock_doc.text = "extracted text"
        mock_client.process_document.return_value = MagicMock(document=mock_doc)

        processor = DocumentProcessor(config)
        result = processor.process(b"fake pdf content", ".pdf")

        assert result.text == "extracted text"
        mock_client.process_document.assert_called_once()

    @patch("src.processor.documentai.DocumentProcessorServiceClient")
    @patch("src.processor.time.sleep")  # Don't actually sleep in tests
    def test_retries_on_transient_error(self, mock_sleep, mock_client_cls, config):
        from google.api_core.exceptions import ServiceUnavailable

        mock_client = MagicMock()
        mock_client_cls.return_value = mock_client

        mock_doc = MagicMock()
        mock_doc.text = "success after retry"
        success_response = MagicMock(document=mock_doc)

        mock_client.process_document.side_effect = [
            ServiceUnavailable("temporary"),
            success_response,
        ]

        processor = DocumentProcessor(config)
        result = processor.process(b"content", ".pdf", max_retries=3)

        assert result.text == "success after retry"
        assert mock_client.process_document.call_count == 2
        mock_sleep.assert_called_once_with(2)  # 2^1 = 2s backoff


class TestConfig:
    def test_validate_catches_missing_fields(self):
        config = Config()
        missing = config.validate()
        assert "project_id" in missing
        assert "processor_id" in missing

    def test_validate_passes_when_complete(self):
        config = Config(
            project_id="p", processor_id="x",
            input_bucket="in", output_bucket="out",
        )
        assert config.validate() == []

    def test_processor_name_format(self):
        config = Config(
            project_id="my-proj", location="eu",
            processor_id="abc", processor_version="stable",
        )
        expected = "projects/my-proj/locations/eu/processors/abc/processorVersions/stable"
        assert config.processor_name == expected

    def test_bq_table_id_format(self):
        config = Config(project_id="p", bq_dataset="ds", bq_table="tbl")
        assert config.bq_table_id == "p.ds.tbl"
