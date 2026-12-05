#!/usr/bin/env python3
"""LONGYU: balas tweet task lewat intent URL, lalu Verify Like/Repost/Comment di aplikasi.

Pemakaian: longyu_reply.py <tweet_id>
Like dan repost dikerjakan juga bila belum (intent URL + tombol konfirmasi).
"""
import asyncio
import re
import sys
from pathlib import Path

from playwright.async_api import async_playwright

STATE = Path("/opt/airdrop/state")
TWEET = sys.argv[1]
REPLY = "Mining $LONG tiap hari di LONGYU, tap sekali sehari."

ROW_CLICK = """([label, want]) => {
    const rows = Array.from(document.querySelectorAll('div')).filter(e => {
        const t = (e.innerText || '').trim();
        return t.startsWith(label) && t.length < 140;
    });
    rows.sort((a, b) => a.innerText.length - b.innerText.length);
    for (const row of rows) {
        const btn = Array.from(row.querySelectorAll('button,[role=button]'))
            .find(b => new RegExp('^' + want + '$', 'i').test((b.innerText || '').trim()));
        if (btn) { btn.click(); return 'clicked:' + want; }
    }
    return 'not-found:' + want;
}"""


async def dismiss(page) -> None:
    btn = page.get_by_role("button", name=re.compile("^Not now$", re.I))
    if await btn.count():
        try:
            await btn.first.click(timeout=5000, force=True)
            await page.wait_for_timeout(1200)
        except Exception:
            pass


async def intent_confirm(ctx, kind: str, done_testid: str) -> None:
    page = await ctx.new_page()
    await page.goto(f"https://x.com/intent/{kind}?tweet_id={TWEET}", wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_timeout(6000)
    if await page.locator(f'[data-testid="{done_testid}"]').count():
        print(f"{kind.upper()}: sudah", flush=True)
    else:
        btn = page.locator('[data-testid="confirmationSheetConfirm"]')
        if await btn.count():
            await btn.first.click(timeout=15000)
            print(f"{kind.upper()}: dikonfirmasi", flush=True)
            await page.wait_for_timeout(4000)
        else:
            print(f"{kind.upper()}: tombol konfirmasi tidak ada", page.url[:80], flush=True)
    await page.close()


async def reply(ctx) -> None:
    page = await ctx.new_page()
    await page.goto(f"https://x.com/intent/post?in_reply_to={TWEET}", wait_until="domcontentloaded", timeout=60000)
    box = page.locator('[data-testid="tweetTextarea_0"]')
    await box.first.wait_for(state="visible", timeout=30000)
    await page.wait_for_timeout(2000)
    await box.first.click()
    await page.keyboard.insert_text(REPLY)
    await page.wait_for_timeout(2000)
    await page.locator('[data-testid="tweetButton"]').first.click(timeout=20000)
    print("REPLY: terkirim", flush=True)
    await page.wait_for_timeout(7000)
    await page.close()


async def main() -> None:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            args=["--no-sandbox", "--disable-dev-shm-usage",
                  "--disable-blink-features=AutomationControlled"],
        )
        ctx = await browser.new_context(
            storage_state=str(STATE / "storage.json"),
            locale="id-ID",
            viewport={"width": 1280, "height": 900},
        )
        await intent_confirm(ctx, "like", "unlike")
        await intent_confirm(ctx, "retweet", "unretweet")
        await reply(ctx)

        app = await ctx.new_page()
        app.on(
            "response",
            lambda r: print("API:", r.status, r.url.split("/v1/")[-1][:60], flush=True)
            if "api.longyu" in r.url and r.request.method != "GET" else None,
        )
        await app.goto("https://mine.longyu.network/mine", wait_until="domcontentloaded", timeout=60000)
        await app.wait_for_timeout(9000)
        await dismiss(app)
        for label in ("Comment on LONGYU's post \u00b7 1", "Like LONGYU's post \u00b7 1", "Repost LONGYU's post \u00b7 1"):
            res = await app.evaluate(ROW_CLICK, [label, "Verify"])
            print("VERIFY", label[:22], res, flush=True)
            await app.wait_for_timeout(5000)
        text = re.sub(r"\s+", " ", await app.inner_text("body"))
        i = text.find("Tasks")
        print("TASKS:", text[i:i + 420], flush=True)
        k = text.find("Power")
        print("POWER:", text[max(0, k - 50):k + 40], flush=True)
        await ctx.storage_state(path=str(STATE / "storage.json"))
        await browser.close()


asyncio.run(main())
