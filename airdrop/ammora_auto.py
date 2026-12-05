#!/usr/bin/env python3
"""Ammora testnet (ammora.org/waitlist#mission): check-in, GIWA ETH Vault,
5 swap x 0.001 ETH, stake 0.1 tAMM — ditandatangani burner dari .env (RPC GIWA
Sepolia, chain 91342).

STATUS: KERANGKA — kontrak/endpoint belum dipetakan (belum dieksekusi).
Cara memetakan: buka halaman mission di browser box/VPS sambil menangkap network
(page.on('request')) — catat URL API + ABI/alamat kontrak yang dipanggil saat
tiap tombol ditekan, lalu isi konstanta di bawah dan jalankan.
"""
import json
import requests

from wallet import load_key  # baca PK dari .env (tidak lewat chat)

RPC = "https://sepolia-rpc.giwa.io"
CHAIN_ID = 91342
BASE = "https://ammora.org"
# TODO: isi dari hasil pemetaan network di halaman /waitlist#mission
API_CHECKIN = None        # mis. f"{BASE}/api/mission/checkin"
API_VAULT = None          # endpoint deposit GIWA ETH Vault
API_SWAP = None           # endpoint swap (atau kontrak router + calldata)
API_STAKE = None          # endpoint stake tAMM
TAMM_CONTRACT = None      # kontrak ERC-20 tAMM (untuk approve)
STAKE_CONTRACT = None     # kontrak staking
SWAP_ROUTER = None        # kontrak router swap


def api_post(path, payload):
    r = requests.post(f"{BASE}{path}", json=payload, timeout=30)
    return r.json()


def address():
    from wallet import load_key
    from eth_account import Account
    return Account.from_key(load_key()).address


def sign_and_send(tx):
    """Tanda tangani tx EIP-1559 dan kirim via RPC — pola sama dengan skrip
    nilly_buy.py / kgiwa (wallet.py: load_key + signed.raw_transaction)."""
    from wallet import load_key
    from eth_account import Account
    import requests
    acct = Account.from_key(load_key())
    signed = acct.sign_transaction(tx)
    r = requests.post(RPC, json={"jsonrpc": "2.0", "id": 1,
                                 "method": "eth_sendRawTransaction",
                                 "params": ["0x" + signed.raw_transaction.hex()]},
                      timeout=30)
    return r.json()


def check_in():
    assert API_CHECKIN, "API_CHECKIN belum dipetakan"
    return api_post(API_CHECKIN, {"address": address()})


def vault_deposit():
    assert API_VAULT, "API_VAULT belum dipetakan"
    return api_post(API_VAULT, {})


def swap_once(value_wei=10**15):
    """Satu swap 0.001 ETH — calldata router perlu dari pemetaan."""
    assert SWAP_ROUTER, "SWAP_ROUTER belum dipetakan"
    # contoh pola (nilly): NillyRouter.swapExactNativeForTokens — sesuaikan Ammora
    raise NotImplementedError


def stake_tamm(amount_wei=10**17):
    """approve(TAMM_CONTRACT, STAKE_CONTRACT, amount) lalu stake."""
    assert TAMM_CONTRACT and STAKE_CONTRACT, "kontrak tAMM belum dipetakan"
    # 1. approve
    # 2. stake
    raise NotImplementedError


if __name__ == "__main__":
    print(json.dumps({"check_in": "belum dipetakan",
                      "vault": "belum dipetakan",
                      "swaps": "belum dipetakan",
                      "stake": "belum dipetakan"}, indent=1))
