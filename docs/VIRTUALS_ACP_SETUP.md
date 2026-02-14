# Virtuals ACP Setup Checklist

Use this checklist to run `services/acp_agent` in Virtuals ACP sandbox mode.

Official references:

- ACP overview: https://whitepaper.virtuals.io/about-virtuals/agent-commerce-protocol-acp
- ACP onboarding: https://whitepaper.virtuals.io/acp-product-resources/acp-dev-onboarding-guide
- Register agent: https://whitepaper.virtuals.io/acp-product-resources/acp-dev-onboarding-guide/set-up-agent-profile/register-agent
- ACP Python SDK: https://whitepaper.virtuals.io/acp-product-resources/acp-dev-onboarding-guide/customize-agent/simulate-agent-with-code/acp-sdk/python
- ACP v2: https://whitepaper.virtuals.io/acp-product-resources/introducing-acp-v2

## 1. Register agent in Virtuals

1. Complete agent registration in ACP UI per the register-agent doc.
2. Complete wallet/entity setup required by ACP onboarding.
3. Collect required runtime values:
   - `ACP_ENTITY_ID`
   - `ACP_PRIVATE_KEY`
   - `ACP_WALLET_ADDRESS`

## 2. Configure environment

In root `.env` (or your deployment env):

- `ACP_ENABLED=true`
- `ACP_ENV=sandbox`
- `ACP_ENTITY_ID=<your_entity_id>`
- `ACP_PRIVATE_KEY=<your_private_key>`
- `ACP_WALLET_ADDRESS=<your_wallet_address>`
- `ACP_AGENT_NAME=health-monitor-agent`
- `ACP_KEYWORDS=health,monitoring,diagnostics`
- `ACP_AGENT_USER_IDS=<comma separated UUID list>`

## 3. Run ACP agent

Local (venv):

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent/services/acp_agent
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main --mode acp
```

Compose:

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent
docker compose up -d --build acp_agent api extractor db
```

## 4. Prime discoverability (sandbox)

ACP discovery often requires initial activity. Run priming once:

```bash
cd /Users/snehaprajapati/Desktop/Sneha_Develop/blockchain_health_agent/services/acp_agent
source .venv/bin/activate
python -m app.main --mode acp --user 11111111-1111-1111-1111-111111111111 --acp-prime
```

What this does:

- Uses official SDK client
- Browses agents by keyword (`ACP_KEYWORDS`)
- Picks first agent with job offering
- Initiates one minimal ACP job with requirement payload:
  `{ "operation": "run_monitoring", "userId": "...", "dryRun": true }`

## 5. Verify operation path

1. Keep ACP agent running.
2. Trigger ACP `run_monitoring` through ACP job flow.
3. Verify logs show request accepted and delivery result.
4. Confirm API response payload includes:
   - `evaluatedBiomarkers`
   - `alertsCreated`
   - `alertsSkippedAsDuplicate`

## 6. Runtime checklist

- [ ] Agent registered in ACP UI
- [ ] Wallet/entity credentials configured
- [ ] ACP agent process running (`--mode acp`)
- [ ] Priming command succeeds (`--acp-prime`)
- [ ] ACP invocation returns operation output
- [ ] Logs confirm ACP task handling and delivery
- [ ] Agent appears in sandbox listings (post-prime, if required)
