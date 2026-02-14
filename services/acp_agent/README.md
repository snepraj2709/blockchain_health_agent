# ACP Agent Runner

Python service that autonomously triggers physical health monitoring in `apps/api`.

- Mode 1: `LOCAL_AUTONOMOUS` (default fallback)
- Mode 2: `ACP` (official `virtuals-acp` callback wiring)

## Folder Structure

- `app/config.py`: environment and runtime mode resolution
- `app/http_client.py`: monitor API client + retry policy
- `app/monitor_loop.py`: scheduled monitoring loop + in-memory status cache
- `app/acp_server.py`: ACP SDK integration + `run_monitoring` operation handler
- `app/main.py`: CLI entrypoint and optional status server

## Requirements

- Python `3.11+`

## Setup

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent/services/acp_agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Environment Variables

`services/acp_agent/.env.example` includes all supported vars:

- `API_BASE_URL` (default `http://localhost:4000`)
- `USER_IDS` (comma-separated UUIDs)
- `INTERVAL_SECONDS`
- `REQUEST_TIMEOUT_SECONDS`
- `MAX_RETRIES`
- `RETRY_BACKOFF_SECONDS`
- `ACP_ENABLED`
- `ACP_ENV` (`sandbox` or `mainnet`)
- `ACP_AGENT_NAME`
- `ACP_ENTITY_ID`
- `ACP_PRIVATE_KEY`
- `ACP_WALLET_ADDRESS`
- `ACP_KEYWORDS`
- `STATUS_HOST`
- `STATUS_PORT`
- `LOG_LEVEL`

## Run Local Autonomous Mode (No ACP Credentials Needed)

Run once:

```bash
python -m app.main --once
```

Run continuously:

```bash
python -m app.main
```

Run one specific user:

```bash
python -m app.main --once --user 11111111-1111-1111-1111-111111111111 --mode local
```

## ACP Mode (Sandbox Ready)

ACP mode uses official SDK interfaces:

- `VirtualsACP`
- `ACPContractClientV2`
- `on_new_task(job, memo_to_sign)`

Set these required ACP vars:

- `ACP_ENTITY_ID`
- `ACP_PRIVATE_KEY`
- `ACP_WALLET_ADDRESS`

Then run:

```bash
python -m app.main --mode acp
```

If ACP credentials are missing or invalid, the service automatically falls back to `LOCAL_AUTONOMOUS` mode without crashing.

Sandbox prerequisites (manual):

- Register/wallet onboarding in Virtuals ACP portal and builder docs
- Keep credentials in `.env`

References:

- [ACP onboarding guide](https://whitepaper.virtuals.io/acp-product-resources/acp-dev-onboarding-guide)
- [ACP Python SDK](https://whitepaper.virtuals.io/acp-product-resources/acp-dev-onboarding-guide/customize-agent/simulate-agent-with-code/acp-sdk/python)

## Local ACP Operation Self-Test

Dry-run (no API call):

```bash
python -m app.main --invoke-run-monitoring --user 11111111-1111-1111-1111-111111111111 --dry-run
```

Live call:

```bash
python -m app.main --invoke-run-monitoring --user 11111111-1111-1111-1111-111111111111
```

Expected strict payload shape used internally and for ACP jobs:

```json
{
  "operation": "run_monitoring",
  "userId": "11111111-1111-1111-1111-111111111111",
  "dryRun": false
}
```

## Optional Status Endpoints

When running, local status endpoints are served on `STATUS_PORT` (default `8010`):

- `GET /health` -> `{ "status": "ok" }`
- `GET /status` -> mode + last cycle summary + per-user last results

## Run Tests

```bash
pytest -q
```

## End-to-End Manual Verification

1. Start Postgres:

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent
docker compose up -d db
```

2. Start extractor:

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent/services/extractor
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn extractor.app:app --host 0.0.0.0 --port 8001
```

3. Start API:

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent
npm install
npm run migrate:up
npm run api:dev
```

4. Upload a PDF report:

```bash
curl -X POST "http://localhost:4000/v1/reports/upload" \
  -F "userId=11111111-1111-1111-1111-111111111111" \
  -F "file=@/absolute/path/to/report.pdf;type=application/pdf"
```

5. Run ACP agent once:

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent/services/acp_agent
source .venv/bin/activate
python -m app.main --once --mode local --user 11111111-1111-1111-1111-111111111111
```

6. Verify alerts:

```bash
curl "http://localhost:4000/v1/users/11111111-1111-1111-1111-111111111111/alerts"
```
