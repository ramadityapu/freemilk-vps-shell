#!/usr/bin/env python3
"""Pemetaan network untuk testnet yang belum dikenal (ammora, rome, moralume).

Buka situsnya di browser VPS (CDP), rekam SEMUA request API/XHR/kontrak, lalu
simpan hasilnya ke /opt/airdrop/dmap/<nama>.json. Hasilnya dipakai untuk
mengisi konstanta di ammora_auto.py / rome_auto.py / moralume_auto.py.

Jalankan: xvfb-run -a /opt/airdrop/venv/bin/python /opt/airdrop/dmap.py ammora
(mending sebagai job background karena perlu interaksi klik di halaman).
"""
import json
import sys
import time
from playwright.sync_api import sync_playwright

CDP = "http://127.0.0.1:9222"
SITES = {
    "ammora": "https://ammora.org/waitlist#mission",
    "rome": "https://ostia.testnet.romeprotocol.xyz/",
    "rome_swap": "https://swap.ostia.testnet.romeprotocol.xyz/",
    "rome_bridge": "https://bridge.ostia.testnet.romeprotocol.xyz/",
    "moralume": "https://www.moralume.fun/",
}


def main():
    names = sys.argv[1:] or list(SITES)
    out = {}
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        ctx = b.contexts[0]
        for name in names:
            url = SITES.get(name)
            if not url:
                print(f"situs '{name}' tidak dikenal; pilihan: {list(SITES)}")
                continue
            reqs = []
            pg = ctx.new_page()
            pg.on("request", lambda r: reqs.append(
                {"m": r.method, "u": r.url[:180],
                 "post": (r.post_data or "")[:300]}) if (
                r.resource_type in ("xhr", "fetch") or "0x" in r.url[-60:]) else None)
            try:
                pg.goto(url, wait_until="domcontentloaded", timeout=60000)
                pg.wait_for_timeout(10000)
                # scroll + klik tombol utama untuk memicu request lazy
                for y in range(0, 2400, 800):
                    pg.mouse.move(640, 400)
                    pg.mouse.wheel(0, 800)
                    pg.wait_for_timeout(700)
            except Exception as e:
                print(f"{name} ERR: {str(e)[:100]}")
            out[name] = {"url": pg.url[:150], "requests": reqs[:80]}
            print(f"{name}: {len(reqs)} request API/XHR terekam")
            pg.close()
    import os
    os.makedirs("/opt/airdrop/dmap", exist_ok=True)
    for name, data in out.items():
        path = f"/opt/airdrop/dmap/{name}.json"
        with open(path, "w") as f:
            json.dump(data, f, indent=1)
        print(f"disimpan: {path}")


if __name__ == "__main__":
    main()
