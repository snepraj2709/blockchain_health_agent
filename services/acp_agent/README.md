# ACP Agent Runner

Python service that triggers physical-health monitoring in `apps/api`.

Runtime modes:

- `LOCAL_AUTONOMOUS`: scheduled loop, no ACP credentials required.
- `ACP`: Virtuals ACP SDK callback mode for ACP task handling.

## Capabilities

- Scheduled monitoring loop: calls `POST /v1/users/{userId}/monitor/run`
- ACP operation handler: strict payload `{operation:"run_monitoring",userId,dryRun}`
- Optional status endpoints:
  - `GET /health`
  - `GET /status`

## Requirements

- Python `3.11+`

## Setup

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent/services/acp_agent
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Environment Variables

- `API_BASE_URL` default `http://localhost:4000`
- `USER_IDS` comma-separated UUID list
- `INTERVAL_SECONDS` default `86400`
- `REQUEST_TIMEOUT_SECONDS` default `15`
- `MAX_RETRIES` default `3`
- `RETRY_BACKOFF_SECONDS` default `2`
- `ACP_ENABLED` default `true`
- `ACP_ENV` `sandbox|mainnet` (default `sandbox`)
- `ACP_AGENT_NAME`
- `ACP_ENTITY_ID`
- `ACP_PRIVATE_KEY`
- `ACP_WALLET_ADDRESS`
- `ACP_KEYWORDS`
- `STATUS_HOST` / `STATUS_PORT`
- `LOG_LEVEL`

## Local Autonomous Mode

Run once:

```bash
python -m app.main --once
```

Run continuous loop:

```bash
python -m app.main
```

Run one user:

```bash
python -m app.main --once --mode local --user 11111111-1111-1111-1111-111111111111
```

## ACP Mode (Sandbox)

Uses official ACP Python SDK interfaces:

- `VirtualsACP`
- `ACPContractClientV2`
- `on_new_task(job, memo_to_sign)` callback

Start ACP mode:

```bash
python -m app.main --mode acp
```

If ACP credentials are missing, service deterministically falls back to local mode for standard runs. For priming, missing credentials cause a hard failure.

## ACP Register + Credential Steps

Follow official docs (no custom flow):

- Register Agent: https://whitepaper.virtuals.io/acp-product-resources/acp-dev-onboarding-guide/set-up-agent-profile/register-agent
- ACP onboarding: https://whitepaper.virtuals.io/acp-product-resources/acp-dev-onboarding-guide
- ACP SDK docs: https://whitepaper.virtuals.io/acp-product-resources/acp-dev-onboarding-guide/customize-agent/simulate-agent-with-code/acp-sdk/python

Set required credentials in environment:

- `ACP_ENTITY_ID`
- `ACP_PRIVATE_KEY`
- `ACP_WALLET_ADDRESS`
- `ACP_ENV=sandbox`

## ACP `run_monitoring` Operation Contract

Payload accepted from ACP job requirement:

```json
{
  "operation": "run_monitoring",
  "userId": "11111111-1111-1111-1111-111111111111",
  "dryRun": false
}
```

Behavior:

- `dryRun=true`: returns planned API request details only.
- `dryRun=false`: calls API monitor endpoint and returns monitor result JSON.

## ACP Discoverability Priming

Run one priming action (official SDK flow: browse agents + initiate one job via offering):

```bash
python -m app.main --mode acp --user 11111111-1111-1111-1111-111111111111 --acp-prime
```

Priming fails with clear error if:

- ACP credentials are missing
- No discoverable agents with job offerings are found for `ACP_KEYWORDS`

## Local Operation Self-Test

Dry-run path:

```bash
python -m app.main --invoke-run-monitoring --user 11111111-1111-1111-1111-111111111111 --dry-run
```

Live API call path:

```bash
python -m app.main --invoke-run-monitoring --user 11111111-1111-1111-1111-111111111111
```

## Network and Reachability Notes

- ACP SDK mode is outbound websocket/client driven.
- Basic ACP callback behavior does not require exposing a public HTTP callback endpoint from this service.
- For sandbox observability/demo access, a reverse proxy/domain (or short-lived tunnel) can still be used if needed.

## Tests

```bash
pytest -q
```

## End-to-End Manual Verification

1. Start stack:

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent
docker compose up -d --build
```

2. Upload report through API:

```bash
curl -X POST "http://localhost:4000/v1/reports/upload" \
  -F "userId=11111111-1111-1111-1111-111111111111" \
  -F "file=@/absolute/path/to/report.pdf;type=application/pdf"
```

3. Run monitor once via agent:

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent/services/acp_agent
source .venv/bin/activate
python -m app.main --once --mode local --user 11111111-1111-1111-1111-111111111111
```

4. Verify alerts:

```bash
curl "http://localhost:4000/v1/users/11111111-1111-1111-1111-111111111111/alerts"
```
