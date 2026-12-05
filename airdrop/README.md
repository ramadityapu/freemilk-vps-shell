# Airdrop toolkit

Tiga modul kecil untuk satu wallet, satu Gmail, dan satu akun X. Semua rahasia
ada di `.env` dengan izin `600` dan tidak pernah masuk repo.

## Pasang di VPS

```bash
git clone --depth 1 https://github.com/ramadityapu/freemilk-vps-shell.git /tmp/fvs
install -d -m 700 /opt/airdrop
cp -r /tmp/fvs/airdrop/. /opt/airdrop/
cd /opt/airdrop
python3 -m venv venv
./venv/bin/pip install -q -r requirements.txt
cp env.example .env && chmod 600 .env
./venv/bin/python wallet.py import
```

`wallet.py import` meminta private key milikmu lewat prompt tersembunyi,
memvalidasinya, dan menuliskannya ke `.env`. Key tidak tampil di layar, tidak
masuk riwayat shell, dan hanya mencetak address hasil impor.

Kalau memang butuh wallet baru, `wallet.py new` membuatnya dan hanya mencetak
address.

## setenv.py

Mengisi `.env` secara interaktif, jadi nilai rahasia tidak masuk ke riwayat
shell.

```bash
./venv/bin/python setenv.py status
./venv/bin/python setenv.py fill
./venv/bin/python setenv.py fill --only gmail
./venv/bin/python setenv.py fill --only x
./venv/bin/python setenv.py fill --only wallet
```

`fill` menanyakan satu per satu; tekan Enter untuk mempertahankan nilai lama.
Field rahasia tidak ditampilkan saat diketik. `--only` membatasi ke satu grup
(`gmail`, `x`, `wallet`) atau satu field tertentu. Untuk field yang bukan
rahasia, `setenv.py set KUNCI NILAI` lebih cepat, misal `set RPC_URL https://...`.

### Pembungkus `airdrop`

Supaya tidak perlu `cd` dan menulis path venv setiap kali:

```bash
curl -fsSL https://raw.githubusercontent.com/ramadityapu/freemilk-vps-shell/main/airdrop/airdrop.sh \
  -o /usr/local/bin/airdrop && chmod +x /usr/local/bin/airdrop

airdrop status
airdrop wallet balance
airdrop mailbox selftest
```

## wallet.py

```bash
./venv/bin/python wallet.py import      # pakai key milikmu sendiri
./venv/bin/python wallet.py address
./venv/bin/python wallet.py balance
./venv/bin/python wallet.py send --to 0x... --value 0.01 --dry-run
./venv/bin/python wallet.py send --to 0x... --value 0.01
./venv/bin/python wallet.py show-key      # untuk impor ke MetaMask
```

Membaca `PK` dan `RPC_URL` dari `.env`. Memakai EIP-1559 kalau chain mendukung,
dan jatuh ke `gasPrice` biasa kalau tidak. `--dry-run` menyusun transaksi tanpa
mengirim.

## mailbox.py

Butuh App Password Gmail (akun harus punya 2-Step Verification aktif):

```bash
./venv/bin/python mailbox.py selftest
./venv/bin/python mailbox.py --subject verify
./venv/bin/python mailbox.py --subject verify --json
./venv/bin/python mailbox.py wait --subject verify --timeout 300
```

`selftest` hanya memastikan login berhasil dan mencetak jumlah pesan; isi email
tidak ditampilkan. Perintah lain mencetak subjek, pengirim, kode 4-8 digit, dan
tautan pertama. `wait` memantau kotak masuk sampai email cocok muncul.

## x_client.py

Ambil `auth_token` dan `ct0` dari DevTools, Application, Cookies, `x.com`,
lalu isi `X_AUTH_TOKEN` dan `X_CT0` di `.env`.

```bash
airdrop x_client whoami
airdrop x_client post "halo"
```

`whoami` memanggil operasi GraphQL `Viewer` dengan query id yang dibaca dari
bundle JS x.com dan di-cache di `.x-ops.json` selama sehari. Endpoint v1.1
seperti `/i/api/1.1/account/settings.json` sudah tidak dipakai karena kini
menjawab 404.

Otomatisasi tindakan di X melanggar aturan mereka. Menjalankan sesi dari IP VPS
sering memicu tantangan login, dan akun bisa dibatasi atau ditangguhkan. Pakai
dengan sadar risiko itu. Jangan pernah menaruh cookie ini di mesin bersama:
`auth_token` setara akses penuh ke akun.

Otomatisasi tindakan di X melanggar aturan mereka. Menjalankan sesi dari IP VPS
sering memicu tantangan login, dan akun bisa dibatasi atau ditangguhkan. Pakai
dengan sadar risiko itu. Jangan pernah menaruh cookie ini di mesin bersama:
`auth_token` setara akses penuh ke akun.

## Script harian & testnet (CDP, butuh browser `vps-vnc` hidup)

Script CDP memakai Chromium yang dikendalikan lewat port 9222. Aksi bersifat
opt-in: `firstprint_auto.py` dan `zentra_auto.py` hanya menampilkan rencana
default; tambahkan `--execute` setelah memeriksa aksinya.

| Script | Fungsi / status |
|---|---|
| `longyu_auto.py` | LONGYU: mulai mining bila mati, klaim bila terbuka, cek task |
| `sible_auto.py` + timer 8 jam | Sible: mulai sesi + klaim (iklan booster manual) |
| `dialectica_watch.sh` + timer 15 menit | Dialectica: coba jawab saat platform buka slot |
| `firstprint_auto.py` | Default dry-run; `--execute` klaim streak dan submit dua prediksi Down × 50 pts pada market Trending teratas |
| `zentra_auto.py` | Default dry-run; `--execute` proses tombol `Open link`, `Claim XP`, dan `Verify`; transaksi Canton tidak termasuk |
| `testnet_run.py` | Plan-only; menolak `--execute` sampai Nilly/Kgiwa/Gama runners tervalidasi dan disimpan di project |
| `bot_token.txt` | Token provance untuk API botany (diperbarui otomatis oleh `btok3.py`; jangan commit) |

Script VPS one-off yang ada di `/opt/airdrop` tidak otomatis menjadi bagian repo
ini. Tiga referensi lama di `testnet_run.py` telah diperiksa dan tidak melakukan
tugas yang dijanjikan, jadi orchestrator sengaja fail-closed.

## Pemetaan testnet baru (ammora, rome, moralume)

```bash
xvfb-run -a ./venv/bin/python dmap.py ammora rome moralume
```

`dmap.py` membuka tiap situs di browser CDP, merekam request API/XHR yang terlihat,
dan menyimpannya ke `dmap/<nama>.json`; jangan klik tombol transaksi saat memetakan.
`ammora_auto.py` dan `rome_auto.py` masih kerangka, dan belum ada runner Moralume.
Isi serta verifikasi endpoint/kontrak sebelum menambahkan transaksi.
