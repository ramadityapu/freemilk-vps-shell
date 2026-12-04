#!/usr/bin/env python3
"""Ambil email verifikasi dari Gmail lewat IMAP dan tarik kode atau tautannya."""
import argparse
import email
import imaplib
import json
import os
import re
import sys
import time
from email.header import decode_header
from email.message import Message
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

LINK_RE = re.compile(r"https?://[^\s\"'<>)]+")
CODE_RE = re.compile(r"(?<![\w-])(\d{4,8})(?![\w-])")
TAG_RE = re.compile(r"<[^>]+>")


def connect() -> imaplib.IMAP4_SSL:
    user = os.getenv("GMAIL_USER", "").strip()
    password = os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    if not user or not password:
        sys.exit("GMAIL_USER dan GMAIL_APP_PASSWORD belum diisi di .env")
    if not user.endswith("@gmail.com"):
        sys.exit(
            f"GMAIL_USER '{user}' tidak berakhiran @gmail.com. "
            "Periksa salah ketik domainnya, atau pakai alamat lengkap untuk Google Workspace."
        )
    box = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    try:
        box.login(user, password)
    except imaplib.IMAP4.error as exc:
        message = str(exc)
        hint = [
            "",
            "Login IMAP ditolak. Periksa:",
            "  - App Password 16 karakter dari myaccount.google.com/apppasswords,",
            "    bukan password akun Google;",
            "  - 2-Step Verification aktif di akun itu;",
            "  - alamat email sudah benar;",
            "  - IMAP tidak dinonaktifkan di Gmail, Settings, Forwarding and POP/IMAP.",
            "",
            f"Pesan server: {message}",
        ]
        sys.exit("\n".join(hint))
    box.select(os.getenv("GMAIL_FOLDER", "INBOX"))
    return box


def to_text(value) -> str:
    if not value:
        return ""
    out = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            out.append(chunk.decode(charset or "utf-8", "replace"))
        else:
            out.append(chunk)
    return "".join(out)


def body_of(message: Message) -> str:
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition")):
                raw = part.get_payload(decode=True) or b""
                return raw.decode(part.get_content_charset() or "utf-8", "replace")
        for part in message.walk():
            if part.get_content_type() == "text/html":
                raw = part.get_payload(decode=True) or b""
                return TAG_RE.sub(" ", raw.decode(part.get_content_charset() or "utf-8", "replace"))
        return ""
    raw = message.get_payload(decode=True) or b""
    return raw.decode(message.get_content_charset() or "utf-8", "replace")


def criteria(args) -> str:
    parts = []
    if not args.include_seen:
        parts.append("UNSEEN")
    if args.subject:
        parts.append(f'SUBJECT "{args.subject}"')
    if args.sender:
        parts.append(f'FROM "{args.sender}"')
    return "(" + " ".join(parts) + ")" if parts else "(ALL)"


def collect(args) -> list:
    box = connect()
    try:
        status, data = box.search(None, criteria(args))
        if status != "OK":
            return []
        ids = data[0].split()[-args.limit:]
        items = []
        for msg_id in reversed(ids):
            status, raw = box.fetch(msg_id, "(RFC822)")
            if status != "OK" or not raw or not raw[0]:
                continue
            message = email.message_from_bytes(raw[0][1])
            text = body_of(message)
            links = [link for link in LINK_RE.findall(text) if "unsubscribe" not in link.lower()]
            items.append(
                {
                    "subject": to_text(message.get("Subject")),
                    "from": to_text(message.get("From")),
                    "date": to_text(message.get("Date")),
                    "codes": sorted(set(CODE_RE.findall(text))),
                    "links": links[:5],
                    "preview": " ".join(text.split())[:300],
                }
            )
        return items
    finally:
        try:
            box.logout()
        except Exception:
            pass


def emit(items, as_json: bool) -> None:
    if as_json:
        print(json.dumps(items, indent=2, ensure_ascii=False))
        return
    if not items:
        print("Tidak ada email yang cocok.")
        return
    for item in items:
        print(f"dari    : {item['from']}")
        print(f"subjek  : {item['subject']}")
        print(f"tanggal : {item['date']}")
        if item["codes"]:
            print(f"kode    : {', '.join(item['codes'][:4])}")
        if item["links"]:
            print(f"tautan  : {item['links'][0]}")
        print(f"cuplikan: {item['preview'][:160]}")
        print("-" * 60)


def cmd_selftest(_args) -> None:
    box = connect()
    try:
        folder = os.getenv("GMAIL_FOLDER", "INBOX") or "INBOX"
        status, data = box.status(folder, "(MESSAGES UNSEEN)")
        if status != "OK":
            sys.exit(f"status folder gagal: {status}")
        detail = data[0].decode() if data and data[0] else folder
        print("login IMAP OK")
        print(f"folder: {detail}")
    finally:
        try:
            box.logout()
        except Exception:
            pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", help="filter subjek, misal 'verify'")
    parser.add_argument("--sender", help="filter pengirim, misal 'noreply@'")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--include-seen", action="store_true", help="jangan batasi ke email belum dibaca")
    parser.add_argument("--json", action="store_true")
    sub = parser.add_subparsers(dest="command")

    wait = sub.add_parser("wait", help="tunggu sampai email cocok muncul")
    wait.add_argument("--timeout", type=int, default=300)
    wait.add_argument("--interval", type=int, default=10)

    selftest = sub.add_parser("selftest", help="cek login IMAP tanpa menampilkan isi email")
    selftest.set_defaults(command="selftest")

    args = parser.parse_args()

    if args.command == "selftest":
        cmd_selftest(args)
        return

    if args.command == "wait":
        deadline = time.time() + args.timeout
        while time.time() < deadline:
            items = collect(args)
            if items:
                emit(items, args.json)
                return
            time.sleep(args.interval)
        sys.exit(f"Tidak ada email cocok dalam {args.timeout} detik.")

    emit(collect(args), args.json)


if __name__ == "__main__":
    main()
