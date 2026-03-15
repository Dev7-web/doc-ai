# Document AI Ingestion Pipeline — Architecture & Implementation Guide

## 1. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        EVENT-DRIVEN PIPELINE                           │
│                                                                        │
│  ┌──────────┐   Eventarc    ┌───────────────┐   Document AI   ┌─────┐ │
│  │  GCS     │──────────────▶│  Cloud Run    │───────────────▶│ DAI  ││
│  │  Input   │  (finalize)   │  Function     │  (process)     │ API  ││
│  │  Bucket  │               │  (Python)     │◀───────────────│      ││
│  └──────────┘               └───────┬───────┘                └─────┘ │
│                                     │                                  │
│                          ┌──────────┴──────────┐                       │
│                          ▼                      ▼                      │
│                   ┌──────────┐          ┌──────────────┐               │
│                   │  GCS     │          │  BigQuery    │               │
│                   │  Output  │          │  (structured │               │
│                   │  (JSON)  │          │   fields)    │               │
│                   └──────────┘          └──────────────┘               │
│                                                                        │
│  ┌──────────────────────────────────────────────────────────┐          │
│  │  OBSERVABILITY: Cloud Logging → Error Reporting → Alerts │          │
│  └──────────────────────────────────────────────────────────┘          │
└─────────────────────────────────────────────────────────────────────────┘
```

### Data Flow (Step-by-Step)

1. A document (PDF/TIFF/image) lands in the **GCS Input Bucket**.
2. **Eventarc** fires an `google.cloud.storage.object.v1.finalized` event.
3. A **Cloud Run Function (2nd gen)** receives the event.
4. The function calls **Document AI** to process the document.
5. The raw Document AI JSON response is written to the **GCS Output Bucket**.
6. Extracted structured fields are inserted into **BigQuery**.
7. Errors go to **Cloud Logging** and **Dead Letter** storage for retry.

---

## 2. GCP Services Required

| Service               | Purpose                                      | Pricing Tier     |
|----------------------|----------------------------------------------|------------------|
| Cloud Storage (x2)   | Input bucket + Output bucket for JSON         | Standard          |
| Document AI           | OCR / form / invoice / custom parsing         | Pay-per-page      |
| Cloud Run Functions   | Event-driven compute (2nd gen)                | Per-invocation    |
| Eventarc              | GCS → Cloud Run event routing                 | Standard          |
| BigQuery              | Structured field storage + analytics          | On-demand         |
| Pub/Sub               | Required for direct Cloud Storage Eventarc delivery | Standard      |
| Secret Manager        | (optional) API keys, config                   | Free tier exists   |
| Artifact Registry     | Container images for Cloud Run Functions      | Standard          |
| Cloud Logging         | Centralized logs                              | Free ingestion    |
| Cloud Error Reporting | Automated error grouping + alerts             | Free              |

---

## 3. IAM & Service Account Plan

### Service Accounts

| Account Name                  | Purpose                    | Roles                                                       |
|------------------------------|----------------------------|-------------------------------------------------------------|
| `docai-pipeline-sa`          | Cloud Run Function runtime | `roles/documentai.apiUser`                                   |
|                               |                            | `roles/storage.objectViewer` (input bucket)                  |
|                               |                            | `roles/storage.objectCreator` (output bucket)                |
|                               |                            | `roles/bigquery.dataEditor`                                  |
|                               |                            | `roles/logging.logWriter`                                    |
| `docai-eventarc-sa`          | Eventarc trigger identity  | `roles/run.invoker`                                          |
|                               |                            | `roles/eventarc.eventReceiver`                               |
| Default Compute SA (disable) | Do NOT use for production  | Remove `roles/editor` — principle of least privilege         |

### IAM Setup Commands

```bash
PROJECT_ID="your-project-id"
REGION="us-central1"

# Create runtime service account
gcloud iam service-accounts create docai-pipeline-sa \
  --display-name="Document AI Pipeline Runtime"

# Grant roles
SA_EMAIL="docai-pipeline-sa@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/documentai.apiUser"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/storage.objectViewer"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/storage.objectCreator"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/bigquery.dataEditor"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/logging.logWriter"

# Create Eventarc trigger service account
gcloud iam service-accounts create docai-eventarc-sa \
  --display-name="Eventarc Trigger for DocAI Pipeline"

TRIGGER_SA="docai-eventarc-sa@${PROJECT_ID}.iam.gserviceaccount.com"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${TRIGGER_SA}" \
  --role="roles/run.invoker"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${TRIGGER_SA}" \
  --role="roles/eventarc.eventReceiver"

PROJECT_NUMBER="$(gcloud projects describe "${PROJECT_ID}" --format="value(projectNumber)")"
GCS_SERVICE_AGENT="service-${PROJECT_NUMBER}@gs-project-accounts.iam.gserviceaccount.com"

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:${GCS_SERVICE_AGENT}" \
  --role="roles/pubsub.publisher"
```

---

## 4. Local Setup Steps

### Prerequisites
- Python 3.11+
- VS Code with Python, Cloud Code, and Pylance extensions
- Google Cloud SDK (`gcloud`) installed and authenticated
- Docker Desktop (for container testing)

### Local Environment Setup

```bash
# 1. Clone / initialize project
cd docai-pipeline
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Authenticate for local development
gcloud auth application-default login
gcloud config set project YOUR_PROJECT_ID

# 4. Create a Document AI processor in the Console
#    Console → Document AI → Create Processor → Choose type
#    Note the PROCESSOR_ID and LOCATION

# 5. Set environment variables (create .env file)
cp .env.example .env
# Edit .env with your values

# 6. Run unit tests locally
pytest tests/ -v

# 7. Test the processing function locally
python -m src.local_test
```

---

## 5. Project Structure & Code Modules

```
docai-pipeline/
├── src/
│   ├── __init__.py
│   ├── main.py              # Cloud Function entry point
│   ├── processor.py          # Document AI processing logic
│   ├── storage.py            # GCS read/write helpers
│   ├── bigquery_writer.py    # BigQuery insert logic
│   ├── field_extractor.py    # Extract structured fields from DAI response
│   ├── config.py             # Configuration / env vars
│   └── local_test.py         # Local testing harness
├── tests/
│   ├── __init__.py
│   ├── test_processor.py
│   ├── test_field_extractor.py
│   ├── test_bigquery_writer.py
│   └── fixtures/
│       └── sample_dai_response.json
├── infra/
│   ├── deploy.sh             # Deployment script
│   ├── setup_gcp.sh          # One-time GCP resource creation
│   └── terraform/            # (optional) IaC
├── docs/
│   └── ARCHITECTURE_GUIDE.md
├── .env.example
├── .gcloudignore
├── requirements.txt
└── README.md
```

---

## 6. Step-by-Step Implementation Plan

### Phase 1 — Local Development (Days 1–3)
1. Create GCP project, enable APIs (Document AI, Cloud Functions, BigQuery, Storage).
2. Create a Document AI processor via Console (start with a prebuilt type).
3. Set up local Python environment, install deps.
4. Build `config.py` — centralized env-var loading.
5. Build `processor.py` — call Document AI synchronously.
6. Build `field_extractor.py` — parse Document AI response into flat dict.
7. Build `storage.py` — read from GCS, write JSON to GCS.
8. Build `bigquery_writer.py` — insert rows to BQ.
9. Write unit tests with mocked Document AI responses.
10. Run `local_test.py` against a real file + real Document AI API.

### Phase 2 — Cloud Deployment (Days 4–5)
11. Create GCS buckets (input + output).
12. Create BigQuery dataset + table with schema matching extracted fields.
13. Create service accounts and bind IAM roles.
14. Build `main.py` — Cloud Function entry point with CloudEvent handling.
15. Deploy Cloud Run Function (2nd gen).
16. Create Eventarc trigger (GCS finalize → function).
17. Upload a test document to the input bucket and verify end-to-end.

### Phase 3 — Production Hardening (Days 6–7)
18. Add structured logging (JSON) with correlation IDs.
19. Add dead-letter handling (failed docs → error bucket).
20. Add retry logic with exponential backoff.
21. Set up Cloud Monitoring alerts (error rate, latency, quota).
22. Add input validation (file type, size limits).
23. Write integration tests.
24. Document runbook for on-call.

---

## 7. Testing Plan

| Level          | What                                  | Tool / Approach                       |
|----------------|---------------------------------------|---------------------------------------|
| Unit           | field_extractor, bigquery_writer      | pytest + mock Document AI responses   |
| Integration    | processor.py against real DAI API     | pytest + real GCP credentials          |
| Local E2E      | local_test.py full pipeline           | Real file → DAI → local JSON + BQ     |
| Cloud E2E      | Upload to GCS, verify BQ row          | gcloud + bq CLI verification           |
| Load           | Batch upload 100 docs                 | gsutil cp, monitor function scaling    |
| Failure        | Upload corrupt file, oversized file   | Verify error logging + dead letter     |

---

## 8. Common Mistakes & How to Avoid Them

| Mistake | Impact | Fix |
|---------|--------|-----|
| Using Document AI `batchProcess` for single docs | Unnecessary complexity + async overhead | Use `processDocument` (sync) for single docs under 20 pages |
| Not granting `roles/pubsub.publisher` to the Cloud Storage service agent | Eventarc trigger never receives storage events | Grant the role during setup and keep the bucket in the same region as the trigger |
| Deploying with default compute SA | Over-privileged, security risk | Always use a dedicated SA with least-privilege roles |
| Not handling Document AI quota (600 req/min default) | 429 errors under load | Implement exponential backoff + request quota increase |
| Storing raw DAI response without the source filename | Cannot trace output back to input | Always include source metadata in the output JSON |
| BigQuery schema mismatch on deploy | Insert failures | Version your BQ schema, use NULLABLE fields, validate before insert |
| Not setting function timeout | Default 60s may be too short for large docs | Set `--timeout=300` (5 min) for Cloud Run Functions |
| Processing non-document files (e.g., .DS_Store) | Wasted API calls + errors | Filter by file extension in the function entry point |
| Forgetting `--gen2` flag on deploy | Deploys as 1st gen (no Eventarc) | Always use `--gen2` for Cloud Run Functions |
| Not setting memory limit | OOM on large documents | Use `--memory=1Gi` or higher based on doc size |

---

## 9. Production Hardening Checklist

- [ ] **Idempotency** — Function can safely reprocess the same file (upsert, not duplicate)
- [ ] **Dead letter queue** — Failed documents copied to `gs://bucket/dead-letter/` with error metadata
- [ ] **Structured logging** — JSON logs with `trace_id`, `file_name`, `processing_time_ms`
- [ ] **Input validation** — Reject files > 20MB, non-PDF/TIFF/image types
- [ ] **Timeout config** — Cloud Run Function timeout set to 300s+
- [ ] **Memory config** — At least 1Gi, 2Gi for large documents
- [ ] **Concurrency limit** — Set `--max-instances` to prevent quota exhaustion
- [ ] **Retry policy** — Eventarc retry with max attempts, dead-letter on final failure
- [ ] **Monitoring alerts** — Error rate > 5%, latency p95 > 30s, quota usage > 80%
- [ ] **Secret management** — No hardcoded credentials, use env vars or Secret Manager
- [ ] **VPC connector** — (if needed) Private networking for BigQuery/internal services
- [ ] **Schema evolution** — BigQuery table uses NULLABLE fields, new fields added as columns
- [ ] **Cost controls** — Budget alerts, max-instances cap, Document AI quota monitoring
- [ ] **Backup/DR** — GCS versioning enabled on output bucket, BQ snapshots scheduled
- [ ] **Runbook** — Documented steps for common failure scenarios
