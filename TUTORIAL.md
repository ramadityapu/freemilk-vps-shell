# Tutorial: VPS Shell API untuk FreeMilk

Tujuan: setelah tutorial ini, aku bisa menjalankan perintah di VPS-mu dari chat.
Target: Ubuntu 22.04/24.04, akses root. Waktu: sekitar 10 menit.

## 0. Yang perlu disiapkan

- IP publik VPS, user `root`, dan password atau SSH key-nya.
- Aplikasi SSH untuk iPhone: Termius, Blink, atau ShellFish.
- Port 80 dan 443 bisa dibuka di firewall provider.

## 1. Masuk ke VPS

```bash
ssh root@IP_VPS
```

Cek singkat bahwa ini mesin yang benar:

```bash
id -u                 # harus 0
lsb_release -ds       # Ubuntu 22.04.x LTS atau 24.04.x LTS
free -m               # RAM
df -h /               # sisa disk, minimal 1 GB bebas
```

## 2. Taruh install.sh di VPS

### Cara A: satu baris (kalau skripnya sudah dipush ke GitHub)

```bash
curl -fsSL https://raw.githubusercontent.com/USER/REPO/main/install.sh -o /root/install.sh
```

Verifikasi hasil unduhan:

```bash
wc -l /root/install.sh     # 403
head -1 /root/install.sh   # #!/usr/bin/env bash
tail -1 /root/install.sh   # # end-of-install.sh
```

### Cara B: tempel manual (heredoc)

Cara ini lebih aman daripada `nano`, karena tab dan baris kosong tidak diubah.

1. Buka `install.sh` di Artifacts, pilih semua, salin.
2. Di sesi SSH, ketik perintah ini lalu Enter:

```bash
cat > /root/install.sh <<'FREEMILK_EOF'
```

3. Tempel isi file. Setelah tempelan selesai, ketik `FREEMILK_EOF` pada baris baru lalu Enter.
4. Verifikasi:

```bash
wc -l /root/install.sh          # 403
tail -1 /root/install.sh        # harus: # end-of-install.sh
bash -n /root/install.sh && echo "sintaks OK"
```

`bash -n` yang tidak mengeluarkan apa pun berarti sintaks valid. Baris terakhir
yang bukan sentinel berarti tempelan terpotong; salin ulang.

Kalau lebih nyaman memakai editor: `nano -w /root/install.sh`, tempel, lalu
`Ctrl+O`, `Enter`, `Ctrl+X`.

Skrip memeriksa dirinya sendiri saat dijalankan. Kalau terpotong, ia berhenti di
baris pertama dengan pesan `install.sh tidak lengkap`, bukan memasang setengah
jalan.

## 3. Jalankan

```bash
bash /root/install.sh 2>&1 | tee /root/install.log
```

Durasi 2 sampai 4 menit. Yang dikerjakan skrip:

- memasang `python3-venv`, `curl`, `dnsutils`;
- mendeteksi IP publik dan memilih hostname `*.sslip.io`;
- memasang Caddy (kalau belum ada) dan meminta sertifikat HTTPS;
- membuat service `vps-mcp` di `127.0.0.1:8765`;
- membuat token 64 karakter di `/opt/vps-mcp/config.env`;
- menguji HTTPS dan satu eksekusi perintah.

Di akhir akan muncul:

```
=============== RINGKASAN ===============
URL API    : https://203-0-113-10.sslip.io
OpenAPI    : https://203-0-113-10.sslip.io/openapi.json
Token      : a1b2c3...
Token file : /opt/vps-mcp/config.env
Health     : OK
=========================================
```

Kalau `Health` masih `BELUM OK`, lihat bagian 8.

## 4. Buka port 80 dan 443

Di panel provider (AWS Security Group, GCP Firewall, OCI Security List, atau panel lain), izinkan TCP 80 dan 443 dari `0.0.0.0/0`.

Kalau memakai ufw di VPS:

```bash
ufw status
ufw allow 80,443/tcp
```

Setelah itu jalankan ulang `bash /root/install.sh`. Aman, karena token tidak berubah.

## 5. Kirim URL ke chat

Salin baris `URL API` dari RINGKASAN dan kirim ke chat. Hanya URL.

**Jangan kirim token ke chat.** Token dimasukkan langsung di kartu integrasi.

## 6. Daftarkan integrasinya

Aku membuat kartu integrasi di atas kolom pesan. Di kartu itu:

1. Tempel token dari RINGKASAN ke kolom API key.
2. Tap tombol untuk menambahkan.

Setelah itu aku punya tool `run_command`, `start_job`, `get_job`, `list_jobs`, dan `kill_job` untuk VPS-mu.

## 7. Uji bersama

Aku akan menjalankan pemeriksaan sederhana, misal:

```bash
uname -a
nproc; free -m; df -h / | tail -1
hermes --version 2>/dev/null || echo "hermes tidak ada di PATH root"
docker ps --format '{{.Names}} {{.Status}}' 2>/dev/null || true
```

Kalau semuanya balik dengan output, jalur 1 siap dipakai.

## 8. Kalau bermasalah

**Health HTTPS gagal**

```bash
curl -s http://127.0.0.1:8765/health          # API shell sendiri
systemctl status vps-mcp --no-pager -l        # service
journalctl -u vps-mcp -n 50 --no-pager        # log aplikasi
journalctl -u caddy -n 50 --no-pager          # log sertifikat
```

Penyebab umum:

- Port 80/443 tertutup di provider, sehingga Let's Encrypt gagal.
- Nginx atau Apache masih memakai port 80/443. Cek `ss -ltnp | grep -E ':(80|443)\b'`. Skrip mencoba menghentikan keduanya, tapi layanan lain (misal panel hosting) perlu dimatikan manual.
- Domain `sslip.io` tidak resolve: `dig +short A 203-0-113-10.sslip.io` harus mengembalikan IP VPS-mu.

**Eksekusi perintah balik 401**

Token tidak cocok. Ambil ulang dengan:

```bash
sed -n 's/^VPS_MCP_TOKEN=//p' /opt/vps-mcp/config.env
```

Lalu perbarui di kartu integrasi.

## 9. Perawatan

**Ganti token** (kalau pernah terlihat orang lain):

```bash
systemctl stop vps-mcp
printf 'VPS_MCP_TOKEN=%s\n' "$(openssl rand -hex 32)" > /opt/vps-mcp/config.env
systemctl start vps-mcp
sed -n 's/^VPS_MCP_TOKEN=//p' /opt/vps-mcp/config.env
```

Perbarui token di kartu integrasi setelah itu.

**Lihat log job yang panjang**

```bash
ls -lt /opt/vps-mcp/logs | head
tail -f /opt/vps-mcp/logs/<id>.log
```

**Cabut semuanya**

```bash
systemctl disable --now vps-mcp
rm -f /etc/systemd/system/vps-mcp.service
systemctl daemon-reload
sed -i '/# >>> vps-mcp/,/# <<< vps-mcp/d' /etc/caddy/Caddyfile
systemctl reload caddy
rm -rf /opt/vps-mcp
```

Caddy dan sertifikatnya dibiarkan, karena mungkin dipakai `hermes-bridge.sh`.

## 10. Keamanan

- Service jalan sebagai **root**, sesuai permintaanmu. Pemegang token setara root di VPS.
- Yang terbuka ke internet hanya Caddy di 443. Port 8765 hanya di loopback.
- Token 64 karakter hex, tidak bisa ditebak.
- Wallet testnet disimpan di `.env` dengan izin `600`, dan private key tidak pernah dikirim ke chat. Pakai wallet baru khusus testnet.
