#!/usr/bin/env python3
"""Firstprint daily: klaim daily streak + 2 prediksi bebas 50 pts di Trending.

Jalan di VPS, browser Chromium lewat CDP 9222 (sesi login sudah tersimpan di profil).
Pemakaian: xvfb-run -a /opt/airdrop/venv/bin/python /opt/airdrop/firstprint_auto.py

Alur yang terbukti (5 Des):
- Daily streak: klik `Claim +200` (button[data-action=claim]); kalau modal backdrop
  menutupi, buang dulu: document.querySelector('.modal-backdrop, #modal-root .backdrop')?.remove()
- Prediksi: buka halaman market, klik rung outcome (mouse.click di bbox tengah —
  event sungguhan, bukan element.click), panel stake muncul inline, isi jumlah
  (mouse click input + Ctrl+A + ketik, atau locator.fill), klik `Predict <out> for <n> pts`.
"""
import time
from playwright.sync_api import sync_playwright

CDP = "http://127.0.0.1:9222"
BASE = "https://firstprint.fun/app"
PTS = 50


def wait_page(ctx, url_part, timeout_s=30):
    pg = [q for q in ctx.pages if url_part in q.url]
    return pg[0] if pg else None


def claim_streak(pg):
    pg.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(5000)
    # buang modal yang menutupi
    pg.evaluate("""() => {
        const d = document.querySelector('.modal-backdrop, #modal-root .backdrop');
        if (d) d.remove();
    }""")
    # cari tombol claim streak
    btn = pg.evaluate("""() => {
        const e = [...document.querySelectorAll('button')].find(e =>
            /claim/i.test(e.innerText) && /streak|\\+200|daily/i.test(e.getAttribute('aria-label') || '') ||
            e.getAttribute('data-action') === 'claim');
        if (!e) return null;
        const r = e.getBoundingClientRect();
        return {x: r.x + r.width / 2, y: r.y + r.height / 2, dis: e.disabled};
    }""")
    if not btn or btn.get("dis"):
        print("STREAK: tidak ada tombol claim (mungkin sudah diklaim)")
        return False
    pg.mouse.click(btn["x"], btn["y"])
    pg.wait_for_timeout(3000)
    print("STREAK: diklaim")
    return True


def predict(pg, sym, outcome):
    """Satu prediksi 50 pts di market `sym` dengan outcome tertentu."""
    href = pg.evaluate("""(s) => {
        const sec = [...document.querySelectorAll('section.feat')].find(s2 =>
            (s2.querySelector('h2')||{}).innerText === s);
        return sec ? sec.getAttribute('data-feat-href') : null;
    }""", sym)
    if not href:
        print(f"PREDICT {sym}: market tidak ada di Trending")
        return False
    pg.goto(BASE + href, wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(6000)
    # klik rung outcome (koordinat bbox → mouse asli)
    r = pg.evaluate("""(o) => {
        const e = [...document.querySelectorAll('.rung')].find(e =>
            e.innerText.trim().startsWith(o));
        if (!e) return null;
        const r = e.getBoundingClientRect();
        return {x: r.x + r.width / 2, y: r.y + r.height / 2};
    }""", outcome)
    if not r:
        print(f"PREDICT {sym}: outcome {outcome} tidak ada")
        return False
    pg.mouse.click(r["x"], r["y"])
    pg.wait_for_timeout(1500)
    # isi jumlah (input stake)
    ib = pg.evaluate("""() => {
        const i = [...document.querySelectorAll('input')].find(i => i.placeholder === '0.0');
        if (!i) return null;
        const r = i.getBoundingClientRect();
        return {x: r.x + r.width / 2, y: r.y + r.height / 2};
    }""")
    if not ib:
        print(f"PREDICT {sym}: input stake tidak muncul")
        return False
    pg.mouse.click(ib["x"], ib["y"])
    pg.keyboard.press("Control+a")
    pg.keyboard.type(str(PTS), delay=40)
    pg.wait_for_timeout(1200)
    # tombol Predict
    pb = pg.evaluate("""(n) => {
        const e = [...document.querySelectorAll('button')].find(e =>
            /Predict/.test(e.innerText) && e.getBoundingClientRect().y > 600);
        if (!e) return null;
        const r = e.getBoundingClientRect();
        return {x: r.x + r.width / 2, y: r.y + r.height / 2, dis: e.disabled};
    }""", PTS)
    if not pb or pb.get("dis"):
        print(f"PREDICT {sym}: tombol Predict tidak aktif")
        return False
    pg.mouse.click(pb["x"], pb["y"])
    pg.wait_for_timeout(4000)
    print(f"PREDICT {sym} {outcome}: dikirim")
    return True


def main():
    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp(CDP)
        ctx = b.contexts[0]
        pg = ctx.new_page()
        claim_streak(pg)
        # 2 prediksi bebas di Trending: ambil 2 market teratas, outcome Down
        pg.goto(BASE + "/", wait_until="domcontentloaded", timeout=60000)
        pg.wait_for_timeout(5000)
        syms = pg.evaluate("""() => [...document.querySelectorAll('section.feat h2')]
            .map(e => e.innerText.trim()).slice(0, 2)""")
        outcomes = ["Down", "Down"]
        n = 0
        for sym, out in zip(syms, outcomes):
            try:
                if predict(pg, sym, out):
                    n += 1
            except Exception as e:
                print(f"PREDICT {sym} ERR: {str(e)[:120]}")
        print(f"SELESAI: {n} prediksi terkirim")


if __name__ == "__main__":
    main()
