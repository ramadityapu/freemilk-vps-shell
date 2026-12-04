# Hermes → FreeMilk

Hermes Agent (Nous Research) sudah punya API server OpenAI-compatible di
`127.0.0.1:8642`. Skrip ini hanya menambahkan tiga hal:

1. `API_SERVER_ENABLED=true` dan `API_SERVER_KEY` acak di `~/.hermes/.env`.
2. Situs Caddy `https://hermes.<ip-berstrip>.sslip.io` yang mem-proxy ke 8642
   dengan sertifikat Let's Encrypt.
3. File OpenAPI di `/fm-openapi.json`, supaya endpoint-nya bisa didaftarkan
   sebagai integrasi di FreeMilk.

## Jalankan

Salin seluruh isi [hermes-bridge.sh](freemilk://file?path=/scratchpad/hermes/hermes-bridge.sh)
ke VPS sebagai root, lalu:

```bash
bash /root/hermes-bridge.sh
```

Skrip aman dijalankan berulang; blok Caddy miliknya diganti, bukan diduplikasi.

## Hasil

Blok **RINGKASAN** berisi:

- `Base URL` — misal `https://hermes.203-0-113-10.sslip.io`
- `OpenAPI` — `https://hermes.203-0-113-10.sslip.io/fm-openapi.json`
- `API key` — 64 karakter hex

Kirim Base URL ke chat. API key dimasukkan sendiri di kartu integrasi.

## Setelah terdaftar

Aku mendapat tiga tool: `hermes_chat`, `hermes_models`, `hermes_health`.
Prompku ke Hermes berjalan penuh dengan toolset-nya di VPS: terminal, file,
web, memory, dan skills. Balasannya sampai ke chat ini sebagai teks final.

Alurnya jadi dua lapis: aku menyusun prompt dan memutuskan apa yang perlu
dijalankan, Hermes mengerjakan langkah-langkahnya di VPS.

## Kalau API server tidak mau hidup

`local 8642 : BELUM OK` berarti env belum terbaca:

- Instalasi systemd: cek `systemctl status hermes-gateway`, lalu
  `journalctl -u hermes-gateway -n 50`.
- Instalasi Docker: env harus diberikan saat container dibuat. Recreate:

  ```bash
  docker rm -f hermes
  docker run -d --name hermes --restart unless-stopped \
    -v ~/.hermes:/opt/data -p 8642:8642 \
    -e API_SERVER_ENABLED=true -e API_SERVER_HOST=127.0.0.1 \
    -e API_SERVER_KEY="$(sed -n 's/^API_SERVER_KEY=//p' ~/.hermes/.env)" \
    nousresearch/hermes-agent gateway run
  ```

- Instalasi manual di tmux: `hermes gateway restart` di sesi itu.

## Catatan

- Hermes tetap hanya mendengarkan di loopback; yang menghadap internet cuma
  Caddy, jadi port 8642 tidak perlu dibuka.
- Siapa pun yang memegang API key bisa memakai agen itu beserta toolset-nya di
  VPS. Ganti key dengan mengubah `API_SERVER_KEY` di `~/.hermes/.env`, restart
  gateway, lalu perbarui di kartu integrasi.
- Kalau lebih suka tanpa integrasi, jalur cadangannya `hermes -z "<prompt>"`
  lewat akses shell VPS, tapi hasilnya tidak ada streaming atau tool progress.
