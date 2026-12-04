#!/usr/bin/env python3
"""Monitor LONGYU MINE: mulai sesi mining bila berhenti, klaim bila terbuka.

Memakai sesi yang sudah login di state/storage.json (bukan private key).
Dijalankan systemd timer tiap 20 menit; satu baris ringkasan per jalan.
"""
import asyncio
import re
import time
from pathlib import Path

from playwright.async_api import async_playwright

STATE = Path("/opt/airdrop/state")
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"
)


def log(*parts) -> None:
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), *parts, flush=True)


def flat(text: str, limit: int = 400) -> str:
    return re.sub(r"\s+", " ", text)[:limit]


async def dismiss(page) -> None:
    btn = page.get_by_role("button", name=re.compile("^Not now$", re.I))
    if await btn.count():
        try:
            await btn.first.click(timeout=4000, force=True)
            await page.wait_for_timeout(1200)
        except Exception:
            pass


async def main() -> None:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            args=["--no-sandbox", "--disable-dev-shm-usage",
                  "--disable-blink-features=AutomationControlled"],
        )
        context = await browser.new_context(
            storage_state=str(STATE / "storage.json"),
            locale="id-ID",
            viewport={"width": 1280, "height": 900},
            user_agent=UA,
        )
        page = await context.new_page()

        # 1. Cek sesi mining, mulai kalau berhenti.
        await page.goto("https://mine.longyu.network/mine", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(9000)
        await dismiss(page)
        text = re.sub(r"\s+", " ", await page.inner_text("body"))
        ready = "Start mining" in text
        started = False
        if ready:
            res = await page.evaluate(
                """() => { const el = document.querySelector('[aria-label="Start mining"]');
                             if (!el) return 'no-button'; el.click(); return 'clicked'; }"""
            )
            log("START:", res)
            started = True
            await page.wait_for_timeout(9000)
            text = re.sub(r"\s+", " ", await page.inner_text("body"))
        sesi = re.search(r"(\d+h \d+m left|Ready)", text)
        rate = re.search(r"Rate LONG/h ([0-9.]+)", text)
        power = re.search(r"Power ([0-9.]+)×", text)
        log("MINING:", "aktif" if not ready else ("dimulai" if started else "berhenti"),
            "| sisa", sesi.group(1) if sesi else "?",
            "| rate", rate.group(1) if rate else "?",
            "| power", power.group(1) if power else "?")

        # 2. Cek klaim.
        await page.goto("https://mine.longyu.network/wallet", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(8000)
        await dismiss(page)
        wtext = re.sub(r"\s+", " ", await page.inner_text("body"))
        av = re.search(r"Available ([0-9.]+)", wtext)
        pend = re.search(r"Pending ([0-9.]+)", wtext)
        claimable_at = re.search(r"Claimable (?:today|tomorrow) (?:at|around) ([0-9.]+)", wtext)
        can = await page.evaluate(
            """() => { const b = Array.from(document.querySelectorAll('button'))
                            .find(e => /^Claim to my wallet$/i.test((e.innerText || '').trim()));
                        return b ? !b.disabled : null; }"""
        )
        if can:
            await page.evaluate(
                """() => { const b = Array.from(document.querySelectorAll('button'))
                                .find(e => /^Claim to my wallet$/i.test((e.innerText || '').trim()));
                            if (b) b.click(); }"""
            )
            log("KLAIM: diklik")
            await page.wait_for_timeout(20000)
            wtext2 = re.sub(r"\s+", " ", await page.inner_text("body"))
            log("KLAIM_HASIL:", flat(wtext2.split("Activity")[0], 200))
        else:
            log("KLAIM: belum terbuka | available", av.group(1) if av else "?",
                "| pending", pend.group(1) if pend else "?",
                "| jadwal", claimable_at.group(1) if claimable_at else "?")

        await context.storage_state(path=str(STATE / "storage.json"))
        await browser.close()


asyncio.run(main())
