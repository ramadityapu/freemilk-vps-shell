#!/usr/bin/env python3
"""Login X (OAuth read-only) lalu buka dashboard LONGYU MINE dengan Playwright.

Memakai cookie X_AUTH_TOKEN / X_CT0 dari .env. Tidak menyentuh private key:
login memakai tombol "Continue with X", bukan "Sign in with your wallet".
"""
import asyncio
import base64
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

from dotenv import load_dotenv
from playwright.async_api import async_playwright, TimeoutError as PwTimeout

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

CLIENT_ID = "alZGR3JsUXo2Sk1oNWpFVmZRZUw6MTpjaQ"
REDIRECT_URI = "https://api.longyu.network/v1/auth/x/callback"
SCOPE = "tweet.read users.read"
STATE_DIR = Path("/opt/airdrop/state")
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def pkce() -> tuple[str, str]:
    verifier = base64.urlsafe_b64encode(os.urandom(48)).rstrip(b"=").decode()
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).rstrip(b"=").decode()
    return verifier, challenge


def authorize_url(challenge: str) -> str:
    query = urlencode(
        {
            "response_type": "code",
            "client_id": CLIENT_ID,
            "redirect_uri": REDIRECT_URI,
            "scope": SCOPE,
            "state": base64.urlsafe_b64encode(os.urandom(16)).rstrip(b"=").decode(),
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    return f"https://x.com/i/oauth2/authorize?{query}"


async def main() -> None:
    auth = os.getenv("X_AUTH_TOKEN", "").strip()
    ct0 = os.getenv("X_CT0", "").strip()
    if not auth or not ct0:
        sys.exit("X_AUTH_TOKEN / X_CT0 kosong di .env")

    STATE_DIR.mkdir(parents=True, exist_ok=True)
    verifier, challenge = pkce()

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"]
        )
        context = await browser.new_context(user_agent=UA, locale="id-ID")
        await context.add_cookies(
            [
                {
                    "name": "auth_token",
                    "value": auth,
                    "domain": ".x.com",
                    "path": "/",
                    "secure": True,
                    "httpOnly": True,
                    "expires": -1,
                },
                {
                    "name": "ct0",
                    "value": ct0,
                    "domain": ".x.com",
                    "path": "/",
                    "secure": True,
                    "httpOnly": False,
                    "expires": -1,
                },
            ]
        )

        page = await context.new_page()

        # 1. Pastikan sesi X masih hidup.
        await page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(4000)
        handle = await page.evaluate(
            "() => (window.__INITIAL_STATE__?.entities?.users?.entities"
            "? Object.values(window.__INITIAL_STATE__.entities.users.entities)[0]?.screen_name"
            " : null)"
        )
        if not handle:
            body = await page.inner_text("body")
            match = re.search(r"@([A-Za-z0-9_]{2,15})", body)
            handle = match.group(1) if match else None
        print(f"SESSION_X: {handle or 'tidak terbaca'}", flush=True)
        if not handle:
            await page.screenshot(path=str(STATE_DIR / "x-not-logged-in.png"), full_page=True)
            await browser.close()
            sys.exit("Sesi X tidak terbaca dari VPS; cookie mungkin ditolak.")

        # 2. Buka halaman izin OAuth LONGYU.
        await page.goto(authorize_url(challenge), wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(3500)
        print(f"CONSENT_URL: {page.url[:120]}", flush=True)
        print(f"CONSENT_TITLE: {await page.title()}", flush=True)
        await page.screenshot(path=str(STATE_DIR / "consent.png"), full_page=True)

        # 3. Klik tombol izinkan (teks bisa Inggris atau Indonesia).
        pattern = re.compile(r"^(allow|authorize app|izinkan|izinkan aplikasi)$", re.I)
        clicked = False
        for _ in range(3):
            for locator in (
                page.get_by_role("button", name=pattern),
                page.get_by_role("link", name=pattern),
            ):
                if await locator.count() > 0:
                    try:
                        await locator.first.click(timeout=8000)
                        clicked = True
                        break
                    except Exception:
                        continue
            if clicked:
                break
            # Kalau belum ada, halaman mungkin masih memuat.
            await page.wait_for_timeout(3000)

        if not clicked:
            await page.screenshot(path=str(STATE_DIR / "consent-noclick.png"), full_page=True)
            text = await page.inner_text("body")
            print("CONSENT_TEXT: " + re.sub(r"\s+", " ", text)[:400], flush=True)
            await browser.close()
            sys.exit("Tombol izinkan tidak ditemukan.")

        # 4. Tunggu redirect balik ke LONGYU.
        try:
            await page.wait_for_url(
                re.compile(r"https://(api|mine)\.longyu\.network/.*"), timeout=90000
            )
        except PwTimeout:
            print(f"REDIRECT_TIMEOUT: {page.url[:200]}", flush=True)
        await page.wait_for_timeout(4000)
        print(f"FINAL_URL: {page.url[:200]}", flush=True)
        print(f"FINAL_TITLE: {await page.title()}", flush=True)

        cookies = await context.cookies()
        longyu = [
            {"name": c["name"], "domain": c["domain"], "expires": c["expires"]}
            for c in cookies
            if "longyu" in c["domain"]
        ]
        print("LONGYU_COOKIES: " + json.dumps(longyu), flush=True)
        (STATE_DIR / "cookies-longyu.json").write_text(
            json.dumps([c for c in cookies if "longyu" in c["domain"]], indent=1)
        )

        # 5. Simpan sesi browser dan buka dashboard.
        await context.storage_state(path=str(STATE_DIR / "storage.json"))
        await page.goto("https://mine.longyu.network/mine", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(6000)
        await page.screenshot(path=str(STATE_DIR / "mine.png"), full_page=True)
        text = await page.inner_text("body")
        (STATE_DIR / "mine.txt").write_text(text)
        print("MINE_URL: " + page.url, flush=True)
        print("MINE_TEXT: " + re.sub(r"\s+", " ", text)[:1500], flush=True)

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
