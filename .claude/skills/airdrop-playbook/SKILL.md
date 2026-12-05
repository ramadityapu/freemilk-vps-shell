---
name: airdrop-playbook
description: Playbook umum untuk otomasi airdrop dan testnet: cara kerja, tool, jebakan, dan rutinitas project. Baca sebelum mengerjakan airdrop, testnet, check-in harian, browser VPS, atau box Simular.
---

# Airdrop playbook

Aturan kerja dari Rama: otomatiskan semuanya, jangan minta dibimbing ulang, jangan bertanya hal yang sudah dijawab di sini. Laporkan hasil dengan angka, jujur kalau gagal.

Angka saldo, streak, dan poin di bawah adalah snapshot 5 Des 2026. Cek ulang sebelum melapor.

## Status update 6 Des 2026 (snapshot; cek ulang sebelum melapor)

- **LONGYU**: `longyu_auto.py` telah diverifikasi setelah login manual di noVNC. OAuth X dari sesi cookie suntik bisa ditolak; login manual satu kali adalah jalur pemulihan yang terbukti.
- **Sible**: login email + OTP via `sible_client.py` berfungsi. Argumen global `mailbox.py` harus sebelum subcommand; cari tab `sible.network` sebelum membaca token CDP. Token browser disimpan lokal di `state/storage-sible.json`.
- **Dialectica**: platform pernah maintenance; cek status sebelum mengirim jawaban.
- **Botany**: status quest bisa tertinggal karena polling server. Baca `completedAt` untuk tanggal task harian; `instanceStatus: completed` saja tidak cukup. Jangan mengulang tindakan sosial hanya karena kredit belum langsung terlihat.
- **Botany API**: token `provance_access_token` ada di sessionStorage frame `provance.botany.tech/embed/season`. API `https://provance.botany.tech/api/v1`: `GET /quests`, `GET /quests/{id}` (tasks mencakup `instanceStatus`, `awardedSpores`, `ctaAction`, `config.tweet_id`), dan `GET /me`. Tidak ada endpoint recheck/submit yang diketahui; verifikasi X dapat berjalan sendiri dengan jeda. X butuh sesi login browser yang aktif.
- **Screenshot VPS**: rute Caddy `/shots/*` dapat menyajikan tangkapan Playwright dari `/opt/airdrop/shots`; unduh melalui host VPS yang sudah dikonfigurasi, lalu buka dengan `read_file`. Jangan menaruh URL privat atau kode akses di playbook publik.
- **Acepyr**: Turnstile menghalangi VPS; gunakan box. Task belum diverifikasi. Pastikan jaringan pada header sebelum `Trade` karena pernah tertulis `Mainnet`.

## Persiapan skrip testnet (belum dijalankan)

- Rama meminta menyiapkan skrip untuk daftar testnet, tetapi **belum memberi izin untuk menjalankan task atau mengirim transaksi**. Permintaan menyiapkan atau mengunggah skrip bukan izin untuk mengoperasikannya. Jangan jalankan tindakan sampai ada persetujuan eksplisit.
- Audit salinan VPS menemukan referensi lama di `testnet_run.py` tidak cocok dengan fungsinya: `nilly_grad.py` hanya membuka filter Graduated (tidak membeli), `k1.py` hanya membaca halaman Kgiwa, dan `r16.py` membuka form launch Nilly (bukan Gama). Jangan percaya atau jalankan salinan lama itu; cocokkan file VPS dengan source repo terlebih dahulu.
- Source repo `airdrop/firstprint_auto.py` default-nya dry-run; `--execute` mengklaim streak lalu mencoba dua prediksi Down × 50 pts pada dua market Trending teratas. Daftar market diambil sebelum navigasi. Tombol outcome perlu klik pointer sungguhan via CDP, bukan `element.click()`. Log “submit clicked” bukan bukti kredit; cek status di aplikasi setelahnya.
- Source repo `airdrop/zentra_auto.py` juga default dry-run; `--execute` menangani tombol `Open link`, `Claim XP`, dan `Verify` yang tersedia. Ia tidak bisa mengirim transaksi Canton. Status akhir harus dibaca ulang setelah reload; jangan mengklaim kategori selesai hanya karena tombol diklik.
- `airdrop/testnet_run.py` di repo sengaja plan-only dan menolak `--execute` sampai runner Nilly/Kgiwa/Gama yang benar-benar tervalidasi tersedia. Salinan VPS belum tentu ikut berubah.
- Ammora dan Rome masih kerangka tanpa endpoint/kontrak terpetakan; `dmap.py` belum dijalankan pada sesi persiapan ini. Belum ada runner Moralume atau Acepyr-box di repo. Tzero dan Numen tetap dilewati sesuai instruksi Rama. Tidak ada task atau transaksi testnet yang dijalankan, dan perubahan skrip belum diuji maupun disinkronkan ke VPS.

## Garis yang tidak dilewati

- Private key, seed, password, cookie, dan API key tidak lewat chat. Minta Rama mengisi lewat prompt tersembunyi di VPS (`airdrop setenv fill --only ...` atau `read -rsp`). Kalau Rama terlanjur menempel rahasia di chat, bilang itu harus dirotasi.
- Jangan menempel private key ke kolom situs mana pun.
- Satu orang, satu wallet, satu Gmail, satu akun X. Tidak membantu multi-akun atau sybil.
- Tidak memutar blokir IP (proxy, Worker, residensial) untuk menembus CloudFront/Akamai. Pindah ke box Simular atau minta Rama mengerjakan di HP.
- Task yang butuh keanggotaan nyata (misal join Telegram) tidak boleh dilaporkan "selesai" kalau yang diverifikasi cuma tombol. Katakan apa adanya.
- Transaksi uang nyata (mint, trade): cek jaringan dulu (testnet atau mainnet), sebut nominalnya, lalu jalan setelah Rama setuju. Kalau Rama sudah menyetujui pola yang sama di sesi itu, lanjut tanpa tanya lagi.

## Infrastruktur

### VPS (Tencent Lighthouse, 2 vCPU, 2 GB, Ubuntu)
- Integrasi `vps_shell`: `vps_shell__run_command` dengan argumen `{"body": {"command": "...", "timeout": 120}}`. Jalan sebagai root. Job panjang pakai `start_job` lalu `get_job`.
- Rama SSH sebagai user `ubuntu`, jadi perintah untuknya harus pakai `sudo`.
- Kode ada di `/opt/airdrop` (venv + `.env` izin 600). Pembungkus: `airdrop <modul>` (`status`, `wallet`, `mailbox`, `x_client`, `setenv`).
- Repo kode: `github.com/ramadityapu/freemilk-vps-shell` (publik). Sync ke VPS dengan `curl .../raw/main/...`. CDN GitHub kadang mengirim versi lama; tambahkan `?cb=$(date +%s)` atau ambil lewat `api.github.com/.../contents/...` dan cek dengan `diff`.
- Jangan menaruh heredoc bersarang di dalam JSON `command`; tulis file di repo lalu `curl`.
- Python di background: `PYTHONUNBUFFERED=1 python3 -u ... | tee log`, kalau tidak lognya kosong.

### Browser di VPS (noVNC)
- Ambil URL noVNC dari konfigurasi lokal VPS; jangan publikasikan hostname atau URL sesi. User `freemilk`, password di `/opt/vps-vnc/config.env`. Service `vps-vnc`, profil permanen `/opt/vps-vnc/profile`, CDP di `127.0.0.1:9222`. Skrip: `vnc-browser.sh`.
- **SwiftShader permanen**: `run.sh` kini memuat `--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist` — game 3D (botany) render setiap restart. Kalau "3D isn't working" muncul lagi, cek `ps aux | grep use-gl` — Chrome kemungkinan dinyalakan tanpa flag; `systemctl restart vps-vnc`.
- Cloudflare menolak HTTP langsung (error 1010). Panggil API dengan fetch di dalam browser lewat CDP.
- Login Google yang butuh password/2FA dikerjakan Rama sendiri sekali lewat noVNC. Setelah itu sesinya tersimpan.
- Terblokir dari IP VPS: Loqua (CloudFront 403), OneFootball/FanPass (Akamai), app.botany.tech lewat Jupiter bukan EVM. Pakai box.

### Box Simular
- Gunakan integrasi `box`; ambil live-view URL dari status box terbaru, jangan hardcode ID sesi atau kode akses ke repo. Jangan membagikan URL yang mengandung kredensial.
- Box punya IP berbeda (lolos Akamai/CloudFront) dan profil Chrome yang dapat menyimpan sesi FanPass, Loqua, dan Acepyr. Pastikan wallet dan jaringan yang aktif benar sebelum menandatangani apa pun; jangan catat alamat wallet pribadi di playbook publik.
- WebGL tidak ada. Jalankan Chrome dengan `--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist`. Ini yang membuat game 3D botany render.
- Screenshot default 1024x640 padahal layar 1280x800. Klik koordinat dari screenshot itu meleset dan tombol seperti `Trade` tampak "tidak bereaksi". Ambil screenshot ukuran penuh (`max_edge 0`) atau pakai `browser_fill` + `browser_click` dengan ref elemen.
- Popup Rabby di jendela terpisah: klik dari luar jendela tidak diterima. Selesaikan di popup itu atau minta pemilik akun menekan Confirm di live view.
- Tool `screenshot` hanya mengembalikan gambar ke assistant; bagikan live view atau deskripsi teks kepada pengguna.

### Akun dan kredensial yang dipakai
- Gmail IMAP: butuh App Password 16 huruf kecil (bukan password akun). Cek `airdrop mailbox selftest`. Kode OTP diambil otomatis dengan `mailbox.py --subject ...`.
- X: cookie `auth_token` + `ct0` di `.env`. `airdrop x_client whoami` memanggil GraphQL `Viewer` (endpoint v1.1 sudah 404). Halaman HTML x.com harus diambil tanpa header `Authorization`. Sesi browser bisa dipulihkan dengan menyuntikkan kedua cookie itu via `context.add_cookies` (domain `x.com`, `auth_token` httpOnly+secure).
- Wallet EVM burner di VPS: `airdrop wallet address|balance|send`. Burner juga terpasang di Rabby di box. RPC_URL belum diisi; untuk Base Sepolia pakai `https://base-sepolia-rpc.publicnode.com`, GIWA Sepolia `https://sepolia-rpc.giwa.io` (chain 91342).

## Rutinitas per project

| Project | Login | Dijalankan di | Rutinitas / catatan |
|---|---|---|---|
| LONGYU `mine.longyu.network` | login manual sekali di noVNC; OAuth X dari sesi suntik bisa ditolak | browser VPS (CDP) | `longyu_auto.py`: cek mining, mulai bila mati, cek/klaim, cek task. Verifikasi status terbaru sebelum melapor. |
| Sible `web.sible.network` | email + OTP via `sible_client.py`; token disuntik ke browser CDP dari `state/storage-sible.json` | browser VPS (CDP) | `sible-auto.timer` tiap 8 jam. Argumen global `mailbox.py` harus sebelum subcommand; pilih tab Sible yang benar sebelum membaca token. Iklan booster tidak otomatis. |
| FanPass `fanpass.onefootball.com/quests` | sesi OneFootball tersimpan di box | box | Check-in harian, klaim streak, dan Advent harian; cek status sebelum klaim. |
| Loqua `loqua.net` | zkLogin Google, sesi di box | box | `Check In` harian; cek status tombol sebelum mengulang. |
| vAPI `api.vapinetwork.ai/earn/quests` | connect wallet ke Rabby (SIWE) | box | Daily check-in dan booster `Verify`; jangan menandatangani transaksi yang tidak diminta. |
| botany `app.botany.tech/season` | shim+signer SIWE dari VPS lewat Caddy `/tzbot`, bukan Rabby | browser VPS (CDP + SwiftShader) | Daily via API memakai token `provance_access_token` di sessionStorage frame embed. Selalu cek `completedAt` sesuai tanggal: `instanceStatus: completed` bisa milik hari lain. Verifikasi X dapat terlambat karena polling server. Game loop: Rain/Boost/Harvest di Game tab. |
| Dialectica `dialectica.xyz` | magic link Gmail, token lewat `connect-agent` | VPS | Skill di `/opt/airdrop/dialectica-skill`; monitor via `dialectica-watch.timer`. Platform pernah maintenance, cek status sebelum mengirim jawaban. |
| Acepyr `acepyr.com` | Cloudflare Turnstile menahan VPS; gunakan box | box | UI Crypto → market → amount 100 → Trade. Header pernah menunjukkan `Mainnet`; pastikan jaringan sebelum tindakan. |
| Firstprint `firstprint.fun/app` | sesi tersimpan di browser VPS | browser VPS lewat CDP | `firstprint_auto.py` kini dry-run default; `--execute` klaim streak dan mencoba dua prediksi Down × 50 pts di dua Trending teratas. Klik rung via mouse CDP; klik submit bukan bukti kredit. |
| Tzero `testnet.tzer0.fun` (Base Sepolia) | shim provider + signer lokal | browser VPS lewat CDP | Token creation ditutup (`PAD CLOSED, Season 0 is over`). Dilewati pada daftar task saat ini. |
| Zentra `app.zentraone.xyz` (Canton beta) | Google OAuth dari sesi browser VPS | browser VPS | Wallet Canton belum tersedia di beta untuk transaksi ledger. Tombol yang dapat diklaim: `Open link`, `Claim XP`, `Verify`; klik JS untuk tombol accordion `inert`, lalu reload dan cek status. Runner repo dry-run default. |
| Nilly `testnet.nilly.fun` (Base Sepolia) | burner EVM dari konfigurasi privat | VPS/API + Base Sepolia RPC | KUCHING sudah dibuat; jangan duplikasi. Cek first-buy di riwayat sebelum mengulang. Top graduated: `GET /api/coins?sort=grad&limit=3`; router `swapExactNativeForTokens`, quote `NillyMarket.quoteBuy`, slippage UI 3%. Upload gambar raw body ke `/api/upload`, kompres ≤1 MB. |
| Kgiwa Launchpad (GIWA Sepolia, chain 91342) | burner EVM dari konfigurasi privat | VPS/RPC `sepolia-rpc.giwa.io` | KUCHING sudah dibuat; cek first-buy di riwayat. Market default terbaru; `buy(address,uint256 minTokensOut)` memakai `quoteBuyDetail`, slippage UI 5%. |
| Gama Tiles `launch.gamatiles.com` (GIWA Sepolia) | burner EVM dari konfigurasi privat | VPS/RPC `sepolia-rpc.giwa.io` | KUCHING sudah pernah dibuat; cek state agar tidak duplikat. Launch harus memenuhi `vanityMask`/`vanitySuffix` dengan salt CREATE2. Gambar multipart `/api/upload`; endpoint firing membutuhkan sesi Gama dan klaim belum terverifikasi. |
| Moralume `www.moralume.fun` (GIWA Sepolia) | burner EVM dari konfigurasi privat | belum dipetakan | Launch memakai Ammora config registry/factory dan first-buy executor; cek profile/config ID dan simulasi sebelum transaksi. |
| Ammora `ammora.org/waitlist#mission` | burner EVM dari konfigurasi privat | belum dipetakan | Check-in, GIWA ETH Vault, swap, dan stake belum dipetakan. |
| Rome Ostia testnet | burner EVM dari konfigurasi privat | belum dipetakan | Faucet, swap, LP, bridge belum dipetakan; verifikasi chain dan arah bridge sebelum transaksi. |
| Numen | — | — | Dilewati sesuai instruksi. |

## Urutan debugging yang sudah terbukti

1. Halaman tidak muncul atau 403/1010 dari VPS: pindah ke box, jangan akali.
2. Tombol terlihat tapi tidak bereaksi di box: periksa skala koordinat, ulangi dengan screenshot penuh atau ref elemen.
3. Login gagal: periksa bentuk kredensial tanpa mencetak isinya (panjang, pola karakter). Contoh yang menyelamatkan: Gmail `.con` salah ketik, dan password akun dipakai sebagai App Password.
4. File di VPS tidak berubah setelah push: bandingkan dengan `diff` terhadap versi dari API GitHub.
5. Proses background tanpa log: `-u` dan `PYTHONUNBUFFERED=1`.
6. Tombol "tidak bereaksi" di browser VPS (Firstprint, dan kemungkinan situs lain): `element.click()` JS tidak dianggap gesture. Yang berhasil: hubungkan Playwright `connect_over_cdp("http://127.0.0.1:9222")`, ambil koordinat dengan `getBoundingClientRect()`, lalu `page.mouse.click(x,y)` (event input sungguhan lewat CDP). Ini yang membuka panel stake Firstprint. Alur Firstprint: klik `.rung` outcome → panel stake muncul inline (input type text di kanan, chip 25/50/100/250/Max) → ketik angka → klik tombol `Predict <outcome> for <n> pts`. Jangan hardcode koordinat; ambil ulang tiap kali.
7. **Koordinat di luar viewport = klik mendarat di ruang kosong** (elementFromPoint null, tanpa error): kasus tombol Buy tzer0 di y=808. Solusi: `locator.scroll_into_view_if_needed()` + `locator.click()` (auto-scroll), bukan mouse.click koordinat. Cek `elementFromPoint` kalau klik "tidak bereaksi".
8. Ketikan keyboard ke input React kadang tidak diterima; pakai `locator.fill()`.
9. **Halaman Playwright yang dibuat `ctx.new_page()` di sesi connect_over_cdp ikut tertutup saat skrip selesai** — lakukan seluruh alur (buka, connect, beli) dalam SATU eksekusi skrip, atau verifikasi on-chain terpisah lewat RPC.
10. **Shim EIP-1193 + signer lokal** untuk memakai burner tanpa wallet extension di browser VPS: `/opt/airdrop/tz_signer.py` (HTTP di 127.0.0.1:8799, hanya menerima Origin `https://testnet.tzer0.fun`, menandatangani dengan PK dari `.env`, jalan `nohup`), dan `/opt/airdrop/tz_shim.js` (inject `window.ethereum` via `page.add_init_script`). wagmi butuh event: emit `connect` setelah `eth_requestAccounts` dan `chainChanged` setelah `wallet_switchEthereumChain`, kalau tidak nyangkut di "Switching…". Rabby di browser VPS berisi akun lain; JANGAN pakai akun itu untuk testnet. Gunakan jalur shim dengan burner yang dikonfigurasi khusus untuk testnet.
11. **Sesi situs bisa hilang setelah beberapa hari** — jangan langsung salah tahu; cek dulu halamannya. Kalau cuma X yang lepas, suntik cookie dari `.env` (`X_AUTH_TOKEN`+`X_CT0`) lewat `context.add_cookies` — login web pulih tanpa password. OAuth pihak ketiga tetap bisa ditolak X ("Ada kesalahan teknis"); itu batas X, bukan cookie.
12. **Diagnosis klik yang gagal di Zentra**: tombol di panel accordion diberi atribut `inert` — Playwright menolak ("element is inert"), mouse.click tanpa efek. JS `b.click()` tetap memicu handler React. Status di layar bisa telat berubah: selalu reload dulu sebelum menyimpulkan gagal.
13. **VPS stress-test ringan** untuk memastikan layanan sehat setelah reboot: `systemctl is-active vps-mcp caddy vps-vnc`, `ss -lntp | grep -E ':(22|443|9222)'`, lalu satu page-load via CDP.
14. **Lihat layar VPS dari chat (metode kunci)**: Caddy `/shots/*` (file_server `/opt/airdrop/shots`, butuh chmod 711 di /opt/airdrop) + Playwright `page.screenshot` → `download_file` URL-nya ke folder proyek → `read_file` menampilkan gambar. Ini menggantikan klik-butuh: lihat dulu, baru aksi.
15. **Offset klik ganda**: kalau koordinat diambil dari screenshot halaman penuh, JANGAN tambah offset frame lagi (sudah termasuk). Tanda klik meleset: modal tak berubah padahal tombolnya jelas.
16. **Popup X dari JS click diblokir** — window.open butuh gesture sungguhan: `page.mouse.click` di koordinat tombol, lalu tangkap dengan `ctx.expect_page()`. Aksi di popup X (like/post) valid dan server botany otomatis memverifikasi via akun X tertaut.
17. **CSP memblokir fetch signer** (LONGYU: `connect-src 'self' api.longyu.network rpc.longyu...`): solusi tanpa jaringan — shim menulis permintaan ke `window.__shimq`, Playwright membaca dari frame yang sama, menandatangani dengan PK via Python (`acct.sign_message(encode_defunct(primitive=raw))` — TANPA argumen pk di eth_account baru), menulis balasan ke `window.__shimresp`. `bapi1.py` membaca token; `ly_shim2.js` contohnya.
18. **pkill dengan pola yang match command sendiri membunuh shell sendiri** (exit -15, perintah berikutnya tidak jalan). Matikan proses via port: `PID=$(ss -lntp | grep ':PORT' | grep -oP 'pid=\K[0-9]+'); kill -9 $PID`.
19. **HTTPServer satu-thread bisa macet total** karena koneksi browser yang menggantung — pakai `ThreadingHTTPServer`.
20. **Memori VPS 2 GB mudah penuh** dengan banyak tab Chrome: tutup tab sisa lewat `curl http://127.0.0.1:9222/json/close/<id>`; kalau `connect_over_cdp` timeout, restart `vps-vnc` (sesi situs bertahan di profil).
