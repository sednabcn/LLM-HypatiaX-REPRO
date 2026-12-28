#!/usr/bin/env python3
"""Paper 1 paired Core-15 analysis. Offline only: no model fitting or API calls.

Primary contrast: test R² (HDS with LLM - HDS without LLM), paired by
equation and averaged across the five repeated seeds. Bootstrap resampling is
at the equation level; seeds and rows are never treated as independent units.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from statistics import mean, stdev

SEEDS = (42, 99, 123, 777, 2024)
ARMS = ("hypatia", "hypatia_nollm")
EXPECTED_EQUATIONS = tuple(str(i) for i in range(15))
PROTOCOL_FIELDS = (
    "source_revision", "benchmark_script_sha256", "engine_version",
    "populations", "niterations", "pysr_timeout_s", "method_timeout_s",
    "hypatia_max_retries", "post_process_budget_s", "model_string",
    "flags", "search_profile", "search_overrides", "split_method",
    "split_test_size", "split_label", "split_protocol_version",
)


def finite(value):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def seed_dir(root: Path, seed: int) -> Path:
    return root / ("exp1_ablation" if seed == 42 else f"exp1_ablation_seed{seed}")


def load(root: Path):
    data_by_seed, provenance_by_seed = {}, {}
    for seed in SEEDS:
        directory = seed_dir(root, seed)
        rp, pp = directory / "exp1_ablation_results.json", directory / "provenance_map_exp1.json"
        if not rp.is_file() or not pp.is_file():
            raise ValueError(f"seed {seed}: missing results/provenance under {directory}")
        results, provenance = json.loads(rp.read_text()), json.loads(pp.read_text())
        if not isinstance(results, dict) or set(results) != set(EXPECTED_EQUATIONS):
            raise ValueError(f"seed {seed}: expected exactly Core-15 equation IDs 0..14")
        if provenance.get("seed") != seed:
            raise ValueError(f"seed {seed}: provenance seed mismatch")
        if provenance.get("split_method") != "random" or finite(provenance.get("split_test_size")) != 0.2:
            raise ValueError(f"seed {seed}: Paper 1 requires the documented random 80/20 in-domain split")
        if provenance.get("search_profile") != "baseline":
            raise ValueError(f"seed {seed}: non-baseline search profile is outside the frozen Paper 1 scope")
        for eq_id in EXPECTED_EQUATIONS:
            eq = results[eq_id]
            if not isinstance(eq, dict):
                raise ValueError(f"seed {seed}, equation {eq_id}: malformed result")
            for arm in ("pysr_only", *ARMS):
                row = eq.get(arm)
                if not isinstance(row, dict) or row.get("completed") is not True:
                    raise ValueError(f"seed {seed}, equation {eq_id}: incomplete {arm} record")
                if not isinstance(row.get("success"), bool):
                    raise ValueError(f"seed {seed}, equation {eq_id}: missing {arm}.success")
                if row.get("test_scope") != "untouched_outer_test":
                    raise ValueError(f"seed {seed}, equation {eq_id}, {arm}: not an untouched outer test")
        data_by_seed[seed], provenance_by_seed[seed] = results, provenance

    baseline = provenance_by_seed[SEEDS[0]]
    for seed in SEEDS[1:]:
        other = provenance_by_seed[seed]
        for field in PROTOCOL_FIELDS:
            if other.get(field) != baseline.get(field):
                raise ValueError(f"cross-seed protocol mismatch for {field}: seed {SEEDS[0]} vs {seed}")
    for eq_id in EXPECTED_EQUATIONS:
        identity = (data_by_seed[SEEDS[0]][eq_id].get("name"),
                    data_by_seed[SEEDS[0]][eq_id].get("domain"))
        for seed in SEEDS[1:]:
            eq = data_by_seed[seed][eq_id]
            if (eq.get("name"), eq.get("domain")) != identity:
                raise ValueError(f"equation identity/domain mismatch for equation {eq_id}, seed {seed}")
    return data_by_seed, provenance_by_seed


def percentile(values, p):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered) - 1) * p
    lo, hi = math.floor(position), math.ceil(position)
    if lo == hi:
        return ordered[lo]
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (position - lo)


def analyze(data_by_seed, provenance_by_seed, bootstrap_reps=10000, bootstrap_seed=20261227):
    equation_rows = []
    arm_counts = {arm: {"attempted": 0, "successful": 0} for arm in ARMS}
    llm_telemetry = {"llm_arm_calls": 0, "no_llm_arm_calls": 0,
                     "no_llm_arm_attempts": 0, "unknown_llm_arm_call_status": 0}
    for eq_id in EXPECTED_EQUATIONS:
        per_seed_delta, arm_values = [], {arm: [] for arm in ARMS}
        name = data_by_seed[SEEDS[0]][eq_id].get("name", eq_id)
        for seed in SEEDS:
            eq = data_by_seed[seed][eq_id]
            rows = {arm: eq[arm] for arm in ARMS}
            for arm, row in rows.items():
                arm_counts[arm]["attempted"] += 1
                if row.get("success") is True:
                    arm_counts[arm]["successful"] += 1
                    value = finite(row.get("test_r2"))
                    if value is not None:
                        arm_values[arm].append(value)
            on, off = rows["hypatia"], rows["hypatia_nollm"]
            if on.get("llm_called") is True:
                llm_telemetry["llm_arm_calls"] += 1
            if off.get("llm_called") is True:
                llm_telemetry["no_llm_arm_calls"] += 1
            if off.get("llm_attempted") is True:
                llm_telemetry["no_llm_arm_attempts"] += 1
            if off.get("llm_called") is None or off.get("llm_attempted") is None:
                llm_telemetry["unknown_llm_arm_call_status"] += 1
            if on.get("success") is True and off.get("success") is True:
                a, b = finite(on.get("test_r2")), finite(off.get("test_r2"))
                if a is not None and b is not None:
                    per_seed_delta.append(a - b)
        equation_rows.append({
            "equation_id": int(eq_id), "equation": name,
            "paired_seed_count": len(per_seed_delta),
            "mean_paired_delta_test_r2": mean(per_seed_delta) if per_seed_delta else None,
            "hypatia_successful_seeds": len(arm_values["hypatia"]),
            "hypatia_nollm_successful_seeds": len(arm_values["hypatia_nollm"]),
        })

    if (llm_telemetry["no_llm_arm_calls"]
            or llm_telemetry["no_llm_arm_attempts"]
            or llm_telemetry["unknown_llm_arm_call_status"]):
        raise ValueError(
            "LLM-off treatment contract failed or is unproven: "
            f"calls={llm_telemetry['no_llm_arm_calls']}, "
            f"attempts={llm_telemetry['no_llm_arm_attempts']}, "
            f"unknown={llm_telemetry['unknown_llm_arm_call_status']}"
        )
    independent = [r["mean_paired_delta_test_r2"] for r in equation_rows
                   if r["mean_paired_delta_test_r2"] is not None]
    if len(independent) < 2:
        raise ValueError("fewer than two equations have paired finite test R² values; no inferential summary produced")
    estimate = mean(independent)
    rng = random.Random(bootstrap_seed)
    boot = [mean(rng.choices(independent, k=len(independent))) for _ in range(bootstrap_reps)]
    summary = {
        "schema_version": 1,
        "paper": "Paper 1",
        "analysis": "Core-15 paired in-domain held-out prediction",
        "primary_metric": "test_r2",
        "contrast": "hypatia minus hypatia_nollm; positive favours LLM-enabled HDS",
        "unit_of_inference": "equation; five seeds are repeated measurements within equation",
        "split": "random 80/20, untouched outer test",
        "n_equations_total": len(EXPECTED_EQUATIONS),
        "n_equations_with_paired_finite_metrics": len(independent),
        "n_seed_repetitions": len(SEEDS),
        "paired_equation_mean_delta_test_r2": estimate,
        "equation_cluster_bootstrap_95pct_ci": [percentile(boot, .025), percentile(boot, .975)],
        "bootstrap_replicates": bootstrap_reps,
        "arm_completion": {
            arm: {**counts, "completion_rate": counts["successful"] / counts["attempted"]}
            for arm, counts in arm_counts.items()
        },
        "llm_execution_telemetry": llm_telemetry,
        "protocol": {field: provenance_by_seed[SEEDS[0]].get(field) for field in PROTOCOL_FIELDS},
        "equation_level_results": equation_rows,
        "interpretation_guardrails": [
            "This is an in-domain random-row holdout, not an unseen-equation-family generalization test.",
            "The inferential resampling unit is the equation; seeds are repeated measurements.",
            "Failed or non-finite outcomes remain in completion denominators and are not silently counted as successes.",
            "This script does not score symbolic recovery and makes no equation-recovery claim.",
            "The bootstrap interval is descriptive uncertainty over the 15 fixed Core-15 equations; external generalization requires a broader benchmark."
        ],
    }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-root", type=Path, default=Path("hypatiax/data/results/ablation"))
    parser.add_argument("--artifact-zip", type=Path, help="Pinned historical campaign ZIP; validated by offline adapter")
    parser.add_argument("--correction-ledger", type=Path, help="Published correction ledger for archive mode")
    parser.add_argument("--output-dir", type=Path, default=Path("paper1/analysis"))
    parser.add_argument("--bootstrap-reps", type=int, default=10000)
    args = parser.parse_args()
    if args.bootstrap_reps < 1000:
        parser.error("--bootstrap-reps must be at least 1000")
    audit = None
    if args.artifact_zip:
        from paper1_prepare_core15_archive import LEDGER, prepare
        results, provenance, audit = prepare(args.artifact_zip, args.correction_ledger or LEDGER)
    else:
        if args.correction_ledger:
            parser.error("--correction-ledger requires --artifact-zip")
        results, provenance = load(args.results_root)
    summary = analyze(results, provenance, args.bootstrap_reps)
    if audit is not None:
        summary["analysis"] = "Retrospective Core-15 historical configuration comparison"
        summary["archive_input"] = {
            key: audit[key] for key in (
                "campaign_run_id", "archive_sha256", "correction_ledger_sha256",
                "matched_fingerprint_groups", "counts", "recorded_budget_engine_counts",
                "score_replay_performed_here", "prior_reported_replay",
            )
        }
        summary["interpretation_guardrails"].extend(
            x for x in audit["limitations"] if not x.startswith("No primary effect computed;")
        )
        summary["interpretation_guardrails"].append(
            "The historical configurations are not established to differ only in LLM enablement."
        )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if audit is not None:
        (args.output_dir / "core15_archive_input_audit.json").write_text(
            json.dumps(audit, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (args.output_dir / "core15_primary_analysis.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    lines = [
        "# Paper 1 — Core-15 primary analysis", "",
        f"- Primary contrast (test R², LLM on − LLM off): **{summary['paired_equation_mean_delta_test_r2']:.6f}**",
        f"- Equation-cluster bootstrap 95% interval: **[{summary['equation_cluster_bootstrap_95pct_ci'][0]:.6f}, {summary['equation_cluster_bootstrap_95pct_ci'][1]:.6f}]**",
        f"- Equations with paired finite metrics: {summary['n_equations_with_paired_finite_metrics']}/15",
        f"- Repeated seeds per equation: {len(SEEDS)}",
        "",
        "## Arm completion",
        "",
        "| Arm | Successful / attempted | Completion rate |",
        "|---|---:|---:|",
    ]
    for arm, values in summary["arm_completion"].items():
        lines.append(f"| {arm} | {values['successful']} / {values['attempted']} | {values['completion_rate']:.3f} |")
    lines += ["", "## Interpretation limits", ""] + [f"- {x}" for x in summary["interpretation_guardrails"]]
    (args.output_dir / "core15_primary_analysis.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("PASS: wrote Paper 1 primary analysis (offline; no model/API calls)")
    print(args.output_dir / "core15_primary_analysis.json")
    print(args.output_dir / "core15_primary_analysis.md")


if __name__ == "__main__":
    main()

