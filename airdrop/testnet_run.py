#!/usr/bin/env python3
"""Orkestrator testnet harian — menjalankan script-script yang sudah TERBUKTI
di /opt/airdrop secara berurutan. Jalankan di VPS:

    xvfb-run -a /opt/airdrop/venv/bin/python /opt/airdrop/testnet_run.py [--only nilly,kgiwa,gama]

Yang SUDAH punya script terbukti:
- nilly: create KUCHING (jika belum) + buy top-3 graduated   -> nilly_create.py / nilly_grad.py / nilly_buy*.py
- kgiwa: create + buy top-3 market                           -> k1.py & lanjutannya (pola CDP + signer)
- gama:  create + buy top-3 tiles + firing claim             -> r-series (r10-r17)

Yang BELUM (butuh pemetaan dulu — jalankan dmap.py): ammora, rome, moralume.
Yang SKIP sesuai instruksi: tzer0 (pad closed), numen.
Acepyr: jalankan via box (Turnstile) — bukan file script.
"""
import subprocess
import sys
import time

VENV = "/opt/airdrop/venv/bin/python"
DIR = "/opt/airdrop"

# (nama, [urutan script], catatan)
JOBS = {
    "nilly": [
        ("nilly_grad.py", "buy top-3 tab graduated (KUCHING sudah ada — jangan create duplikat)"),
    ],
    "kgiwa": [
        ("k1.py", "cek state launchpad (buat/buy mengikuti pola 5 Des: JKY/BEBECA/KLAKA)"),
    ],
    "gama": [
        ("r16.py", "buy top-3 tiles sort=new + cek firing"),
    ],
}


def run(script, note):
    print(f"\n=== {script} — {note}")
    t0 = time.time()
    r = subprocess.run(["xvfb-run", "-a", VENV, "-u", f"{DIR}/{script}"],
                       capture_output=True, text=True, timeout=900, cwd=DIR)
    out = (r.stdout or "") + (r.stderr or "")
    tail = "\n".join(out.strip().splitlines()[-6:])
    print(tail)
    print(f"--- selesai dalam {time.time()-t0:.0f}s, exit {r.returncode}")
    return r.returncode == 0


def main():
    only = None
    for a in sys.argv[1:]:
        if a.startswith("--only="):
            only = set(a.split("=", 1)[1].split(","))
    for name, steps in JOBS.items():
        if only and name not in only:
            continue
        print(f"\n########## {name.upper()} ##########")
        for script, note in steps:
            try:
                run(script, note)
            except subprocess.TimeoutExpired:
                print(f"{script}: TIMEOUT (lewat 900s) — cek log manual")
            except FileNotFoundError:
                print(f"{script}: FILE TIDAK ADA di {DIR}")
    print("\nSelesai. Belum termasuk: ammora/rome/moralume (jalankan dmap.py dulu untuk pemetaan), acepyr (via box).")


if __name__ == "__main__":
    main()
