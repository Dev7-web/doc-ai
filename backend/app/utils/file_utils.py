"""Filesystem helper functions for the local workspace."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4


def ensure_directory(path: Path) -> Path:
    """Create a directory when it does not already exist."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_filename(filename: str) -> str:
    """Strip path separators and unsupported characters from incoming file names."""
    cleaned = Path(filename).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", cleaned).strip("-")
    return cleaned or "document.pdf"


def build_document_id(file_name: str) -> str:
    """Create a stable-ish workspace id that is sortable and unique."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    slug = Path(safe_filename(file_name)).stem[:40] or "document"
    return f"{timestamp}-{slug}-{uuid4().hex[:8]}"


def write_json(path: Path, payload: dict[str, Any]) -> None:
    """Persist structured JSON with readable formatting."""
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")


def read_json(path: Path) -> dict[str, Any]:
    """Load JSON content from disk."""
    return json.loads(path.read_text(encoding="utf-8"))
