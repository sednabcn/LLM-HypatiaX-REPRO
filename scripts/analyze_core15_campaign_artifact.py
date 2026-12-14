#!/usr/bin/env python3
"""Reanalyse Core-15 aggregate workflow artifact 49381716759.

Input is the ZIP downloaded from GitHub Actions. The script checks the
expected 4 split x 3 arm x 5 seed worker grid, 15 records per worker,
and cross-arm dataset fingerprints before producing descriptive and
equation-clustered paired summaries.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

SPLITS = ("random_8020", "random_4060", "pca_8020", "pca_4060")
ARMS = ("pysr_only", "hypatia_nollm", "hypatia")
SEEDS = (42, 99, 123, 777, 2024)
COMPARISONS = (
    ("hypatia", "pysr_only"),
    ("hypatia", "hypatia_nollm"),
    ("hypatia_nollm", "pysr_only"),
)
N_BOOT = 100_000
BOOT_SEED = 49_381_716_759


def finite(values):
    return [float(x) for x in values if isinstance(x, (int, float)) and math.isfinite(x)]


def write_csv(path: Path, rows: list[dict]):
    if not rows:
        raise ValueError(f"No rows to write: {path}")
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-zip", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    fingerprints = {}
    far_status = defaultdict(Counter)
    llm_calls = Counter()
    model_ids = set()
    prompt_hashes = set()
    source_hashes = set()

    with zipfile.ZipFile(args.artifact_zip) as zf:
        names = set(zf.namelist())
        expected_paths = []
        for split in SPLITS:
            for arm in ARMS:
                for seed in SEEDS:
                    rel = f"core15_matrix/{split}/{arm}/seed{seed}/exp1_ablation_results.json"
                    expected_paths.append(rel)
                    if rel not in names:
                        raise AssertionError(f"Missing worker result: {rel}")
                    obj = json.loads(zf.read(rel))
                    manifest = obj["__reproducibility_manifest__"]
                    cfg = manifest["experiment_config"]
                    model_ids.add(manifest.get("model_identifier"))
                    prompt_hashes.add(manifest.get("prompt_template_sha256"))
                    source_hashes.add(manifest.get("sources_sha256", {}).get("benchmark"))
                    if cfg.get("seed") != seed:
                        raise AssertionError(f"Seed mismatch in {rel}")
                    if cfg.get("data", {}).get("n") != 200:
                        raise AssertionError(f"Unexpected sample count in {rel}")
                    if cfg.get("data", {}).get("noise") != 0.05:
                        raise AssertionError(f"Unexpected noise level in {rel}")
                    if len([k for k in obj if k.isdigit()]) != 15:
                        raise AssertionError(f"Expected 15 equation records in {rel}")

                    for eq_i in range(15):
                        rec = obj[str(eq_i)]
                        fp = rec.get("dataset_fingerprint", {}).get("sha256")
                        if not fp:
                            raise AssertionError(f"Missing dataset fingerprint: {rel} eq={eq_i}")
                        fingerprints[(split, seed, eq_i, arm)] = fp
                        m = rec[arm]
                        st = m.get("extrap_r2_status", {})
                        st = st.get("far") if isinstance(st, dict) else st
                        st_label = "unavailable" if st is None else str(st)
                        far_status[(split, arm)][st_label] += 1
                        llm_calls[(split, arm)] += int(bool(m.get("llm_called")))
                        rows.append({
                            "split": split, "arm": arm, "seed": seed, "eq_i": eq_i,
                            "equation": rec.get("name"), "fingerprint": fp,
                            "completed": bool(m.get("completed")),
                            "success": bool(m.get("success")),
                            "scientific_status": m.get("scientific_status"),
                            "test_r2": m.get("test_r2"),
                            "far_r2": m.get("extrap_r2_far"),
                            "total_time_s": m.get("total_time_s"),
                        })

        if len(expected_paths) != 60:
            raise AssertionError("Internal expected worker count is not 60")
        actual = [n for n in names if n.startswith("core15_matrix/") and n.endswith("/exp1_ablation_results.json")]
        if len(actual) != 60:
            raise AssertionError(f"Expected exactly 60 result files, found {len(actual)}")
        if len(rows) != 900:
            raise AssertionError(f"Expected 900 equation records, found {len(rows)}")
        if len(model_ids) != 1 or len(prompt_hashes) != 1 or len(source_hashes) != 1:
            raise AssertionError("Model, prompt, or benchmark-source identity differs across workers")

    mismatch_groups = []
    for split in SPLITS:
        for seed in SEEDS:
            for eq_i in range(15):
                fps = {fingerprints[(split, seed, eq_i, arm)] for arm in ARMS}
                if len(fps) != 1:
                    mismatch_groups.append((split, seed, eq_i))
    if mismatch_groups:
        raise AssertionError(f"Cross-arm dataset fingerprints mismatch in {len(mismatch_groups)} groups")

    summary = []
    for split in SPLITS:
        for arm in ARMS:
            group = [r for r in rows if r["split"] == split and r["arm"] == arm]
            test = finite([r["test_r2"] for r in group])
            far = finite([r["far_r2"] for r in group])
            times = finite([r["total_time_s"] for r in group])
            statuses = far_status[(split, arm)]
            summary.append({
                "split": split, "arm": arm, "n": len(group),
                "completed": sum(r["completed"] for r in group),
                "success": sum(r["success"] for r in group),
                "gate_pass": sum(r["scientific_status"] == "pass" for r in group),
                "gate_fail": sum(r["scientific_status"] == "failed" for r in group),
                "finite_test_r2": len(test),
                "median_test_r2": f"{np.median(test):.8f}" if test else "",
                "finite_far_r2": len(far),
                "median_far_r2": f"{np.median(far):.8f}" if far else "",
                "median_runtime_s": f"{np.median(times):.8f}" if times else "",
                "far_ok": statuses["ok"],
                "far_catastrophic": statuses["catastrophic"],
                "far_nonfinite": statuses["nonfinite_pred"],
                "far_out_of_range": statuses["pred_out_of_range"],
                "far_unavailable": statuses["unavailable"],
                "llm_calls": llm_calls[(split, arm)],
            })
    write_csv(args.output_dir / "core15_campaign_49381716759_split_summary.csv", summary)

    # Paired far-R2 analysis: pair finite seed records, take the median
    # within each equation, then bootstrap equation clusters.
    lookup = {(r["split"], r["arm"], r["seed"], r["eq_i"]): r for r in rows}
    rng = np.random.default_rng(BOOT_SEED)
    paired = []
    for split in SPLITS:
        for arm_a, arm_b in COMPARISONS:
            cell_deltas = defaultdict(list)
            for seed in SEEDS:
                for eq_i in range(15):
                    a = lookup[(split, arm_a, seed, eq_i)]["far_r2"]
                    b = lookup[(split, arm_b, seed, eq_i)]["far_r2"]
                    if (isinstance(a, (int, float)) and math.isfinite(a)
                            and isinstance(b, (int, float)) and math.isfinite(b)):
                        cell_deltas[eq_i].append(float(a) - float(b))
            eq_deltas = np.asarray([np.median(v) for v in cell_deltas.values() if v], dtype=float)
            if len(eq_deltas) == 0:
                raise AssertionError(f"No paired equation clusters for {split}: {arm_a} vs {arm_b}")
            boot = np.median(rng.choice(eq_deltas, size=(N_BOOT, len(eq_deltas)), replace=True), axis=1)
            p = float(wilcoxon(eq_deltas, zero_method="wilcox", alternative="two-sided").pvalue) if np.any(eq_deltas) else 1.0
            paired.append({
                "split": split, "contrast": f"{arm_a} - {arm_b}",
                "paired_seed_cells": sum(len(v) for v in cell_deltas.values()),
                "equation_clusters": len(eq_deltas),
                "median_eq_paired_delta_farR2": f"{np.median(eq_deltas):.10f}",
                "cluster_boot_lo": f"{np.quantile(boot, 0.025):.10f}",
                "cluster_boot_hi": f"{np.quantile(boot, 0.975):.10f}",
                "wilcoxon_p_exploratory": f"{p:.8f}",
            })

    # Holm step-down adjustment over all 12 split x pairwise-arm tests.
    order = sorted(range(len(paired)), key=lambda i: float(paired[i]["wilcoxon_p_exploratory"]))
    running = 0.0
    adjusted = [1.0] * len(paired)
    m = len(paired)
    for rank, idx in enumerate(order):
        raw = float(paired[idx]["wilcoxon_p_exploratory"])
        running = max(running, (m - rank) * raw)
        adjusted[idx] = min(1.0, running)
    for i, value in enumerate(adjusted):
        paired[i]["holm_p_12"] = f"{value:.8f}"
    write_csv(args.output_dir / "core15_campaign_49381716759_paired_far_r2.csv", paired)

    status_rows = []
    for split in SPLITS:
        for arm in ARMS:
            c = far_status[(split, arm)]
            status_rows.append({"split": split, "arm": arm, **{
                key: c[label] for key, label in (
                    ("ok", "ok"), ("catastrophic", "catastrophic"),
                    ("nonfinite_pred", "nonfinite_pred"),
                    ("pred_out_of_range", "pred_out_of_range"),
                    ("unavailable", "unavailable"))}})
    write_csv(args.output_dir / "core15_campaign_49381716759_far_status.csv", status_rows)

    print(json.dumps({
        "worker_result_files": 60, "equation_records": 900,
        "fingerprint_groups_checked": 300, "fingerprint_mismatches": 0,
        "model_identifier": next(iter(model_ids)),
        "prompt_template_sha256": next(iter(prompt_hashes)),
        "benchmark_source_sha256": next(iter(source_hashes)),
        "output_dir": str(args.output_dir),
    }, indent=2))


if __name__ == "__main__":
    main()
