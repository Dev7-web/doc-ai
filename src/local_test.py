"""Local testing harness — run the full pipeline against a real file.

Usage:
    python -m src.local_test path/to/sample.pdf

This calls the real Document AI API using application-default credentials.
It can also write the JSON output to GCS and insert structured fields into
BigQuery unless those steps are skipped.
"""

import argparse
import json
import logging
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

# Load .env before importing config
load_dotenv()

from .bigquery_writer import BigQueryWriter
from .config import Config
from .field_extractor import extract_fields
from .processor import DocumentProcessor
from .storage import StorageClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("local_test")


def _validate_local_config(config: Config, skip_gcs: bool, skip_bq: bool) -> list[str]:
    """Return only the config keys required for the requested local run."""
    required = {
        "project_id": config.project_id,
        "processor_id": config.processor_id,
    }
    if not skip_gcs:
        required["output_bucket"] = config.output_bucket
    if not skip_bq:
        required["bq_dataset"] = config.bq_dataset
        required["bq_table"] = config.bq_table
    return [key for key, value in required.items() if not value]


def _create_artifact_dir(input_path: Path, artifacts_root: Path | None = None) -> Path:
    """Create a predictable artifact directory for the current run."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    root = artifacts_root or (Path.cwd() / "artifacts" / "local_test")
    artifact_dir = root / f"{input_path.stem}_{timestamp}"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def run_local(
    file_path: str,
    skip_bq: bool = False,
    skip_gcs: bool = False,
    artifacts_root: str | None = None,
) -> None:
    """Run the pipeline locally against a file on disk."""
    config = Config.from_env()
    missing = _validate_local_config(config, skip_gcs=skip_gcs, skip_bq=skip_bq)
    if missing:
        logger.error("Missing config (check .env): %s", missing)
        sys.exit(1)

    path = Path(file_path)
    if not path.exists():
        logger.error("File not found: %s", path)
        sys.exit(1)

    ext = path.suffix.lower()
    if ext not in config.allowed_extensions:
        logger.error("Unsupported extension: %s", ext)
        sys.exit(1)

    content = path.read_bytes()
    logger.info("Read local file: %s (%d bytes)", path.name, len(content))

    artifact_dir = _create_artifact_dir(
        path,
        Path(artifacts_root).expanduser().resolve() if artifacts_root else None,
    )
    input_copy_path = artifact_dir / path.name
    shutil.copy2(path, input_copy_path)
    logger.info("Copied input file to %s", input_copy_path)

    # Step 1: Call Document AI
    logger.info("Calling Document AI processor: %s", config.processor_id)
    start = time.monotonic()

    processor = DocumentProcessor(config)
    document = processor.process(content, ext)

    elapsed = (time.monotonic() - start) * 1000
    logger.info("Document AI completed in %.0f ms", elapsed)

    # Step 2: Convert to dict
    dai_output = DocumentProcessor.document_to_dict(document)
    dai_output["_metadata"] = {
        "source_file": path.name,
        "source_bucket": "local",
        "processor_id": config.processor_id,
    }

    # Save local artifacts for inspection
    output_path = artifact_dir / "document_ai_response.json"
    output_path.write_text(json.dumps(dai_output, indent=2, default=str), encoding="utf-8")
    logger.info("Saved Document AI output to %s", output_path)

    text_path = artifact_dir / "extracted_text.txt"
    text_path.write_text(dai_output.get("text", ""), encoding="utf-8")
    logger.info("Saved extracted text to %s", text_path)

    # Step 3: Write JSON to GCS
    gcs_uri = None
    if skip_gcs:
        logger.info("Skipping GCS write (--skip-gcs)")
    else:
        storage = StorageClient()
        output_blob = f"processed/local_test/{path.stem}.json"
        gcs_uri = storage.write_json(config.output_bucket, output_blob, dai_output)
        logger.info("Wrote to GCS: %s", gcs_uri)

    # Step 4: Extract fields
    fields = extract_fields(dai_output, path.name, "local")
    fields_path = artifact_dir / "structured_fields.json"
    fields_path.write_text(json.dumps(fields, indent=2, default=str), encoding="utf-8")
    logger.info("Saved structured fields to %s", fields_path)
    logger.info("Extracted fields: %s", json.dumps(fields, indent=2, default=str))

    # Step 5: Write to BigQuery
    if skip_bq:
        logger.info("Skipping BigQuery write (--skip-bq)")
    else:
        bq = BigQueryWriter(config)
        bq.ensure_table_exists()
        bq.insert_row(fields)
        logger.info("Inserted row into BigQuery: %s", config.bq_table_id)

    logger.info("Local test complete.")

    # Print summary
    print("\n" + "=" * 60)
    print("PIPELINE SUMMARY")
    print("=" * 60)
    print(f"  Input:         {path.name}")
    print(f"  Artifact dir:  {artifact_dir}")
    print(f"  Stored PDF:    {input_copy_path}")
    print(f"  Text file:     {text_path}")
    print(f"  Local JSON:    {output_path}")
    print(f"  Fields JSON:   {fields_path}")
    print(f"  Pages:         {len(dai_output.get('pages', []))}")
    print(f"  Entities:      {len(dai_output.get('entities', []))}")
    print(f"  Form fields:   {sum(len(p.get('form_fields', [])) for p in dai_output.get('pages', []))}")
    print(f"  GCS output:    {gcs_uri or 'skipped'}")
    print(f"  BigQuery:      {'skipped' if skip_bq else config.bq_table_id}")
    print(f"  DAI time:      {elapsed:.0f} ms")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run the Document AI pipeline locally against a document."
    )
    parser.add_argument("file_path", help="Path to the local PDF/image to process")
    parser.add_argument(
        "--skip-bq",
        action="store_true",
        help="Skip inserting structured fields into BigQuery",
    )
    parser.add_argument(
        "--skip-gcs",
        action="store_true",
        help="Skip uploading the full Document AI JSON to the output bucket",
    )
    parser.add_argument(
        "--artifacts-dir",
        help="Optional local directory to store the copied PDF, text, and JSON artifacts",
    )
    args = parser.parse_args()
    run_local(
        args.file_path,
        skip_bq=args.skip_bq,
        skip_gcs=args.skip_gcs,
        artifacts_root=args.artifacts_dir,
    )
