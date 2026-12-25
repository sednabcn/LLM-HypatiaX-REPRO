#!/usr/bin/env python3
"""Split exp1_v4_failure into worker jobs that finish well inside the job time limit."""
import argparse
import json
import math

EQUATIONS = {"pilot": 24, "full": 340}  # checked against the protocol by the tests
SECONDS_PER_CASE = 30  # pilot runs: median 20 s, longest 32 s
TARGET_S = 3600        # planned work per job; the hard budget is set in the workflow


def plan(set_name, seeds, shards=0):
    n = shards or math.ceil(EQUATIONS[set_name] * SECONDS_PER_CASE / TARGET_S)
    if not 1 <= n * len(seeds) <= 256:
        raise SystemExit(f"{n} parts x {len(seeds)} seeds is outside GitHub's 1-256 job matrix")
    return {"include": [{"seed": s, "shard": i, "shards": n} for s in seeds for i in range(n)]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--set", choices=sorted(EQUATIONS), required=True)
    ap.add_argument("--seeds", required=True, help="comma-separated")
    ap.add_argument("--shards", type=int, default=0, help="parts per seed; default from the set size")
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]
    print("matrix=" + json.dumps(plan(a.set, seeds, a.shards), separators=(",", ":")))
