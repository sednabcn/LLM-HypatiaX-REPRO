#!/usr/bin/env python3
"""Produce Task 3 descriptive checks and labelled sensitivities; no fitting."""
from __future__ import annotations
import argparse
import csv
import json
import math
from pathlib import Path
import random
from statistics import mean, median

import paper1_prepare_core15_archive as adapter
from paper1_replay_core15_archive import replay
from paper1_analyze_core15 import analyze, percentile

B, C = "hypatia_nollm", "hypatia"
REPS, BOOT_SEED = 10000, 20261227


def interval(values):
    rng = random.Random(BOOT_SEED)
    draws = [mean(rng.choices(values, k=len(values))) for _ in range(REPS)]
    return [percentile(draws, 0.025), percentile(draws, 0.975)]


def calculate(data, eligible, exclude=()):
    groups = []
    for eq in sorted(adapter.IDS, key=int):
        if int(eq) in exclude:
            continue
        pairs = []
        for seed in adapter.SEEDS:
            row = data[seed][eq]
            if eligible(seed, eq, row):
                pairs.append(row[C]["test_r2"] - row[B]["test_r2"])
        groups.append({"equation_id": int(eq), "equation": data[42][eq]["name"],
                       "paired_seeds": len(pairs), "mean_delta": mean(pairs) if pairs else None})
    values = [g["mean_delta"] for g in groups if g["mean_delta"] is not None]
    return {"paired_seed_cells": sum(g["paired_seeds"] for g in groups),
            "equations": len(values), "mean_delta": mean(values), "median_equation_delta": median(values),
            "ci95": interval(values), "equation_results": groups}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact-zip", type=Path, required=True)
    p.add_argument("--correction-ledger", type=Path, default=adapter.LEDGER)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    a = p.parse_args()
    d, prov, audit = adapter.prepare(a.artifact_zip, a.correction_ledger)
    rr = replay(a.artifact_zip, a.correction_ledger, a.source_dir)
    replay_index = {(r["seed"], str(r["equation_id"]), r["arm"]): r for r in rr["records"]}
    assert len(replay_index) == rr["hybrid_formulas_replayed"]
    def finite_pair(seed, eq, row):
        return all(isinstance(row[arm].get("test_r2"), (int,float)) and math.isfinite(row[arm]["test_r2"]) for arm in (B,C))
    def primary(seed, eq, row):
        return finite_pair(seed, eq, row) and row[B]["success"] is True and row[C]["success"] is True
    def strict(seed, eq, row):
        return primary(seed, eq, row) and all(replay_index[seed,eq,arm][metric]["match"] is True
                    for arm in (B,C) for metric in ("test_r2","test_rmse","test_mae","train_r2","train_rmse"))
    primary_stats = calculate(d, primary)
    legacy = analyze(d, prov)
    assert primary_stats["mean_delta"] == legacy["paired_equation_mean_delta_test_r2"]
    assert primary_stats["ci95"] == legacy["equation_cluster_bootstrap_95pct_ci"]
    assert all(replay_index[seed,eq,arm]["test_r2"]["match"] is True for seed in adapter.SEEDS
               for eq in adapter.IDS if primary(seed,eq,d[seed][eq]) for arm in (B,C))
    statuses = {"both_success": 0, "B_only_success": 0, "C_only_success": 0, "neither_success": 0}
    completion = []
    excluded = []
    signature_matches = 0
    override_matches = 0
    pair_rows = []
    for eq in sorted(adapter.IDS, key=int):
        completion_delta = []
        for seed in adapter.SEEDS:
            row = d[seed][eq]
            for arm in adapter.ARMS:
                signature_matches += int(row["arm_protocol_signatures"][arm] == audit["worker_manifests"][seed][arm]["fingerprint_sha256"])
            override_matches += int(row[B].get("search_overrides") == row[C].get("search_overrides"))
            sb, sc = row[B]["success"], row[C]["success"]
            status = ("both_success" if sb and sc else "B_only_success" if sb else "C_only_success" if sc else "neither_success")
            statuses[status] += 1
            completion_delta.append(int(sc) - int(sb))
            if primary(seed,eq,row) and not strict(seed,eq,row):
                excluded.append({"seed":seed,"equation_id":int(eq),"equation":row["name"]})
            pair_rows.append({"seed":seed,"equation_id":int(eq),"equation":row["name"],
                              "B_success":sb,"C_success":sc,"B_test_r2":row[B].get("test_r2"),
                              "C_test_r2":row[C].get("test_r2"),"primary_included":primary(seed,eq,row),
                              "strict_replay_included":strict(seed,eq,row),"success_status":status})
        completion.append(mean(completion_delta))
    result = {
        "campaign_run": adapter.RUN, "artifact_sha256": adapter.SHA, "bootstrap_replicates": REPS,
        "bootstrap_seed": BOOT_SEED, "primary_status": "retrospective complete-case, provisional with training-replay discrepancy",
        "primary": primary_stats, "paired_success_status": statuses,
        "completion_difference": {"mean": mean(completion), "ci95": interval(completion), "n_equations": len(completion)},
        "sensitivity_strict_train_and_test_replay": calculate(d, strict),
        "sensitivity_finite_only": calculate(d, finite_pair),
        "sensitivity_omit_allometric_scaling": calculate(d, primary, exclude=(3,)),
        "strict_training_replay_excludes": excluded,
        "worker_protocol_signature_matches": signature_matches,
        "BC_search_override_matches": override_matches,
        "replay_summary": {k:v for k,v in rr.items() if k!="records"},
        "negative_result": "Primary interval includes zero; no established improvement. Not evidence of equivalence or universal harm."
    }
    a.output_dir.mkdir(parents=True, exist_ok=True)
    (a.output_dir/"core15_task3_statistics.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    with (a.output_dir/"core15_paired_cells.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(pair_rows[0]),lineterminator="\n")
        w.writeheader();w.writerows(pair_rows)
    with (a.output_dir/"core15_equation_results.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(primary_stats["equation_results"][0]),lineterminator="\n")
        w.writeheader();w.writerows(primary_stats["equation_results"])
    print(json.dumps({k:{x:y for x,y in v.items() if x!="equation_results"} if isinstance(v,dict) else v for k,v in result.items() if k!="replay_summary"},indent=2))


if __name__ == "__main__":
    main()
