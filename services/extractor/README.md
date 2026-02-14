# Extractor Service

Python FastAPI microservice for PDF -> normalized biomarker extraction.

## Endpoints

- `GET /health` -> `{ "status": "ok" }`
- `POST /extract` (`multipart/form-data`)
  - `file`: PDF (required)
  - `userId`: string (optional passthrough)
  - `reportId`: string (optional passthrough)

Response shape:

```json
{
  "biomarkers": [
    {
      "name": "HbA1c",
      "value": 5.7,
      "unit": "%",
      "observedAt": "2026-02-14T00:00:00.000Z",
      "referenceLow": 4.0,
      "referenceHigh": 5.6
    }
  ],
  "meta": {
    "parser": "deterministic",
    "pages": 1,
    "confidence": 0.86,
    "warnings": []
  }
}
```

## Environment

- `EXTRACTOR_MAX_PDF_MB` (default: `10`)
- `EXTRACTOR_REQUEST_TIMEOUT_SEC` (default: `20`)
- `EXTRACTOR_LLM_FALLBACK_ENABLED` (default: `false`)
- `EXTRACTOR_LLM_PROVIDER` (`openai` or `anthropic`)
- `EXTRACTOR_LLM_MODEL`
- `EXTRACTOR_LLM_API_KEY`
- `EXTRACTOR_LLM_FALLBACK_CONFIDENCE_THRESHOLD` (default: `0.65`)
- `EXTRACTOR_LLM_TIMEOUT_SEC` (default: `20`)

## Exact Commands

Create venv:

```bash
cd services/extractor
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run server:

```bash
uvicorn extractor.app:app --host 0.0.0.0 --port 8001
```

Run tests:

```bash
pytest -q
```

## Notes

- PDF files are processed fully in memory and not stored on disk.
- Deterministic parsing is the default path.
- LLM fallback is optional and disabled by default.
