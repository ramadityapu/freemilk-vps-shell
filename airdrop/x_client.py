#!/usr/bin/env python3
"""Sesi X (Twitter) dari cookie auth_token + ct0 milik akun sendiri.

Peringatan: otomatisasi tindakan di X melanggar aturan mereka dan bisa membuat
akun dibatasi atau ditangguhkan. Cookie ini setara akses penuh ke akun, jadi
jangan dipakai di mesin bersama.
"""
import argparse
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

# Bearer publik milik web client x.com. Bisa berubah kapan saja.
BEARER = (
    "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs"
    "%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
)


def headers() -> dict:
    auth = os.getenv("X_AUTH_TOKEN", "").strip()
    ct0 = os.getenv("X_CT0", "").strip()
    if not auth or not ct0:
        sys.exit("X_AUTH_TOKEN dan X_CT0 belum diisi di .env")
    return {
        "authorization": f"Bearer {BEARER}",
        "x-csrf-token": ct0,
        "cookie": f"auth_token={auth}; ct0={ct0}",
        "content-type": "application/x-www-form-urlencoded",
        "x-twitter-active-user": "yes",
        "x-twitter-auth-type": "OAuth2Session",
        "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    }


def call(method: str, path: str, data: dict = None) -> dict:
    response = requests.request(
        method,
        "https://x.com" + path,
        headers=headers(),
        data=data,
        timeout=30,
    )
    if response.status_code == 401 or response.status_code == 403:
        sys.exit(f"Cookie ditolak ({response.status_code}). Perbarui auth_token dan ct0.")
    if response.status_code >= 400:
        sys.exit(f"HTTP {response.status_code}: {response.text[:300]}")
    return response.json()


def cmd_whoami(_args) -> None:
    settings = call("GET", "/i/api/1.1/account/settings.json")
    print(json.dumps({"screen_name": settings.get("screen_name")}, indent=2))


def cmd_post(args) -> None:
    text = args.text or sys.stdin.read().strip()
    if not text:
        sys.exit("Teks kosong.")
    if len(text) > 280:
        sys.exit(f"Terlalu panjang: {len(text)} karakter.")
    result = call("POST", "/i/api/1.1/statuses/update.json", {"status": text})
    print(json.dumps(
        {
            "id": result.get("id_str"),
            "url": f"https://x.com/i/status/{result.get('id_str')}",
        },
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
