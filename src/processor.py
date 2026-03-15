"""Document AI processing — sync single-document processing."""

import logging
import time
from typing import Any

from google.api_core.client_options import ClientOptions
from google.api_core.exceptions import GoogleAPICallError, RetryError
from google.cloud import documentai

from .config import Config

logger = logging.getLogger(__name__)

# MIME type mapping for Document AI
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
    """Wraps Document AI synchronous processing with retry logic."""

    def __init__(self, config: Config):
        self.config = config
        opts = ClientOptions(
            api_endpoint=f"{config.location}-documentai.googleapis.com"
        )
        self._client = documentai.DocumentProcessorServiceClient(client_options=opts)

    def process(
        self, content: bytes, file_extension: str, max_retries: int = 3
    ) -> documentai.Document:
        """
        Process a document synchronously with exponential backoff.

        Args:
            content: Raw document bytes.
            file_extension: e.g. ".pdf", ".png"
            max_retries: Number of retry attempts on transient errors.

        Returns:
            documentai.Document — the parsed document object.

        Raises:
            ValueError: If the file extension is not supported.
            GoogleAPICallError: If processing fails after all retries.
        """
        mime_type = MIME_TYPES.get(file_extension.lower())
        if not mime_type:
            raise ValueError(
                f"Unsupported file extension: {file_extension}. "
                f"Supported: {list(MIME_TYPES.keys())}"
            )

        raw_document = documentai.RawDocument(content=content, mime_type=mime_type)
        request = documentai.ProcessRequest(
            name=self.config.processor_name,
            raw_document=raw_document,
        )

        last_exception = None
        for attempt in range(1, max_retries + 1):
            try:
                logger.info(
                    "Document AI request (attempt %d/%d, mime=%s, size=%d bytes)",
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
                    wait = 2**attempt  # 2s, 4s, 8s
                    logger.warning(
                        "Document AI transient error (attempt %d): %s — retrying in %ds",
                        attempt,
                        exc,
                        wait,
                    )
                    time.sleep(wait)
                else:
                    logger.error(
                        "Document AI failed after %d attempts: %s", max_retries, exc
                    )

        raise last_exception  # type: ignore[misc]

    @staticmethod
    def document_to_dict(document: documentai.Document) -> dict[str, Any]:
        """
        Convert a Document AI Document proto to a JSON-serializable dict.

        Extracts: text, pages (dimensions, detected languages, paragraphs,
        tables, form fields), and entities.
        """
        output: dict[str, Any] = {
            "text": document.text,
            "pages": [],
            "entities": [],
        }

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

            # Paragraphs
            for para in page.paragraphs:
                text = _layout_text(para.layout, document.text)
                page_data["paragraphs"].append(
                    {"text": text, "confidence": para.layout.confidence}
                )

            # Tables
            for table in page.tables:
                header_rows = _extract_table_rows(table.header_rows, document.text)
                body_rows = _extract_table_rows(table.body_rows, document.text)
                page_data["tables"].append(
                    {"header_rows": header_rows, "body_rows": body_rows}
                )

            # Form fields
            for field in page.form_fields:
                name_text = _layout_text(field.field_name, document.text)
                value_text = _layout_text(field.field_value, document.text)
                page_data["form_fields"].append(
                    {
                        "name": name_text.strip(),
                        "value": value_text.strip(),
                        "name_confidence": field.field_name.confidence,
                        "value_confidence": field.field_value.confidence,
                    }
                )

            output["pages"].append(page_data)

        # Entities (for specialized processors like Invoice, W2, etc.)
        for entity in document.entities:
            entity_data = {
                "type": entity.type_,
                "mention_text": entity.mention_text,
                "confidence": entity.confidence,
                "normalized_value": None,
            }
            if entity.normalized_value:
                entity_data["normalized_value"] = {
                    "text": entity.normalized_value.text,
                }
            output["entities"].append(entity_data)

        return output


def _layout_text(layout, full_text: str) -> str:
    """Extract text from a layout's text_anchor segments."""
    if not layout or not layout.text_anchor or not layout.text_anchor.text_segments:
        return ""
    return "".join(
        full_text[int(seg.start_index) : int(seg.end_index)]
        for seg in layout.text_anchor.text_segments
    )


def _extract_table_rows(
    rows: list, full_text: str
) -> list[list[str]]:
    """Extract table row cells as list of lists of strings."""
    result = []
    for row in rows:
        cells = [_layout_text(cell.layout, full_text).strip() for cell in row.cells]
        result.append(cells)
    return result
