#!/usr/bin/env python3
"""Read-only symbolic audit of all four DeFi Exp1 split collections.

This script consumes committed result JSON only. It never launches a benchmark,
trains a model, calls an LLM, or modifies its input files.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from hypatiax.experiments.audit.saved_results import audit_saved_files

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "hypatiax" / "data" / "results" / "comparison_results" / "noise-noiseless"
SEEDS = (42, 99, 123, 777, 2024)


def input_files() -> dict[str, list[Path]]:
    random_4060 = RESULTS / "noiseless" / "defi_random_4060"
    random_8020 = RESULTS / "noiseless" / "defi_random_8020"
    pca_4060 = RESULTS / "15_pca"
    pca_8020 = RESULTS / "noiseless" / "defi_pca_8020"
    return {
        "random_40_60": [
            random_4060 / "hypatiax_defi_benchmark_v3c_4060_results.json",
            *[
                random_4060 / f"hypatiax_defi_benchmark_v3c_4060_results_seed{s}.json"
                for s in SEEDS if s != 42
            ],
        ],
        "random_80_20": [
            random_8020 / "hypatiax_defi_benchmark_v3c_8020_results.json",
            *[
                random_8020 / f"hypatiax_defi_benchmark_v3c_8020_results_seed{s}.json"
                for s in SEEDS if s != 42
            ],
        ],
        "pca_40_60": [
            pca_4060 / f"hypatiax_defi_benchmark_pca_results_seed{s}.json"
            for s in SEEDS
        ],
        "pca_80_20": [
            pca_8020 / f"hypatiax_defi_benchmark_pca_8020_results_seed{s}.json"
            for s in SEEDS
        ],
    }


def _counter_label(value: Any) -> str:
    """Convert structured metadata values into deterministic, hashable labels."""
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    if value is None:
        return "<missing>"
    return str(value)


def inspect_metadata(files: list[Path]) -> dict[str, Any]:
    """Collect source-metadata coverage and protocol-label diagnostics."""
    records: list[dict[str, Any]] = []
    for path in files:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError(f"{path} must contain a JSON list")
        records.extend(item for item in payload if isinstance(item, dict))

    aliases_present = sum(
        bool((r.get("formula_context") or {}).get("ground_truth_aliases"))
        for r in records
    )
    aliases_field_present = sum(
        "ground_truth_aliases" in (r.get("formula_context") or {})
        for r in records
    )
    answer_key_present = sum(
        bool((r.get("formula_context") or {}).get("ground_truth_expression"))
        for r in records
    )
    nested_protocols = Counter(
        _counter_label((r.get("formula_context") or {}).get("split_protocol"))
        for r in records
    )
    top_level_protocols = Counter(
        _counter_label(r.get("split_protocol")) for r in records
    )
    return {
        "ground_truth_aliases_field_present_cases": aliases_field_present,
        "nonempty_ground_truth_aliases_cases": aliases_present,
        "ground_truth_expression_present_cases": answer_key_present,
        "nested_formula_context_split_protocol_counts": dict(nested_protocols),
        "top_level_split_protocol_counts": dict(top_level_protocols),
    }



def reason_summary(experiment: dict[str, Any]) -> dict[str, Any]:
    """Summarize symbolic outcomes and parser/schema reasons by equation ID."""
    grouped: dict[str, Counter[str]] = {}
    for case in experiment["cases"]:
        equation_id = str(case.get("equation_id") or "<missing-equation-id>")
        symbolic = case.get("symbolic_audit") or {}
        metadata = case.get("formula_metadata") or {}
        status = str(symbolic.get("status") or "unknown")
        reasons = []
        if symbolic.get("reason"):
            reasons.append(str(symbolic["reason"]))
        reasons.extend(str(item) for item in metadata.get("errors", []))
        if not reasons:
            reasons.append(f"status:{status}")
        counter = grouped.setdefault(equation_id, Counter())
        counter[f"status:{status}"] += 1
        for reason in reasons:
            counter[f"reason:{reason}"] += 1
    return {
        equation_id: dict(sorted(counter.items()))
        for equation_id, counter in sorted(grouped.items())
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# DeFi Exp1 four-runner saved-results symbolic audit",
        "",
        f"Audit date: {report['audit_date']}",
        "",
        "## Scope and method",
        "",
        "This is an offline, read-only post-hoc audit of the committed per-case JSON "
        "records for Random 40/60, Random 80/20, PCA 40/60, and PCA 80/20. "
        "It uses the repository's restricted AST-to-SymPy adjudicator through "
        "`audit_saved_files`. Formula strings are parsed, not executed. Predictive "
        "R² is not evidence of symbolic identity.",
        "",
        "- Benchmark runs: **not performed**",
        "- LLM calls: **none**",
        "- Model training: **not performed**",
        "- Historical result files: **not modified**",
        "",
        "## Collection results",
        "",
        "| Collection | Cases | Formula metadata valid | Symbolic status counts |",
        "|---|---:|---:|---|",
    ]
    for name, result in report["experiments"].items():
        lines.append(
            f"| {name} | {result['case_count']} | "
            f"{result['coverage']['formula_present']} | "
            f"`{json.dumps(result['symbolic_status_counts'], sort_keys=True)}` |"
        )
    lines += ["", "## Per-equation reason breakdown", "",
              "Counts are grouped by saved equation_id (the case/family identifier in these records). "
              "Each group reports symbolic statuses and explicit parser/schema reasons. "
              "Where the evaluator provides no error reason, the status itself is retained.",
              "",
              "| Collection | Equation ID | Status / reason | Count |",
              "|---|---|---|---:|"]
    for name, grouped in report["reason_counts_by_equation_id"].items():
        for equation_id, counts in grouped.items():
            for label, count in counts.items():
                lines.append(f"| {name} | {equation_id} | `{label}` | {count} |")
    lines += ["", "## Metadata and provenance diagnostics", ""]
    for name, diagnostics in report["metadata_diagnostics"].items():
        lines += [
            f"### {name}",
            "",
            f"- Cases with a non-empty ground-truth expression: "
            f"{diagnostics['ground_truth_expression_present_cases']}",
            f"- Cases containing the aliases field: "
            f"{diagnostics['ground_truth_aliases_field_present_cases']}",
            f"- Cases with a non-empty alias mapping: "
            f"{diagnostics['nonempty_ground_truth_aliases_cases']}",
            f"- Nested formula-context split labels: "
            f"`{json.dumps(diagnostics['nested_formula_context_split_protocol_counts'], sort_keys=True)}`",
            f"- Top-level split labels: "
            f"`{json.dumps(diagnostics['top_level_split_protocol_counts'], sort_keys=True)}`",
            "",
        ]
    lines += [
        "## Interpretation guardrails",
        "",
        "- `exact_symbolic_equivalent` means exact identity under the recorded variable, "
        "constant, and alias schema; it is not a claim of empirical generalization.",
        "- `not_symbolically_equivalent` is distinct from `not_assessable`.",
        "- Missing ground truth, missing variable schema, or unsupported parser syntax "
        "must not be converted into a failure or a pass.",
        "- Alias mappings are only used when present in the saved record. No aliases are "
        "inferred or retroactively inserted.",
        "- PCA 80/20 records may carry the stale nested `pca_40_60_pc1` label despite "
        "80/20 case metadata. This is reported as a provenance discrepancy, not silently "
        "rewritten.",
        "- This audit does not retroactively change benchmark scores or historical JSON.",
        "",
        "## Machine-readable detail",
        "",
        "The adjacent JSON report contains every case-level metadata validation result, "
        "symbolic status, source file, seed, equation ID, and provenance flag.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-json",
        type=Path,
        default=ROOT / "research" / "reports" /
        f"defi-exp1-four-runner-symbolic-audit-{date.today().isoformat()}.json",
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        default=ROOT / "research" / "reports" /
        f"DEFI_EXP1_FOUR_RUNNER_SAVED_RESULTS_AUDIT_{date.today().isoformat()}.md",
    )
    args = parser.parse_args()

    experiments: dict[str, Any] = {}
    diagnostics: dict[str, Any] = {}
    for name, files in input_files().items():
        missing = [str(path) for path in files if not path.is_file()]
        if missing:
            raise FileNotFoundError(
                f"{name}: expected {len(files)} input files; missing: {missing}"
            )
        protocol = name
        experiments[name] = audit_saved_files(
            files, experiment_id=f"exp1_{name}", split_protocol=protocol
        )
        diagnostics[name] = inspect_metadata(files)

    report = {
        "schema_version": 1,
        "audit_date": date.today().isoformat(),
        "audit_mode": "offline_posthoc_saved_results",
        "experiments_rerun": False,
        "llm_calls_made": False,
        "training_performed": False,
        "historical_inputs_modified": False,
        "expected_seeds": list(SEEDS),
        "experiments": experiments,
        "metadata_diagnostics": diagnostics,
        "reason_counts_by_equation_id": {
            name: reason_summary(result) for name, result in experiments.items()
        },
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_md.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    args.output_md.write_text(render_markdown(report), encoding="utf-8")
    for name, result in experiments.items():
        print(
            f"{name}: {result['case_count']} cases; "
            f"symbolic={result['symbolic_status_counts']}"
        )
    print(f"JSON report: {args.output_json}")
    print(f"Markdown report: {args.output_md}")


if __name__ == "__main__":
    main()
