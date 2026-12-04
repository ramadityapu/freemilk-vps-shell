#!/usr/bin/env python3
"""Wallet burner: baca private key dari .env, cek saldo, kirim transaksi."""
import argparse
import getpass
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from eth_account import Account
from web3 import Web3

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".env"
load_dotenv(ENV)


def write_env(key: str, value: str) -> None:
    lines = []
    if ENV.exists():
        lines = [
            line
            for line in ENV.read_text().splitlines()
            if not line.startswith(key + "=")
        ]
    lines.append(f"{key}={value}")
    tmp = ENV.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n")
    os.chmod(tmp, 0o600)
    tmp.replace(ENV)


def load_key() -> str:
    key = os.getenv("PK", "").strip()
    if not key:
        sys.exit("PK belum ada di .env. Jalankan: ./venv/bin/python wallet.py new")
    return key if key.startswith("0x") else "0x" + key


def connect() -> Web3:
    url = os.getenv("RPC_URL", "").strip()
    if not url:
        sys.exit("RPC_URL belum diisi di .env")
    w3 = Web3(Web3.HTTPProvider(url, request_kwargs={"timeout": 30}))
    if not w3.is_connected():
        sys.exit(f"Tidak bisa terhubung ke {url}")
    return w3


def cmd_new(_args) -> None:
    existing = os.getenv("PK", "").strip()
    if existing:
        account = Account.from_key(existing if existing.startswith("0x") else "0x" + existing)
        print(f"Wallet sudah ada, tidak ditimpa.\naddress: {account.address}")
        return
    account = Account.create()
    write_env("PK", account.key.hex())
    print("Wallet baru dibuat dan ditulis ke .env (izin 600).")
    print(f"address: {account.address}")
    print("Private key tidak dicetak. Untuk mengimpornya ke MetaMask:")
    print("  ./venv/bin/python wallet.py show-key")


def cmd_import(_args) -> None:
    print("Tempel private key wallet milikmu. Tidak akan tampil saat diketik dan tidak masuk riwayat shell.")
    key = getpass.getpass("private key: ").strip()
    if not key:
        sys.exit("Dibatalkan.")
    if not key.startswith("0x"):
        key = "0x" + key
    try:
        account = Account.from_key(key)
    except Exception as exc:
        sys.exit(f"Private key tidak valid: {exc}")
    write_env("PK", account.key.hex())
    print(f"PK diimpor dan ditulis ke .env (izin 600).\naddress: {account.address}")


def cmd_address(_args) -> None:
    print(Account.from_key(load_key()).address)


def cmd_show_key(_args) -> None:
    key = load_key()
    answer = input("Private key akan tampil di layar. Ketik 'ya' untuk lanjut: ")
    if answer.strip().lower() != "ya":
        sys.exit("Dibatalkan.")
    print(key)


def cmd_balance(args) -> None:
    w3 = connect()
    address = Account.from_key(load_key()).address
    wei = w3.eth.get_balance(address)
    print(json.dumps(
        {
            "address": address,
            "chain_id": w3.eth.chain_id,
            "balance_wei": str(wei),
            "balance_eth": str(w3.from_wei(wei, "ether")),
        },
        indent=2,
    ))


def cmd_send(args) -> None:
    w3 = connect()
    account = Account.from_key(load_key())
    to = Web3.to_checksum_address(args.to)
    value = w3.to_wei(args.value, "ether")

    tx = {
        "from": account.address,
        "to": to,
        "value": value,
        "nonce": w3.eth.get_transaction_count(account.address),
        "chainId": w3.eth.chain_id,
    }

    base_fee = None
    try:
        base_fee = w3.eth.get_block("latest").get("baseFeePerGas")
    except Exception:
        base_fee = None

    if base_fee:
        tip = w3.to_wei(args.priority_gwei, "gwei")
        tx["maxPriorityFeePerGas"] = tip
        tx["maxFeePerGas"] = base_fee * 2 + tip
    else:
        tx["gasPrice"] = w3.eth.gas_price

    try:
        tx["gas"] = int(w3.eth.estimate_gas({k: v for k, v in tx.items() if k != "chainId"}) * 1.2)
    except Exception:
        tx["gas"] = 21000

    if args.dry_run:
        print(json.dumps({"dry_run": True, "tx": {k: str(v) for k, v in tx.items()}}, indent=2))
        return

    signed = account.sign_transaction(tx)
    raw = getattr(signed, "raw_transaction", None) or signed.rawTransaction
    tx_hash = w3.eth.send_raw_transaction(raw)
    print(f"tx: {tx_hash.hex()}")

    if not args.no_wait:
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=args.wait)
        print(json.dumps(
            {
                "status": receipt.status,
                "block": receipt.blockNumber,
                "gas_used": receipt.gasUsed,
            },
            indent=2,
        ))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("new", help="buat wallet baru dan tulis PK ke .env").set_defaults(func=cmd_new)
    sub.add_parser("import", help="impor private key yang sudah ada").set_defaults(func=cmd_import)
    sub.add_parser("address", help="cetak address").set_defaults(func=cmd_address)
    sub.add_parser("show-key", help="cetak private key (untuk impor)").set_defaults(func=cmd_show_key)

    balance = sub.add_parser("balance", help="saldo dan chain id dari RPC")
    balance.set_defaults(func=cmd_balance)

    send = sub.add_parser("send", help="kirim native token")
    send.add_argument("--to", required=True)
    send.add_argument("--value", required=True, help="jumlah dalam ether, misal 0.01")
    send.add_argument("--priority-gwei", default="1.5")
    send.add_argument("--wait", type=int, default=300)
    send.add_argument("--no-wait", action="store_true")
    send.add_argument("--dry-run", action="store_true")
    send.set_defaults(func=cmd_send)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
