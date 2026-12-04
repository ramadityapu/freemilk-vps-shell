#!/usr/bin/env python3
"""Sesi X (Twitter) dari cookie auth_token + ct0 milik akun sendiri.

Peringatan: otomatisasi tindakan di X melanggar aturan mereka dan bisa membuat
akun dibatasi atau ditangguhkan. Cookie ini setara akses penuh ke akun, jadi
jangan dipakai di mesin bersama.
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

OPS_CACHE = ROOT / ".x-ops.json"
CACHE_TTL = 86400
BUNDLE_RE = re.compile(r"https://abs\.twimg\.com/responsive-web/client-web[^\"\\]+\.js")
OP_RE = re.compile(r'queryId:"([A-Za-z0-9_-]+)",operationName:"([A-Za-z0-9_]+)"')

# Bearer publik milik web client x.com. Bisa berubah kapan saja.
BEARER = (
    "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs"
    "%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
)
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def cookie_values() -> dict:
    auth = os.getenv("X_AUTH_TOKEN", "").strip()
    ct0 = os.getenv("X_CT0", "").strip()
    if not auth or not ct0:
        sys.exit("X_AUTH_TOKEN dan X_CT0 belum diisi di .env")
    return {"auth_token": auth, "ct0": ct0}


def headers() -> dict:
    jar = cookie_values()
    return {
        "authorization": f"Bearer {BEARER}",
        "x-csrf-token": jar["ct0"],
        "cookie": f"auth_token={jar['auth_token']}; ct0={jar['ct0']}",
        "content-type": "application/x-www-form-urlencoded",
        "x-twitter-active-user": "yes",
        "x-twitter-auth-type": "OAuth2Session",
        "user-agent": UA,
    }


def page_headers() -> dict:
    """Halaman HTML x.com menolak header Authorization; cukup cookie."""
    jar = cookie_values()
    return {
        "cookie": f"auth_token={jar['auth_token']}; ct0={jar['ct0']}",
        "user-agent": UA,
    }


def fail_if_blocked(response) -> None:
    if response.status_code in (401, 403):
        sys.exit(f"Cookie ditolak ({response.status_code}). Perbarui auth_token dan ct0.")
    if response.status_code == 429:
        sys.exit("Kena rate limit dari X. Coba lagi nanti.")


def operations(force: bool = False) -> dict:
    """Peta operationName -> queryId dari bundle JS x.com, di-cache satu hari."""
    if not force and OPS_CACHE.exists() and time.time() - OPS_CACHE.stat().st_mtime < CACHE_TTL:
        try:
            return json.loads(OPS_CACHE.read_text())
        except Exception:
            pass

    page = requests.get("https://x.com/home", headers=page_headers(), timeout=30)
    fail_if_blocked(page)
    ops = {}
    for url in sorted(set(BUNDLE_RE.findall(page.text))):
        script = requests.get(url, timeout=30)
        for query_id, name in OP_RE.findall(script.text):
            ops.setdefault(name, query_id)
    if ops:
        OPS_CACHE.write_text(json.dumps(ops, indent=0))
    return ops


def graphql(name: str, variables: dict) -> dict:
    ops = operations()
    query_id = ops.get(name)
    if not query_id:
        sys.exit(f"Operasi {name} tidak ada di bundle x.com. Coba lagi beberapa saat lagi.")
    response = requests.get(
        f"https://x.com/i/api/graphql/{query_id}/{name}",
        headers=headers(),
        params={"variables": json.dumps(variables), "features": "{}"},
        timeout=30,
    )
    fail_if_blocked(response)
    if response.status_code >= 400:
        sys.exit(f"{name}: HTTP {response.status_code} {response.text[:300]}")
    return response.json()


def cmd_whoami(_args) -> None:
    data = graphql("Viewer", {})
    user = data.get("data", {}).get("viewer", {}).get("user_results", {}).get("result", {})
    legacy = user.get("legacy") or {}
    core = user.get("core") or {}
    handle = core.get("screen_name") or legacy.get("screen_name")
    if not handle:
        sys.exit(f"Tidak bisa membaca data user: {json.dumps(data)[:300]}")
    print(json.dumps(
        {
            "screen_name": handle,
            "name": core.get("name") or legacy.get("name"),
            "id": user.get("rest_id"),
        },
        indent=2,
    ))


def cmd_post(args) -> None:
    text = args.text or sys.stdin.read().strip()
    if not text:
        sys.exit("Teks kosong.")
    if len(text) > 280:
        sys.exit(f"Terlalu panjang: {len(text)} karakter.")
    response = requests.post(
        "https://x.com/i/api/1.1/statuses/update.json",
        headers=headers(),
        data={"status": text},
        timeout=30,
    )
    fail_if_blocked(response)
    if response.status_code >= 400:
        sys.exit(f"HTTP {response.status_code}: {response.text[:300]}")
    result = response.json()
    print(json.dumps(
        {"id": result.get("id_str"), "url": f"https://x.com/i/status/{result.get('id_str')}"},
        indent=2,
    ))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("whoami", help="cek cookie masih valid").set_defaults(func=cmd_whoami)
    post = sub.add_parser("post", help="kirim tweet")
    post.add_argument("text", nargs="?")
    post.set_defaults(func=cmd_post)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
