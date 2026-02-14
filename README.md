# health-agent

Production-oriented monorepo for a health biomarker API.

## Structure

- `apps/api`: Fastify + TypeScript API with PostgreSQL persistence
- `packages/shared`: Shared Zod schemas and biomarker domain types
- `services/extractor`: Python FastAPI PDF -> biomarkers extractor service
- `services/acp_agent`: Python ACP/local autonomous monitoring agent runner

## Prerequisites

- Node.js 20+
- npm 10+
- Docker + Docker Compose

## Environment

```bash
cp .env.example .env
```

## Exact Commands

Start db:

```bash
docker compose up -d db
```

Set API environment (extractor URL):

```bash
cp .env.example .env
# Ensure this is set in .env:
# EXTRACTOR_BASE_URL=http://localhost:8001
```

Install dependencies:

```bash
npm install
```

Run migrations:

```bash
npm run migrate:up
```

Start extractor locally on port `8001`:

```bash
cd services/extractor
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn extractor.app:app --host 0.0.0.0 --port 8001
```

Start api:

```bash
npm run api:dev
```

Run ACP agent once (local autonomous):

```bash
cd services/acp_agent && python -m app.main --once --mode local --user 11111111-1111-1111-1111-111111111111
```

Sample upload through API (API calls extractor):

```bash
curl -X POST "http://localhost:4000/v1/reports/upload" \
  -F "userId=11111111-1111-1111-1111-111111111111" \
  -F "file=@/absolute/path/to/report.pdf;type=application/pdf"
```

Run tests:

```bash
npm test
```

Run extractor tests:

```bash
cd services/extractor
source .venv/bin/activate
pytest -q
```

For ACP agent setup and ACP mode instructions, see:

- `services/acp_agent/README.md`

Stop local stack:

```bash
docker compose down
```

## API Endpoints

- `POST /v1/reports/upload` (multipart: `userId`, `file` as PDF)
- `GET /v1/users/:userId/biomarkers?name=HbA1c`
- `GET /v1/users/:userId/alerts`
- `POST /v1/users/:userId/monitor/run`

## Run Monitoring Manually

```bash
curl -X POST http://localhost:4000/v1/users/{userId}/monitor/run
```

Example response:

```json
{
  "evaluatedBiomarkers": 3,
  "alertsCreated": 2,
  "alertsSkippedAsDuplicate": 1
}
```
