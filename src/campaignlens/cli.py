"""Analyst commands. The viewer only reads."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

import duckdb

from . import fixtures
from .export import export, whole_period
from .store import Store
from .validate import BatchRejected, parse_day

ROOT = Path(__file__).resolve().parents[2]


def default_store():
    return Path(os.environ.get("CAMPAIGNLENS_STORE", ROOT / "var"))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="run.py", description="CampaignLens local campaign analytics")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("view", help="open the read-only page on this computer only")
    commands.add_parser("demo", help="load the simulated demo data")
    commands.add_parser("fixtures", help="regenerate the simulated files")
    commands.add_parser("reset", help="delete the local store only")
    refresh = commands.add_parser("refresh", help="validate two files and make them the active snapshot")
    refresh.add_argument("campaigns", type=Path)
    refresh.add_argument("performance", type=Path)
    refresh.add_argument("--simulated", action="store_true", required=True,
                         help="confirm the data is simulated, as every output will say so")
    out = commands.add_parser("export", help="write CSV, Excel, HTML and summary_v1 files to a new folder")
    out.add_argument("folder", type=Path)
    out.add_argument("--start", type=parse_day)
    out.add_argument("--end", type=parse_day)
    out.add_argument("--channel")
    out.add_argument("--campaign", dest="campaign_id")
    out.add_argument("--segment")
    args = parser.parse_args(argv)
    if args.command == "view":
        return subprocess.call([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
                                "--server.address", "127.0.0.1", "--server.port", "8603"])
    store = Store(default_store())
    try:
        if args.command == "fixtures":
            fixtures.generate(ROOT / "fixtures")
        elif args.command == "reset":
            store.reset()
        elif args.command == "export":
            snapshot = store.snapshot()
            if snapshot is None:
                raise RuntimeError("load data before exporting: python run.py demo")
            filters = whole_period(snapshot, start=args.start, end=args.end, channel=args.channel,
                                   campaign_id=args.campaign_id, segment=args.segment)
            for reason in export(store, filters, args.folder):
                print("No summary_v1 file:", reason)
            print("Wrote", args.folder)
        else:
            files = ((args.campaigns, args.performance) if args.command == "refresh"
                     else (ROOT / "fixtures/demo/campaigns.csv", ROOT / "fixtures/demo/performance.csv"))
            identity, changed = store.refresh(*files)
            snapshot = store.snapshot()
            print(identity, "loaded" if changed else "already active, nothing changed")
            print(f"{snapshot['row_count']} rows, {snapshot['first_day']} to {snapshot['last_day']}")
    except (BatchRejected, RuntimeError, ValueError, OSError, duckdb.Error) as exc:
        print(f"Failed. The active snapshot is unchanged.\n{exc}", file=sys.stderr)
        return 1
    return 0
