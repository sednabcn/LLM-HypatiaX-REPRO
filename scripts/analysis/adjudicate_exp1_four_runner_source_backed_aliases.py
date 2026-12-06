#!/usr/bin/env python3
"""Read-only source-backed alias adjudication across all four DeFi Exp1 collections.

This is a sensitivity audit only. It never edits saved records or changes the
primary four-runner audit. Missing ground truth is kept as its own status.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from hypatiax.experiments.audit import audit_formula
from adjudicate_4060_source_backed_aliases import (
    ALIASES,
    SOURCE,
    SOURCE_BACKED_CONSTANTS,
    expand_source_defined_d1_d2,
)
from audit_saved_defi_exp1_four_runners import input_files, SEEDS

ROOT = Path(__file__).resolve().parents[2]


def load_collection(name: str, paths: list[Path]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError(f"{path}: expected a JSON list")
        if len(payload) != 74:
            raise ValueError(f"{path}: expected 74 cases, found {len(payload)}")
        for index, record in enumerate(payload):
            if not isinstance(record, dict):
                raise ValueError(f"{path}[{index}]: expected an object")
            record = dict(record)
            record["_audit_source_file"] = str(path.relative_to(ROOT))
            records.append(record)
    if len(records) != 370:
        raise ValueError(f"{name}: expected 370 records across five seeds, found {len(records)}")
    return records


def adjudicate_record(record: dict[str, Any]) -> dict[str, Any]:
    equation_id = str(record.get("equation_id") or "<missing-equation-id>")
    context = record.get("formula_context") or {}
    hybrid = (record.get("results") or {}).get("hybrid") or {}
    formula = hybrid.get("formula")
    ground_truth = context.get("ground_truth_expression")

    base = {
        "equation_id": equation_id,
        "seed": record.get("seed"),
        "source_file": record.get("_audit_source_file"),
        "ground_truth_present": bool(
            isinstance(ground_truth, str) and ground_truth.strip()
        ),
        "formula_present": bool(isinstance(formula, str) and formula.strip()),
    }
    if not base["ground_truth_present"]:
        return {
            **base,
            "strict_status": "ground_truth_missing",
            "source_backed_status": "ground_truth_missing",
            "reason": "saved ground_truth_expression is absent; no reconstruction attempted",
            "aliases_applied": {},
            "invalid_aliases": {},
            "source_backed_constants_applied": {},
        }

    variables = context.get("variable_names")
    constants = dict(context.get("constants")) if isinstance(context.get("constants"), dict) else {}
    proposed_constants = dict(SOURCE_BACKED_CONSTANTS.get(equation_id, {}))
    aliases = dict(context.get("ground_truth_aliases") or {})
    proposed_aliases = dict(ALIASES.get(equation_id, {}))
    aliases.update(proposed_aliases)

    allowed = set(variables) if isinstance(variables, list) else set()
    allowed.update(constants)
    allowed.update(proposed_constants)
    invalid_aliases = {
        alias: target for alias, target in aliases.items() if target not in allowed
    }
    valid_aliases = {
        alias: target for alias, target in aliases.items() if target in allowed
    }

    strict = audit_formula(
        formula, ground_truth,
        variables if isinstance(variables, list) else None,
        context.get("ground_truth_aliases")
        if isinstance(context.get("ground_truth_aliases"), dict) else None,
        context.get("constants")
        if isinstance(context.get("constants"), dict) else None,
    )
    constants.update(proposed_constants)
    expanded_ground_truth = expand_source_defined_d1_d2(equation_id, ground_truth)
    source_backed = audit_formula(
        formula, expanded_ground_truth,
        variables if isinstance(variables, list) else None,
        valid_aliases, constants,
    )
    return {
        **base,
        "strict_status": strict.get("status", "missing_status"),
        "source_backed_status": source_backed.get("status", "missing_status"),
        "strict_reason": strict.get("reason"),
        "reason": source_backed.get("reason"),
        "aliases_applied": valid_aliases,
        "invalid_aliases": invalid_aliases,
        "source_backed_constants_applied": proposed_constants,
        "variable_schema_present": isinstance(variables, list),
    }


def summarize(records: list[dict[str, Any]]) -> dict[str, Any]:
    cases = [adjudicate_record(record) for record in records]
    strict_counts = Counter(case["strict_status"] for case in cases)
    adjudicated_counts = Counter(case["source_backed_status"] for case in cases)
    family_cases: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in cases:
        family_cases[case["equation_id"]].append(case)
    families = []
    for equation_id, items in sorted(family_cases.items()):
        families.append({
            "equation_id": equation_id,
            "case_count": len(items),
            "strict_status_counts": dict(sorted(Counter(x["strict_status"] for x in items).items())),
            "source_backed_status_counts": dict(sorted(Counter(x["source_backed_status"] for x in items).items())),
            "invalid_alias_case_count": sum(bool(x["invalid_aliases"]) for x in items),
            "cases": items,
        })
    return {
        "case_count": len(cases),
        "ground_truth_present": sum(x["ground_truth_present"] for x in cases),
        "ground_truth_missing": sum(not x["ground_truth_present"] for x in cases),
        "formula_present": sum(x["formula_present"] for x in cases),
        "strict_status_counts": dict(sorted(strict_counts.items())),
        "source_backed_status_counts": dict(sorted(adjudicated_counts.items())),
        "invalid_alias_case_count": sum(bool(x["invalid_aliases"]) for x in cases),
        "families": families,
    }


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# DeFi Exp1 four-runner source-backed alias sensitivity audit",
        "",
        f"Audit date: {report['audit_date']}",
        "",
        "**Mode:** offline, read-only analysis of committed result JSON. No benchmark, model, training, or LLM execution.",
        "**Important:** this is a secondary sensitivity analysis; it does not replace or overwrite the strict saved-results audit.",
        "",
        f"Alias source: `{SOURCE}` via `adjudicate_4060_source_backed_aliases.py`.",
        "",
        "## Collection summary",
        "",
        "| Collection | Cases | Ground truth present | Missing ground truth | Strict statuses | Source-backed statuses | Invalid alias cases |",
        "|---|---:|---:|---:|---|---|---:|",
    ]
    for name, result in report["collections"].items():
        lines.append(
            f"| {name} | {result['case_count']} | {result['ground_truth_present']} | "
            f"{result['ground_truth_missing']} | "
            f"`{json.dumps(result['strict_status_counts'], sort_keys=True)}` | "
            f"`{json.dumps(result['source_backed_status_counts'], sort_keys=True)}` | "
            f"{result['invalid_alias_case_count']} |"
        )
    lines += [
        "",
        "## Interpretation and safeguards",
        "",
        "- `strict_status` uses only aliases/constants saved in the historical record.",
        "- `source_backed_status` applies the equation-specific source mappings as a post-hoc sensitivity analysis.",
        "- A mapping is applied only when its target exists in that record's declared variable schema or saved/source-backed constants; rejected mappings are reported.",
        "- Random 80/20 records with no saved ground-truth expression remain `ground_truth_missing`; no answer key is reconstructed.",
        "- The report does not establish semantic correctness solely from target-name membership. Review every applied mapping against the canonical equation definition before using it to support a scientific claim.",
        "- No aliases, constants, formulas, benchmark scores, or historical JSON records are written back.",
        "",
        "## Per-family results",
        "",
    ]
    for collection, result in report["collections"].items():
        lines += [f"### {collection}", ""]
        for family in result["families"]:
            lines += [
                f"#### {family['equation_id']}",
                "",
                f"- Cases: {family['case_count']}",
                f"- Strict statuses: `{json.dumps(family['strict_status_counts'], sort_keys=True)}`",
                f"- Source-backed statuses: `{json.dumps(family['source_backed_status_counts'], sort_keys=True)}`",
                f"- Cases with rejected alias targets: {family['invalid_alias_case_count']}",
            ]
            for case in family["cases"]:
                if case["invalid_aliases"]:
                    lines.append(f"- Seed {case['seed']} rejected aliases: `{json.dumps(case['invalid_aliases'], sort_keys=True)}`")
            lines.append("")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--output-md", type=Path, required=True)
    args = parser.parse_args()

    collections = {
        name: summarize(load_collection(name, paths))
        for name, paths in input_files().items()
    }
    report = {
        "schema_version": 1,
        "audit_date": __import__("datetime").date.today().isoformat(),
        "repository": "sednabcn/LLM-HypatiaX-REPRO",
        "source_file": SOURCE,
        "expected_seeds": list(SEEDS),
        "read_only": True,
        "experiments_rerun": False,
        "llm_calls": 0,
        "training_performed": False,
        "historical_inputs_modified": False,
        "alias_policy": "equation-specific source mappings; target must exist in the case schema/constants",
        "collections": collections,
    }
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_md.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    args.output_md.write_text(render_markdown(report) + "\n", encoding="utf-8")
    for name, result in collections.items():
        print(f"{name}: {result['case_count']} cases; source_backed={result['source_backed_status_counts']}")


if __name__ == "__main__":
    main()
