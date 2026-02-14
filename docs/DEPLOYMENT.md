# Deployment Guide (Single VPS)

This guide deploys `health-agent` on Ubuntu 22.04 using Docker Compose.

## 1. Provision server

- Ubuntu 22.04 LTS
- At least 2 vCPU / 4 GB RAM recommended
- Open inbound port for API (`4000` by default) and SSH (`22`)

## 2. Install Docker + Compose

```bash
sudo apt update
sudo apt install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"
```

Log out/in once after adding the docker group.

## 3. Deploy code

```bash
git clone <YOUR_REPO_URL> /opt/health-agent
cd /opt/health-agent
```

Or pull latest updates:

```bash
cd /opt/health-agent
git pull
```

## 4. Configure environment

```bash
cp .env.example.prod .env
```

Edit `.env` and set at minimum:

- `POSTGRES_PASSWORD`
- `DATABASE_URL`
- `API_PORT`
- `ACP_AGENT_USER_IDS`
- ACP credentials if ACP mode is desired (`ACP_ENTITY_ID`, `ACP_PRIVATE_KEY`, `ACP_WALLET_ADDRESS`)

## 5. Start production stack

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

## 6. Verify services

```bash
curl http://127.0.0.1:${API_PORT:-4000}/health
```

Check container health/status:

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f api extractor acp_agent
```

## 7. Operational basics

Restart services:

```bash
docker compose -f docker-compose.prod.yml restart
```

Pull new code and redeploy:

```bash
git pull
docker compose -f docker-compose.prod.yml up -d --build
```

Stop stack:

```bash
docker compose -f docker-compose.prod.yml down
```

## 8. TLS and domain

Recommended: place API behind Caddy for automatic HTTPS.

### Caddy quick path

- Point DNS `A` record to VPS IP (for example `api.yourdomain.com`).
- Run Caddy reverse proxy to `http://api:4000` (or host-mapped port).

Alternative: Nginx + Certbot is also valid if your ops stack already uses Nginx.

## 9. Logging and monitoring suggestions

- Stream logs with `docker compose ... logs -f`.
- Add centralized log shipping (e.g., Loki/ELK/CloudWatch).
- Monitor `/health` and container restart counts.
- Rotate Docker logs (daemon `log-opts` such as `max-size`, `max-file`).
