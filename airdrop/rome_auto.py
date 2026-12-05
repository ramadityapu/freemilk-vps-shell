#!/usr/bin/env python3
"""Rome Ostia testnet: claim faucet, swap, add LP, bridge — burner dari .env.

STATUS: KERANGKA — chain, kontrak, dan endpoint belum dipetakan (belum dieksekusi).
Langkah pemetaan:
1. Cek chainId & RPC: buka https://ostia.testnet.romeprotocol.xyz/ dan
   https://swap.ostia.testnet.romeprotocol.xyz/ di browser (CDP), tangkap
   `page.on('request')` — catat RPC, kontrak router, LP, bridge, faucet.
2. Faucet: biasanya tombol "Claim" → POST endpoint (butuh captcha? catat).
3. Swap: calldata router (like nilly_buy.py pattern).
4. Add LP: approve token A/B lalu addLiquidity di kontrak LP.
5. Bridge: kontrak bridge (arah in/out — pastikan testnet ke testnet).
Semua ditandatangani burner (`eth_account`) — sama seperti skrip Nilly/Kgiwa/Gama.
"""
import json

# TODO konstanta kontrak (isi setelah pemetaan network di browser):
ROUTER = None
LP_CONTRACT = None
BRIDGE_CONTRACT = None
TOKEN_A = None
TOKEN_B = None


def claim_faucet():
    raise NotImplementedError("endpoint faucet belum dipetakan")


def swap(value_wei=10**15):
    raise NotImplementedError("router/calldata swap belum dipetakan")


def add_lp(value_a=10**15, value_b=10**15):
    raise NotImplementedError("kontrak LP belum dipetakan")


def bridge(value_wei=10**15):
    raise NotImplementedError("kontrak bridge belum dipetakan")


if __name__ == "__main__":
    print(json.dumps({"status": "kerangka — perlu pemetaan network di browser"}, indent=1))
