#!/usr/bin/env bash
# deploy.sh — Deploy the Cloud Run Function and create the Eventarc trigger.
set -euo pipefail

# ── Configuration ─────────────────────────────────────────────────────
PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID}"
REGION="${GCP_REGION:-us-central1}"
FUNCTION_NAME="docai-ingest"
INPUT_BUCKET="${INPUT_BUCKET:?Set INPUT_BUCKET}"
OUTPUT_BUCKET="${OUTPUT_BUCKET:?Set OUTPUT_BUCKET}"
SA_EMAIL="docai-pipeline-sa@${PROJECT_ID}.iam.gserviceaccount.com"
TRIGGER_SA_EMAIL="docai-eventarc-sa@${PROJECT_ID}.iam.gserviceaccount.com"

echo "=== Deploying ${FUNCTION_NAME} to ${REGION} ==="

# ── Deploy Cloud Run Function (2nd gen) ──────────────────────────────
gcloud functions deploy "${FUNCTION_NAME}" \
  --gen2 \
  --region="${REGION}" \
  --runtime=python312 \
  --source=backend \
  --entry-point=process_document \
  --trigger-http \
  --no-allow-unauthenticated \
  --service-account="${SA_EMAIL}" \
  --memory=1Gi \
  --timeout=300s \
  --max-instances=10 \
  --min-instances=0 \
  --set-env-vars="GCP_PROJECT_ID=${PROJECT_ID},\
GCP_REGION=${REGION},\
DOCAI_LOCATION=${DOCAI_LOCATION:-us},\
DOCAI_PROCESSOR_ID=${DOCAI_PROCESSOR_ID:?Set DOCAI_PROCESSOR_ID},\
DOCAI_PROCESSOR_VERSION=${DOCAI_PROCESSOR_VERSION:-rc},\
INPUT_BUCKET=${INPUT_BUCKET},\
OUTPUT_BUCKET=${OUTPUT_BUCKET},\
BQ_DATASET=${BQ_DATASET:-document_ai},\
BQ_TABLE=${BQ_TABLE:-extracted_fields}" \
  --project="${PROJECT_ID}"

echo "Function deployed."

# ── Create Eventarc Trigger ──────────────────────────────────────────
TRIGGER_NAME="docai-gcs-trigger"

# Delete existing trigger if present (for redeployment)
gcloud eventarc triggers delete "${TRIGGER_NAME}" \
  --location="${REGION}" \
  --project="${PROJECT_ID}" \
  --quiet 2>/dev/null || true

gcloud eventarc triggers create "${TRIGGER_NAME}" \
  --location="${REGION}" \
  --destination-run-service="${FUNCTION_NAME}" \
  --destination-run-region="${REGION}" \
  --event-filters="type=google.cloud.storage.object.v1.finalized" \
  --event-filters="bucket=${INPUT_BUCKET}" \
  --service-account="${TRIGGER_SA_EMAIL}" \
  --project="${PROJECT_ID}"

echo "Eventarc trigger created."

echo ""
echo "=== Deployment Complete ==="
echo "  Function:  ${FUNCTION_NAME}"
echo "  Trigger:   ${TRIGGER_NAME}"
echo "  Watching:  gs://${INPUT_BUCKET}"
echo ""
echo "Test with:"
echo "  gsutil cp sample.pdf gs://${INPUT_BUCKET}/test/"
echo "  # Then check: gs://${OUTPUT_BUCKET}/processed/"
echo "  # And BigQuery: SELECT * FROM \`${PROJECT_ID}.${BQ_DATASET:-document_ai}.${BQ_TABLE:-extracted_fields}\` ORDER BY processed_at DESC LIMIT 5"
