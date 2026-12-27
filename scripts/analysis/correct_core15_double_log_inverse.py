#!/usr/bin/env python3
"""Rescore Core-15 records whose formula was log-inverted twice.

Campaign 49381716759 published some formulas already converted to original
units while also reporting y_log=True, so the evaluator converted them again.
This script regenerates each dataset with the campaign's code, checks its
fingerprint, reproduces the recorded scores, and rescores the affected records
with no outer transform. No provider calls are made.

Run with numpy 2.5.5, scipy 1.18.1, scikit-learn 1.9.1 and sympy 1.14.0, with
--campaign-checkout pointing at a checkout of commit 3f94940a.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import math
import re
import sys
import zipfile
from pathlib import Path

import numpy as np

SPLITS = ("random_8020", "random_4060", "pca_8020", "pca_4060")
SEEDS = (42, 99, 123, 777, 2024)
ARTIFACT_SHA256 = "25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b"
WRAPPED = re.compile(r"-\s*1\)\*sign\(")


def fingerprint(split_metadata, bundle):
    digest = hashlib.sha256()
    digest.update(json.dumps(split_metadata, sort_keys=True, separators=(",", ":")).encode())
    for label, arrays in (
        ("train_bundle", bundle["train"]),
        *[(f"extrapolation_{n}", a) for n, a in sorted(bundle["extrapolation"].items())],
    ):
        digest.update(label.encode())
        for array in arrays:
            value = np.ascontiguousarray(np.asarray(array, dtype=np.float64))
            digest.update(str(value.shape).encode("ascii"))
            digest.update(value.tobytes())
    return digest.hexdigest()


def same(recorded, replayed):
    if recorded is None:
        return replayed is None or not math.isfinite(replayed)
    return replayed is not None and abs(recorded - replayed) <= 1e-8 * max(1, abs(recorded))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifact-zip", required=True, type=Path)
    parser.add_argument("--campaign-checkout", required=True, type=Path)
    parser.add_argument("--record", required=True, type=Path)
    parser.add_argument("--corrected-zip", required=True, type=Path)
    args = parser.parse_args()
    if hashlib.sha256(args.artifact_zip.read_bytes()).hexdigest() != ARTIFACT_SHA256:
        raise SystemExit("Artifact SHA-256 does not match campaign 49381716759")

    sys.path.insert(0, str(args.campaign_checkout.resolve()))
    import sympy as sp
    with contextlib.redirect_stdout(io.StringIO()):
        from hypatiax.core.constants import PHYSICAL_CONSTANTS
        from hypatiax.core.r2_canonical import r2_detail
        from hypatiax.experiments.benchmarks import exp1_ablation as bench
        from hypatiax.tools.symbolic import hybrid_system_v50_2 as hybrid
    equations = {eq["name"]: eq for eq in bench.CORE_15}

    def predictor(expression, names, x_flags, y_log):
        symbolic = sp.sympify(expression, locals={n: sp.Symbol(n) for n in names})
        return hybrid._make_original_space_predictor(
            symbolic, names, names, x_flags, y_log,
            [bench.HybridDiscoverySystem._TRIG_NUMERIC_FUNCS, "numpy"],
            constants=PHYSICAL_CONSTANTS,
        )

    def predict(function, X):
        with np.errstate(all="ignore"):
            return np.asarray(function(X), dtype=float).reshape(-1)

    counts = {"datasets": 0, "exact": 0, "identical_arrays_pca_stats_differ": 0,
              "hybrid_formulas_reproduced": 0}
    corrections, replaced = [], {}
    with zipfile.ZipFile(args.artifact_zip) as source:
        for split in SPLITS:
            method, pct = split.split("_")
            bench.EXP1_SPLIT_METHOD, bench.EXP1_TEST_SIZE = method, int(pct[2:]) / 100
            for seed in SEEDS:
                cache = {}
                for arm in ("pysr_only", "hypatia_nollm", "hypatia"):
                    member = f"core15_matrix/{split}/{arm}/seed{seed}/exp1_ablation_results.json"
                    results = json.loads(source.read(member))
                    changed = False
                    for key, row in results.items():
                        if key.startswith("__"):
                            continue
                        name = row["name"]
                        if name not in cache:
                            with contextlib.redirect_stdout(io.StringIO()):
                                bundle, generated = bench.build_core15_dataset_override(equations[name], seed)
                            recorded = row["dataset_fingerprint"]
                            counts["datasets"] += 1
                            if generated["sha256"] == recorded["sha256"]:
                                counts["exact"] += 1
                            elif fingerprint(recorded["split_metadata"], bundle) == recorded["sha256"]:
                                counts["identical_arrays_pca_stats_differ"] += 1
                            else:
                                raise SystemExit(f"Dataset not reproduced: {split} {seed} {name}")
                            cache[name] = (bundle, recorded["sha256"])
                        bundle, sha = cache[name]
                        if row["dataset_fingerprint"]["sha256"] != sha:
                            raise SystemExit(f"Cross-arm fingerprint mismatch: {split} {seed} {name}")
                        record = row[arm]
                        expression = record.get("best_expression")
                        if arm == "pysr_only" or expression in (None, "", "N/A", "None"):
                            continue
                        names = equations[name]["vars"]
                        X_train, X_test, y_train, y_test = bundle["train"][:4]
                        regimes = bundle["extrapolation"]
                        x_flags, y_log = [False] * len(names), False
                        if record.get("scale_log"):
                            _, _, x_flags, y_log, _ = hybrid.apply_extreme_scale_preprocessing(
                                X_train, y_train, preserve_original_variable_space=False,
                                log_threshold=4, abs_mag_threshold=1e5,
                            )
                        replay = predictor(expression, names, x_flags, y_log)
                        if replay is None:
                            continue
                        test_r2 = bench._safe_r2(y_test, predict(replay, X_test))
                        far_r2 = bench._safe_r2(regimes["far"][1], predict(replay, regimes["far"][0]))
                        if not (same(record.get("test_r2"), test_r2)
                                and same(record.get("extrap_r2_far"), far_r2)):
                            raise SystemExit(f"Recorded score not reproduced: {split} {arm} {seed} {name}")
                        counts["hybrid_formulas_reproduced"] += 1
                        if not (record.get("scale_log") and WRAPPED.search(expression)):
                            continue

                        fixed = predictor(expression, names, [False] * len(names), False)
                        new = {}
                        prediction = predict(fixed, X_test)
                        finite = bool(np.isfinite(prediction).all())
                        for metric, function in (("test_r2", bench._safe_r2),
                                                 ("test_rmse", bench._safe_rmse),
                                                 ("test_mae", bench._safe_mae)):
                            new[metric] = function(y_test, prediction) if finite else None
                        new["predictor_valid"] = finite
                        status, raw = {}, {}
                        for regime, (X_e, y_e) in regimes.items():
                            prediction = predict(fixed, X_e)
                            new[f"extrap_r2_{regime}"] = bench._safe_r2(y_e, prediction)
                            new[f"extrap_rmse_{regime}"] = bench._safe_rmse(y_e, prediction)
                            new[f"extrap_mae_{regime}"] = bench._safe_mae(y_e, prediction)
                            raw[regime], status[regime] = r2_detail(y_e, prediction)
                        new["extrap_r2_raw"], new["extrap_r2_status"] = raw, status
                        primary = [record.get("train_r2"), record.get("train_rmse"),
                                   new["test_r2"], new["test_rmse"], new["test_mae"]]
                        ok = all(v is not None and math.isfinite(v) for v in primary)
                        # Same rule as the campaign: fit success and primary metrics.
                        new["success"] = bool(record.get("fit_status") == "success" and ok)
                        new["evaluation_status"] = "success" if ok else "failed"
                        new["evaluation_error"] = (
                            None if ok else record.get("evaluation_error")
                        )
                        corrections.append({
                            "split": split, "arm": arm, "seed": seed, "eq_i": int(key),
                            "equation": name, "best_expression": expression,
                            "recorded": {k: record.get(k) for k in new},
                            "corrected": new,
                        })
                        record.update(new)
                        changed = True
                    if changed:
                        replaced[member] = json.dumps(results).encode()
        args.corrected_zip.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(args.corrected_zip, "w", zipfile.ZIP_DEFLATED) as target:
            for info in source.infolist():
                target.writestr(info, replaced.get(info.filename, source.read(info.filename)))

    args.record.write_text(json.dumps({
        "schema_version": 1,
        "campaign_run_id": 49381716759,
        "artifact_sha256": ARTIFACT_SHA256,
        "campaign_code_commit": "3f94940a",
        "defect": "original-units formula log-inverted a second time by the evaluator",
        "original_artifact_modified": False,
        "scientific_gate_reevaluated": False,
        "verification": counts,
        "records": corrections,
    }, indent=2, default=float) + "\n", encoding="utf-8")
    print(json.dumps(counts), len(corrections), "records corrected")


if __name__ == "__main__":
    main()
