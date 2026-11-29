#!/usr/bin/env python3
"""Validate and aggregate the five archived PCA-directed DeFi 80/20 workers.

This is an aggregate-only recovery tool. It never launches a benchmark and never
copies or overwrites per-seed result files. It writes a run-pinned manifest,
summary, and split disclosure after all five artifacts validate.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, median

SEEDS = (42, 99, 123, 777, 2024)
EXPECTED_CASES = 74
EXPECTED_STANDARD = 73
PROTOCOL = "pca_80_20_pc1"
CLIP_FLOOR = -10.0
THRESHOLDS = (0.90, 0.99)
RESULT_PREFIX = "hypatiax_defi_benchmark_pca_8020_results"


def result_names(seed: int) -> tuple[str, ...]:
    # The benchmark itself uses an untagged seed-42 filename, while the CI
    # worker's committed output is seed-tagged. Accept either, never both.
    if seed == 42:
        return (f"{RESULT_PREFIX}_seed42.json", f"{RESULT_PREFIX}.json")
    return (f"{RESULT_PREFIX}_seed{seed}.json",)


def _records(payload: object) -> list[dict]:
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = payload.get("results")
    else:
        rows = None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("result JSON must contain a list of object records")
    return rows


def _finite_score(record: dict, method: str) -> float | None:
    value = ((record.get("results") or {}).get(method) or {}).get("test_r2")
    if isinstance(value, bool) or value is None:
        return None
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    return score if math.isfinite(score) else None


def _validate_split(record: dict, seed: int) -> None:
    split = record.get("split_protocol")
    if not isinstance(split, dict) or split.get("name") != PROTOCOL:
        raise ValueError(f"seed {seed} {record.get('equation_id')}: missing/wrong split protocol")
    if not math.isclose(float(split.get("test_fraction", -1)), 0.2, abs_tol=1e-9):
        raise ValueError(f"seed {seed} {record.get('equation_id')}: test_fraction is not 0.2")
    if "train_fraction" in split and not math.isclose(
        float(split["train_fraction"]), 0.8, abs_tol=1e-9
    ):
        raise ValueError(f"seed {seed} {record.get('equation_id')}: train_fraction is not 0.8")
    if split.get("random_state") is not None and split.get("random_state") != seed:
        raise ValueError(f"seed {seed} {record.get('equation_id')}: PCA random_state does not match seed")
    legacy_label = split.get("split_protocol")
    if legacy_label not in (None, "pca_40_60_pc1", "pca_80_20_pc1"):
        raise ValueError(f"seed {seed} {record.get('equation_id')}: unexpected nested split label {legacy_label!r}")
    train, test = split.get("train_size"), split.get("test_size")
    if not isinstance(train, int) or not isinstance(test, int) or train <= 0 or test <= 0:
        raise ValueError(f"seed {seed} {record.get('equation_id')}: invalid split sizes")
    total = train + test
    if train != int(total * 0.8) or test != total - train:
        raise ValueError(f"seed {seed} {record.get('equation_id')}: split sizes do not encode 80/20")
    # The split utility also records the input and realized partition sizes.
    # Require these to agree with the outer record's canonical sizes.
    if split.get("n_samples") != total:
        raise ValueError(f"seed {seed} {record.get('equation_id')}: n_samples disagrees with train/test sizes")
    if split.get("n_train") != train or split.get("n_test") != test:
        raise ValueError(f"seed {seed} {record.get('equation_id')}: PCA utility sizes disagree with train/test sizes")
    if split.get("split_method") != "PCA(n_components=1) on raw, unstandardized features":
        raise ValueError(f"seed {seed} {record.get('equation_id')}: unexpected PCA split method")
    if split.get("feature_scaling") != "none" or split.get("split_is_transductive") is not True:
        raise ValueError(f"seed {seed} {record.get('equation_id')}: PCA split scaling/transductive metadata is invalid")
    if split.get("requested_method") != "pca_pc1_order" or split.get("realized_method") != "pca_pc1_order":
        raise ValueError(f"seed {seed} {record.get('equation_id')}: PCA split method request/realization mismatch")
    if split.get("shuffle") is not False:
        raise ValueError(f"seed {seed} {record.get('equation_id')}: PCA split must be unshuffled")
    if split.get("selection_rule") != "stable ascending oriented PC1; lowest 80% train, highest 20% test":
        raise ValueError(f"seed {seed} {record.get('equation_id')}: unexpected PCA selection rule")


# Compare only protocol-defining fields across seeds. PCA loadings, explained
# variance, feature summaries and PC1 score extrema are fit diagnostics: they
# legitimately vary with each seed's generated data and must remain disclosed,
# not be mistaken for a cross-seed protocol inconsistency.
_SPLIT_PROTOCOL_FIELDS = (
    "name", "split_protocol", "split_method", "feature_scaling",
    "n_samples", "n_train", "n_test", "test_size", "test_fraction",
    "split_is_transductive", "requested_method", "realized_method",
    "shuffle", "selection_rule", "validation_split_var_idx",
    "validation_split_type", "validation_split_realized_method",
    "train_size",
)


def _protocol_signature(meta: dict) -> dict:
    return {key: meta.get(key) for key in _SPLIT_PROTOCOL_FIELDS}


def _metric_summary(rows: list[dict], method: str, denominator: int) -> dict:
    scores = [score for row in rows if (score := _finite_score(row, method)) is not None]
    clipped = [min(1.0, max(CLIP_FLOOR, score)) for score in scores]
    undefined_reasons: dict[str, int] = {}
    for row in rows:
        if _finite_score(row, method) is not None:
            continue
        result = ((row.get("results") or {}).get(method) or {})
        reason = (
            result.get("test_r2_status")
            or result.get("failure_reason")
            or "missing_or_non_numeric_test_r2"
        )
        key = str(reason)
        undefined_reasons[key] = undefined_reasons.get(key, 0) + 1
    return {
        "n_records": len(rows),
        "n_finite_test_r2": len(scores),
        "n_undefined_or_nonfinite_test_r2": len(rows) - len(scores),
        "undefined_or_nonfinite_test_r2_reasons": dict(sorted(undefined_reasons.items())),
        "n_negative_test_r2": sum(score < 0.0 for score in scores),
        "mean_test_r2_raw": mean(scores) if scores else None,
        "min_test_r2_raw": min(scores) if scores else None,
        "median_test_r2_clipped": median(clipped) if clipped else None,
        "mean_test_r2_clipped": mean(clipped) if clipped else None,
        "n_test_r2_gt_0_90": sum(score > THRESHOLDS[0] for score in scores),
        "pct_test_r2_gt_0_90_fixed_denominator": (
            100.0 * sum(score > THRESHOLDS[0] for score in scores) / denominator
            if denominator else None
        ),
        "n_test_r2_gt_0_99": sum(score > THRESHOLDS[1] for score in scores),
        "pct_test_r2_gt_0_99_fixed_denominator": (
            100.0 * sum(score > THRESHOLDS[1] for score in scores) / denominator
            if denominator else None
        ),
        "n_catastrophic_test_r2_lt_minus_10": sum(score < CLIP_FLOOR for score in scores),
        "fixed_percentage_denominator": denominator,
    }


def aggregate_artifacts(
    artifacts_dir: str | Path,
    output_dir: str | Path,
    *,
    run_id: str,
    source_commit: str,
) -> dict:
    artifacts_dir, output_dir = Path(artifacts_dir), Path(output_dir)
    validated: list[dict] = []
    common_ids: set[str] | None = None
    disclosure_cases: dict[str, dict] = {}
    errors: list[str] = []
    expected_artifact_dirs = {
        f"results-exp1_pca_8020_seeds-shard{shard}" for shard in range(len(SEEDS))
    }
    actual_artifact_dirs = {
        path.name for path in artifacts_dir.glob("results-exp1_pca_8020_seeds-shard*")
        if path.is_dir()
    }
    if actual_artifact_dirs != expected_artifact_dirs:
        errors.append(
            "expected exactly the five seed worker artifact directories; "
            f"missing={sorted(expected_artifact_dirs - actual_artifact_dirs)}, "
            f"unexpected={sorted(actual_artifact_dirs - expected_artifact_dirs)}"
        )

    for shard, seed in enumerate(SEEDS):
        artifact_dir = artifacts_dir / f"results-exp1_pca_8020_seeds-shard{shard}"
        matches = [
            path for name in result_names(seed)
            for path in artifact_dir.rglob(name)
        ] if artifact_dir.is_dir() else []
        if len(matches) != 1:
            errors.append(
                f"shard {shard}, seed {seed}: expected exactly one result file "
                f"under {artifact_dir}; found {len(matches)}"
            )
            continue
        result_path = matches[0]
        try:
            raw = result_path.read_bytes()
            payload = json.loads(raw.decode("utf-8"))
            rows = _records(payload)
            if len(rows) != EXPECTED_CASES:
                raise ValueError(f"expected {EXPECTED_CASES} records, found {len(rows)}")
            if {str(row.get("seed")) for row in rows} != {str(seed)}:
                raise ValueError("record seed stamps do not all match the worker seed")
            ids = [row.get("equation_id") for row in rows]
            if any(not isinstance(value, str) or not value for value in ids):
                raise ValueError("missing/empty equation_id")
            if len(set(ids)) != EXPECTED_CASES:
                raise ValueError("expected 74 unique equation_id values")
            current_ids = set(ids)
            if common_ids is None:
                common_ids = current_ids
            elif current_ids != common_ids:
                raise ValueError("equation_id coverage differs from the other seed files")
            for row in rows:
                _validate_split(row, seed)
            intractable = [row for row in rows if row.get("extrapolation_intractable") is True]
            if len(intractable) != 1:
                raise ValueError(f"expected one separately labelled intractable case, found {len(intractable)}")
            if sum(row.get("extrapolation_intractable") is False for row in rows) != EXPECTED_STANDARD:
                raise ValueError("expected 73 explicitly labelled standard cases")
            if any("extrapolation_intractable" not in row for row in rows):
                raise ValueError("every record must explicitly label extrapolation_intractable")

            standard = [row for row in rows if row.get("extrapolation_intractable") is False]
            intractable_row = intractable[0]
            committed_matches = [output_dir / name for name in result_names(seed) if (output_dir / name).is_file()]
            if len(committed_matches) != 1:
                raise ValueError(
                    f"expected exactly one committed per-seed file in {output_dir}; "
                    f"found {len(committed_matches)}"
                )
            committed_path = committed_matches[0]
            if committed_path.read_bytes() != raw:
                raise ValueError(
                    f"artifact bytes do not match committed result {committed_path.name}; "
                    "refusing to aggregate a mixed-run collection"
                )
            seed_entry = {
                "seed": seed,
                "shard": shard,
                "artifact": f"results-exp1_pca_8020_seeds-shard{shard}",
                "artifact_result_path": str(result_path.relative_to(artifacts_dir)),
                "result_file": result_path.name,
                "committed_result_file": committed_path.name,
                "sha256": hashlib.sha256(raw).hexdigest(),
                "n_records": len(rows),
                "n_standard_records": len(standard),
                "n_intractable_records": len(intractable),
                "hybrid_standard": _metric_summary(standard, "hybrid", EXPECTED_STANDARD),
                "neural_network_standard": _metric_summary(standard, "neural_network", EXPECTED_STANDARD),
                "hybrid_intractable_test_r2": _finite_score(intractable_row, "hybrid"),
                "neural_network_intractable_test_r2": _finite_score(intractable_row, "neural_network"),
                "n_finite_hybrid_all_74": sum(_finite_score(row, "hybrid") is not None for row in rows),
                "n_finite_neural_network_all_74": sum(_finite_score(row, "neural_network") is not None for row in rows),
            }
            validated.append({"entry": seed_entry, "rows": rows, "standard": standard})
            disclosure_cases[str(seed)] = {
                row["equation_id"]: row["split_protocol"] for row in rows
            }
        except Exception as exc:
            errors.append(f"{result_path.name}: {exc}")

    if errors:
        raise ValueError("PCA 80/20 aggregate rejected; no outputs written:\n- " + "\n- ".join(errors))
    if len(validated) != len(SEEDS):
        raise ValueError("PCA 80/20 aggregate rejected: all five seed files are required")

    # All seeds must use the same protocol and the same per-case partition
    # sizes. PCA fit diagnostics are seed-dependent and are intentionally not
    # compared; the full values are retained in the disclosure artifact.
    reference = {
        case_id: _protocol_signature(meta)
        for case_id, meta in disclosure_cases[str(SEEDS[0])].items()
    }
    for seed in SEEDS[1:]:
        current = {
            case_id: _protocol_signature(meta)
            for case_id, meta in disclosure_cases[str(seed)].items()
        }
        if current != reference:
            differing = next(
                case_id for case_id in reference
                if current.get(case_id) != reference[case_id]
            )
            raise ValueError(
                f"seed {seed}, case {differing}: protocol-defining PCA split metadata "
                f"differs from seed {SEEDS[0]}"
            )

    all_standard = [row for item in validated for row in item["standard"]]
    pooled = {
        "hybrid_standard": _metric_summary(all_standard, "hybrid", EXPECTED_STANDARD * len(SEEDS)),
        "neural_network_standard": _metric_summary(all_standard, "neural_network", EXPECTED_STANDARD * len(SEEDS)),
    }
    all_rows = [row for item in validated for row in item["rows"]]
    legacy_label_count = sum(
        row.get("split_protocol", {}).get("split_protocol") == "pca_40_60_pc1"
        for row in all_rows
    )
    metadata_warnings = []
    if legacy_label_count:
        metadata_warnings.append(
            f"{legacy_label_count} per-case records carry the PCA utility's stale nested "
            "'split_protocol=pca_40_60_pc1' label; the record-level name is pca_80_20_pc1, "
            "test_fraction is 0.2, and train/test row sizes are independently validated. "
            "Do not use the stale nested label as the protocol identifier."
        )
    summary = {
        "experiment_id": "exp1_pca_8020_seeds",
        "workflow_run_id": int(run_id),
        "source_commit_sha": source_commit,
        "split_protocol": PROTOCOL,
        "split_method": "PCA(n_components=1) on raw, unstandardized features; stable oriented-PC1 order",
        "split_is_transductive": True,
        "targets_used_to_construct_split": False,
        "train_fraction": 0.8,
        "test_fraction": 0.2,
        "seeds_observed": list(SEEDS),
        "n_seeds_observed": len(SEEDS),
        "expected_cases_per_seed": EXPECTED_CASES,
        "validated_case_records": len(all_rows),
        "standard_case_records": len(all_standard),
        "intractable_case_records": sum(row.get("extrapolation_intractable") is True for row in all_rows),
        "metric_estimand": "pooled case-level predictive test R2; standard cases only unless explicitly labelled otherwise",
        "clipping": {"lower": CLIP_FLOOR, "upper": 1.0, "applies_to": ["median_test_r2_clipped", "mean_test_r2_clipped"]},
        "percentage_denominator_policy": "fixed 73 standard cases per seed; undefined/nonfinite scores count as zero in threshold percentages",
        "thresholds": list(THRESHOLDS),
        "pooled_standard_case_metrics": pooled,
        "per_seed": {str(item["entry"]["seed"]): item["entry"] for item in validated},
        "n_finite_hybrid_all_370": sum(_finite_score(row, "hybrid") is not None for row in all_rows),
        "n_undefined_hybrid_all_370": sum(_finite_score(row, "hybrid") is None for row in all_rows),
        "n_finite_neural_network_all_370": sum(_finite_score(row, "neural_network") is not None for row in all_rows),
        "n_undefined_neural_network_all_370": sum(_finite_score(row, "neural_network") is None for row in all_rows),
        "source_artifacts": [item["entry"] for item in validated],
        "metadata_warnings": metadata_warnings,
    }
    manifest = {
        "experiment_id": "exp1_pca_8020_seeds",
        "status": "passed_with_metadata_warning" if metadata_warnings else "passed",
        "workflow_run_id": int(run_id),
        "source_commit_sha": source_commit,
        "protocol": PROTOCOL,
        "train_fraction": 0.8,
        "test_fraction": 0.2,
        "expected_seeds": list(SEEDS),
        "validated_seeds": [item["entry"]["seed"] for item in validated],
        "expected_cases_per_seed": EXPECTED_CASES,
        "validated_case_records": len(all_rows),
        "source_files": [item["entry"] for item in validated],
        "metadata_warnings": metadata_warnings,
        "validation_contract": [
            "exactly five seed-specific worker artifacts",
            "74 unique equation IDs per seed and identical equation coverage across seeds",
            "record seed stamps match the assigned seed",
            "all records carry pca_80_20_pc1 split metadata and valid 80/20 row counts",
            "exactly 73 standard and one explicitly intractable case per seed",
            "per-case protocol fields and train/test partition sizes are identical across seeds",
            "seed-dependent PCA loadings, explained variance, feature summaries and score extrema are retained as diagnostics and are not required to match",
        ],
    }
    disclosure = {
        "experiment_id": "exp1_pca_8020_seeds",
        "split_protocol": PROTOCOL,
        "split_method": "PCA(n_components=1) on raw, unstandardized features",
        "train_fraction": 0.8,
        "test_fraction": 0.2,
        "split_is_transductive": True,
        "targets_used_to_construct_split": False,
        "feature_scaling": "none",
        "seeds": list(SEEDS),
        "case_count_per_seed": EXPECTED_CASES,
        "per_seed_case_split_metadata": disclosure_cases,
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    run_suffix = f"_run{int(run_id)}"
    outputs = {
        f"exp1_pca_8020_seeds_summary{run_suffix}.json": summary,
        f"pca_8020_seed_aggregate_manifest{run_suffix}.json": manifest,
        f"split_protocol_disclosure{run_suffix}.json": disclosure,
    }
    collisions = [name for name in outputs if (output_dir / name).exists()]
    if collisions:
        raise FileExistsError(
            "refusing to overwrite historical PCA 80/20 aggregate metadata: "
            + ", ".join(collisions)
        )
    for name, payload in outputs.items():
        (output_dir / name).write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts-dir", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    manifest = aggregate_artifacts(
        args.artifacts_dir, args.output_dir,
        run_id=args.run_id, source_commit=args.source_commit,
    )
    print(
        "PASS: validated five PCA 80/20 seed artifacts "
        f"({', '.join(map(str, manifest['validated_seeds']))}); "
        f"{manifest['validated_case_records']} case records."
    )


if __name__ == "__main__":
    main()
