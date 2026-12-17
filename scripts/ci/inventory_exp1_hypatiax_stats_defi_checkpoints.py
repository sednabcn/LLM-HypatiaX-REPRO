#!/usr/bin/env python3
"""Inventory legacy per-case DeFi checkpoints without executing experiments.

The report distinguishes complete case data from finalized family payloads:
legacy case checkpoints do not, by themselves, prove campaign/workflow provenance.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

SEEDS = (42, 99, 123, 777, 2024)
ARMS = ("pysr_only", "hypatia", "hypatia_nollm")
FAMILIES = ("A", "B", "C", "D")


def load_helper(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_checkpoint(path: Path):
    raw = path.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def inspect_checkpoint(payload, seed: int, split: str, family: str, case_name: str, manifest_hash: str):
    problems = []
    if payload.get("schema_version") != 1: problems.append("schema_version_mismatch")
    if payload.get("seed") != seed: problems.append("seed_mismatch")
    if payload.get("split") != split: problems.append("split_mismatch")
    if payload.get("family") != family: problems.append("family_mismatch")
    if payload.get("case_name") != case_name: problems.append("case_name_mismatch")
    if payload.get("family_manifest_sha256") != manifest_hash: problems.append("family_manifest_hash_mismatch")
    if not isinstance(payload.get("run_config"), dict) or not payload["run_config"]:
        problems.append("missing_run_config")
    provenance = payload.get("source_provenance")
    if not isinstance(provenance, dict) or provenance.get("provenance_status") != "verified_source_hashes":
        problems.append("unverified_source_provenance")
    elif not provenance.get("git_commit_sha") or not isinstance(provenance.get("source_file_sha256"), dict):
        problems.append("incomplete_source_provenance")
    records = payload.get("records")
    if not isinstance(records, list):
        problems.append("records_not_list")
        records = []
    observed = set()
    for row in records:
        if not isinstance(row, dict):
            problems.append("non_object_record")
            continue
        key = (row.get("equation_id"), row.get("arm"))
        if key in observed: problems.append("duplicate_arm_record")
        observed.add(key)
        if key[0] != case_name or row.get("seed") != seed or key[1] not in ARMS:
            problems.append("record_identity_mismatch")
        if row.get("status") not in {"completed", "failed"}:
            problems.append("nonterminal_record_status")
        if row.get("equation_specific_candidate_shortcut") is not False:
            problems.append("shortcut_flag_not_disabled")
    wanted = {(case_name, arm) for arm in ARMS}
    if observed != wanted: problems.append("incomplete_arm_coverage")
    # This is intentionally not treated as finalized campaign provenance.
    campaign_fields = ("campaign_id", "workflow_run_id", "workflow_run_attempt")
    missing_campaign = [key for key in campaign_fields if not payload.get(key)]
    return sorted(set(problems)), missing_campaign


def inventory(checkpoint_root: Path, output: Path, split: str, campaign_id: str,
              seeds=None, families=None):
    root = Path(__file__).resolve().parents[2]
    catalogue_mod = load_helper("defi_catalogue_inventory",
        root / "hypatiax/experiments/benchmarks/defi_stats_catalogue.py")
    families_mod = load_helper("defi_families_inventory",
        root / "hypatiax/experiments/benchmarks/defi_stats_families.py")
    catalogue = catalogue_mod.get_test_cases()
    expected_manifest_hash = families_mod.manifest_sha256(catalogue)
    selected_seeds = list(SEEDS if seeds is None else seeds)
    selected_families = list(FAMILIES if families is None else families)
    results = []
    for seed in selected_seeds:
        case_dir = checkpoint_root / f"seed{seed}"
        found = {}
        invalid_files = []
        for path in sorted(case_dir.glob("*.json")):
            try:
                payload, digest = read_checkpoint(path)
                name = payload.get("case_name")
                family = payload.get("family")
                if name in found:
                    invalid_files.append({"file": path.name, "error": "duplicate_case_checkpoint"})
                    continue
                found[name] = (payload, digest, path.name, family)
            except Exception as exc:
                invalid_files.append({"file": path.name, "error": str(exc)})
        for family in selected_families:
            expected_cases = [str(item["name"]) for item in families_mod.cases_for_family(catalogue, family)]
            case_rows, missing, invalid, lacking_campaign = [], [], [], []
            for case_name in expected_cases:
                item = found.get(case_name)
                if item is None:
                    missing.append(case_name)
                    continue
                payload, digest, filename, actual_family = item
                problems, absent = inspect_checkpoint(payload, seed, split, family, case_name, expected_manifest_hash)
                if problems:
                    invalid.append({"case_name": case_name, "file": filename, "problems": problems})
                if absent:
                    lacking_campaign.append({"case_name": case_name, "file": filename, "missing_fields": absent})
                case_rows.append({"case_name": case_name, "file": filename, "sha256": digest,
                                  "family": actual_family, "status": payload.get("records") and
                                  [r.get("status") for r in payload["records"] if isinstance(r, dict)]})
            structurally_complete = not missing and not invalid and len(case_rows) == len(expected_cases)
            source_identities = sorted({str(x[0].get("source_provenance", {}).get("source_identity_sha256"))
                                        for x in (found.get(n) for n in expected_cases) if x})
            results.append({
                "seed": seed, "family": family, "expected_cases": len(expected_cases),
                "checkpoint_cases_found": len(case_rows), "missing_cases": missing,
                "invalid_cases": invalid, "structurally_complete": structurally_complete,
                "campaign_provenance_complete": structurally_complete and not lacking_campaign,
                "missing_campaign_provenance": lacking_campaign,
                "source_identity_sha256_values": source_identities,
                "case_checkpoints": case_rows,
            })
    report = {
        "schema_version": 1, "campaign_id": campaign_id, "split": split,
        "expected_seeds": selected_seeds, "expected_families": selected_families,
        "family_manifest_sha256": expected_manifest_hash,
        "checkpoint_root": str(checkpoint_root),
        "experiment_execution_performed": False,
        "results": results,
        "summary": {
            "family_seed_combinations": len(results),
            "structurally_complete": sum(bool(x["structurally_complete"]) for x in results),
            "campaign_provenance_complete": sum(bool(x["campaign_provenance_complete"]) for x in results),
            "with_missing_cases": sum(bool(x["missing_cases"]) for x in results),
            "with_invalid_cases": sum(bool(x["invalid_cases"]) for x in results),
        },
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign-id", required=True)
    parser.add_argument("--split", choices=("4060", "8020"), required=True)
    parser.add_argument("--checkpoint-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=SEEDS)
    parser.add_argument("--family", choices=FAMILIES)
    args = parser.parse_args()
    inventory(args.checkpoint_root, args.output, args.split, args.campaign_id,
              seeds=[args.seed] if args.seed else None,
              families=[args.family] if args.family else None)


if __name__ == "__main__":
    main()
