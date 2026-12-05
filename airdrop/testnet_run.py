#!/usr/bin/env python3
"""Fail-closed plan for the Nilly, Kgiwa, and Gama testnet tasks.

The old VPS references were not valid task runners: nilly_grad.py only opened
Nilly's Graduated filter, k1.py was a read-only Kgiwa page probe, and r16.py
opened Nilly's token-launch form rather than Gama. This file therefore never
launches them. Keep it as a plan until verified runners are added here.
"""
import argparse

TASKS = {
    "nilly": "verify existing KUCHING; buy the top 3 Graduated tokens for 0.001 ETH each",
    "kgiwa": "verify existing KUCHING; buy the top 3 Market tokens for 0.001 ETH each",
    "gama": "verify existing KUCHING; buy the top 3 Tiles sorted new for 0.001 ETH each; check firing",
}

BLOCKERS = {
    "nilly": "the inspected VPS nilly_grad.py only selects the Graduated filter; it does not buy",
    "kgiwa": "the inspected VPS k1.py only reads the Kgiwa page; it does not create or buy",
    "gama": "the inspected VPS r16.py opens Nilly's launch form; it is not a Gama runner",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="comma-separated task names: nilly,kgiwa,gama")
    parser.add_argument("--execute", action="store_true",
                        help="refuse until verified task runners are configured")
    args = parser.parse_args()

    selected = set(args.only.split(",")) if args.only else set(TASKS)
    unknown = selected - set(TASKS)
    if unknown:
        parser.error(f"unknown task(s): {', '.join(sorted(unknown))}")

    print("PLAN ONLY — no browser opened and no transactions sent")
    for name in TASKS:
        if name in selected:
            print(f"{name}: {TASKS[name]}")

    if args.execute:
        print("REFUSED: no verified runner is configured for the selected tasks.")
        for name in TASKS:
            if name in selected:
                print(f"{name}: {BLOCKERS[name]}")
        return 2
    print("Use --execute only after verified, project-contained runners replace these stale VPS references.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
