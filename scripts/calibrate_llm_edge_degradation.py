#!/usr/bin/env python3
"""Leakage-controlled LLM-versus-NN training-edge calibration cohort.

Each LLM formula is generated from central training rows only. The frozen
formula and an NN baseline trained on the same core rows are both scored on
the disjoint, withheld training-edge rows. Equations are stratified into
calibration and independent evaluation cohorts before any LLM request.
This script records a paired non-inferiority diagnostic; it never changes
production routing or selects a routing tau.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hypatiax.core.routing import training_edge_split_indices
from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_v3c as benchmark
from hypatiax.protocols.experiment_protocol_defi import DeFiExperimentProtocol


MODEL = "claude-sonnet-4-6"
PROTOCOL_VERSION = "llm-edge-calibration-v4-family-disjoint-validity-gated"
SPLIT_SEED = 20261122
EDGE_FRACTION = 0.15
CALIBRATION_FRACTION = 0.60
FAMILY_MANIFEST = ROOT / "research/manifests/llm_edge_calibration_families.json"


def _validate_family_manifest(cases: list[dict], manifest: dict) -> dict[str, dict]:
    """Require an explicit, evidence-backed family adjudication for every case."""
    if manifest.get("schema_version") != 1:
        raise RuntimeError("Unsupported family manifest schema_version")
    entries = manifest.get("cases")
    if not isinstance(entries, list):
        raise RuntimeError("Family manifest must contain a cases list")
    by_name = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise RuntimeError("Invalid family manifest entry")
        name = entry.get("equation_id")
        if not isinstance(name, str) or not name or name in by_name:
            raise RuntimeError(f"Missing or duplicate equation_id in family manifest: {name!r}")
        by_name[name] = entry
    expected = {case["name"] for case in cases}
    if set(by_name) != expected:
        missing, extra = sorted(expected - set(by_name)), sorted(set(by_name) - expected)
        raise RuntimeError(f"Family manifest catalogue mismatch; missing={missing}, extra={extra}")
    pending = []
    for name, entry in by_name.items():
        family_id = entry.get("family_id")
        evidence = entry.get("evidence")
        if (entry.get("adjudication_status") != "adjudicated"
                or not isinstance(family_id, str) or not family_id.strip()
                or not isinstance(evidence, str) or len(evidence.strip()) < 12):
            pending.append(name)
    if pending:
        raise RuntimeError(
            "Family adjudication incomplete; no LLM calls permitted. "
            f"Pending {len(pending)} cases: {pending[:12]}"
        )
    return by_name


def _cohort_assignment(cases: list[dict], family_entries: dict[str, dict]) -> dict[str, str]:
    """Assign whole adjudicated equation families, never individual equations."""
    family_cases: dict[str, list[dict]] = {}
    for case in cases:
        family_id = family_entries[case["name"]]["family_id"]
        family_cases.setdefault(family_id, []).append(case)
    if len(family_cases) < 2:
        raise RuntimeError("At least two adjudicated equation families are required")
    # Stratify families by their dominant catalogue difficulty. Ties and
    # cross-difficulty families are assigned to the lexically first difficulty.
    strata: dict[str, list[str]] = {}
    for family_id, members in family_cases.items():
        counts = {}
        for member in members:
            counts[member["difficulty"]] = counts.get(member["difficulty"], 0) + 1
        stratum = sorted(counts, key=lambda d: (-counts[d], d))[0]
        strata.setdefault(stratum, []).append(family_id)
    rng = np.random.RandomState(SPLIT_SEED)
    assigned_families: dict[str, str] = {}
    sparse = []
    for stratum in sorted(strata):
        families = sorted(strata[stratum])
        if len(families) < 2:
            sparse.extend(families)
            continue
        order = rng.permutation(len(families))
        n_cal = min(max(int(round(len(families) * CALIBRATION_FRACTION)), 1), len(families) - 1)
        for idx in order[:n_cal]:
            assigned_families[families[int(idx)]] = "calibration"
        for idx in order[n_cal:]:
            assigned_families[families[int(idx)]] = "evaluation"
    if sparse:
        if len(sparse) < 2:
            # A singleton sparse family is placed by a deterministic global
            # balancing step; it is never split across cohorts.
            current = list(assigned_families.values())
            target = "calibration" if current.count("calibration") <= current.count("evaluation") else "evaluation"
            assigned_families[sparse[0]] = target
        else:
            order = rng.permutation(len(sparse))
            n_cal = min(max(int(round(len(sparse) * CALIBRATION_FRACTION)), 1), len(sparse) - 1)
            for idx in order[:n_cal]:
                assigned_families[sparse[int(idx)]] = "calibration"
            for idx in order[n_cal:]:
                assigned_families[sparse[int(idx)]] = "evaluation"
    if set(assigned_families.values()) != {"calibration", "evaluation"}:
        raise RuntimeError("Family split failed to produce both cohorts")
    return {
        case["name"]: assigned_families[family_entries[case["name"]]["family_id"]]
        for case in cases
    }


def _assert_family_cohort_integrity(records: list[dict]) -> None:
    """Reject artifacts that split an adjudicated family across cohorts."""
    family_cohorts: dict[str, set[str]] = {}
    for record in records:
        family_id = record.get("family_id")
        cohort = record.get("cohort")
        if not isinstance(family_id, str) or not family_id.strip():
            raise RuntimeError(f"Missing family_id for {record.get('equation_id')!r}")
        if cohort not in {"calibration", "evaluation"}:
            raise RuntimeError(f"Invalid cohort for {record.get('equation_id')!r}")
        family_cohorts.setdefault(family_id, set()).add(cohort)
    split_families = sorted(family for family, cohorts in family_cohorts.items()
                            if len(cohorts) != 1)
    if split_families:
        raise RuntimeError(f"Equation families cross calibration/evaluation cohorts: {split_families}")


def _match_protocol_case(name: str, matches: list[tuple]):
    """Prefer exact descriptions; substring fallback is only for legacy aliases."""
    exact = next((item for item in matches if name.lower() == item[0].lower()), None)
    if exact is not None:
        return exact
    return next((item for item in matches if name.lower() in item[0].lower()), None)


def _array_hash(*arrays: np.ndarray) -> str:
    digest = hashlib.sha256()
    for array in arrays:
        values = np.ascontiguousarray(np.asarray(array, dtype="<f8"))
        digest.update(str(values.shape).encode("ascii"))
        digest.update(values.tobytes())
    return digest.hexdigest()


def _json_rows(X: np.ndarray, y: np.ndarray, names: list[str]) -> str:
    rows = []
    for x, target in zip(X, y):
        row = {name: float(format(float(value), ".10g"))
               for name, value in zip(names, x)}
        row["target"] = float(format(float(target), ".10g"))
        rows.append(row)
    return json.dumps(rows, separators=(",", ":"), allow_nan=False)


def _generate_from_core(description: str, domain: str, var_names: list[str],
                        metadata: dict, X_core: np.ndarray, y_core: np.ndarray) -> dict:
    """Exactly one live request; the prompt contains no edge rows or labels."""
    timeout_s = float(os.environ.get("LLM_METHOD_TIMEOUT", "120"))
    if not np.isfinite(timeout_s) or timeout_s <= 0:
        raise ValueError("LLM_METHOD_TIMEOUT must be finite and positive")
    from anthropic import Anthropic
    from hypatiax.core.llm_call import create_message, last_call_info

    client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"],
                       timeout=timeout_s, max_retries=0)
    variables = ", ".join(var_names)
    constants = metadata.get("constants") or {}
    constants_text = "\n".join(f"{k} = {v}" for k, v in constants.items())
    examples = _json_rows(X_core, y_core, var_names)
    prompt = f"""You are deriving a general mathematical formula from examples.

Quantity: {description}
Domain: {domain}
Variables in positional order: {variables}
Known constants (if any):
{constants_text or "(none)"}

CENTRAL TRAINING EXAMPLES (the complete information available to you):
{examples}

Infer a general mathematical relationship that explains these examples.
Do not memorize or interpolate individual rows. Do not assume access to any
other observations. Return ONLY a Python function named formula accepting
the listed variables as positional numpy-array arguments and returning a
numpy array. Use numpy as np. No imports, markdown, or explanation.

Required signature:
def formula({variables}):
    return <expression>
"""
    start = time.monotonic()
    attempted = False
    info = {}
    try:
        attempted = True
        response = create_message(
            client, model=MODEL, max_tokens=1000,
            messages=[{"role": "user", "content": prompt}],
        )
        info = last_call_info()
        code = response.content[0].text.strip()
        fence = chr(96) * 3
        if fence in code:
            code = "\n".join(line for line in code.splitlines()
                              if not line.strip().startswith(fence)).strip()
        return {
            "formula": code if "def formula" in code else None,
            "llm_called": True,
            "llm_source": "live_anthropic",
            "model": MODEL,
            "temperature_requested": info.get("temperature_requested"),
            "temperature_sent": info.get("temperature_sent", False),
            "generation_time_s": round(time.monotonic() - start, 3),
            "error": None if "def formula" in code else "response_missing_formula_function",
        }
    except Exception as exc:
        try:
            info = last_call_info()
        except Exception:
            pass
        return {
            "formula": None,
            "llm_called": attempted,
            "llm_source": "live_anthropic_failed" if attempted else "not_started",
            "model": MODEL,
            "temperature_requested": info.get("temperature_requested"),
            "temperature_sent": info.get("temperature_sent", False),
            "generation_time_s": round(time.monotonic() - start, 3),
            "error": f"{type(exc).__name__}: {exc}",
        }


def _atomic_save(path: Path, records: list[dict], family_manifest_sha256: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump({
                "protocol_version": PROTOCOL_VERSION,
                "model": MODEL,
                "split_seed": SPLIT_SEED,
                "edge_fraction": EDGE_FRACTION,
                "calibration_fraction": CALIBRATION_FRACTION,
                "family_manifest_sha256": family_manifest_sha256,
                "records": records,
            }, handle, indent=2, allow_nan=False)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _bootstrap_interval(values: np.ndarray, statistic: str, seed: int) -> list[float] | None:
    if values.size < 2:
        return None
    rng = np.random.RandomState(seed)
    samples = rng.choice(values, size=(2000, values.size), replace=True)
    if statistic == "median":
        estimates = np.median(samples, axis=1)
    elif statistic == "q90":
        estimates = np.quantile(samples, 0.90, axis=1)
    else:
        raise ValueError(f"unsupported bootstrap statistic: {statistic}")
    bounds = np.quantile(estimates, [0.025, 0.975])
    return [float(bounds[0]), float(bounds[1])]


def _score_predictions(y_true: np.ndarray, y_pred: np.ndarray,
                       reference_scale: float) -> dict:
    """Return transparent fit diagnostics; never clip or discard poor finite fits."""
    y_true = np.asarray(y_true, dtype=float).reshape(-1)
    y_pred = np.asarray(y_pred, dtype=float).reshape(-1)
    if y_true.shape != y_pred.shape:
        return {"ok": False, "failure_reason": "prediction_target_shape_mismatch"}
    if y_true.size < 2:
        return {"ok": False, "failure_reason": "fewer_than_two_targets"}
    if not np.isfinite(y_true).all():
        return {"ok": False, "failure_reason": "nonfinite_targets"}
    if not np.isfinite(y_pred).all():
        return {"ok": False, "failure_reason": "nonfinite_predictions"}
    metrics = benchmark._compute_metrics(y_true, y_pred)
    if not np.isfinite(metrics["r2"]):
        return {"ok": False, "failure_reason": "undefined_r2"}
    scale = float(reference_scale)
    nrmse = float(metrics["rmse"] / scale) if np.isfinite(scale) and scale > 1e-12 else None
    return {
        "ok": True,
        "r2": float(metrics["r2"]),
        "mae": float(metrics["mae"]),
        "rmse": float(metrics["rmse"]),
        "nrmse_core_scale": nrmse,
        "target_min": float(np.min(y_true)),
        "target_max": float(np.max(y_true)),
        "target_std": float(np.std(y_true)),
        "prediction_min": float(np.min(y_pred)),
        "prediction_max": float(np.max(y_pred)),
        "prediction_std": float(np.std(y_pred)),
    }


def _evaluate_formula_pair(formula: str, X_core: np.ndarray, y_core: np.ndarray,
                           X_edge: np.ndarray, y_edge: np.ndarray,
                           constants: dict | None = None) -> dict:
    """Score both disjoint partitions and normalize both errors by core target scale."""
    core_scale = float(np.std(np.asarray(y_core, dtype=float)))
    diagnostics = {}
    for label, X, y in (("core", X_core, y_core), ("edge", X_edge, y_edge)):
        execution = benchmark._execute_formula_diagnostic(
            formula, X, constants=constants
        )
        if not execution.get("ok"):
            diagnostics[label] = {
                "ok": False,
                "failure_reason": execution.get("failure_reason", "unknown_execution_failure"),
                "execution_diagnostics": {
                    key: value for key, value in execution.items()
                    if key not in {"predictions", "ok", "failure_reason"}
                },
                **({"detail": execution["detail"]} if execution.get("detail") else {}),
            }
            continue
        repaired_fraction = float(execution.get("nonfinite_fraction", 0.0) or 0.0)
        if repaired_fraction > 0.0:
            diagnostics[label] = {
                "ok": False,
                "failure_reason": "nonfinite_predictions_repaired",
                "nonfinite_fraction_repaired": repaired_fraction,
                "execution_mode": execution.get("execution_mode"),
            }
            continue
        scored = _score_predictions(y, execution["predictions"], core_scale)
        scored["execution_mode"] = execution.get("execution_mode")
        scored["nonfinite_fraction_repaired"] = repaired_fraction
        diagnostics[label] = scored

    core, edge = diagnostics["core"], diagnostics["edge"]
    if core.get("ok") and edge.get("ok"):
        delta_r2 = float(core["r2"] - edge["r2"])
        core_nrmse, edge_nrmse = (
            core.get("nrmse_core_scale"), edge.get("nrmse_core_scale")
        )
        delta_nrmse = (
            float(edge_nrmse - core_nrmse)
            if core_nrmse is not None and edge_nrmse is not None else None
        )
        return {
            "ok": True, "core": core, "edge": edge,
            "delta_llm": delta_r2, "delta_nrmse_core_scale": delta_nrmse,
        }
    return {
        "ok": False, "core": core, "edge": edge,
        "failure_reason": ";".join(
            f"{part}:{data.get('failure_reason', 'unknown')}"
            for part, data in diagnostics.items() if not data.get("ok")
        ),
    }



def _finite_number(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if np.isfinite(number) else None


def _case_nn_seed(equation_id: str) -> int:
    digest = hashlib.sha256(equation_id.encode("utf-8")).hexdigest()
    return int((SPLIT_SEED + int(digest[:8], 16)) % (2**32 - 1))


def _run_matched_nn_edge_probe(
    X_core: np.ndarray, y_core: np.ndarray,
    X_edge: np.ndarray, y_edge: np.ndarray,
    equation_id: str,
) -> dict:
    """Fit the NN-side comparator without perturbing protocol-generation RNG state."""
    numpy_state = np.random.get_state()
    torch_state = benchmark.torch.random.get_rng_state()
    seed = _case_nn_seed(equation_id)
    try:
        probe = benchmark._train_and_eval_nn(
            X_core, y_core, X_edge, y_edge, seed=seed
        )
        return {
            "status": (
                "scored" if _finite_number(probe.get("train_r2")) is not None
                and _finite_number(probe.get("test_r2")) is not None
                else "score_undefined"
            ),
            "seed": int(seed),
            "selected_model": probe.get("selected_model"),
            "abstained": bool(probe.get("abstained", False)),
            "r2_core": _finite_number(probe.get("train_r2")),
            "r2_edge": _finite_number(probe.get("test_r2")),
            "failure_reason": probe.get("failure_reason"),
        }
    finally:
        np.random.set_state(numpy_state)
        benchmark.torch.random.set_rng_state(torch_state)


def _compare_llm_to_nn_edge(
    llm_core_r2, llm_edge_r2, nn_core_r2, nn_edge_r2,
    minimum_llm_core_r2: float = 0.95,
) -> dict:
    """Training-only paired comparison; no outer test values enter this gate."""
    llm_core = _finite_number(llm_core_r2)
    llm_edge = _finite_number(llm_edge_r2)
    nn_core = _finite_number(nn_core_r2)
    nn_edge = _finite_number(nn_edge_r2)
    if None in (llm_core, llm_edge, nn_core, nn_edge):
        return {
            "r2_nn_core": nn_core, "r2_nn_edge": nn_edge,
            "delta_nn": None, "delta_llm_minus_nn": None,
            "edge_r2_llm_minus_nn": None,
            "relative_noninferiority_pass": None,
            "relative_comparison_status": "nn_or_llm_edge_metric_undefined",
        }
    delta_llm = llm_core - llm_edge
    delta_nn = nn_core - nn_edge
    edge_difference = llm_edge - nn_edge
    core_pass = llm_core >= float(minimum_llm_core_r2)
    noninferior = edge_difference >= 0.0
    return {
        "r2_nn_core": nn_core, "r2_nn_edge": nn_edge,
        "delta_nn": float(delta_nn),
        "delta_llm_minus_nn": float(delta_llm - delta_nn),
        "edge_r2_llm_minus_nn": float(edge_difference),
        "relative_noninferiority_pass": bool(core_pass and noninferior),
        "relative_comparison_status": "scored",
        "minimum_llm_core_r2": float(minimum_llm_core_r2),
    }


def _summarize(records: list[dict]) -> dict:
    summary = {}
    for cohort in ("calibration", "evaluation"):
        cohort_records = [r for r in records if r["cohort"] == cohort]
        valid = [r for r in cohort_records if r.get("status") == "scored"
                 and r.get("delta_llm") is not None]
        deltas = np.asarray([r["delta_llm"] for r in valid], dtype=float)
        nrmse_deltas = np.asarray([
            r["delta_nrmse_core_scale"] for r in valid
            if r.get("delta_nrmse_core_scale") is not None
        ], dtype=float)
        nn_comparable = [
            r for r in valid
            if r.get("delta_llm_minus_nn") is not None
            and r.get("edge_r2_llm_minus_nn") is not None
        ]
        relative_deltas = np.asarray(
            [r["delta_llm_minus_nn"] for r in nn_comparable], dtype=float
        )
        edge_differences = np.asarray(
            [r["edge_r2_llm_minus_nn"] for r in nn_comparable], dtype=float
        )
        summary[cohort] = {
            "n_equations": len(cohort_records),
            "n_scored": int(deltas.size),
            "n_nn_comparable": int(relative_deltas.size),
            "n_llm_edge_noninferior_to_nn": sum(
                r.get("relative_noninferiority_pass") is True for r in nn_comparable
            ),
            "relative_degradation_delta_mean": (
                float(np.mean(relative_deltas)) if relative_deltas.size else None
            ),
            "relative_degradation_delta_median": (
                float(np.median(relative_deltas)) if relative_deltas.size else None
            ),
            "edge_r2_llm_minus_nn_mean": (
                float(np.mean(edge_differences)) if edge_differences.size else None
            ),
            "edge_r2_llm_minus_nn_median": (
                float(np.median(edge_differences)) if edge_differences.size else None
            ),
            "n_failed_or_undefined": sum(r.get("status") != "scored" for r in cohort_records),
            "n_finite_r2_below_minus_one_core": sum(
                (r.get("core_diagnostics") or {}).get("r2", 0) < -1 for r in valid
            ),
            "n_finite_r2_below_minus_one_edge": sum(
                (r.get("edge_diagnostics") or {}).get("r2", 0) < -1 for r in valid
            ),
            "delta_mean": float(np.mean(deltas)) if deltas.size else None,
            "delta_median": float(np.median(deltas)) if deltas.size else None,
            "delta_q10": float(np.quantile(deltas, 0.10)) if deltas.size else None,
            "delta_q90": float(np.quantile(deltas, 0.90)) if deltas.size else None,
            "delta_nrmse_core_scale_median": (
                float(np.median(nrmse_deltas)) if nrmse_deltas.size else None
            ),
            "delta_median_bootstrap_95ci": _bootstrap_interval(
                deltas, "median", SPLIT_SEED + (0 if cohort == "calibration" else 1)
            ),
            "delta_q90_bootstrap_95ci": _bootstrap_interval(
                deltas, "q90", SPLIT_SEED + (10 if cohort == "calibration" else 11)
            ),
            "tau_eligible": False,
            "tau_ineligibility_reason": (
                "Paired NN edge comparison is diagnostic only; no production false-acceptance/risk objective has been approved or validated on the independent outer test cohort"
            ),
        }
    return summary


def run(output: Path, max_calls: int, resume: bool = True,
        family_manifest_path: Path = FAMILY_MANIFEST) -> dict:
    cases = benchmark._get_test_cases()
    if len(cases) != 74:
        raise RuntimeError(f"Expected canonical 74-case catalogue, found {len(cases)}")
    manifest = json.loads(Path(family_manifest_path).read_text(encoding="utf-8"))
    family_entries = _validate_family_manifest(cases, manifest)
    manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
    family_manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()
    assignment = _cohort_assignment(cases, family_entries)
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("ANTHROPIC_API_KEY is required; no calls were made")

    records_by_name: dict[str, dict] = {}
    if resume and output.exists():
        saved = json.loads(output.read_text(encoding="utf-8"))
        if (saved.get("protocol_version") != PROTOCOL_VERSION
                or saved.get("family_manifest_sha256") != family_manifest_sha256):
            raise RuntimeError("Existing output uses a different protocol or family manifest; start a fresh artifact")
        records_by_name = {r["equation_id"]: r for r in saved.get("records", [])}

    protocol = DeFiExperimentProtocol()
    calls_made = 0
    for case in cases:
        name = case["name"]
        if name in records_by_name and records_by_name[name].get("status") == "scored":
            continue
        if calls_made >= max_calls:
            break

        cohort = assignment[name]
        result = {
            "equation_id": name,
            "domain": case["domain"],
            "difficulty": case["difficulty"],
            "family_id": family_entries[name]["family_id"],
            "cohort": cohort,
            "status": "failed",
            "llm_called": False,
            "formula": None,
            "r2_core": None,
            "r2_edge": None,
            "delta_llm": None,
            "nn_edge_probe": None,
            "r2_nn_core": None,
            "r2_nn_edge": None,
            "delta_nn": None,
            "delta_llm_minus_nn": None,
            "edge_r2_llm_minus_nn": None,
            "relative_noninferiority_pass": None,
            "relative_comparison_status": "not_run",
        }
        try:
            matches = protocol.load_test_data(case["domain"], num_samples=case["num_samples"])
            match = _match_protocol_case(name, matches)
            if match is None:
                raise ValueError("protocol_case_not_found")
            description, X_full, y_full, var_names, metadata = match
            metadata = dict(metadata or {})
            X_train, y_train, _, _, outer_split = benchmark._random_split_80_20(
                X_full, y_full, return_metadata=True
            )
            core_idx, edge_idx = training_edge_split_indices(
                X_train, EDGE_FRACTION
            )
            X_core, y_core = X_train[core_idx], y_train[core_idx]
            X_edge, y_edge = X_train[edge_idx], y_train[edge_idx]
            if len(X_core) < 10 or len(X_edge) < 5:
                raise ValueError("insufficient_core_or_edge_rows")

            # Matched NN comparator: fit/model-select on the same core rows,
            # score on the same withheld edge rows. These are outer-training
            # rows only; no outer test covariates or labels enter this probe.
            nn_seed = _case_nn_seed(name)
            try:
                result["nn_edge_probe"] = _run_matched_nn_edge_probe(
                    X_core, y_core, X_edge, y_edge, name
                )
                nn_core_r2 = result["nn_edge_probe"].get("r2_core")
                nn_edge_r2 = result["nn_edge_probe"].get("r2_edge")
            except Exception as nn_exc:
                nn_core_r2 = nn_edge_r2 = None
                result["nn_edge_probe"] = {
                    "status": "error", "seed": int(nn_seed),
                    "error": f"{type(nn_exc).__name__}: {nn_exc}",
                }

            # Only core rows are passed to the generation function. Edge labels
            # remain in this process solely for post-generation scoring.
            calls_made += 1  # conservative cap: count each generation attempt, including provider failures
            generated = _generate_from_core(
                description, case["domain"], var_names, metadata, X_core, y_core
            )
            result.update(generated)
            result.update({
                "n_core": int(len(X_core)),
                "n_edge": int(len(X_edge)),
                "core_indices_in_outer_train": core_idx.astype(int).tolist(),
                "edge_indices_in_outer_train": edge_idx.astype(int).tolist(),
                "core_examples_sha256": _array_hash(X_core, y_core),
                "edge_data_sha256": _array_hash(X_edge, y_edge),
                "outer_split": outer_split,
                "edge_split": {
                    "method": "two_tails_training_pca",
                    "fraction": EDGE_FRACTION,
                    "edge_sides": 2,
                },
            })
            formula = result.get("formula")
            if not formula:
                result["status"] = "generation_failed"
            else:
                constants = metadata.get("constants") or {}
                scored = _evaluate_formula_pair(
                    formula, X_core, y_core, X_edge, y_edge, constants=constants
                )
                result["core_diagnostics"] = scored.get("core")
                result["edge_diagnostics"] = scored.get("edge")
                if scored["ok"]:
                    result.update({
                        "status": "scored",
                        "r2_core": scored["core"]["r2"],
                        "r2_edge": scored["edge"]["r2"],
                        "delta_llm": scored["delta_llm"],
                        "delta_nrmse_core_scale": scored["delta_nrmse_core_scale"],
                    })
                    result.update(_compare_llm_to_nn_edge(
                        scored["core"]["r2"], scored["edge"]["r2"],
                        nn_core_r2, nn_edge_r2,
                    ))
                else:
                    result["status"] = "score_undefined"
                    result["score_failure_reason"] = scored.get("failure_reason")
                    result["r2_core"] = (
                        scored["core"].get("r2") if scored.get("core", {}).get("ok") else None
                    )
                    result["r2_edge"] = (
                        scored["edge"].get("r2") if scored.get("edge", {}).get("ok") else None
                    )
        except Exception as exc:
            result["status"] = "error"
            result["error"] = f"{type(exc).__name__}: {exc}"
            result["llm_called"] = bool(result.get("llm_called", False))

        records_by_name[name] = result
        records = [records_by_name[k] for k in sorted(records_by_name)]
        _atomic_save(output, records, family_manifest_sha256)
        print(f"{name}: {result['status']} ({calls_made}/{max_calls} new API calls)",
              flush=True)

    final_records = [records_by_name[k] for k in sorted(records_by_name)]
    _assert_family_cohort_integrity(final_records)
    summary = _summarize(final_records)
    print(json.dumps(summary, indent=2))
    return {"records": final_records, "summary": summary}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
                        default=Path("hypatiax/data/results/routing_tau_calibration.json"))
    parser.add_argument("--max-calls", type=int, default=74,
                        help="Hard cap on new live LLM requests (default: 74)")
    parser.add_argument("--no-resume", action="store_true",
                        help="Do not reuse prior scored records")
    args = parser.parse_args()
    if not 1 <= args.max_calls <= 74:
        parser.error("--max-calls must be between 1 and 74")
    run(args.output, args.max_calls, resume=not args.no_resume)


if __name__ == "__main__":
    main()