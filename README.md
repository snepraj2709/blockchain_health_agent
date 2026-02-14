# health-agent

Monorepo for deterministic physical-health report ingestion, biomarker monitoring, and alerting.

## Services

- `apps/api`: Fastify + TypeScript API with PostgreSQL
- `packages/shared`: shared Zod schemas/types
- `services/extractor`: Python FastAPI PDF -> normalized biomarkers
- `services/acp_agent`: Python runner for local autonomous monitoring and Virtuals ACP mode

## Local Run (One Command)

Prerequisites:

- Docker + Docker Compose

Start full stack:

```bash
docker compose up --build
```

Or with Makefile:

```bash
make up
```

Stop and remove volumes:

```bash
make down
```

Tail service logs:

```bash
make logs
```

## Health Endpoints

- API: `http://localhost:4000/health`
- Extractor: `http://localhost:8001/health`
- ACP Agent: `http://localhost:8010/health`

## End-to-End Demo

1. Pick a user UUID:

```bash
export USER_ID="11111111-1111-1111-1111-111111111111"
```

2. Upload a PDF report:

```bash
curl -X POST "http://localhost:4000/v1/reports/upload" \
  -F "userId=${USER_ID}" \
  -F "file=@/absolute/path/to/report.pdf;type=application/pdf"
```

3. Fetch biomarkers:

```bash
curl "http://localhost:4000/v1/users/${USER_ID}/biomarkers"
```

4. Run monitoring:

```bash
curl -X POST "http://localhost:4000/v1/users/${USER_ID}/monitor/run"
```

5. Fetch alerts:

```bash
curl "http://localhost:4000/v1/users/${USER_ID}/alerts"
```

## Deterministic Smoke Test

```bash
./scripts/smoke_test.sh
```

This script boots the stack, uploads a synthetic PDF, runs monitoring, and asserts alerts are created.

## Production Deployment

Use the production compose file:

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

Full VPS instructions:

- `docs/DEPLOYMENT.md`

Production env template:

- `.env.example.prod`

## Virtuals ACP Setup

ACP setup and verification checklist:

- `docs/VIRTUALS_ACP_SETUP.md`

ACP agent service details:

- `services/acp_agent/README.md`

## CI

GitHub Actions workflow:

- `.github/workflows/ci.yml`

Runs:

- Node typecheck/lint/test
- Extractor pytest
- ACP agent pytest
- Compose image builds

## Useful Commands

Run Node checks locally:

```bash
npm run typecheck
npm test
```

Run Python tests:

```bash
cd services/extractor && pytest -q
cd services/acp_agent && pytest -q
```

## Known Limitations

- No automatic cross-unit conversion for biomarkers.
- Out-of-range checks rely on report-provided reference ranges.
- Monitoring and alerting logic is deterministic rule-based (no LLM).
