#!/usr/bin/env python3
"""Validate the frozen design contract for the query-aware extrapolation pilot.

This is a no-provider preflight utility. It validates manifest structure and
matched-arm configuration; it does not execute models or inspect sealed labels.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
STRATA = {"familiar_physical", "novel_synthetic"}
ARMS = {"P", "N", "H"}


class ManifestError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ManifestError(message)


def _sha(value: object, where: str) -> None:
    require(isinstance(value, str) and SHA256_RE.fullmatch(value) is not None,
            f"{where} must be a lowercase SHA-256 hex digest")


def _positive_int(value: object, where: str) -> None:
    require(isinstance(value, int) and not isinstance(value, bool) and value > 0,
            f"{where} must be a positive integer")


def validate_manifest(data: dict) -> list[str]:
    require(isinstance(data, dict), "manifest root must be an object")
    require(data.get("schema_version") == 1, "schema_version must equal 1")
    require(data.get("protocol_id") == "query_aware_far_extrapolation_pilot",
            "unexpected protocol_id")
    require(data.get("status") in {"draft", "frozen"},
            "status must be 'draft' or 'frozen'")

    seeds = data.get("seeds")
    require(isinstance(seeds, list) and len(seeds) == 3,
            "exactly three predeclared seeds are required")
    require(all(isinstance(s, int) and not isinstance(s, bool) and s >= 0 for s in seeds),
            "seeds must be non-negative integers")
    require(len(set(seeds)) == 3, "seeds must be distinct")

    families = data.get("families")
    require(isinstance(families, list) and len(families) == 8,
            "exactly eight families are required")
    family_ids = [f.get("family_id") for f in families if isinstance(f, dict)]
    require(len(family_ids) == 8 and len(set(family_ids)) == 8,
            "family_id values must be present and unique")
    counts = {s: 0 for s in STRATA}
    instance_ids: set[str] = set()
    for fi, family in enumerate(families):
        where = f"families[{fi}]"
        require(isinstance(family, dict), f"{where} must be an object")
        require(family.get("stratum") in STRATA, f"{where}.stratum is invalid")
        counts[family["stratum"]] += 1
        audit = family.get("novelty_audit")
        require(isinstance(audit, dict), f"{where}.novelty_audit is required")
        require(audit.get("status") in {"pending", "passed", "excluded"},
                f"{where}.novelty_audit.status is invalid")
        require(isinstance(audit.get("search_scope"), list) and audit["search_scope"],
                f"{where}.novelty_audit.search_scope must be a non-empty list")
        instances = family.get("instances")
        require(isinstance(instances, list) and len(instances) == 2,
                f"{where} must contain exactly two parameterized instances")
        for ii, instance in enumerate(instances):
            iw = f"{where}.instances[{ii}]"
            require(isinstance(instance, dict), f"{iw} must be an object")
            iid = instance.get("instance_id")
            require(isinstance(iid, str) and iid and iid not in instance_ids,
                    f"{iw}.instance_id must be present and globally unique")
            instance_ids.add(iid)
            require(isinstance(instance.get("parameterization_id"), str)
                    and instance["parameterization_id"],
                    f"{iw}.parameterization_id is required")
            arrays = instance.get("arrays")
            require(isinstance(arrays, dict), f"{iw}.arrays is required")
            for key in ("train_x_sha256", "train_y_sha256",
                        "query_x_sha256", "query_y_sha256"):
                _sha(arrays.get(key), f"{iw}.arrays.{key}")
            for key in ("train_rows", "query_rows"):
                _positive_int(arrays.get(key), f"{iw}.arrays.{key}")
            require(arrays["train_rows"] >= 3 and arrays["query_rows"] >= 2,
                    f"{iw} has too few train/query rows")

    require(counts == {"familiar_physical": 4, "novel_synthetic": 4},
            f"strata must contain four families each; got {counts}")

    arms = data.get("arms")
    require(isinstance(arms, dict) and set(arms) == ARMS,
            "arms must contain exactly P, N, and H")
    for arm in ARMS:
        require(isinstance(arms[arm], dict), f"arms.{arm} must be an object")
        require(isinstance(arms[arm].get("config"), dict),
                f"arms.{arm}.config is required")
    n_config = dict(arms["N"]["config"])
    h_config = dict(arms["H"]["config"])
    require(n_config.get("llm_proposals_enabled") is False,
            "N must explicitly disable LLM proposals")
    require(h_config.get("llm_proposals_enabled") is True,
            "H must explicitly enable LLM proposals")
    n_config.pop("llm_proposals_enabled", None)
    h_config.pop("llm_proposals_enabled", None)
    require(n_config == h_config,
            "H and N configurations must be identical except llm_proposals_enabled")

    p_config = arms["P"]["config"]
    require(p_config.get("system") == "pysr_only",
            "P must identify the standalone pysr_only baseline")
    require(p_config.get("search_budget") == h_config.get("search_budget"),
            "P and HypatiaX arms must use the same declared PySR search budget")
    for key in ("timeout_policy", "retry_policy"):
        require(p_config.get(key) == h_config.get(key),
                f"P and HypatiaX arms must share {key}")

    info = data.get("information_contract")
    require(isinstance(info, dict), "information_contract is required")
    for key in ("same_training_arrays_for_all_arms",
                "same_query_coordinates_for_all_arms",
                "query_coordinates_unlabeled",
                "query_targets_sealed_until_predictions_frozen",
                "selection_uses_training_rows_only",
                "fresh_structure_search_per_inner_fold",
                "equation_identity_withheld_from_all_arms"):
        require(info.get(key) is True, f"information_contract.{key} must be true")
    require(info.get("query_targets_used_for_selection") is False,
            "query targets must not be used for selection")
    require(info.get("query_targets_in_llm_prompt") is False,
            "query targets must not enter the LLM prompt")

    budget = data.get("budget")
    require(isinstance(budget, dict), "budget is required")
    cap = budget.get("aggregate_cap_usd")
    per_job = budget.get("per_job_cap_usd")
    require(isinstance(cap, (int, float)) and not isinstance(cap, bool) and cap > 0,
            "budget.aggregate_cap_usd must be positive")
    require(isinstance(per_job, (int, float)) and not isinstance(per_job, bool)
            and 0 < per_job <= cap,
            "budget.per_job_cap_usd must be positive and no greater than aggregate cap")
    require(budget.get("aggregate_enforcement") == "shared_atomic_ledger",
            "aggregate_enforcement must be shared_atomic_ledger")
    require(isinstance(budget.get("ledger_scope_key"), str)
            and budget["ledger_scope_key"],
            "budget.ledger_scope_key is required")
    require(budget.get("provider_calls_authorized") is False,
            "preflight manifest must not authorize provider calls")

    warnings = []
    if data.get("status") == "frozen":
        require(all(f["novelty_audit"]["status"] == "passed" for f in families),
                "frozen manifest requires every novelty audit to pass")
        require(isinstance(data.get("source_commit"), str)
                and re.fullmatch(r"[0-9a-f]{40}", data["source_commit"]),
                "frozen manifest requires a full source_commit SHA")
        require(isinstance(data.get("frozen_at_utc"), str) and data["frozen_at_utc"],
                "frozen manifest requires frozen_at_utc")
    else:
        warnings.append("draft manifest: novelty audits and source freeze are incomplete")
    return warnings


def estimate_prompt_cost(prompt_dir: Path, max_output_tokens: int,
                         input_usd_per_million: float,
                         output_usd_per_million: float) -> dict:
    require(prompt_dir.is_dir(), f"prompt directory does not exist: {prompt_dir}")
    prompts = sorted(prompt_dir.glob("*.txt"))
    require(bool(prompts), "no .txt prompt fixtures found; refusing to estimate")
    rows = []
    total_input = 0
    for path in prompts:
        chars = len(path.read_text(encoding="utf-8"))
        tokens = math.ceil(chars / 2)
        total_input += tokens
        rows.append({"file": path.name, "characters": chars,
                     "estimated_input_tokens": tokens})
    output_tokens = len(prompts) * max_output_tokens
    cost = (total_input * input_usd_per_million
            + output_tokens * output_usd_per_million) / 1_000_000
    return {
        "estimate_type": "offline_character_heuristic_not_provider_usage",
        "prompt_count": len(prompts),
        "estimated_input_tokens": total_input,
        "assumed_max_output_tokens": output_tokens,
        "input_usd_per_million": input_usd_per_million,
        "output_usd_per_million": output_usd_per_million,
        "estimated_usd": round(cost, 8),
        "prompts": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--estimate-prompts-dir", type=Path)
    parser.add_argument("--max-output-tokens", type=int, default=1024)
    parser.add_argument("--input-usd-per-million", type=float)
    parser.add_argument("--output-usd-per-million", type=float)
    args = parser.parse_args()
    try:
        data = json.loads(args.manifest.read_text(encoding="utf-8"))
        warnings = validate_manifest(data)
        print("MANIFEST_VALID")
        for warning in warnings:
            print(f"WARNING: {warning}")
        if args.estimate_prompts_dir is not None:
            require(args.input_usd_per_million is not None
                    and args.output_usd_per_million is not None,
                    "both token prices are required for a cost estimate")
            require(args.max_output_tokens > 0, "max-output-tokens must be positive")
            estimate = estimate_prompt_cost(
                args.estimate_prompts_dir, args.max_output_tokens,
                args.input_usd_per_million, args.output_usd_per_million)
            print(json.dumps(estimate, indent=2, sort_keys=True))
        return 0
    except (OSError, json.JSONDecodeError, ManifestError) as exc:
        print(f"MANIFEST_INVALID: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
