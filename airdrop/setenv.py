#!/usr/bin/env python3
"""Isi .env secara interaktif tanpa meninggalkan rahasia di riwayat shell."""
import argparse
import getpass
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".env"

FIELDS = [
    ("RPC_URL", "RPC testnet (misal https://sepolia.base.org)", False),
    ("GMAIL_USER", "Alamat Gmail", False),
    ("GMAIL_APP_PASSWORD", "App Password Gmail, 16 karakter", True),
    ("X_AUTH_TOKEN", "Cookie auth_token X", True),
    ("X_CT0", "Cookie ct0 X", True),
]

GROUPS = {
    "wallet": ["RPC_URL"],
    "gmail": ["GMAIL_USER", "GMAIL_APP_PASSWORD"],
    "x": ["X_AUTH_TOKEN", "X_CT0"],
}


def select_fields(only: str):
    if not only:
        return FIELDS
    wanted = set()
    for part in only.split(","):
        part = part.strip().lower()
        wanted.update(GROUPS.get(part, [part.upper()]))
    fields = [field for field in FIELDS if field[0] in wanted]
    unknown = wanted - {field[0] for field in fields}
    if unknown:
        sys.exit(f"Field tidak dikenal: {', '.join(sorted(unknown))}")
    return fields


def read_env() -> dict:
    values = {}
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                values[key.strip()] = value
    return values


def write_env(values: dict) -> None:
    order = ["PK"] + [name for name, _, _ in FIELDS] + ["GMAIL_FOLDER"]
    lines = [f"{key}={values[key]}" for key in order if key in values]
    for key, value in values.items():
        if key not in order:
            lines.append(f"{key}={value}")
    tmp = ENV.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n")
    os.chmod(tmp, 0o600)
    tmp.replace(ENV)


def cmd_status(_args) -> None:
    values = read_env()
    if not ENV.exists():
        sys.exit(f"{ENV} belum ada. Jalankan dulu: cp env.example .env")
    for key, label, secret in [("PK", "Private key wallet", True)] + FIELDS:
        value = values.get(key, "")
        if not value:
            state = "kosong"
        elif secret:
            state = f"terisi ({len(value)} karakter)"
        else:
            state = value
        print(f"{key:<20} {state}")
    mode = oct(ENV.stat().st_mode & 0o777)
    print(f"\nizin .env: {mode}" + ("" if mode == "0o600" else "  (seharusnya 0o600)"))


def cmd_fill(args) -> None:
    values = read_env()
    print("Tekan Enter untuk mempertahankan nilai yang sudah ada.\n")
    for key, label, secret in select_fields(args.only):
        current = values.get(key, "")
        hint = f" [terisi, {len(current)} karakter]" if current and secret else (f" [{current}]" if current else "")
        try:
            answer = getpass.getpass(f"{label}{hint}: ") if secret else input(f"{label}{hint}: ")
        except (EOFError, KeyboardInterrupt):
            print()
            sys.exit("Dibatalkan.")
        answer = answer.strip()
        if answer:
            values[key] = answer
    if "GMAIL_FOLDER" not in values:
        values["GMAIL_FOLDER"] = "INBOX"
    write_env(values)
    print("\n.env diperbarui, izin 600.")


SECRET_KEYS = {name for name, _, secret in FIELDS if secret} | {"PK"}


def cmd_set(args) -> None:
    key = args.key.strip().upper()
    if key in SECRET_KEYS:
        sys.exit(f"{key} bersifat rahasia, tidak bisa diisi lewat argumen. Pakai: setenv.py fill --only ...")
    values = read_env()
    values[key] = args.value.strip()
    write_env(values)
    print(f"{key}={values[key]} ditulis ke .env (izin 600).")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("status", help="lihat field mana yang sudah terisi").set_defaults(func=cmd_status)
    fill = sub.add_parser("fill", help="isi .env secara interaktif")
    fill.add_argument("--only", help="batasi ke grup atau field: gmail, x, wallet, RPC_URL, ...")
    fill.set_defaults(func=cmd_fill)
    setter = sub.add_parser("set", help="set satu field non-rahasia, misal RPC_URL atau GMAIL_USER")
    setter.add_argument("key")
    setter.add_argument("value")
    setter.set_defaults(func=cmd_set)
    args = parser.parse_args()
    if not getattr(args, "func", None):
        parser.print_help()
        return
    args.func(args)


if __name__ == "__main__":
    main()
