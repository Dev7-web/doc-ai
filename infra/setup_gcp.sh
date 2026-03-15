#!/usr/bin/env bash
# setup_gcp.sh — One-time GCP resource creation.
# Run this ONCE to set up buckets, BQ, service accounts, and enable APIs.
set -euo pipefail

# ── Configuration (edit these) ────────────────────────────────────────
PROJECT_ID="${GCP_PROJECT_ID:?Set GCP_PROJECT_ID}"
REGION="${GCP_REGION:-us-central1}"
DOCAI_LOCATION="${DOCAI_LOCATION:-us}"
INPUT_BUCKET="${INPUT_BUCKET:?Set INPUT_BUCKET}"
OUTPUT_BUCKET="${OUTPUT_BUCKET:?Set OUTPUT_BUCKET}"
BQ_DATASET="${BQ_DATASET:-document_ai}"

echo "=== Setting up GCP resources for project: ${PROJECT_ID} ==="

# ── Enable APIs ───────────────────────────────────────────────────────
echo "Enabling APIs..."
gcloud services enable \
  documentai.googleapis.com \
  cloudfunctions.googleapis.com \
  run.googleapis.com \
  eventarc.googleapis.com \
  pubsub.googleapis.com \
  cloudbuild.googleapis.com \
  storage.googleapis.com \
  bigquery.googleapis.com \
  logging.googleapis.com \
  --project="${PROJECT_ID}"

# ── Create GCS Buckets ───────────────────────────────────────────────
echo "Creating GCS buckets..."
gsutil mb -p "${PROJECT_ID}" -l "${REGION}" -b on "gs://${INPUT_BUCKET}" 2>/dev/null || echo "  Input bucket exists"
gsutil mb -p "${PROJECT_ID}" -l "${REGION}" -b on "gs://${OUTPUT_BUCKET}" 2>/dev/null || echo "  Output bucket exists"

# Enable versioning on output bucket
gsutil versioning set on "gs://${OUTPUT_BUCKET}"

# ── Create BigQuery Dataset ──────────────────────────────────────────
echo "Creating BigQuery dataset..."
bq mk --dataset --location="${REGION}" "${PROJECT_ID}:${BQ_DATASET}" 2>/dev/null || echo "  Dataset exists"

# ── Create Service Accounts ──────────────────────────────────────────
echo "Creating service accounts..."
SA_NAME="docai-pipeline-sa"
SA_EMAIL="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud iam service-accounts create "${SA_NAME}" \
  --display-name="Document AI Pipeline Runtime" \
  --project="${PROJECT_ID}" 2>/dev/null || echo "  Runtime SA exists"

TRIGGER_SA_NAME="docai-eventarc-sa"
TRIGGER_SA_EMAIL="${TRIGGER_SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud iam service-accounts create "${TRIGGER_SA_NAME}" \
  --display-name="Eventarc Trigger for DocAI Pipeline" \
  --project="${PROJECT_ID}" 2>/dev/null || echo "  Trigger SA exists"

# ── Bind IAM Roles ───────────────────────────────────────────────────
echo "Binding IAM roles..."
ROLES=(
  "roles/documentai.apiUser"
  "roles/storage.objectViewer"
  "roles/storage.objectCreator"
  "roles/bigquery.dataEditor"
  "roles/logging.logWriter"
)
for ROLE in "${ROLES[@]}"; do
  gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
    --member="serviceAccount:${SA_EMAIL}" \
    --role="${ROLE}" \
    --condition=None \
    --quiet
done

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${TRIGGER_SA_EMAIL}" \
  --role="roles/run.invoker" --condition=None --quiet

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${TRIGGER_SA_EMAIL}" \
  --role="roles/eventarc.eventReceiver" --condition=None --quiet

# ── Allow Cloud Storage to publish direct events to Eventarc ──────────
echo "Granting Pub/Sub Publisher to the Cloud Storage service agent..."
PROJECT_NUMBER="$(gcloud projects describe "${PROJECT_ID}" --format="value(projectNumber)")"
GCS_SERVICE_AGENT="service-${PROJECT_NUMBER}@gs-project-accounts.iam.gserviceaccount.com"

gcloud projects add-iam-policy-binding "${PROJECT_ID}" \
  --member="serviceAccount:${GCS_SERVICE_AGENT}" \
  --role="roles/pubsub.publisher" \
  --condition=None \
  --quiet

# ── Notes for direct Cloud Storage events ─────────────────────────────
echo ""
echo "Direct Cloud Storage Eventarc triggers do not require Cloud Audit Logs."
echo "Keep the input bucket in the same region as the Eventarc trigger and function."
echo ""

echo "=== Setup complete ==="
echo "  Runtime SA:  ${SA_EMAIL}"
echo "  Trigger SA:  ${TRIGGER_SA_EMAIL}"
echo "  GCS Agent:   ${GCS_SERVICE_AGENT}"
echo "  Input:       gs://${INPUT_BUCKET}"
echo "  Output:      gs://${OUTPUT_BUCKET}"
echo "  BigQuery:    ${PROJECT_ID}:${BQ_DATASET}"
