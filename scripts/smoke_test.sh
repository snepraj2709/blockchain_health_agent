#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

USER_ID="11111111-1111-1111-1111-111111111111"

echo "[smoke] Starting stack..."
docker compose up -d --build

wait_for_url() {
  local url="$1"
  local name="$2"
  local retries="${3:-60}"

  for ((i=1; i<=retries; i++)); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      echo "[smoke] $name is healthy"
      return 0
    fi
    sleep 2
  done

  echo "[smoke] ERROR: $name did not become healthy at $url"
  return 1
}

wait_for_url "http://localhost:8001/health" "extractor"
wait_for_url "http://localhost:4000/health" "api"
wait_for_url "http://localhost:8010/health" "acp_agent"

echo "[smoke] Running end-to-end upload + monitor verification..."
docker compose exec -T extractor python - <<PY
import io
import json
import sys

import httpx
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

user_id = "${USER_ID}"

pdf_buffer = io.BytesIO()
pdf = canvas.Canvas(pdf_buffer, pagesize=letter)
lines = [
    "Report Date: 14/02/2026",
    "HbA1c: 7.2 % (4.0 - 5.6)",
    "LDL Cholesterol: 170 mg/dL (<100)",
    "Fasting Blood Sugar: 122 mg/dL (70 - 99)",
]

y = 760
for line in lines:
    pdf.drawString(40, y, line)
    y -= 24

pdf.save()
pdf_bytes = pdf_buffer.getvalue()

client = httpx.Client(timeout=30.0)

upload = client.post(
    "http://api:4000/v1/reports/upload",
    files={"file": ("smoke-report.pdf", pdf_bytes, "application/pdf")},
    data={"userId": user_id},
)
if upload.status_code != 201:
    print("[smoke] upload failed", upload.status_code, upload.text)
    sys.exit(1)

monitor = client.post(f"http://api:4000/v1/users/{user_id}/monitor/run")
if monitor.status_code != 200:
    print("[smoke] monitor run failed", monitor.status_code, monitor.text)
    sys.exit(1)

alerts = client.get(f"http://api:4000/v1/users/{user_id}/alerts")
if alerts.status_code != 200:
    print("[smoke] alerts fetch failed", alerts.status_code, alerts.text)
    sys.exit(1)

payload = alerts.json()
items = payload.get("items", [])
if not isinstance(items, list) or len(items) < 1:
    print("[smoke] expected at least 1 alert, got", json.dumps(payload))
    sys.exit(1)

print("[smoke] success", json.dumps({"alerts": len(items), "monitor": monitor.json()}))
PY

echo "[smoke] Completed successfully."
