#!/usr/bin/env python3
"""Run one six-method, seed-42 Photon-energy far-target holdout experiment.

The benchmark generates 80 noiseless samples, fits on the first 64 rows in
feature-0 order, and evaluates on the 16 rows strictly beyond the training
feature range. The output directory must be fresh. This is a one-equation
diagnostic, not the 98-equation benchmark.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hypatiax.protocols.experiment_protocol_benchmark_v2 import FEYNMAN_BY_ID
from scripts.ci.validate_exp2_extrap_smoke import validate_smoke_outputs

EQUATION_ID = "I.34.27"
DOMAIN = "feynman_quantum"
EXPECTED_METHODS = (
    "PureLLM Baseline (core)",
    "ImprovedNN (core)",
    "EnhancedHybridSystemDeFi (core)",
    "HybridSystemLLMNN all-domains (core)",
    "SymbolicEngineWithLLM (tools)",
    "HybridDiscoverySystem v50_2 (tools)",
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--samples", type=int, default=80)
    parser.add_argument("--pysr-timeout", type=int, default=180)
    parser.add_argument("--method-timeout", type=int, default=1020)
    parser.add_argument("--populations", type=int, default=5)
    args = parser.parse_args()

    if args.seed != 42 or args.samples != 80:
        raise SystemExit("registered far-holdout contract requires seed=42 and samples=80")
    if min(args.pysr_timeout, args.method_timeout, args.populations) <= 0:
        raise SystemExit("timeouts and populations must be positive")

    equation = FEYNMAN_BY_ID.get(EQUATION_ID)
    if equation is None or equation.domain != DOMAIN.removeprefix("feynman_"):
        raise SystemExit("pre-registered Photon energy equation/domain is absent or changed")

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise SystemExit(f"refusing to reuse non-empty output directory: {output_dir}")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(REPO_ROOT), env.get("PYTHONPATH", "")) if part
    )
    env["HYPATIAX_INCLUDE_METRIC_AUDIT_VECTORS"] = "1"
    env["HYPATIAX_FLAT_OUTPUT_DIR"] = str(output_dir / "flat")
    env["PYSR_SEED"] = env["EXPERIMENT_SEED"] = env["NN_SEED"] = str(args.seed)
    env["FEYNMAN_SAMPLES"] = str(args.samples)
    env["FEYNMAN_TIMEOUT"] = str(args.pysr_timeout)
    env["METHOD_TIMEOUT"] = str(args.method_timeout)
    env["PYSR_POPULATIONS"] = str(args.populations)
    env["HYPATIAX_DISABLE_HARDCODED"] = "1"
    env["HYPATIAX_DISABLE_PROMPT_HINTS"] = "1"
    env["HYPATIAX_R2_SIGN_FLIP"] = "0"
    env["HYPATIAX_STRICT"] = "1"

    cmd = [
        sys.executable,
        "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py",
        "--benchmark", "feynman",
        "--domain", DOMAIN,
        "--test", EQUATION_ID,
        "--samples", str(args.samples),
        "--methods", "1", "2", "3", "4", "5", "6",
        "--noiseless",
        "--extrap",
        "--extrap-feature-index", "0",
        "--extrap-train-frac", "0.8",
        "--extrap-multiplier", "2.0",
        "--pysr-timeout", str(args.pysr_timeout),
        "--method-timeout", str(args.method_timeout),
        "--populations", str(args.populations),
        "--no-llm-cache",
        "--no-checkpoint",
        "--output-dir", str(output_dir),
    ]
    subprocess.run(cmd, cwd=REPO_ROOT, env=env, check=True)

    protocol_files = sorted(output_dir.glob("protocol_core_extrap_*.json"))
    if len(protocol_files) != 1:
        raise RuntimeError(f"expected one extrapolation protocol artifact, found {len(protocol_files)}")
    protocol_path = protocol_files[0]
    protocol = json.loads(protocol_path.read_text(encoding="utf-8"))
    tests = protocol.get("tests")
    if not isinstance(tests, list) or len(tests) != 1:
        raise RuntimeError("far-holdout protocol must contain exactly one equation/direction record")
    case = tests[0]
    if case.get("domain") != DOMAIN:
        raise RuntimeError(f"unexpected domain: {case.get('domain')!r}")
    if case.get("extrap_train_frac") != 0.8 or case.get("extrap_multiplier") != 2.0:
        raise RuntimeError("far-holdout split parameters differ from the registered protocol")
    if case.get("extrap_n_train") != 64 or case.get("extrap_n_test") != 16:
        raise RuntimeError(
            "far-holdout split must contain exactly 64 training and 16 far-target rows; "
            f"got train={case.get('extrap_n_train')}, far={case.get('extrap_n_test')}"
        )
    if not str(case.get("description", "")).endswith("[extrap:f]"):
        raise RuntimeError("expected the single photon-frequency extrapolation direction [extrap:f]")
    results = case.get("results")
    if not isinstance(results, dict) or set(results) != set(EXPECTED_METHODS):
        raise RuntimeError("protocol does not contain exactly the six registered methods")

    # Independently recompute training-set metrics from persisted aligned vectors.
    train_audit = output_dir / "exp2_training_metric_audit.json"
    subprocess.run(
        [
            sys.executable,
            "scripts/ci/audit_exp2_protocol_metrics.py",
            str(protocol_path),
            "--output",
            str(train_audit),
        ],
        cwd=REPO_ROOT,
        env=env,
        check=True,
    )

    # Recompute far-region metrics from aligned far target/prediction vectors,
    # validate method-6 provenance, and preserve unavailable predictions as
    # explicit outcomes rather than inventing scores.
    far_summary = validate_smoke_outputs(
        output_dir,
        expected_equations=1,
        expected_methods=6,
        hybrid_implementation="v50_2",
    )
    method_status = {
        name: {
            "fit_success": results[name].get("success") is True,
            "far_prediction_status": (
                (case.get("extrap_prediction_audit") or {}).get(name, {}).get("verification_status")
            ),
            "far_r2": (case.get("extrap_r2_far") or {}).get(name),
            "far_rmse": (case.get("extrap_rmse_far") or {}).get(name),
        }
        for name in EXPECTED_METHODS
    }
    summary = {
        "schema_version": "exp2_photon_far_holdout_v1",
        "diagnostic_only": True,
        "official_benchmark": False,
        "equation_id": EQUATION_ID,
        "domain": DOMAIN,
        "seed": args.seed,
        "samples": args.samples,
        "train_rows": 64,
        "far_target_rows": 16,
        "train_fraction": 0.8,
        "extrapolation_multiplier": 2.0,
        "direction": "feature_0",
        "git_sha": os.environ.get("GITHUB_SHA"),
        "protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
        "training_metric_audit": train_audit.name,
        "far_region_validation": far_summary,
        "method_outcomes": method_status,
        "all_six_fits_successful": all(item["fit_success"] for item in method_status.values()),
        "far_predictions_verified": far_summary["prediction_audit_verified_count"],
        "far_predictions_unavailable": far_summary["prediction_audit_unavailable_count"],
        "context_disclosure": (
            "The canonical equation name/description is supplied to methods; this is "
            "conditional far-range prediction, not blind equation identification."
        ),
        "interpretation": (
            "Far-target R2/RMSE are the generalization outcomes. Null far scores or "
            "unavailable prediction audits remain explicit method outcomes; they are not passes."
        ),
    }
    summary_path = output_dir / "exp2_photon_far_holdout_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, allow_nan=False))
    if not summary["all_six_fits_successful"]:
        raise SystemExit("far-holdout run incomplete: at least one registered method failed to fit")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
