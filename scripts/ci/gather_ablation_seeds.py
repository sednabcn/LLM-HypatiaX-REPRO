#!/usr/bin/env python3
"""Validate and index the fixed five-seed Core-15 Exp1 ablation replication.

Each seed is an ordinary exp1_ablation workflow with one worker running
all 15 Core-15 equations. This gatherer verifies the 15 x 3 terminal result records and provenance for
every seed, then writes a manifest even when the collection is incomplete.
Cross-seed descriptive statistics are produced by
aggregate_exp1_ablation_multiseed.py after this validation succeeds.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

CANONICAL_SEEDS = (42, 99, 123, 777, 2024)
ARMS = ("pysr_only", "hypatia", "hypatia_nollm")
REQUIRED = (
    "exp1_ablation_results.json",
    "exp1_rf01_mannwhitney.json",
    "exp1_llm_contribution.json",
    "provenance_map_exp1.json",
)
PROTOCOL_FIELDS = ("engine_version", "populations", "niterations", "pysr_timeout_s",
                   "method_timeout_s", "hypatia_max_retries", "post_process_budget_s",
                   "model_string", "flags", "search_profile", "search_overrides")
CANONICAL_SEED = 42
OUT_SUBDIR = "exp1_ablation_seeds"
MANIFEST_NAME = "exp1_ablation_seeds_manifest.json"


def seed_dir(root: Path, seed: int) -> Path:
    return root / ("exp1_ablation" if seed == CANONICAL_SEED else f"exp1_ablation_seed{seed}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def describe_json(path: Path):
    """Return (shape, problem, parsed_data)."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception as exc:
        return None, f"not valid JSON ({exc})", None
    if isinstance(data, dict):
        shape = {"type": "dict", "n_keys": len(data), "keys": sorted(map(str, data))[:25]}
    elif isinstance(data, list):
        shape = {"type": "list", "length": len(data)}
    else:
        shape = {"type": type(data).__name__}
    return shape, None, data


def git_last_commit(path: Path):
    try:
        output = subprocess.run(
            ["git", "log", "-1", "--format=%H %cI", "--", str(path)],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
        if output:
            sha, when = output.split(" ", 1)
            return {"commit": sha, "committed_at": when}
    except Exception:
        pass
    return None


def parse_seeds(raw: str):
    seeds = []
    for token in raw.replace(",", " ").split():
        if not token.isdigit():
            raise SystemExit(f"invalid seed {token!r}: seeds must be non-negative integers")
        seeds.append(int(token))
    if tuple(seeds) != CANONICAL_SEEDS:
        raise SystemExit(
            f"exp1_ablation_seeds is fixed to {list(CANONICAL_SEEDS)} in this order; got {seeds}"
        )
    return seeds


def parse_run_map(raw: str):
    output = {}
    for pair in (raw or "").split(","):
        if not pair.strip():
            continue
        seed_text, separator, run_id = pair.partition(":")
        if not separator or not seed_text.isdigit() or not run_id.strip().isdigit():
            raise SystemExit(f"invalid run-map entry {pair!r}; expected seed:run_id")
        seed = int(seed_text)
        if seed in output:
            raise SystemExit(f"duplicate seed {seed} in run map")
        output[seed] = run_id.strip()
    unknown = sorted(set(output) - set(CANONICAL_SEEDS))
    if unknown:
        raise SystemExit(f"run map contains unexpected seed(s): {unknown}")
    return output


def validate_core15_results(data):
    problems = []
    if not isinstance(data, dict):
        return ["exp1_ablation_results.json: expected an object keyed by equation ID"]
    expected_ids = {str(index) for index in range(15)}
    actual_ids = set(data)
    missing = sorted(expected_ids - actual_ids, key=int)
    extra = sorted(actual_ids - expected_ids)
    if missing:
        problems.append(f"exp1_ablation_results.json: missing Core-15 equation IDs {missing}")
    if extra:
        problems.append(f"exp1_ablation_results.json: unexpected equation IDs {extra}")
    for eq_id in sorted(expected_ids & actual_ids, key=int):
        equation = data[eq_id]
        if not isinstance(equation, dict):
            problems.append(f"equation {eq_id}: expected an object")
            continue
        if not isinstance(equation.get("name"), str) or not equation["name"].strip():
            problems.append(f"equation {eq_id}: missing equation name")
        if not isinstance(equation.get("domain"), str) or not equation["domain"].strip():
            problems.append(f"equation {eq_id}: missing domain")
        for arm in ARMS:
            row = equation.get(arm)
            if not isinstance(row, dict):
                problems.append(f"equation {eq_id}: missing {arm} record")
                continue
            if row.get("condition") != arm:
                problems.append(f"equation {eq_id}/{arm}: condition field is {row.get('condition')!r}")
            if row.get("completed") is not True:
                problems.append(f"equation {eq_id}/{arm}: record is not terminal")
            if not isinstance(row.get("success"), bool):
                problems.append(f"equation {eq_id}/{arm}: missing boolean success field")
            if not isinstance(row.get("fit_status"), str):
                problems.append(f"equation {eq_id}/{arm}: missing fit_status")
            if not isinstance(row.get("evaluation_status"), str):
                problems.append(f"equation {eq_id}/{arm}: missing evaluation_status")
    return problems


def validate_dataset_fingerprints(results, provenance):
    """Require per-equation input hashes for runs using fingerprint schema v1+."""
    if not isinstance(provenance, dict) or provenance.get("dataset_fingerprint_schema_version", 0) < 1:
        return []
    problems = []
    if not isinstance(results, dict):
        return ["dataset fingerprints: results must be an object"]
    for eq_id in (str(index) for index in range(15)):
        row = results.get(eq_id)
        fingerprint = row.get("dataset_fingerprint") if isinstance(row, dict) else None
        digest = fingerprint.get("sha256") if isinstance(fingerprint, dict) else None
        if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
            problems.append(
                f"equation {eq_id}: missing/invalid dataset_fingerprint.sha256 "
                "for fingerprint schema v1"
            )
        elif type(fingerprint.get("equation_seed")) is not int:
            problems.append(f"equation {eq_id}: dataset fingerprint has no integer equation_seed")
        elif provenance.get("dataset_fingerprint_schema_version", 0) >= 2:
            if fingerprint.get("split_method") != provenance.get("split_method"):
                problems.append(f"equation {eq_id}: dataset fingerprint split_method disagrees with provenance")
            if fingerprint.get("holdout_fraction") != provenance.get("split_test_size"):
                problems.append(f"equation {eq_id}: dataset fingerprint holdout_fraction disagrees with provenance")
            if not isinstance(fingerprint.get("split_metadata"), dict):
                problems.append(f"equation {eq_id}: missing split_metadata in dataset fingerprint")
    return problems


def validate_provenance(data, seed, expected_search_profile=None, expected_split_method="random", expected_test_size=0.2):
    problems = []
    if not isinstance(data, dict):
        return ["provenance_map_exp1.json: expected a JSON object"]
    if type(data.get("seed")) is not int or data["seed"] != seed:
        problems.append(f"provenance_map_exp1.json: records seed {data.get('seed')!r}, expected {seed}")
    for field in ("source_revision", "benchmark_script_sha256", "engine_version", "model_string"):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            problems.append(f"provenance_map_exp1.json: missing {field}")
    for field in ("populations", "niterations"):
        if type(data.get(field)) is not int or data[field] <= 0:
            problems.append(f"provenance_map_exp1.json: invalid {field}")
    if not isinstance(data.get("flags"), dict):
        problems.append("provenance_map_exp1.json: missing flags object")
    # Schema v2 records the split as a first-class protocol dimension. Legacy
    # schema-v1 results are accepted only for the historical random 80/20 feed.
    if data.get("dataset_fingerprint_schema_version", 0) >= 2:
        if data.get("split_method") != expected_split_method:
            problems.append(f"provenance_map_exp1.json: split_method={data.get('split_method')!r}, expected {expected_split_method!r}")
        try:
            actual_test_size = float(data.get("split_test_size"))
        except (TypeError, ValueError):
            actual_test_size = None
        if actual_test_size != expected_test_size:
            problems.append(f"provenance_map_exp1.json: split_test_size={data.get('split_test_size')!r}, expected {expected_test_size!r}")
        expected_label = f"{expected_split_method}_{int(round((1-expected_test_size)*100))}{int(round(expected_test_size*100))}"
        if data.get("split_label") != expected_label:
            problems.append(f"provenance_map_exp1.json: split_label={data.get('split_label')!r}, expected {expected_label!r}")
    elif expected_split_method != "random" or expected_test_size != 0.2:
        problems.append("provenance_map_exp1.json: legacy schema-v1 result cannot certify a non-default split protocol")

    # Search profile is part of the experimental condition, not optional
    # descriptive metadata. Reject missing/unknown values even when every seed
    # is missing it (None == None must never validate a five-seed set).
    profile = data.get("search_profile")
    if profile not in ("baseline", "physics_boost", "arrhenius_fold_search_v1"):
        problems.append(
            "provenance_map_exp1.json: search_profile must be baseline, physics_boost, or arrhenius_fold_search_v1; "
            f"got {profile!r}"
        )
    elif expected_search_profile and profile != expected_search_profile:
        problems.append(
            f"provenance_map_exp1.json: search_profile is {profile!r}, "
            f"requested {expected_search_profile!r}"
        )

    overrides = data.get("search_overrides")
    physics_equations = ("Kinetic Energy", "Gravitational Force", "Ideal Gas Law")
    expected_equations = (*physics_equations, "Arrhenius")
    if not isinstance(overrides, dict):
        problems.append("provenance_map_exp1.json: missing search_overrides object")
    else:
        missing_equations = sorted(set(expected_equations) - set(overrides))
        extra_equations = sorted(set(overrides) - set(expected_equations))
        if missing_equations or extra_equations:
            problems.append(
                "provenance_map_exp1.json: search_overrides must contain exactly "
                f"{list(expected_equations)}; missing={missing_equations}, extra={extra_equations}"
            )
        for equation in expected_equations:
            value = overrides.get(equation)
            if not isinstance(value, dict):
                problems.append(
                    f"provenance_map_exp1.json: search_overrides[{equation!r}] must be an object"
                )
                continue
            if profile == "baseline" and value:
                problems.append(
                    f"provenance_map_exp1.json: baseline profile must have no overrides for {equation}"
                )
            if profile == "physics_boost" and equation in physics_equations:
                retries = value.get("hypatia_max_retries")
                candidates = value.get("llm_n_candidates")
                selection = value.get("select_search_configuration")
                if type(retries) is not int or retries < 1:
                    problems.append(
                        f"provenance_map_exp1.json: invalid physics_boost retry override for {equation}"
                    )
                if type(candidates) is not int or candidates < 1:
                    problems.append(
                        f"provenance_map_exp1.json: invalid physics_boost LLM candidate override for {equation}"
                    )
                if type(selection) is not bool:
                    problems.append(
                        f"provenance_map_exp1.json: invalid physics_boost search-selection override for {equation}"
                    )
        arrhenius_override = overrides.get("Arrhenius", {})
        if profile == "arrhenius_fold_search_v1":
            if not isinstance(arrhenius_override, dict):
                problems.append("provenance_map_exp1.json: Arrhenius override must be an object")
            else:
                if type(arrhenius_override.get("hypatia_max_retries")) is not int or arrhenius_override["hypatia_max_retries"] < 1:
                    problems.append("provenance_map_exp1.json: invalid Arrhenius retry override")
                if type(arrhenius_override.get("llm_n_candidates")) is not int or arrhenius_override["llm_n_candidates"] < 1:
                    problems.append("provenance_map_exp1.json: invalid Arrhenius LLM candidate override")
                if arrhenius_override.get("select_search_configuration") is not True:
                    problems.append("provenance_map_exp1.json: Arrhenius profile requires training-fold search configuration selection")
            if any(overrides.get(name) for name in physics_equations):
                problems.append("provenance_map_exp1.json: Arrhenius profile must not alter Physics equations")
        elif arrhenius_override:
            problems.append("provenance_map_exp1.json: Arrhenius override is only valid for arrhenius_fold_search_v1")

    return problems


def gather_seed(root: Path, seed: int, run_id=None, expected_search_profile=None, expected_split_method="random", expected_test_size=0.2):
    directory = seed_dir(root, seed)
    entry = {"directory": str(directory), "files": {}, "problems": []}
    parsed = {}
    if not directory.is_dir():
        entry["problems"].append(f"results directory missing: {directory}")
    else:
        for name in REQUIRED:
            path = directory / name
            if not path.is_file() or path.stat().st_size == 0:
                entry["problems"].append(f"{name}: missing or empty")
                continue
            shape, problem, data = describe_json(path)
            if problem:
                entry["problems"].append(f"{name}: {problem}")
                continue
            entry["files"][name] = {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
                "structure": shape,
            }
            parsed[name] = data
        if "exp1_ablation_results.json" in parsed:
            entry["problems"].extend(validate_core15_results(parsed["exp1_ablation_results.json"]))
        if "provenance_map_exp1.json" in parsed:
            entry["problems"].extend(validate_provenance(
                parsed["provenance_map_exp1.json"], seed, expected_search_profile,
                expected_split_method, expected_test_size
            ))
            entry["problems"].extend(validate_dataset_fingerprints(
                parsed.get("exp1_ablation_results.json"),
                parsed["provenance_map_exp1.json"],
            ))
        commit = git_last_commit(directory)
        if commit:
            entry["last_commit"] = commit
    provenance = parsed.get("provenance_map_exp1.json")
    if isinstance(provenance, dict):
        entry["provenance"] = {
            key: provenance.get(key)
            for key in ("seed", "source_revision", "benchmark_script_sha256",
                        "github_run_id", "split_method", "split_test_size", "split_label",
                        "split_protocol_version", *PROTOCOL_FIELDS)
        }
        if run_id and provenance.get("github_run_id") != run_id:
            entry["problems"].append(
                f"provenance_map_exp1.json: written by run {provenance.get('github_run_id')!r}, "
                f"expected dispatched run {run_id} (stale results from an earlier run?)")
    entry["status"] = "complete" if not entry["problems"] else "incomplete"
    return entry


def cross_seed_problems(per_seed, seeds):
    available = [
        per_seed[str(seed)].get("provenance")
        for seed in seeds if per_seed[str(seed)].get("provenance")
    ]
    if len(available) < 2:
        return []
    problems = []
    for field in ("source_revision", "benchmark_script_sha256", *PROTOCOL_FIELDS,
                  "split_method", "split_test_size", "split_label", "split_protocol_version"):
        groups = {}
        for seed in seeds:
            item = per_seed[str(seed)].get("provenance")
            if item:
                groups.setdefault(json.dumps(item.get(field), sort_keys=True), []).append(seed)
        if len(groups) > 1:
            problems.append(f"cross-seed provenance mismatch: {field}: "
                            + "; ".join(f"{v} -> seeds {s}" for v, s in groups.items()))
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--results-root", required=True, help="e.g. hypatiax/data/results/ablation")
    parser.add_argument("--seeds", required=True, help="fixed ordered set: 42,99,123,777,2024")
    parser.add_argument("--run-map", default="", help="optional 'seed:run_id,...' from dispatcher")
    parser.add_argument(
        "--search-profile", choices=("baseline", "physics_boost", "arrhenius_fold_search_v1"), required=True,
        help="search profile requested for this five-seed replication; every seed must match",
    )
    parser.add_argument("--split-method", choices=("random", "pca"), default="random")
    parser.add_argument("--test-size", type=float, choices=(0.2, 0.6), default=0.2)
    args = parser.parse_args(argv)

    root = Path(args.results_root)
    seeds = parse_seeds(args.seeds)
    run_map = parse_run_map(args.run_map)
    per_seed = {}
    for seed in seeds:
        entry = gather_seed(root, seed, run_map.get(seed), args.search_profile,
                            args.split_method, args.test_size)
        if seed in run_map:
            entry["workflow_run_id"] = run_map[seed]
        per_seed[str(seed)] = entry

    cross_problems = cross_seed_problems(per_seed, seeds)
    manifest = {
        "schema_version": 2,
        "experiment": "exp1_ablation_seeds",
        "split_method": args.split_method,
        "test_size": args.test_size,
        "split_label": f"{args.split_method}_{int(round((1-args.test_size)*100))}{int(round(args.test_size*100))}",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "results_root": str(root),
        "seeds": seeds,
        "expected_equations": 15,
        "expected_arms": list(ARMS),
        "required_files": list(REQUIRED),
        "cross_seed_problems": cross_problems,
        "all_complete": (
            all(entry["status"] == "complete" for entry in per_seed.values())
            and not cross_problems
        ),
        "per_seed": per_seed,
    }
    output_dir = root / OUT_SUBDIR
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / MANIFEST_NAME
    output_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    lines = [
        "### exp1_ablation_seeds - validated results", "",
        "| seed | status | Core-15 arms | directory | run |", "|---:|---|---:|---|---|",
    ]
    for seed in seeds:
        entry = per_seed[str(seed)]
        count = "15 x 3" if entry["status"] == "complete" else "invalid/incomplete"
        lines.append(
            f"| {seed} | {entry['status']} | {count} | {entry['directory']} | "
            f"{entry.get('workflow_run_id', '-')} |"
        )
        for problem in entry["problems"]:
            lines.append(f"|  | - {problem} | | | |")
    for problem in cross_problems:
        lines.append(f"|  | - {problem} | | | |")
    report = "\n".join(lines)
    print(report)
    print(f"\nmanifest: {output_path}")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(report + "\n")

    if not manifest["all_complete"]:
        bad = [seed for seed in seeds if per_seed[str(seed)]["status"] != "complete"]
        print(
            f"::error::exp1_ablation_seeds incomplete/inconsistent: seeds={bad}, "
            f"cross_seed_problems={cross_problems}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
