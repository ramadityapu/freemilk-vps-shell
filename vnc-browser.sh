#!/usr/bin/env bash
# Akses browser VPS lewat noVNC: Chromium permanen di layar virtual,
# dibuka lewat HTTPS dengan basic auth. Login Google/Sible sekali di sana,
# profilnya tersimpan di /opt/vps-vnc/profile.
#
# Jalankan sebagai root:  bash vnc-browser.sh
set -euo pipefail

DIR=/opt/vps-vnc
PROFILE="$DIR/profile"
CONF="$DIR/config.env"

log() { printf '\n== %s\n' "$*"; }

log "1/7 paket"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq xvfb x11vnc novnc websockify >/dev/null
for bin in Xvfb x11vnc websockify; do
  command -v "$bin" >/dev/null || { echo "gagal memasang $bin" >&2; exit 1; }
done
[ -f /usr/share/novnc/vnc.html ] || { echo "novnc tidak ada di /usr/share/novnc" >&2; exit 1; }

log "2/7 chromium"
CHROME=$(find /root/.cache/ms-playwright -maxdepth 4 -type f -name chrome 2>/dev/null | head -1)
if [ -z "$CHROME" ]; then
  echo "Chromium Playwright tidak ditemukan. Jalankan dulu:" >&2
  echo "  /opt/airdrop/venv/bin/python -m playwright install --with-deps chromium" >&2
  exit 1
fi
echo "chromium: $CHROME"

log "3/7 konfigurasi"
install -d -m 700 -o root -g root "$DIR" "$PROFILE"
if [ ! -f "$CONF" ]; then
  IP=$(curl -4 -s https://api.ipify.org)
  HOST="vnc.$(echo "$IP" | tr . -).sslip.io"
  PASS=$(openssl rand -base64 12 | tr -d '/+=' | cut -c1-14)
  {
    echo "VNC_HOST=$HOST"
    echo "VNC_USER=freemilk"
    echo "VNC_PASS=$PASS"
  } > "$CONF"
  chmod 600 "$CONF"
fi
# shellcheck disable=SC1090
. "$CONF"

log "4/7 layanan systemd"
cat > "$DIR/run.sh" <<EOF
#!/usr/bin/env bash
set -uo pipefail
CHROME="$CHROME"
DIR="$DIR"
PROFILE="$PROFILE"
export DISPLAY=:99

cleanup() {
  pkill -f "x11vnc -display :99" 2>/dev/null || true
  pkill -f "websockify.*6080" 2>/dev/null || true
  pkill -f "user-data-dir=\$PROFILE" 2>/dev/null || true
  pkill -f "Xvfb :99" 2>/dev/null || true
}
trap cleanup EXIT

Xvfb :99 -screen 0 1440x960x24 -nolisten tcp &
sleep 2
x11vnc -display :99 -localhost -nopw -forever -shared -quiet -rfbport 5900 &
sleep 2
websockify --web /usr/share/novnc 127.0.0.1:6080 127.0.0.1:5900 &
sleep 1
"\$CHROME" --user-data-dir="\$PROFILE" --no-sandbox --disable-dev-shm-usage \\
  --disable-blink-features=AutomationControlled --no-first-run --no-default-browser-check \\
  --remote-debugging-port=9222 --remote-debugging-address=127.0.0.1 \\
  --window-size=1440,930 --window-position=0,0 --lang=id-ID \\
  "https://accounts.google.com/AddSession?continue=https://web.sible.network/login" &
wait -n
EOF
chmod 700 "$DIR/run.sh"

cat > /etc/systemd/system/vps-vnc.service <<EOF
[Unit]
Description=Browser VPS lewat noVNC
After=network-online.target

[Service]
Type=simple
ExecStart=$DIR/run.sh
Restart=always
RestartSec=5
KillMode=control-group

[Install]
WantedBy=multi-user.target
EOF

log "5/7 Caddy"
HASH=$(caddy hash-password --plaintext "$VNC_PASS")
CADDY=/etc/caddy/Caddyfile
touch "$CADDY"
cp -a "$CADDY" "$CADDY.bak.$(date +%s)"
python3 - "$CADDY" "$VNC_HOST" "$VNC_USER" "$HASH" <<'PY'
import re, sys
path, host, user, hashed = sys.argv[1:]
text = open(path).read()
block = f"""# >>> vps-vnc >>>
https://{host} {{
	basic_auth {{
		{user} {hashed}
	}}
	reverse_proxy 127.0.0.1:6080
}}
# <<< vps-vnc <<<
"""
text = re.sub(r"# >>> vps-vnc >>>.*?# <<< vps-vnc <<<\n?", "", text, flags=re.S)
open(path, "w").write(text.rstrip("\n") + "\n\n" + block)
PY

log "6/7 jalankan"
systemctl daemon-reload
systemctl enable --now vps-vnc >/dev/null
systemctl restart caddy
sleep 6
systemctl is-active --quiet vps-vnc && echo "vps-vnc: aktif" || echo "vps-vnc: GAGAL"
systemctl is-active --quiet caddy && echo "caddy: aktif" || echo "caddy: GAGAL"

log "7/7 uji"
HEALTH=$(curl -s -o /dev/null -w '%{http_code}' "https://$VNC_HOST/vnc.html" || true)
echo "halaman noVNC tanpa sandi: HTTP $HEALTH (401 = terkunci, benar)"
curl -s -o /dev/null -w 'dengan sandi: HTTP %{http_code}\n' -u "$VNC_USER:$VNC_PASS" "https://$VNC_HOST/vnc.html" || true

cat <<TXT

RINGKASAN
  Buka   : https://$VNC_HOST/vnc.html
  User   : $VNC_USER
  Sandi  : lihat sendiri, jangan lewat chat
  Perintah: cat $CONF
  Profil : $PROFILE (permanen)
  Ulang  : systemctl restart vps-vnc
TXT
