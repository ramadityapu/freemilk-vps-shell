#!/usr/bin/env bash
# Hermes bridge — buka API server Hermes Agent ke HTTPS dengan hostname sslip.io,
# supaya bisa didaftarkan sebagai integrasi dari FreeMilk.
# Idempoten: menulis ulang blok Caddyfile di antara marker.
set -euo pipefail

BRIDGE_DIR=/opt/hermes-bridge
HERMES_PORT=8642

if [ "$(id -u)" -ne 0 ]; then
  echo "Jalankan sebagai root." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq curl ca-certificates gnupg debian-keyring debian-archive-keyring \
  apt-transport-https openssl dnsutils >/dev/null

echo "==> Mencari direktori data Hermes"
HERMES_HOME=""
for dir in /root/.hermes /home/*/.hermes; do
  if [ -d "$dir" ]; then
    HERMES_HOME="$dir"
    break
  fi
done
if [ -z "$HERMES_HOME" ]; then
  echo "Tidak menemukan ~/.hermes. Pastikan Hermes sudah diinstal dan dijalankan minimal sekali." >&2
  exit 1
fi
echo "    $HERMES_HOME"

if ! command -v caddy >/dev/null 2>&1; then
  echo "==> Memasang Caddy"
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
    | gpg --batch --yes --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
    > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -qq
  apt-get install -y -qq caddy >/dev/null
fi

echo "==> Menyiapkan API server Hermes"
ENV_FILE="$HERMES_HOME/.env"
touch "$ENV_FILE"
chmod 600 "$ENV_FILE"
if grep -q '^API_SERVER_KEY=' "$ENV_FILE"; then
  API_KEY=$(sed -n 's/^API_SERVER_KEY=//p' "$ENV_FILE" | tail -n1 | tr -d '"' | tr -d "'")
fi
if [ -z "${API_KEY:-}" ] || [ "$API_KEY" = "change-me-local-dev" ]; then
  API_KEY=$(openssl rand -hex 32)
  sed -i '/^API_SERVER_KEY=/d' "$ENV_FILE"
  printf 'API_SERVER_KEY=%s\n' "$API_KEY" >> "$ENV_FILE"
fi
sed -i '/^API_SERVER_ENABLED=/d' "$ENV_FILE"
sed -i '/^API_SERVER_HOST=/d' "$ENV_FILE"
printf 'API_SERVER_ENABLED=true\nAPI_SERVER_HOST=127.0.0.1\n' >> "$ENV_FILE"

echo "==> Me-restart Hermes"
restarted=""
for unit in hermes-gateway hermes-gateway.service hermes.service hermes-agent.service; do
  if systemctl cat "$unit" >/dev/null 2>&1; then
    systemctl restart "$unit"
    restarted="systemd: $unit"
    break
  fi
done
if [ -z "$restarted" ] && command -v docker >/dev/null 2>&1; then
  container=$(docker ps -a --format '{{.Names}}' 2>/dev/null | grep -i hermes | head -n1 || true)
  if [ -n "$container" ]; then
    docker restart "$container" >/dev/null
    restarted="docker: $container"
  fi
fi
if [ -z "$restarted" ]; then
  if command -v hermes >/dev/null 2>&1; then
    (hermes gateway restart >/dev/null 2>&1 || true)
    restarted="hermes gateway restart"
  else
    echo "    ! Tidak menemukan service Hermes. Restart manual: hermes gateway restart" >&2
    restarted="manual"
  fi
fi
echo "    $restarted"

echo "==> Menunggu API server di 127.0.0.1:$HERMES_PORT"
local_ok=0
for _ in $(seq 1 20); do
  if curl -fsS --max-time 3 "http://127.0.0.1:$HERMES_PORT/v1/models" \
      -H "Authorization: Bearer $API_KEY" >/dev/null 2>&1; then
    local_ok=1
    break
  fi
  sleep 2
done
if [ "$local_ok" -ne 1 ]; then
  echo "    ! API server belum merespons di localhost. Cek: hermes gateway status / docker logs <container>"
fi

echo "==> Menentukan hostname"
IP=$(curl -4 -fsS --max-time 10 https://api.ipify.org || true)
if [ -z "${IP:-}" ]; then
  IP=$(curl -4 -fsS --max-time 10 https://ifconfig.me || true)
fi
if ! echo "${IP:-}" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$'; then
  echo "Gagal mendeteksi IP publik. Jalankan ulang dengan: IP=1.2.3.4 bash hermes-bridge.sh" >&2
  echo "${IP:-}" >&2
  exit 1
fi
SLUG=$(echo "$IP" | tr '.' '-')
HOST="hermes.${SLUG}.sslip.io"
for candidate in "hermes.${SLUG}.sslip.io" "hermes.${SLUG}.nip.io"; do
  resolved=$(dig +short A "$candidate" 2>/dev/null | tail -n1 || true)
  if [ "$resolved" = "$IP" ]; then
    HOST="$candidate"
    break
  fi
done

echo "==> Menulis OpenAPI"
mkdir -p "$BRIDGE_DIR"
cat > "$BRIDGE_DIR/openapi.json" <<'JSONEOF'
{
  "openapi": "3.0.3",
  "info": {
    "title": "Hermes Agent",
    "version": "1.0.0",
    "description": "OpenAI-compatible endpoint of a self-hosted Hermes Agent, behind a bearer token."
  },
  "servers": [{ "url": "__BASE_URL__" }],
  "paths": {
    "/v1/chat/completions": {
      "post": {
        "operationId": "hermes_chat",
        "summary": "Send a message to the Hermes agent and get its final reply",
        "description": "The agent runs with its full toolset (terminal, files, web, memory) and returns the final answer text in choices[0].message.content. Keep stream false.",
        "parameters": [
          {
            "name": "X-Hermes-Session-Id",
            "in": "header",
            "required": false,
            "description": "An API-created session id, to continue the same conversation and memory scope.",
            "schema": { "type": "string" }
          }
        ],
        "requestBody": {
          "required": true,
          "content": {
            "application/json": {
              "schema": {
                "type": "object",
                "required": ["model", "messages"],
                "properties": {
                  "model": { "type": "string", "default": "hermes-agent", "description": "Profile name, usually hermes-agent" },
                  "messages": {
                    "type": "array",
                    "items": {
                      "type": "object",
                      "required": ["role", "content"],
                      "properties": {
                        "role": { "type": "string", "enum": ["system", "user", "assistant"] },
                        "content": { "type": "string" }
                      }
                    }
                  },
                  "stream": { "type": "boolean", "default": false }
                }
              }
            }
          }
        },
        "responses": {
          "200": {
            "description": "The agent's reply",
            "content": {
              "application/json": {
                "schema": {
                  "type": "object",
                  "properties": {
                    "id": { "type": "string" },
                    "model": { "type": "string" },
                    "choices": {
                      "type": "array",
                      "items": {
                        "type": "object",
                        "properties": {
                          "index": { "type": "integer" },
                          "finish_reason": { "type": "string" },
                          "message": {
                            "type": "object",
                            "properties": {
                              "role": { "type": "string" },
                              "content": { "type": "string" }
                            }
                          }
                        }
                      }
                    },
                    "usage": { "type": "object" }
                  }
                }
              }
            }
          },
          "401": { "description": "Missing or wrong bearer token" },
          "429": { "description": "Too many concurrent runs" }
        }
      }
    },
    "/v1/models": {
      "get": {
        "operationId": "hermes_models",
        "summary": "List the Hermes profiles that can be prompted",
        "responses": { "200": { "description": "Model list" } }
      }
    },
    "/health": {
      "get": {
        "operationId": "hermes_health",
        "summary": "Health check",
        "responses": { "200": { "description": "Healthy" } }
      }
    }
  }
}
JSONEOF
sed -i "s#__BASE_URL__#https://$HOST#g" "$BRIDGE_DIR/openapi.json"

echo "==> Menulis blok Caddyfile"
touch /etc/caddy/Caddyfile
sed -i '/# >>> hermes-bridge/,/# <<< hermes-bridge/d' /etc/caddy/Caddyfile
cat >> /etc/caddy/Caddyfile <<CADDYEOF
# >>> hermes-bridge
$HOST {
	handle /fm-openapi.json {
		root * $BRIDGE_DIR
		file_server
	}
	handle {
		reverse_proxy 127.0.0.1:$HERMES_PORT
	}
}
# <<< hermes-bridge
CADDYEOF

if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  ufw allow 80/tcp >/dev/null 2>&1 || true
  ufw allow 443/tcp >/dev/null 2>&1 || true
fi

caddy validate --config /etc/caddy/Caddyfile >/dev/null
systemctl enable caddy >/dev/null 2>&1 || true
systemctl restart caddy

echo "==> Menunggu sertifikat untuk $HOST"
public_ok=0
for _ in $(seq 1 30); do
  if curl -fsS --max-time 5 "https://$HOST/health" >/dev/null 2>&1; then
    public_ok=1
    break
  fi
  sleep 2
done
if [ "$public_ok" -ne 1 ]; then
  if curl -fsS --max-time 5 -o /dev/null "https://$HOST/v1/models" -H "Authorization: Bearer $API_KEY" 2>/dev/null; then
    public_ok=1
  fi
fi

if [ "$public_ok" -eq 1 ]; then health_label=OK; else health_label="BELUM OK"; fi

echo
echo "=============== RINGKASAN ==============="
echo "Base URL   : https://$HOST"
echo "OpenAPI    : https://$HOST/fm-openapi.json"
echo "API key    : $API_KEY"
echo "Key file   : $ENV_FILE"
echo "Hermes home: $HERMES_HOME"
echo "Restart    : $restarted"
echo "Local 8642 : $( [ "$local_ok" -eq 1 ] && echo OK || echo 'BELUM OK' )"
echo "HTTPS      : $health_label"
echo "========================================="
echo

if [ "$public_ok" -ne 1 ]; then
  echo "HTTPS belum jalan. Cek:"
  echo "  journalctl -u caddy -n 40 --no-pager"
  echo "  pastikan port 80 dan 443 terbuka di firewall provider"
  echo "  curl -v http://127.0.0.1:$HERMES_PORT/health"
  exit 1
fi

echo "==> Uji prompt lewat HTTPS"
curl -sS --max-time 180 -X POST "https://$HOST/v1/chat/completions" \
  -H "Authorization: Bearer $API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"model":"hermes-agent","messages":[{"role":"user","content":"Balas dengan satu kata: siap"}],"stream":false}'

echo
echo "Selesai. Kirim Base URL di atas ke chat; API key ditempel sendiri di kartu integrasi."
