#!/usr/bin/env bash
# VPS Shell API — akses shell ber-token lewat HTTPS, untuk dipakai sebagai integrasi.
# Target: Ubuntu 22.04 / 24.04, dijalankan sebagai root.
set -euo pipefail

# Penjaga: tempelan yang terpotong harus gagal di awal, bukan setengah jalan.
INSTALL_SENTINEL='# end-of-install.sh'
if [ -f "$0" ] && ! tail -n3 "$0" | tr -d '\r' | grep -qx "$INSTALL_SENTINEL"; then
  echo "install.sh tidak lengkap: baris sentinel di akhir file tidak ditemukan." >&2
  echo "Salin ulang seluruh isi file, lalu cek: tail -1 $0 ; wc -l $0" >&2
  exit 1
fi

APP_DIR=/opt/vps-mcp
PORT=8765

if [ "$(id -u)" -ne 0 ]; then
  echo "Jalankan sebagai root." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive

echo "==> Memasang paket dasar"
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip curl ca-certificates \
  gnupg debian-keyring debian-archive-keyring apt-transport-https openssl dnsutils >/dev/null

echo "==> Mendeteksi IP publik"
IP=$(curl -4 -fsS --max-time 10 https://api.ipify.org || true)
if [ -z "${IP:-}" ]; then
  IP=$(curl -4 -fsS --max-time 10 https://ifconfig.me || true)
fi
if ! echo "${IP:-}" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$'; then
  echo "Gagal mendeteksi IP publik. Jalankan ulang dengan: IP=1.2.3.4 bash install.sh" >&2
  exit 1
fi
SLUG=$(echo "$IP" | tr '.' '-')

echo "==> Memilih hostname HTTPS"
HOST="${SLUG}.sslip.io"
for candidate in "${SLUG}.sslip.io" "${SLUG}.nip.io"; do
  resolved=$(dig +short A "$candidate" 2>/dev/null | tail -n1 || true)
  if [ "$resolved" = "$IP" ]; then
    HOST="$candidate"
    break
  fi
done

echo "==> Memeriksa port 80/443"
if ss -ltn 2>/dev/null | awk 'NR>1 {print $4}' | grep -Eq ':(80|443)$'; then
  for svc in nginx apache2 httpd; do
    if systemctl is-active --quiet "$svc" 2>/dev/null; then
      echo "    menghentikan $svc agar Caddy bisa memakai port 80/443"
      systemctl disable --now "$svc" >/dev/null 2>&1 || true
    fi
  done
fi

if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  echo "==> Membuka 80/443 di ufw"
  ufw allow 80/tcp >/dev/null 2>&1 || true
  ufw allow 443/tcp >/dev/null 2>&1 || true
fi

if ! command -v caddy >/dev/null 2>&1; then
  echo "==> Memasang Caddy"
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
    | gpg --batch --yes --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
    > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -qq
  apt-get install -y -qq caddy >/dev/null
fi

echo "==> Menyiapkan aplikasi di $APP_DIR"
mkdir -p "$APP_DIR/logs"
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --quiet --upgrade pip
"$APP_DIR/venv/bin/pip" install --quiet fastapi uvicorn

cat > "$APP_DIR/server.py" <<'PYEOF'
import asyncio
import hmac
import os
import signal
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field

TOKEN = os.environ.get("VPS_MCP_TOKEN", "")
if len(TOKEN) < 32:
    raise SystemExit("VPS_MCP_TOKEN missing or shorter than 32 characters")

DEFAULT_TIMEOUT = int(os.environ.get("VPS_MCP_DEFAULT_TIMEOUT", "120"))
MAX_TIMEOUT = int(os.environ.get("VPS_MCP_MAX_TIMEOUT", "900"))
MAX_OUTPUT = int(os.environ.get("VPS_MCP_MAX_OUTPUT", "20000"))
LOG_DIR = Path(os.environ.get("VPS_MCP_LOG_DIR", "/opt/vps-mcp/logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="VPS Shell API",
    description="Bearer-token protected shell execution on one host.",
    version="1.0.0",
)


def require_token(authorization: Optional[str] = Header(default=None)) -> None:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    if not hmac.compare_digest(authorization[7:].strip(), TOKEN):
        raise HTTPException(status_code=401, detail="invalid token")


def clamp_timeout(value: int) -> int:
    return max(1, min(int(value), MAX_TIMEOUT))


def clip(text: str) -> Tuple[str, bool]:
    if len(text) <= MAX_OUTPUT:
        return text, False
    return text[:MAX_OUTPUT] + "\n...[truncated]", True


class ExecRequest(BaseModel):
    command: str = Field(..., description="Shell command, run with: bash -lc <command>")
    timeout: int = Field(DEFAULT_TIMEOUT, description="Seconds before the process group is killed")
    cwd: str = Field("/root", description="Working directory")


class ExecResult(BaseModel):
    command: str
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool
    truncated: bool
    duration_ms: int


class JobRequest(BaseModel):
    command: str = Field(..., description="Shell command to run in the background")
    cwd: str = Field("/root", description="Working directory")
    name: Optional[str] = Field(None, description="A label to remember the job by")


JOBS: Dict[str, Dict[str, Any]] = {}


def job_status(job: Dict[str, Any]) -> str:
    proc = job["proc"]
    if proc.returncode is None:
        return "running"
    return "done" if proc.returncode == 0 else "failed"


def tail_lines(path: str, lines: int, max_bytes: int = 262144) -> str:
    target = Path(path)
    if not target.exists():
        return ""
    with target.open("rb") as handle:
        handle.seek(0, os.SEEK_END)
        size = handle.tell()
        handle.seek(max(0, size - max_bytes))
        data = handle.read().decode("utf-8", "replace")
    return "\n".join(data.splitlines()[-lines:])


async def reap(job_id: str, proc: Any, handle: Any) -> None:
    await proc.wait()
    try:
        handle.close()
    except Exception:
        pass


@app.get("/health", operation_id="get_health")
async def get_health() -> Dict[str, Any]:
    return {"ok": True, "unix_time": time.time(), "jobs": len(JOBS)}


@app.post("/exec", dependencies=[Depends(require_token)], response_model=ExecResult, operation_id="run_command")
async def run_command(payload: ExecRequest) -> ExecResult:
    timeout = clamp_timeout(payload.timeout)
    if not os.path.isdir(payload.cwd):
        raise HTTPException(status_code=400, detail="cwd not found: " + payload.cwd)
    started = time.time()
    try:
        proc = await asyncio.create_subprocess_exec(
            "/bin/bash",
            "-lc",
            payload.command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=payload.cwd,
            start_new_session=True,
        )
    except OSError as exc:
        raise HTTPException(status_code=400, detail="cannot start command: " + str(exc))

    timed_out = False
    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        timed_out = True
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, err = await proc.communicate()

    stdout, cut_a = clip(out.decode("utf-8", "replace"))
    stderr, cut_b = clip(err.decode("utf-8", "replace"))
    return ExecResult(
        command=payload.command,
        exit_code=proc.returncode if proc.returncode is not None else -1,
        stdout=stdout,
        stderr=stderr,
        timed_out=timed_out,
        truncated=cut_a or cut_b,
        duration_ms=int((time.time() - started) * 1000),
    )


@app.post("/jobs", dependencies=[Depends(require_token)], operation_id="start_job")
async def start_job(payload: JobRequest) -> Dict[str, str]:
    if not os.path.isdir(payload.cwd):
        raise HTTPException(status_code=400, detail="cwd not found: " + payload.cwd)
    job_id = uuid.uuid4().hex[:12]
    log_path = LOG_DIR / (job_id + ".log")
    handle = open(log_path, "ab", buffering=0)
    try:
        proc = await asyncio.create_subprocess_exec(
            "/bin/bash",
            "-lc",
            payload.command,
            stdout=handle,
            stderr=asyncio.subprocess.STDOUT,
            cwd=payload.cwd,
            start_new_session=True,
        )
    except OSError as exc:
        handle.close()
        raise HTTPException(status_code=400, detail="cannot start command: " + str(exc))

    JOBS[job_id] = {
        "id": job_id,
        "command": payload.command,
        "name": payload.name,
        "proc": proc,
        "started_at": time.time(),
        "log_path": str(log_path),
    }
    JOBS[job_id]["task"] = asyncio.create_task(reap(job_id, proc, handle))
    return {"id": job_id, "log_path": str(log_path)}


@app.get("/jobs", dependencies=[Depends(require_token)], operation_id="list_jobs")
async def list_jobs() -> List[Dict[str, Any]]:
    items = sorted(JOBS.values(), key=lambda item: item["started_at"], reverse=True)
    return [
        {
            "id": job["id"],
            "name": job["name"],
            "command": job["command"],
            "status": job_status(job),
            "exit_code": job["proc"].returncode,
            "pid": job["proc"].pid,
            "started_at": job["started_at"],
            "log_path": job["log_path"],
        }
        for item in items
    ]


@app.get("/jobs/{job_id}", dependencies=[Depends(require_token)], operation_id="get_job")
async def get_job(
    job_id: str,
    lines: int = Query(200, ge=1, le=2000, description="How many trailing log lines to return"),
) -> Dict[str, Any]:
    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="unknown job: " + job_id)
    text, cut = clip(tail_lines(job["log_path"], lines))
    return {
        "id": job["id"],
        "name": job["name"],
        "command": job["command"],
        "status": job_status(job),
        "exit_code": job["proc"].returncode,
        "pid": job["proc"].pid,
        "started_at": job["started_at"],
        "log_path": job["log_path"],
        "truncated": cut,
        "tail": text,
    }


@app.post("/jobs/{job_id}/kill", dependencies=[Depends(require_token)], operation_id="kill_job")
async def kill_job(job_id: str) -> Dict[str, Any]:
    job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="unknown job: " + job_id)
    proc = job["proc"]
    if proc.returncode is None:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except ProcessLookupError:
            pass
    return {"id": job_id, "status": job_status(job), "signal": "SIGTERM"}
PYEOF

echo "==> Menulis konfigurasi"
if [ ! -f "$APP_DIR/config.env" ]; then
  printf 'VPS_MCP_TOKEN=%s\n' "$(openssl rand -hex 32)" > "$APP_DIR/config.env"
fi
chmod 600 "$APP_DIR/config.env"

cat > /etc/systemd/system/vps-mcp.service <<UNIT
[Unit]
Description=VPS Shell API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
EnvironmentFile=$APP_DIR/config.env
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/venv/bin/uvicorn server:app --host 127.0.0.1 --port $PORT --app-dir $APP_DIR
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now vps-mcp >/dev/null
systemctl restart vps-mcp

touch /etc/caddy/Caddyfile
sed -i '/# >>> vps-mcp/,/# <<< vps-mcp/d' /etc/caddy/Caddyfile
cat >> /etc/caddy/Caddyfile <<CADDY
# >>> vps-mcp
$HOST {
	reverse_proxy 127.0.0.1:$PORT
}
# <<< vps-mcp
CADDY
caddy validate --config /etc/caddy/Caddyfile >/dev/null

systemctl enable caddy >/dev/null 2>&1 || true
systemctl restart caddy

echo "==> Menunggu sertifikat HTTPS untuk $HOST"
token=$(sed -n 's/^VPS_MCP_TOKEN=//p' "$APP_DIR/config.env")
reachable=0
for _ in $(seq 1 30); do
  if curl -fsS --max-time 5 "https://$HOST/health" >/dev/null 2>&1; then
    reachable=1
    break
  fi
  sleep 2
done

if [ "$reachable" -eq 1 ]; then
  health_label=OK
else
  health_label="BELUM OK"
fi

echo
echo "================ RINGKASAN ================"
echo "URL API    : https://$HOST"
echo "OpenAPI    : https://$HOST/openapi.json"
echo "Token      : $token"
echo "Token file : $APP_DIR/config.env"
echo "Health     : $health_label"
echo "==========================================="
echo

if [ "$reachable" -ne 1 ]; then
  echo "Health check HTTPS gagal. Cek:"
  echo "  systemctl status caddy --no-pager -l | tail -20"
  echo "  journalctl -u caddy -n 30 --no-pager"
  echo "Pastikan port 80 dan 443 terbuka di firewall provider (Security Group / Network ACL)."
  exit 1
fi

echo "==> Uji eksekusi perintah"
curl -fsS --max-time 30 -X POST "https://$HOST/exec" \
  -H "Authorization: Bearer $token" \
  -H 'Content-Type: application/json' \
  -d '{"command":"uname -srm; id -un; uptime -p"}'

echo
echo "Selesai. Kirim URL API di atas (bukan token) ke chat; token dimasukkan di kartu integrasi."

# end-of-install.sh
