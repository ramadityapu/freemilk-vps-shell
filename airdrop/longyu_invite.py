#!/usr/bin/env python3
"""LONGYU: kerjakan task 'Post your invite on X' lewat popup intent X, lalu Verify.

Memakai sesi yang sudah login di state/storage.json (cookie X milik akun sendiri).
Popup `Open X` membuka compose dengan teks undangan yang sudah terisi.
"""
import asyncio
import re
from pathlib import Path

from playwright.async_api import async_playwright

STATE = Path("/opt/airdrop/state")
LABEL = "Post your invite on X"

ROW_CLICK = """([label, want]) => {
    const els = Array.from(document.querySelectorAll('div,span'));
    const el = els.find(e => (e.innerText || '').trim().startsWith(label) && e.innerText.length < 140);
    if (!el) return 'label-not-found';
    let n = el;
    for (let i = 0; i < 6 && n; i++) {
        const btns = n.querySelectorAll ? Array.from(n.querySelectorAll('button,[role=button]')) : [];
        const btn = btns.find(b => new RegExp('^' + want + '$', 'i').test((b.innerText || '').trim()));
        if (btn) { btn.click(); return 'clicked:' + want; }
        n = n.parentElement;
    }
    return 'button-not-found:' + want;
}"""


async def dismiss(page) -> None:
    btn = page.get_by_role("button", name=re.compile("^Not now$", re.I))
    if await btn.count():
        try:
            await btn.first.click(timeout=5000, force=True)
            await page.wait_for_timeout(1200)
        except Exception:
            pass


async def send_post(popup) -> None:
    box = popup.locator('[data-testid="tweetTextarea_0"]')
    try:
        await box.first.wait_for(state="visible", timeout=30000)
    except Exception:
        print("  popup: kotak tweet tidak muncul", popup.url[:100], flush=True)
        return
    text = await box.first.inner_text()
    print("  popup: teks terisi:", re.sub(r"\s+", " ", text)[:120], flush=True)
    for tid in ("tweetButton", "tweetButtonInline"):
        btn = popup.locator(f'[data-testid="{tid}"]')
        if await btn.count():
            await btn.first.click(timeout=20000)
            print("  popup: klik", tid, flush=True)
            await popup.wait_for_timeout(6000)
            return
    print("  popup: tombol kirim tidak ada", flush=True)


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
        )
        page = await context.new_page()
        page.on(
            "response",
            lambda r: print("API:", r.status, r.url.split("/v1/")[-1][:60], flush=True)
            if "longyu" in r.url and r.request.method != "GET" else None,
        )
        await page.goto("https://mine.longyu.network/mine", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(8000)
        await dismiss(page)

        popup = None
        try:
            async with context.expect_page(timeout=20000) as info:
                print("  open:", await page.evaluate(ROW_CLICK, [LABEL, "Open X"]), flush=True)
            popup = await info.value
        except Exception as exc:
            print("  popup gagal:", str(exc)[:100], flush=True)

        if popup:
            await popup.wait_for_load_state("domcontentloaded", timeout=30000)
            await popup.wait_for_timeout(5000)
            print("  popup url:", popup.url[:110], flush=True)
            await send_post(popup)
            try:
                await popup.close()
            except Exception:
                pass

        await page.bring_to_front()
        for _ in range(3):
            res = await page.evaluate(ROW_CLICK, [LABEL, "Verify"])
            print("  verify:", res, flush=True)
            if res.startswith("clicked"):
                break
            await page.wait_for_timeout(3000)
        await page.wait_for_timeout(6000)

        text = re.sub(r"\s+", " ", await page.inner_text("body"))
        i = text.find(LABEL)
        print("TASK:", text[i:i + 120] if i >= 0 else "tidak ditemukan", flush=True)
        m = text.find("Estimated")
        print("SESSION:", text[m:m + 130] if m >= 0 else "n/a", flush=True)
        p = text.find("Power")
        print("POWER:", text[p:p + 40] if p >= 0 else "n/a", flush=True)
        await context.storage_state(path=str(STATE / "storage.json"))
        await browser.close()


asyncio.run(main())
