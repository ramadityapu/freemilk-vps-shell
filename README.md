# freemilk-vps-shell

Dua perkakas untuk menyambungkan VPS Ubuntu ke chat FreeMilk:

| File | Fungsi |
|---|---|
| [`install.sh`](install.sh) | Memasang API shell ber-token di VPS. Setelah terdaftar sebagai integrasi, chat bisa menjalankan perintah shell di VPS dan membaca hasilnya. |
| [`hermes-bridge.sh`](hermes-bridge.sh) | Membuka API server Hermes Agent (port 8642) ke HTTPS, plus file OpenAPI supaya bisa didaftarkan sebagai integrasi. |

Panduan langkah demi langkah: [`TUTORIAL.md`](TUTORIAL.md) dan [`HERMES.md`](HERMES.md).

## Mulai

Di VPS sebagai root:

```bash
curl -fsSL https://raw.githubusercontent.com/ramadityapu/freemilk-vps-shell/main/install.sh -o /root/install.sh
bash /root/install.sh 2>&1 | tee /root/install.log
```

Di akhir muncul blok RINGKASAN berisi URL API dan token. Kirim URL-nya ke chat;
token dimasukkan sendiri di kartu integrasi, tidak lewat chat.

## Isi API shell

- `POST /exec` — jalankan perintah, tunggu hasil: `exit_code`, `stdout`, `stderr`.
- `POST /jobs` — jalankan di background, dapat `id`.
- `GET /jobs`, `GET /jobs/{id}`, `POST /jobs/{id}/kill` — pantau dan hentikan.
- `GET /health`, `GET /openapi.json` — tanpa token.

## Keamanan

- Service jalan sebagai **root**; pemegang token setara root di VPS.
- Yang terbuka ke internet hanya Caddy di 443 dengan sertifikat Let's Encrypt.
  Port 8765 hanya mendengarkan di loopback.
- Token 64 karakter hex di `/opt/vps-mcp/config.env`, izin `600`.
- Jangan pernah menaruh private key wallet di repo ini atau mengirimkannya ke chat.
  Wallet testnet disimpan di `.env` VPS dengan izin `600`.
