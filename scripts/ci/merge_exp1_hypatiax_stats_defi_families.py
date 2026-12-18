#!/usr/bin/env python3
"""Merge one DeFi family into a validated, cumulative five-seed checkpoint."""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SEEDS = (42, 99, 123, 777, 2024)
ARMS = ("pysr_only", "hypatia", "hypatia_nollm")
FILENAME = "exp1_hypatiax_stats_{split}_seed{seed}.json"
ARCHIVE_FILENAME = "exp1_hypatiax_stats_{split}-seed-{seed}--family-{family}.json"


def _load_script(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {name} from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# Load these small, standard-library-only helpers by file path. Importing them
# through hypatiax.experiments would execute package initializers and pull in
# the full ML stack, which artifact-only restore jobs deliberately omit.
_family_utils = _load_script(
    "defi_stats_family_helpers",
    ROOT / "hypatiax/experiments/benchmarks/defi_stats_families.py",
)
FAMILIES = _family_utils.FAMILIES
cases_for_family = _family_utils.cases_for_family
completed_families = _family_utils.completed_families
manifest_sha256 = _family_utils.manifest_sha256


def _catalogue():
    repo = Path(__file__).resolve().parents[2]
    source = repo / "hypatiax/experiments/benchmarks/defi_stats_catalogue.py"
    module = _load_script("defi_stats_lightweight_catalogue", source)
    return module.get_test_cases()


def _aggregate_module():
    return _load_script(
        "defi_stats_family_aggregate",
        Path(__file__).resolve().with_name("aggregate_exp1_hypatiax_stats_defi.py"),
    )


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _record_keys(payload):
    return {(str(row.get("equation_id")), str(row.get("arm"))) for row in payload.get("records", [])}


def _config_signatures(records):
    return {
        json.dumps(row["model_config"], sort_keys=True)
        for row in records
        if isinstance(row.get("model_config"), dict) and row.get("model_config")
    }


def _validate_payload(payload, expected_cases, seed, split, label, aggregate):
    if payload.get("seed") != seed:
        raise ValueError(f"{label}: seed metadata mismatch")
    if payload.get("split_protocol") != f"pca_{split}_pc1":
        raise ValueError(f"{label}: split metadata mismatch")
    if tuple(payload.get("arms", ())) != ARMS:
        raise ValueError(f"{label}: arm registry mismatch")
    errors, _ = aggregate.validate([payload], expected_cases)
    if errors:
        raise ValueError(f"{label}: validation failed: {'; '.join(errors[:12])}")



def _validate_cross_seed_source_provenance(payloads):
    """Require identical benchmark source fingerprints, not identical Git commits.

    Workflow-only commits may differ between seed workers. Keep each worker's
    real commit SHA, but require every benchmark source file and the derived
    source identity to match exactly across the five seeds.
    """
    by_seed = {}
    for payload in payloads:
        seed = int(payload.get("seed", -1))
        if seed in by_seed:
            raise ValueError(f"duplicate seed {seed} in source provenance validation")
        provenance = payload.get("source_provenance")
        if not isinstance(provenance, dict):
            raise ValueError(f"seed {seed}: missing source_provenance")
        if provenance.get("provenance_status") != "verified_source_hashes":
            raise ValueError(f"seed {seed}: source provenance is not verified_source_hashes")
        commit_sha = provenance.get("git_commit_sha")
        identity = provenance.get("source_identity_sha256")
        file_hashes = provenance.get("source_file_sha256")
        if not isinstance(commit_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", commit_sha, re.I):
            raise ValueError(f"seed {seed}: invalid or missing source provenance git_commit_sha")
        if not isinstance(identity, str) or not re.fullmatch(r"[0-9a-f]{64}", identity, re.I):
            raise ValueError(f"seed {seed}: invalid or missing source_identity_sha256")
        if not isinstance(file_hashes, dict) or not file_hashes:
            raise ValueError(f"seed {seed}: missing source_file_sha256 map")
        if any(
            not isinstance(path, str) or not path
            or not isinstance(digest, str)
            or not re.fullmatch(r"[0-9a-f]{64}", digest, re.I)
            for path, digest in file_hashes.items()
        ):
            raise ValueError(f"seed {seed}: malformed source_file_sha256 entry")
        by_seed[seed] = {
            "git_commit_sha": commit_sha,
            "source_identity_sha256": identity,
            "source_file_sha256": file_hashes,
        }

    if tuple(sorted(by_seed)) != SEEDS:
        raise ValueError(
            f"source provenance requires exactly seeds {SEEDS}; got {tuple(sorted(by_seed))}"
        )
    identities = {item["source_identity_sha256"] for item in by_seed.values()}
    file_maps = {
        json.dumps(item["source_file_sha256"], sort_keys=True)
        for item in by_seed.values()
    }
    if len(identities) != 1 or len(file_maps) != 1:
        raise ValueError(
            "benchmark source provenance differs across seed workers: "
            "source_identity_sha256 and source_file_sha256 must match exactly"
        )
    return {
        "source_identity_sha256": next(iter(identities)),
        "source_file_sha256": by_seed[SEEDS[0]]["source_file_sha256"],
        "seed_git_commit_shas": {
            str(seed): by_seed[seed]["git_commit_sha"] for seed in SEEDS
        },
    }


def merge_family(family_results_root: Path, checkpoint_root: Path, family: str,
                 split: str, run_id: str, force_rerun: bool = False):
    family = str(family).upper()
    if family not in FAMILIES:
        raise ValueError(f"family must be one of {FAMILIES}")
    if split not in {"4060", "8020"}:
        raise ValueError("split must be 4060 or 8020")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,47}", run_id or ""):
        raise ValueError("run_id must be 1-48 safe characters: letters, digits, dot, underscore, hyphen")

    cases = _catalogue()
    partitions = {key: cases_for_family(cases, key) for key in FAMILIES}
    names = {key: [str(item["name"]) for item in value] for key, value in partitions.items()}
    expected_hash = manifest_sha256(cases)
    index = FAMILIES.index(family)
    prior_families = list(FAMILIES[:index])
    cumulative_families = completed_families(family)
    expected_current = names[family]
    expected_prior = [name for key in prior_families for name in names[key]]
    expected_cumulative = expected_prior + expected_current
    aggregate = _aggregate_module()

    # Validate all five worker payloads before creating, replacing, or deleting
    # any archive/checkpoint. Different workflow commits are acceptable only
    # when every benchmark-source file hash and the source identity are equal.
    preflight_payloads = []
    for seed in SEEDS:
        candidate = family_results_root / f"seed{seed}" / ARCHIVE_FILENAME.format(
            split=split, seed=seed, family=family
        )
        if not candidate.is_file():
            candidate = family_results_root / f"seed{seed}" / FILENAME.format(
                split=split, seed=seed
            )
        if not candidate.is_file():
            raise FileNotFoundError(f"missing family worker output: {candidate}")
        payload = _read(candidate)
        if payload.get("family") != family:
            raise ValueError(
                f"{candidate}: expected family {family}, got {payload.get('family')!r}"
            )
        if payload.get("family_manifest_sha256") != expected_hash:
            raise ValueError(f"{candidate}: family manifest hash mismatch")
        _validate_payload(payload, expected_current, seed, split, "new family payload", aggregate)
        if not payload.get("run_config"):
            raise ValueError(f"{candidate}: missing run_config provenance")
        record_configs = _config_signatures(payload.get("records", []))
        if record_configs and record_configs != {
            json.dumps(payload.get("run_config", {}), sort_keys=True)
        }:
            raise ValueError(
                f"seed {seed}: record configuration differs from family run_config"
            )
        preflight_payloads.append(payload)
    source_audit = _validate_cross_seed_source_provenance(preflight_payloads)
    print(
        "validated identical benchmark source identity across seeds; "
        f"preserved per-seed source commits: {json.dumps(source_audit['seed_git_commit_shas'], sort_keys=True)}"
    )

    checkpoint_root.mkdir(parents=True, exist_ok=True)
    # Raw family payloads are immutable repository records and the source of
    # truth for later collection. Cumulative checkpoints remain separate.
    family_archive_root = checkpoint_root.parent / "family_results"
    family_archive_root.mkdir(parents=True, exist_ok=True)
    if force_rerun:
        for saved in family_archive_root.glob(
            f"exp1_hypatiax_stats_{split}-seed-*--family-*.json"
        ):
            match = re.search(r"--family-([A-D])\.json$", saved.name)
            if match and FAMILIES.index(match.group(1)) >= index:
                saved.unlink()

    for seed in SEEDS:
        current_path = family_results_root / f"seed{seed}" / ARCHIVE_FILENAME.format(
            split=split, seed=seed, family=family
        )
        if not current_path.is_file():
            # Backward compatibility for worker artifacts created before the
            # explicit seed/family filename contract.
            current_path = family_results_root / f"seed{seed}" / FILENAME.format(
                split=split, seed=seed
            )
        if not current_path.is_file():
            raise FileNotFoundError(f"missing family worker output: {current_path}")
        current = _read(current_path)
        if current.get("family") != family:
            raise ValueError(f"{current_path}: expected family {family}, got {current.get('family')!r}")
        if current.get("family_manifest_sha256") != expected_hash:
            raise ValueError(f"{current_path}: family manifest hash mismatch")
        _validate_payload(current, expected_current, seed, split, "new family payload", aggregate)
        current_config = json.dumps(current.get("run_config", {}), sort_keys=True)
        if not current.get("run_config"):
            raise ValueError(f"{current_path}: missing run_config provenance")
        record_configs = _config_signatures(current.get("records", []))
        if record_configs and record_configs != {current_config}:
            raise ValueError(f"seed {seed}: record configuration differs from family run_config")

        archive_path = family_archive_root / ARCHIVE_FILENAME.format(
            split=split, seed=seed, family=family
        )
        encoded_current = json.dumps(current, indent=2, allow_nan=False) + "\n"
        if archive_path.is_file() and not force_rerun:
            existing = archive_path.read_text(encoding="utf-8")
            if existing != encoded_current:
                raise ValueError(
                    f"immutable family result already exists with different content: {archive_path}; "
                    "use force_rerun=true to replace this family and downstream family files"
                )
        else:
            archive_path.write_text(encoded_current, encoding="utf-8")
        destination = checkpoint_root / f"seed{seed}" / FILENAME.format(split=split, seed=seed)
        previous = _read(destination) if destination.is_file() else None
        if index == 0:
            if previous is not None and not force_rerun:
                raise ValueError(
                    f"family A checkpoint already exists for seed {seed}; set force_rerun=true to restart the campaign"
                )
            base_records = []
            environment = current.get("environment", {})
        else:
            if previous is None:
                raise ValueError(f"family {family} requires the committed checkpoint from {prior_families[-1]}")
            if previous.get("defi_stats_run_id") != run_id:
                raise ValueError(f"seed {seed}: checkpoint run_id mismatch")
            if previous.get("family_manifest_sha256") != expected_hash:
                raise ValueError(f"seed {seed}: checkpoint family manifest mismatch")
            previous_completed = previous.get("families_completed", [])
            if previous_completed[:index] != prior_families:
                raise ValueError(
                    f"seed {seed}: family {family} requires completed predecessors {prior_families}; "
                    f"checkpoint has {previous_completed}"
                )
            if not force_rerun and previous_completed != prior_families:
                raise ValueError(
                    f"seed {seed}: family {family} is not the next stage; checkpoint has {previous_completed}. "
                    "Use force_rerun=true to replace this family and invalidate later families."
                )
            _validate_payload(previous, expected_prior + (
                [name for key in previous_completed[index:] for name in names[key]]
                if force_rerun else []
            ), seed, split, "previous cumulative checkpoint", aggregate)
            environment = previous.get("environment", {})
            if json.dumps(environment, sort_keys=True) != json.dumps(current.get("environment", {}), sort_keys=True):
                raise ValueError(f"seed {seed}: environment provenance changed between families")
            previous_config = json.dumps(previous.get("run_config", {}), sort_keys=True)
            if not previous.get("run_config"):
                raise ValueError(f"seed {seed}: previous checkpoint is missing run_config provenance")
            if previous_config != current_config:
                raise ValueError(f"seed {seed}: model configuration changed between families")
            retained = set(expected_prior)
            base_records = [
                row for row in previous.get("records", [])
                if str(row.get("equation_id")) in retained
            ]

        combined = dict(current)
        combined["records"] = base_records + list(current.get("records", []))
        combined["family"] = family
        combined["families_completed"] = cumulative_families
        combined["family_case_names"] = {key: names[key] for key in cumulative_families}
        combined["family_manifest_sha256"] = expected_hash
        combined["defi_stats_run_id"] = run_id
        combined["equation_count"] = len(expected_cumulative)
        combined["record_count"] = len(combined["records"])
        _validate_payload(combined, expected_cumulative, seed, split, "merged cumulative checkpoint", aggregate)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(combined, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        print(f"seed {seed}: committed-stage payload {len(expected_cumulative)}/{len(cases)} cases")

    if family != "D":
        # A/B/C checkpoints must not retain a stale all-74 aggregate from an
        # earlier D stage after force-rerunning an upstream family.
        stale_manifest = checkpoint_root / f"exp1_hypatiax_stats_{split}_manifest.json"
        stale_report = checkpoint_root / f"exp1_hypatiax_stats_{split}_multiseed"
        if stale_manifest.exists():
            stale_manifest.unlink()
        if stale_report.exists():
            shutil.rmtree(stale_report)

    manifest = {
        "schema_version": 1,
        "experiment_id": f"exp1_hypatiax_stats_{split}_seeds",
        "defi_stats_run_id": run_id,
        "split_protocol": f"pca_{split}_pc1",
        "families_completed": cumulative_families,
        "family_case_names": {key: names[key] for key in cumulative_families},
        "expected_case_count": len(expected_cumulative),
        "expected_total_cases": len(cases),
        "expected_seeds": list(SEEDS),
        "family_manifest_sha256": expected_hash,
        "validated": True,
    }
    (checkpoint_root / f"checkpoint_manifest_{split}.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    cumulative_payloads = [
        _read(checkpoint_root / f"seed{seed}" / FILENAME.format(split=split, seed=seed))
        for seed in SEEDS
    ]
    cross_seed_errors, _ = aggregate.validate(cumulative_payloads, expected_cumulative)
    if cross_seed_errors:
        raise ValueError("cross-seed cumulative validation failed: " + "; ".join(cross_seed_errors[:20]))
    config_signatures = {
        json.dumps(payload.get("run_config", {}), sort_keys=True)
        for payload in cumulative_payloads
    }
    if len(config_signatures) != 1 or "[]" in config_signatures or "{}" in config_signatures:
        raise ValueError("run_config differs across seed workers or is missing")
    if any(payload.get("defi_stats_run_id") != run_id for payload in cumulative_payloads):
        raise ValueError("run_id differs across cumulative seed checkpoints")
    if any(payload.get("families_completed") != cumulative_families for payload in cumulative_payloads):
        raise ValueError("family progress differs across cumulative seed checkpoints")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family-results-root", type=Path, required=True)
    parser.add_argument("--checkpoint-root", type=Path, required=True)
    parser.add_argument("--family", choices=FAMILIES, required=True)
    parser.add_argument("--split", choices=("4060", "8020"), required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--force-rerun", action="store_true")
    args = parser.parse_args()
    result = merge_family(
        args.family_results_root, args.checkpoint_root, args.family,
        args.split, args.run_id, args.force_rerun,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
