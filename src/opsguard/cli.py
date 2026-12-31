"""Reproducible command-line entry point."""
from __future__ import annotations

import argparse
import json
import platform
import numpy as np
import pandas as pd
import sklearn
from pathlib import Path
import sys

from .data import AcquisitionError, acquire, collect
from .model import run_benchmark


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".part")
    tmp.write_text(json.dumps(value, indent=2) + "\n")
    tmp.replace(path)


def main(argv=None):
    p = argparse.ArgumentParser(prog="opsguard")
    commands = p.add_subparsers(dest="command", required=True)
    for action in ("fetch", "inspect", "evaluate"):
        s = commands.add_parser(action)
        s.add_argument("--mode", choices=["sample", "full"], required=True)
        s.add_argument("--data-dir", type=Path, default=Path("data/private"))
        if action != "fetch":
            s.add_argument("--fraction", type=float, default=None,
                help="deterministic retained fraction (sample default 1; full default 0.01)")
            s.add_argument("--output", type=Path)
    args = p.parse_args(argv)
    try:
        provenance = acquire(args.mode, args.data_dir)
        if args.command == "fetch":
            print(json.dumps(provenance, indent=2))
            return 0
        fraction = args.fraction if args.fraction is not None else (1.0 if args.mode == "sample" else .01)
        rows, population = collect(args.mode, args.data_dir, fraction)
        public = {
            "provenance": provenance,
            "software_versions": {"python": platform.python_version(), "numpy": np.__version__,
                                  "pandas": pd.__version__, "scikit_learn": sklearn.__version__},
            "population": {key: population[key] for key in
                           ("lines", "valid", "malformed", "alerts", "fraction", "seed")},
            "population_observed_days": len(population["counts"]),
            "population_start_date": min(population["counts"]).isoformat(),
            "population_end_date": max(population["counts"]).isoformat(),
            "retained_rows": len(rows), "retained_alerts": sum(r.alert for r in rows),
            "scope": "official 2k sample only, not full BGL" if args.mode == "sample"
                     else "full archive; retained fraction reported, not all rows modeled",
        }
        if args.command == "evaluate":
            public.update(run_benchmark(rows, population["counts"]))
        if args.output:
            write_json(args.output, public)
        print(json.dumps(public, indent=2))
        return 0
    except (AcquisitionError, ValueError) as exc:
        # Error messages are intentionally generic, never include a raw log line.
        print(f"opsguard: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
