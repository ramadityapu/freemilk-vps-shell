#!/usr/bin/env python3
"""Sible Network: login email + kata sandi + kode OTP dari Gmail, lalu cek status.

Kredensial dibaca dari .env:
  SIBLE_EMAIL, SIBLE_PASSWORD

Kode OTP diambil sendiri dari Gmail lewat mailbox.py (IMAP), jadi tidak perlu
diketik manual. Token sesi disimpan di state/storage-sible.json.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
from playwright.async_api import async_playwright, TimeoutError as PwTimeout

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "state"
STATE.mkdir(exist_ok=True)
load_dotenv(ROOT / ".env")

URL_LOGIN = "https://web.sible.network/login"
URL_OTP = "https://web.sible.network/verify-otp"
URL_HOME = "https://web.sible.network/home"


def flat(text: str, limit: int = 1800) -> str:
    return re.sub(r"\s+", " ", text)[:limit]


def otp_from_mail(subject: str = "sign-in", timeout: int = 240) -> str:
    """Ambil kode OTP terbaru yang belum dibaca lewat mailbox.py."""
    cmd = [
        str(ROOT / "venv" / "bin" / "python"),
        str(ROOT / "mailbox.py"),
        "wait",
        "--subject",
        subject,
        "--limit",
        "1",
        "--json",
        "--timeout",
        str(timeout),
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 30)
    if out.returncode != 0:
        raise RuntimeError(f"mailbox gagal: {(out.stderr or out.stdout)[:300]}")
    items = json.loads(out.stdout or "[]")
    if not items:
        raise RuntimeError("tidak ada email OTP baru")
    codes = items[0].get("codes") or []
    if not codes:
        raise RuntimeError(f"email tanpa kode: {items[0].get('subject')}")
    return codes[0]


async def dismiss_dialog(page) -> None:
    await page.evaluate(
        """() => { const d = document.querySelector('.dialog__portal, [class*=dialog]');
                   if (d) { const b = d.querySelector('button'); if (b) b.click(); } }"""
    )


async def fill_otp(page, code: str) -> bool:
    """Isi kode OTP: bisa satu input, atau enam kotak terpisah."""
    inputs = page.locator('input:visible')
    count = await inputs.count()
    boxes = []
    for i in range(count):
        el = inputs.nth(i)
        im = (await el.get_attribute("inputmode")) or ""
        mx = (await el.get_attribute("maxlength")) or ""
        ty = (await el.get_attribute("type")) or ""
        if im == "numeric" or mx == "1" or ty in ("tel", "number", "text"):
            boxes.append(el)
    if boxes and len(boxes) >= 6:
        for el, digit in zip(boxes[:6], code):
            await el.click()
            await page.keyboard.type(digit, delay=60)
        return True
    if boxes:
        await boxes[0].click()
        await page.keyboard.type(code, delay=80)
        return True
    return False


async def submit(page, names: str) -> bool:
    pattern = re.compile(rf"^({names})$", re.I)
    btn = page.get_by_role("button", name=pattern)
    if await btn.count() == 0:
        return False
    el = btn.last
    for _ in range(10):
        if not await el.is_disabled():
            await el.click(timeout=15000)
            return True
        await page.wait_for_timeout(1000)
    return False


async def login(page) -> bool:
    email = os.getenv("SIBLE_EMAIL", "").strip()
    password = os.getenv("SIBLE_PASSWORD", "").strip()
    if not email or not password:
        sys.exit("SIBLE_EMAIL / SIBLE_PASSWORD kosong di .env")

    await page.goto(URL_LOGIN, wait_until="domcontentloaded", timeout=60000)
    await page.wait_for_timeout(8000)
    await dismiss_dialog(page)
    await page.wait_for_timeout(1500)

    await page.locator('input[type="email"]').first.fill(email)
    await page.locator('input[type="password"]').first.fill(password)
    print("LOGIN: kirim email + kata sandi", flush=True)
    await submit(page, "masuk|login|sign in")
    await page.wait_for_timeout(9000)
    print("URL_SETELAH_LOGIN:", page.url, flush=True)

    if "/verify-otp" in page.url:
        print("OTP: menunggu email kode", flush=True)
        code = otp_from_mail()
        print(f"OTP: kode {len(code)} digit diterima", flush=True)
        ok = await fill_otp(page, code)
        print("OTP: terisi", ok, flush=True)
        if not ok:
            return False
        await submit(page, "verifikasi|verify|lanjut|continue|masuk|submit")
        await page.wait_for_timeout(10000)

    print("URL_AKHIR_LOGIN:", page.url, flush=True)
    return "/login" not in page.url and "/verify-otp" not in page.url


async def snapshot(page, name: str) -> None:
    text = await page.inner_text("body")
    (STATE / f"sible-{name}.txt").write_text(text)
    await page.screenshot(path=str(STATE / f"sible-{name}.png"), full_page=True)
    print(f"{name.upper()}:", flat(text), flush=True)


async def main() -> None:
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
            ],
        )
        context = await browser.new_context(
            storage_state=str(STATE / "storage-sible.json")
            if (STATE / "storage-sible.json").exists()
            else None,
            locale="id-ID",
            viewport={"width": 1280, "height": 900},
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"
            ),
        )
        page = await context.new_page()
        page.on(
            "response",
            lambda r: print("NET:", r.status, r.request.method, r.url[:120], flush=True)
            if "/api/" in r.url and r.request.method != "GET"
            else None,
        )

        if not await login(page):
            await snapshot(page, "login-gagal")
            await context.storage_state(path=str(STATE / "storage-sible.json"))
            await browser.close()
            sys.exit("Login belum berhasil.")

        await page.goto(URL_HOME, wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(10000)
        await dismiss_dialog(page)
        await page.wait_for_timeout(2000)
        print("URL_HOME:", page.url, flush=True)
        await snapshot(page, "home")
        print("WAKTU:", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), flush=True)
        await context.storage_state(path=str(STATE / "storage-sible.json"))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
