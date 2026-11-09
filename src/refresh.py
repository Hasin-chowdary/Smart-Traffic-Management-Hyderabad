"""Keep the portal's forecasts current.

The collector alone keeps the live map current -- the API rebuilds its cache
whenever a new poll lands. Forecasts are different: they run through
conflation, aggregation and the model, so they only move when this runs.

Run alongside the collector and the portal is fully live with no manual steps:

    python -m src.data.tile_collector      # terminal 1
    python -m src.refresh --loop           # terminal 2
    python -m uvicorn src.api.main:app --port 8000   # terminal 3

Conflation is incremental and free-flow barely moves once established, so a
loop iteration is cheap; both are skipped unless due.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from datetime import datetime, timedelta

from src.config import CONFIG, ROOT, data_path

TZ_NOTE = CONFIG["city"]["timezone"]


def run(args: list[str], label: str) -> bool:
    """Run one pipeline stage, returning whether it succeeded."""
    started = time.time()
    proc = subprocess.run([sys.executable, "-m", *args], cwd=ROOT,
                          capture_output=True, text=True)
    took = time.time() - started
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout).strip().splitlines()[-3:]
        print(f"  {label:<22} FAILED ({took:.0f}s)")
        for line in tail:
            print(f"      {line}")
        return False
    print(f"  {label:<22} ok ({took:.0f}s)")
    return True


def stale_hours(path) -> float:
    """Age of a file in hours; infinite when it does not exist."""
    if not path.exists():
        return float("inf")
    age = time.time() - path.stat().st_mtime
    return age / 3600


def refresh_once(tier: str, model: str, freeflow_every_h: float,
                 conflate_every_h: float) -> bool:
    now = datetime.now()
    print(f"[{now:%Y-%m-%d %H:%M:%S}] refreshing")

    # New tile geometries appear steadily, but conflation is incremental and
    # only worth running occasionally.
    if stale_hours(data_path("network", "tile_to_segment.parquet")) >= conflate_every_h:
        if not run(["src.data.conflate"], "conflate"):
            return False
    else:
        print(f"  {'conflate':<22} skipped (recent)")

    if not run(["src.data.aggregate", "--tier", tier], "aggregate core"):
        return False

    # Free-flow is a slow-moving baseline; recomputing it every few minutes
    # would burn time to change almost nothing.
    if stale_hours(data_path("network", "freeflow.parquet")) >= freeflow_every_h:
        run(["src.data.aggregate"], "aggregate all")
        run(["src.data.freeflow"], "freeflow")
    else:
        print(f"  {'freeflow':<22} skipped (recent)")

    if not run(["src.features.graph_dataset", "--tier", tier,
                "--test-days", "2"], "graph dataset"):
        return False
    if not run(["src.models.predict", "--model", model], "predict"):
        return False

    import pandas as pd
    fc = pd.read_parquet(data_path("processed", "forecast_core.parquet"))
    if "stale_min" in fc.columns:
        mins = int(fc["stale_min"].iloc[0])
        state = "current" if mins <= 90 else "STALE"
        print(f"  forecast anchor is {mins} min old — {state}")
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default="core")
    ap.add_argument("--model", default="lstm")
    ap.add_argument("--loop", action="store_true", help="keep refreshing")
    ap.add_argument("--every", type=int, default=20,
                    help="minutes between refreshes when looping")
    ap.add_argument("--freeflow-every-h", type=float, default=12.0)
    ap.add_argument("--conflate-every-h", type=float, default=6.0)
    args = ap.parse_args()

    while True:
        ok = refresh_once(args.tier, args.model,
                          args.freeflow_every_h, args.conflate_every_h)
        if not args.loop:
            raise SystemExit(0 if ok else 1)
        nxt = datetime.now() + timedelta(minutes=args.every)
        print(f"  next refresh {nxt:%H:%M:%S}\n")
        time.sleep(args.every * 60)


if __name__ == "__main__":
    main()
