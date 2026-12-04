#!/usr/bin/env python3
"""Sible Network otomatis lewat browser VPS (CDP), bukan HTTP langsung.

Cloudflare menolak klien non-browser (error 1010), jadi semua panggilan API
lewat fetch di dalam browser yang sudah login (127.0.0.1:9222).

Kerja: mulai sesi bila berhenti, tonton iklan sampai +60%, klaim bila bisa.
Dijadwalkan systemd timer pada batas slot 8 jam (01/09/17 UTC).
"""
import asyncio
import json
import sys
import time

from playwright.async_api import async_playwright

CDP = "http://127.0.0.1:9222"
JS = """async ([path, method, token]) => {
    const headers = {};
    if (token) headers.Authorization = 'Bearer ' + token;
    const opt = {method, headers, credentials: 'include'};
    const r = await fetch('https://prod.sible.network/api/v1' + path, opt);
    const text = await r.text();
    let j = null;
    try { j = JSON.parse(text); } catch (e) {}
    return {s: r.status, j, raw: text.slice(0, 160)};
}"""


def log(*parts) -> None:
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), *parts, flush=True)


async def main() -> None:
    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp(CDP)
        page = browser.contexts[0].pages[0]

        token = await page.evaluate(
            "()=>{try{return JSON.parse(localStorage.getItem('session.tokens')).accessToken||''}catch(e){return ''}}"
        )
        if not token:
            log("TOKEN: kosong, login ulang lewat VNC")
            sys.exit(1)

        async def call(path, method="GET", tok=None):
            res = await page.evaluate(JS, [path, method, tok if tok is not None else token])
            return res["s"], res.get("j") or {}

        status, body = await call("/mining/status")
        if status == 401:
            rt = await page.evaluate(
                "()=>{try{return JSON.parse(localStorage.getItem('session.tokens')).refreshToken||''}catch(e){return ''}}"
            )
            if not rt:
                log("REFRESH: tidak ada refreshToken")
                sys.exit(1)
            st, bd = await page.evaluate(
                """async (rt) => {
                    const r = await fetch('https://prod.sible.network/api/v1/auth/refresh', {method:'POST', headers:{'Content-Type':'application/json'}, credentials:'include', body: JSON.stringify({refreshToken: rt})});
                    const t = await r.text();
                    let j = null; try { j = JSON.parse(t); } catch (e) {}
                    return {s:r.status, j, raw:t.slice(0,160)};
                }""",
                rt,
            )
            data = (st and (bd or {}).get("data")) or {}
            new_tok = data.get("accessToken") or (data.get("tokens") or {}).get("accessToken")
            log("REFRESH:", st, "token baru" if new_tok else "gagal")
            if not new_tok:
                sys.exit(1)
            await page.evaluate(
                """(t) => { const k='session.tokens'; const v=JSON.parse(localStorage.getItem(k)||'{}'); v.accessToken=t; localStorage.setItem(k, JSON.stringify(v)); }""",
                new_tok,
            )
            status, body = await call("/mining/status", tok=new_tok)

        if status >= 400:
            log("STATUS_GAGAL:", status, json.dumps(body)[:160])
            sys.exit(1)

        d = body.get("data") or {}
        ses = d.get("session") or {}
        log("STATUS: saldo", d.get("balance"), "| sesi", ses.get("status"), "jalan",
            ses.get("isRunning"), "| ads", d.get("aiAdsWatched"), "boost",
            d.get("aiBoostPct"), "% | slot", d.get("slotIndex"))

        if not ses.get("isRunning"):
            st, bd = await call("/mining/start", "POST")
            log("START_SESI:", st)
            if st < 400:
                d = (bd.get("data") or {}) or d
                ses = d.get("session") or ses

        for i in range(5):
            if d.get("aiAdsWatched", 0) >= 3 or not d.get("canWatchAd"):
                break
            st, bd = await call("/mining/ad", "POST")
            log("IKLAN:", i + 1, st)
            await asyncio.sleep(35)
            st2, b2 = await call("/mining/status")
            if st2 < 400:
                d = b2.get("data") or d

        if d.get("canClaim") and float(d.get("claimableAmount") or 0) > 0:
            st, bd = await call("/mining/claim", "POST")
            log("KLAIM:", st, json.dumps(bd.get("data"))[:160])
            st2, b2 = await call("/mining/status")
            if st2 < 400:
                d = b2.get("data") or d
        else:
            log("KLAIM: belum ada (canClaim", d.get("canClaim"), "amount",
                d.get("claimableAmount"), ")")

        log("HASIL: ads", d.get("aiAdsWatched"), "boost", d.get("aiBoostPct"), "%",
            "rate", d.get("currentHourlyReward"), "sesi", d.get("currentSessionAmount"),
            "saldo", d.get("balance"))


asyncio.run(main())
