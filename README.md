# Document AI Workbench

A modular full-stack document processing app built around Google Document AI.

The repo now has two primary applications:

- `frontend/` — a React + Vite + TypeScript dashboard for uploading documents and inspecting artifacts
- `backend/` — a FastAPI service with modular routes/controllers/services plus a shared Cloud Function entry point

## Architecture

The app supports two processing paths that share the same backend core:

1. **Full-stack local/API flow**
   - Upload a PDF from the frontend
   - Backend processes it with Document AI
   - Backend stores the original file, extracted text, structured fields, and raw JSON locally
   - Frontend lets you inspect all of those artifacts in one workspace

2. **Event-driven cloud flow**
   - Upload a PDF to the GCS input bucket
   - Eventarc triggers the Cloud Function
   - The backend Cloud Function uses the same Document AI core
   - Raw JSON goes to GCS and structured fields go to BigQuery

`FastAPI + React/Vite` was chosen deliberately here because the original pipeline was already Python-based. This adds a modern UI without rewriting the processing layer in another language.

## Folder Structure

```text
docai-pipeline/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── dependencies.py
│   │   │   └── routes/
│   │   │       ├── documents.py
│   │   │       └── health.py
│   │   ├── cloud_function/
│   │   │   └── handler.py
│   │   ├── config/
│   │   │   └── settings.py
│   │   ├── controllers/
│   │   │   ├── document_controller.py
│   │   │   └── health_controller.py
│   │   ├── core/
│   │   │   ├── bigquery_writer.py
│   │   │   ├── config.py
│   │   │   ├── field_extractor.py
│   │   │   ├── gcs_storage.py
│   │   │   └── processor.py
│   │   ├── models/
│   │   │   └── document.py
│   │   ├── services/
│   │   │   ├── document_pipeline_service.py
│   │   │   ├── document_query_service.py
│   │   │   └── local_storage_service.py
│   │   ├── utils/
│   │   │   └── file_utils.py
│   │   └── main.py
│   ├── tests/
│   │   └── test_api_smoke.py
│   ├── .env.example
│   ├── .gcloudignore
│   ├── main.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── common/
│   │   │   ├── dashboard/
│   │   │   ├── documents/
│   │   │   └── upload/
│   │   ├── pages/
│   │   │   └── DashboardPage.tsx
│   │   ├── services/
│   │   │   ├── api.ts
│   │   │   └── documents.ts
│   │   ├── styles/
│   │   │   ├── global.css
│   │   │   └── variables.css
│   │   ├── types/
│   │   │   └── document.ts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── .env.example
│   ├── index.html
│   ├── package.json
│   └── vite.config.ts
├── docs/
├── infra/
│   ├── deploy.sh
│   └── setup_gcp.sh
├── src/              # legacy pipeline modules retained for backward compatibility
├── tests/            # legacy tests retained for backward compatibility
└── README.md
```

## Backend Setup

```powershell
cd backend
copy .env.example .env
..\.venv\Scripts\python -m pip install -r requirements.txt
..\.venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Use these minimum backend env vars for upload processing:

```env
GCP_PROJECT_ID=your-project-id
DOCAI_LOCATION=us
DOCAI_PROCESSOR_ID=your-processor-id
DOCAI_PROCESSOR_VERSION=rc
ENABLE_GCS_EXPORT=false
ENABLE_BIGQUERY_EXPORT=false
```

Optional backend env vars:

- `OUTPUT_BUCKET` when `ENABLE_GCS_EXPORT=true`
- `BQ_DATASET` and `BQ_TABLE` when `ENABLE_BIGQUERY_EXPORT=true`
- `LOCAL_STORAGE_DIR` to change where processed files are saved locally

## Frontend Setup

```powershell
cd frontend
copy .env.example .env
npm install
npm run dev
```

Frontend runs on `http://localhost:5173` and proxies `/api/*` to `http://localhost:8000`.

## Run Order

1. Start backend:

```powershell
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

2. Start frontend:

```powershell
cd frontend
npm run dev
```

3. Open:

```text
http://localhost:5173
```

## What You Can See In The UI

After uploading a document in the frontend:

- Original PDF preview
- Extracted text
- Raw Document AI JSON
- Structured fields
- Local artifact paths
- Optional GCS/BigQuery export status

## Local Artifact Storage

Processed files are stored under:

```text
backend/storage/documents/<document-id>/
```

Each workspace contains:

- original uploaded file
- `extracted_text.txt`
- `document_ai_response.json`
- `structured_fields.json`
- `metadata.json`

## Cloud Deployment

The event-driven Cloud Function is now deployed from `backend/`:

```bash
source backend/.env
bash infra/setup_gcp.sh
bash infra/deploy.sh
```

`infra/deploy.sh` now uses `--source=backend` so the Cloud Function runs the new modular backend package.

## Verification

Verified locally:

- Root legacy tests: `16 passed`
- Backend API smoke tests: `2 passed`
- Frontend production build: `npm run build`

## Assumptions

- FastAPI is the preferred backend framework because the processing logic is already Python
- React + Vite is the preferred frontend stack because it keeps the UI separate and lightweight
- The frontend is focused on a single dashboard workflow rather than multiple pages because the main use case is upload → inspect → review
