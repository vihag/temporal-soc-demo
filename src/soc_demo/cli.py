"""soc-demo: play the presenter runbook against a running temporal-soc-agents console.

soc-demo run                      # with captions and pauses (the demo)
soc-demo run --fast               # no pauses (the end-to-end test)
soc-demo check                    # only compare the live API with the pinned contract
soc-demo pin                      # re-pin contract/openapi.json from the live app (on purpose)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

import httpx

from soc_demo.contract import PINNED, Contract, ContractDrift
from soc_demo.director import Director, RunbookFailed, load

TOUR = Path(__file__).resolve().parents[2] / "runbooks" / "tour.yaml"


def main() -> None:
    parser = argparse.ArgumentParser(prog="soc-demo", description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://127.0.0.1:8080", help="the app's console")
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("--fast", action="store_true", help="no presenter pauses (the e2e test)")
    run.add_argument("--runbook", default=str(TOUR))
    run.add_argument("--prefix", help="alert id prefix (default DEMO-<time>)")
    sub.add_parser("check")
    sub.add_parser("pin")
    args = parser.parse_args()

    try:
        if args.cmd == "run":
            director = Director(args.base_url, fast=args.fast)
            director.prefix = args.prefix or director.prefix
            asyncio.run(director.run(load(args.runbook)))
        else:
            live = httpx.get(f"{args.base_url}/openapi.json", timeout=10).json()
            if args.cmd == "check":
                Contract.pinned().check(live)
                print(f"OK: {args.base_url} serves contract {live['info']['version']}")
            else:
                PINNED.write_text(json.dumps(live, indent=2, sort_keys=True) + "\n")
                print(f"pinned contract {live['info']['version']} -> {PINNED}")
    except (ContractDrift, RunbookFailed) as err:
        sys.exit(f"FAILED: {err}")
    except httpx.ConnectError:
        sys.exit(f"FAILED: nothing answers at {args.base_url}; is the console running?")
