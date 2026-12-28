#!/usr/bin/env python3
"""Prepare a hash-pinned historical Core-15 archive; no fitting or API calls."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import zipfile

SHA = "25c26271e5728cddebadef5bde476253d82727e935d57e550dae12b82896fe1b"
LEDGER_SHA = "b65a42e5de379d85be657806ee0d672562439c62daa48ce508e6380da31b3fdb"
RUN = 49381716759
SPLIT = "random_8020"
SEEDS = (42, 99, 123, 777, 2024)
ARMS = ("pysr_only", "hypatia_nollm", "hypatia")
IDS = {str(i) for i in range(15)}
REPO = Path(__file__).resolve().parents[2]
LEDGER = REPO / "docs/exp1/CORE15_DOUBLE_LOG_INVERSE_CORRECTION_2026-12-27.json"
FIELDS = (
    "condition", "completed", "success", "fit_status", "evaluation_status",
    "evaluation_error", "predictor_valid", "train_r2", "train_rmse",
    "test_r2", "test_rmse", "test_mae", "test_scope", "scientific_status",
    "best_expression", "scale_log", "x_normalization_scales",
    "formula_display_annotation", "engine_version", "search_profile",
    "search_overrides", "wall_clock_budget_s", "pysr_attempts_allowed",
    "llm_enabled", "llm_called", "llm_attempted", "llm_provider_request_count",
    "llm_model", "llm_temperature_requested", "llm_temperature_sent",
    "selected_route", "selected_predictor_identity", "complexity", "total_time_s",
    "llm_input_tokens", "llm_output_tokens", "llm_cost_usd",
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def equal(a, b):
    # The published Python JSON ledger contains NaN and Infinity in far metrics.
    if isinstance(a, float) and isinstance(b, float) and math.isnan(a) and math.isnan(b):
        return True
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    return a == b


def json_safe(v):
    if isinstance(v, float) and not math.isfinite(v):
        return None
    if isinstance(v, dict):
        return {k: json_safe(x) for k, x in v.items()}
    if isinstance(v, list):
        return [json_safe(x) for x in v]
    return v


def correction_map(path):
    ledger = json.loads(path.read_text())
    require(ledger["campaign_run_id"] == RUN and ledger["artifact_sha256"] == SHA,
            "correction ledger is not for the pinned archive")
    require(ledger["original_artifact_modified"] is False and ledger["scientific_gate_reevaluated"] is False,
            "unexpected correction provenance")
    rows = ledger["records"]
    keys = [(r["split"], r["arm"], r["seed"], str(r["eq_i"])) for r in rows]
    require(len(rows) == len(set(keys)) == 8, "expected eight unique correction records")
    return ledger, {k: r for k, r in zip(keys, rows) if k[0] == SPLIT}


def apply_correction(row, rec, correction):
    require(row["name"] == correction["equation"] and rec.get("best_expression") == correction["best_expression"],
            "correction equation or formula mismatch")
    old, new = correction["recorded"], correction["corrected"]
    require(old.keys() == new.keys(), "correction field mismatch")
    for field, value in old.items():
        require(equal(rec.get(field), value), f"correction old value mismatch: {field}")
    rec.update(new)


def prepare(archive: Path, ledger_path: Path):
    require(digest(archive) == SHA, "archive SHA-256 mismatch")
    require(digest(ledger_path) == LEDGER_SHA, "correction ledger SHA-256 mismatch")
    ledger, corrections = correction_map(ledger_path)
    results, manifests, worker_markers, changes, provenance = {}, {}, {}, [], {}
    counts = {a: Counter() for a in ARMS}
    budget = {a: Counter() for a in ARMS}
    baseline = None
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), "duplicate ZIP member")
        expected = {f"core15_matrix/{SPLIT}/{a}/seed{s}/exp1_ablation_results.json"
                    for s in SEEDS for a in ARMS}
        actual = {n for n in names if n.startswith(f"core15_matrix/{SPLIT}/")
                  and n.endswith("/exp1_ablation_results.json")}
        require(actual == expected, "primary worker grid mismatch")
        for seed in SEEDS:
            combined, manifests[seed], worker_markers[seed] = {}, {}, {}
            for arm in ARMS:
                prefix = f"core15_matrix/{SPLIT}/{arm}/seed{seed}/"
                obj = json.loads(z.read(prefix + "exp1_ablation_results.json"))
                manifest = obj.pop("__reproducibility_manifest__")
                cfg = manifest["experiment_config"]
                marker = json.loads(z.read(prefix + "core15_arm_worker_complete.json"))
                require(set(obj) == IDS, f"equation grid mismatch: {prefix}")
                require(cfg["seed"] == seed and cfg["search_profile"] == "baseline", f"worker configuration mismatch: {prefix}")
                d = cfg["data"]
                require(d["split_method"] == "random" and d["split_label"] == SPLIT
                        and d["holdout_fraction"] == 0.2 and d["n"] == 200 and d["noise"] == 0.05,
                        f"split configuration mismatch: {prefix}")
                require(marker["status"] == "complete" and marker["arm"] == arm
                        and marker["seed"] == seed and marker["split_protocol"] == SPLIT
                        and marker["equations_expected"] == marker["equations_terminal"] == 15
                        and marker["reproducibility_fingerprint"] == manifest["fingerprint_sha256"],
                        f"worker completion mismatch: {prefix}")
                # Full archived manifest retained. Only explicitly seed-dependent
                # fields are removed for comparison across repeated seeds.
                normalized = json.loads(json.dumps(manifest))
                normalized.pop("fingerprint_sha256")
                nc = normalized["experiment_config"]
                nc.pop("seed")
                require(nc["flags"].pop("PYTHONHASHSEED") == str(seed), "hash seed mismatch")
                if baseline is None:
                    baseline = normalized
                require(normalized == baseline, f"unexpected worker protocol difference: {prefix}")
                if manifests[seed]:
                    require(manifest == next(iter(manifests[seed].values())),
                            f"same-seed archived manifests differ: {prefix}")
                manifests[seed][arm] = manifest
                worker_markers[seed][arm] = marker
                for eq, row in obj.items():
                    rec = row[arm]
                    fp = row["dataset_fingerprint"]
                    require(isinstance(fp["sha256"], str) and len(fp["sha256"]) == 64
                            and fp["split_method"] == "random" and fp["holdout_fraction"] == 0.2
                            and fp["split_is_transductive"] is False,
                            f"invalid fingerprint/split: {prefix}{eq}")
                    identity = {k: row[k] for k in ("name", "domain", "dataset_fingerprint", "_protocol_signature")}
                    entry = combined.setdefault(eq, identity.copy())
                    # Protocol signature may encode arm; retain independently rather than assume equivalence.
                    require(all(entry[k] == identity[k] for k in ("name", "domain", "dataset_fingerprint")),
                            f"cross-arm data mismatch: {prefix}{eq}")
                    entry.setdefault("arm_protocol_signatures", {})[arm] = identity["_protocol_signature"]
                    require(rec["condition"] == arm and rec["completed"] is True
                            and type(rec["success"]) is bool and rec["test_scope"] == "untouched_outer_test",
                            f"invalid terminal record: {prefix}{eq}")
                    if arm != "pysr_only":
                        enabled = arm == "hypatia"
                        require(rec["llm_enabled"] is enabled and rec["llm_called"] is enabled
                                and rec["llm_attempted"] is enabled
                                and rec["llm_provider_request_count"] == int(enabled),
                                f"LLM telemetry mismatch: {prefix}{eq}")
                        require(rec["search_profile"] == "baseline", f"unexpected search profile: {prefix}{eq}")
                    key = (SPLIT, arm, seed, eq)
                    if key in corrections:
                        correction = corrections.pop(key)
                        apply_correction(row, rec, correction)
                        changes.append({"arm": arm, "seed": seed, "equation_id": eq,
                                        "equation": row["name"], "recorded": json_safe(correction["recorded"]),
                                        "corrected": json_safe(correction["corrected"])})
                    entry[arm] = json_safe({k: rec[k] for k in FIELDS if k in rec})
                    c = counts[arm]
                    c["attempts"] += 1
                    c["success"] += int(rec["success"])
                    v = rec.get("test_r2")
                    c["finite_test_r2"] += int(isinstance(v, (int,float)) and math.isfinite(v))
                    c["gate_pass"] += int(rec.get("scientific_status") == "pass")
                    c["llm_calls"] += int(rec.get("llm_called") is True)
                    if arm != "pysr_only":
                        c["llm_attempts"] += int(rec["llm_attempted"])
                    budget[arm][str((rec.get("wall_clock_budget_s"), rec.get("pysr_attempts_allowed"),
                                     rec.get("engine_version")))] += 1
            results[seed] = combined
            m = manifests[seed]["hypatia"]
            cfg = m["experiment_config"]
            provenance[seed] = {
                "seed": seed, "source_revision": None,  # not recorded in worker manifest
                "benchmark_script_sha256": m["sources_sha256"]["benchmark"],
                "engine_version": sorted({e["hypatia"]["engine_version"] for e in combined.values()}),
                "populations": cfg["populations"], "niterations": cfg["niterations"],
                "pysr_timeout_s": cfg["pysr_timeout_s"], "method_timeout_s": cfg["method_timeout_s"],
                "hypatia_max_retries": cfg["hypatia_max_retries"], "post_process_budget_s": cfg["post_process_budget_s"],
                "model_string": m["model_identifier"], "flags": cfg["flags"],
                "search_profile": cfg["search_profile"], "search_overrides": cfg["search_overrides"],
                "split_method": cfg["data"]["split_method"], "split_test_size": cfg["data"]["holdout_fraction"],
                "split_label": cfg["data"]["split_label"], "split_protocol_version": cfg["data"]["split_protocol_version"],
            }
    require(not corrections and len(changes) == 2, "unapplied or unexpected primary correction records")
    for eq in IDS:
        require(len({(results[s][eq]["name"], results[s][eq]["domain"]) for s in SEEDS}) == 1,
                f"equation identity differs across seeds: {eq}")
    require(digest(archive) == SHA, "archive changed during preparation")
    audit = {
        "schema_version": 1, "campaign_run_id": RUN, "archive_sha256": SHA,
        "archive_byte_digest_verified": True, "correction_ledger_sha256": digest(ledger_path),
        "split": SPLIT, "workers_verified": 15, "matched_fingerprint_groups": 75,
        "corrections": changes, "counts": counts, "recorded_budget_engine_counts": budget,
        "worker_manifests": manifests, "worker_completion_markers": worker_markers,
        "scientific_gate_reevaluated": False, "score_replay_performed_here": False,
        "prior_reported_replay": ledger["verification"],
        "reported_correction_campaign_code": ledger["campaign_code_commit"],
        "limitations": [
            "Recorded fingerprints match; arrays were not independently regenerated here.",
            "Worker manifests are shared configuration records, not proof of identical realised compute.",
            "Reported worker code and engine_version must not be conflated with a v50.2 product label.",
            "Training-score and corrected test-score replay not rerun here; prior ledger documents hybrid replay.",
            "No primary effect computed; Task 3 must validate provenance/replay and interpret historical configurations.",
        ],
    }
    return results, provenance, audit


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact-zip", type=Path, required=True)
    p.add_argument("--correction-ledger", type=Path, default=LEDGER)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    require(args.output.resolve() not in (args.artifact_zip.resolve(), args.correction_ledger.resolve()),
            "output must not overwrite input")
    results, provenance, audit = prepare(args.artifact_zip, args.correction_ledger)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({"results": results, "provenance": provenance, "audit": audit},
                                      indent=2, allow_nan=False) + "\n")
    print("PASS: archive input prepared; no paired effect computed")
    print(json.dumps({"counts": audit["counts"], "corrections": len(audit["corrections"]),
                      "matched_fingerprint_groups": audit["matched_fingerprint_groups"]}))


if __name__ == "__main__":
    main()
