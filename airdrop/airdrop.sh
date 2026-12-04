#!/usr/bin/env bash
# Pembungkus supaya modul bisa dijalankan dari direktori mana pun.
# Pasang: curl -fsSL .../airdrop/airdrop.sh -o /usr/local/bin/airdrop && chmod +x
set -euo pipefail

DIR=${AIRDROP_DIR:-/opt/airdrop}

if [ ! -x "$DIR/venv/bin/python" ]; then
  echo "venv tidak ditemukan di $DIR" >&2
  exit 1
fi

cmd="${1:-}"
shift || true

case "$cmd" in
  wallet|mailbox|x_client|setenv)
    exec "$DIR/venv/bin/python" "$DIR/$cmd.py" "$@"
    ;;
  status)
    exec "$DIR/venv/bin/python" "$DIR/setenv.py" status
    ;;
  ""|-h|--help|help)
    cat <<'USAGE'
airdrop <modul> [argumen...]

modul dan grup .env:
  status                  field .env mana yang sudah terisi
  setenv fill             isi .env interaktif, tambahkan --only gmail|x|wallet
  setenv set KUNCI NILAI  isi field non-rahasia, misal RPC_URL

dompet:
  wallet import           impor private key yang sudah ada (prompt tersembunyi)
  wallet new              buat wallet baru
  wallet address          cetak address
  wallet balance          saldo dan chain id dari RPC_URL
  wallet send --to 0x.. --value 0.01 [--dry-run]
  wallet show-key         tampilkan private key, dengan konfirmasi

email:
  mailbox selftest        cek login IMAP tanpa menampilkan isi
  mailbox --subject verify [--json]
  mailbox wait --subject verify --timeout 300

x:
  x_client whoami
  x_client post "teks"

contoh:
  airdrop status
  airdrop mailbox selftest
USAGE
    ;;
  *)
    echo "modul tidak dikenal: $cmd (coba: airdrop help)" >&2
    exit 2
    ;;
esac
