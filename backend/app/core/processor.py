"""Document AI processing helpers."""

import logging
import time
from typing import Any

from google.api_core.client_options import ClientOptions
from google.api_core.exceptions import GoogleAPICallError, RetryError
from google.cloud import documentai

from app.core.config import PipelineConfig

logger = logging.getLogger(__name__)

MIME_TYPES = {
    ".pdf": "application/pdf",
    ".tiff": "image/tiff",
    ".tif": "image/tiff",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".webp": "image/webp",
}


class DocumentProcessor:
    """Small wrapper around the synchronous Document AI API."""

    def __init__(self, config: PipelineConfig):
        self.config = config
        options = ClientOptions(api_endpoint=f"{config.location}-documentai.googleapis.com")
        self._client = documentai.DocumentProcessorServiceClient(client_options=options)

    def process(self, content: bytes, file_extension: str, max_retries: int = 3) -> documentai.Document:
        """Process a document with basic exponential backoff."""
        mime_type = MIME_TYPES.get(file_extension.lower())
        if not mime_type:
            raise ValueError(f"Unsupported file extension: {file_extension}")

        request = documentai.ProcessRequest(
            name=self.config.processor_name,
            raw_document=documentai.RawDocument(content=content, mime_type=mime_type),
        )

        last_exception: Exception | None = None
        for attempt in range(1, max_retries + 1):
            try:
                logger.info(
                    "Document AI request (attempt=%d/%d, mime=%s, bytes=%d)",
                    attempt,
                    max_retries,
                    mime_type,
                    len(content),
                )
                start = time.monotonic()
                result = self._client.process_document(request=request)
                elapsed_ms = (time.monotonic() - start) * 1000
                logger.info(
                    "Document AI completed in %.0f ms, text length=%d",
                    elapsed_ms,
                    len(result.document.text),
                )
                return result.document
            except (GoogleAPICallError, RetryError) as exc:
                last_exception = exc
                if attempt < max_retries:
                    wait_seconds = 2**attempt
                    logger.warning("Document AI transient error: %s. Retrying in %ds", exc, wait_seconds)
                    time.sleep(wait_seconds)
                else:
                    logger.error("Document AI failed after %d attempts: %s", max_retries, exc)

        raise last_exception if last_exception else RuntimeError("Document AI request failed without details")

    @staticmethod
    def document_to_dict(document: documentai.Document) -> dict[str, Any]:
        """Convert the Document AI response into a JSON-friendly structure."""
        output: dict[str, Any] = {"text": document.text, "pages": [], "entities": []}

        for page in document.pages:
            page_data: dict[str, Any] = {
                "page_number": page.page_number,
                "width": page.dimension.width if page.dimension else None,
                "height": page.dimension.height if page.dimension else None,
                "detected_languages": [
                    {"code": lang.language_code, "confidence": lang.confidence}
                    for lang in page.detected_languages
                ],
                "paragraphs": [],
                "tables": [],
                "form_fields": [],
            }

            for paragraph in page.paragraphs:
                paragraph_text = _layout_text(paragraph.layout, document.text)
                page_data["paragraphs"].append(
                    {"text": paragraph_text, "confidence": paragraph.layout.confidence}
                )

            for table in page.tables:
                page_data["tables"].append(
                    {
                        "header_rows": _extract_table_rows(table.header_rows, document.text),
                        "body_rows": _extract_table_rows(table.body_rows, document.text),
                    }
                )

            for form_field in page.form_fields:
                page_data["form_fields"].append(
                    {
                        "name": _layout_text(form_field.field_name, document.text).strip(),
                        "value": _layout_text(form_field.field_value, document.text).strip(),
                        "name_confidence": form_field.field_name.confidence,
                        "value_confidence": form_field.field_value.confidence,
                    }
                )

            output["pages"].append(page_data)

        for entity in document.entities:
            entity_data = {
                "type": entity.type_,
                "mention_text": entity.mention_text,
                "confidence": entity.confidence,
                "normalized_value": None,
            }
            if entity.normalized_value:
                entity_data["normalized_value"] = {"text": entity.normalized_value.text}
            output["entities"].append(entity_data)

        return output


def _layout_text(layout: Any, full_text: str) -> str:
    """Resolve text anchor segments into plain text."""
    if not layout or not layout.text_anchor or not layout.text_anchor.text_segments:
        return ""
    return "".join(
        full_text[int(segment.start_index) : int(segment.end_index)]
        for segment in layout.text_anchor.text_segments
    )


def _extract_table_rows(rows: list[Any], full_text: str) -> list[list[str]]:
    """Return table cells as a list of rows."""
    result: list[list[str]] = []
    for row in rows:
        result.append([_layout_text(cell.layout, full_text).strip() for cell in row.cells])
    return result
