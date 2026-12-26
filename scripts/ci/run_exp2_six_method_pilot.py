#!/usr/bin/env python3
"""Bounded six-method Exp2 pilot on one pre-registered Feynman equation.

This is a diagnostic pilot, not the official 98-equation benchmark. It runs
methods 1-6 once on Photon energy (I.34.27), seed 42, with a fresh output root.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from hypatiax.protocols.experiment_protocol_benchmark_v2 import FEYNMAN_BY_ID

EQUATION_ID = "I.34.27"
DOMAIN = "feynman_quantum"
METHOD_NAME = "HybridDiscoverySystem v50_2 (tools)"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-root", required=True, type=Path)
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--pysr-timeout", type=int, default=180)
    parser.add_argument("--method-timeout", type=int, default=180)
    parser.add_argument("--populations", type=int, default=5)
    args = parser.parse_args()
    if args.seed != 42 or args.samples < 4 or args.samples > 80:
        raise SystemExit("pilot requires seed 42 and 4 <= samples <= 80")
    if min(args.pysr_timeout, args.method_timeout, args.populations) <= 0:
        raise SystemExit("timeouts and populations must be positive")
    equation = FEYNMAN_BY_ID.get(EQUATION_ID)
    if equation is None or equation.domain != DOMAIN.removeprefix("feynman_"):
        raise SystemExit("pre-registered pilot equation is absent or has changed domain")
    root = args.output_root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise SystemExit(f"refusing to reuse non-empty pilot output root: {root}")
    flat = root / "flat"
    flat.mkdir()
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(REPO_ROOT), env.get("PYTHONPATH", "")) if part
    )
    env["HYPATIAX_FLAT_OUTPUT_DIR"] = str(flat)
    env["HYPATIAX_INCLUDE_METRIC_AUDIT_VECTORS"] = "1"
    env["PYSR_SEED"] = env["EXPERIMENT_SEED"] = env["NN_SEED"] = str(args.seed)
    env["FEYNMAN_SAMPLES"] = str(args.samples)
    env["FEYNMAN_TIMEOUT"] = str(args.pysr_timeout)
    env["METHOD_TIMEOUT"] = str(args.method_timeout)
    env["PYSR_POPULATIONS"] = str(args.populations)
    env["HYPATIAX_DISABLE_HARDCODED"] = "1"
    env["HYPATIAX_DISABLE_PROMPT_HINTS"] = "1"
    cmd = [
        sys.executable, "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py",
        "--benchmark", "feynman", "--domain", DOMAIN, "--test", EQUATION_ID,
        "--samples", str(args.samples), "--methods", "1", "2", "3", "4", "5", "6",
        "--pysr-timeout", str(args.pysr_timeout), "--method-timeout", str(args.method_timeout),
        "--populations", str(args.populations), "--noiseless", "--no-llm-cache",
        "--no-checkpoint", "--output-dir", str(root),
    ]
    subprocess.run(cmd, cwd=REPO_ROOT, env=env, check=True)
    protocol_files = sorted(root.glob("protocol_core_*.json"))
    if len(protocol_files) != 1:
        raise RuntimeError(f"expected exactly one protocol JSON, found {len(protocol_files)}")
    payload = json.loads(protocol_files[0].read_text(encoding="utf-8"))
    tests = payload.get("tests")
    if not isinstance(tests, list) or len(tests) != 1:
        raise RuntimeError("pilot protocol must contain exactly one equation record")
    results = tests[0].get("results")
    if not isinstance(results, dict):
        raise RuntimeError("pilot protocol has no method results mapping")
    expected_methods = {
        "1": "PureLLM Baseline (core)",
        "2": "ImprovedNN (core)",
        "3": "EnhancedHybridSystemDeFi (core)",
        "4": "HybridSystemLLMNN all-domains (core)",
        "5": "SymbolicEngineWithLLM (tools)",
        "6": "HybridDiscoverySystem v50_2 (tools)",
    }
    summary = {
        "schema_version": "exp2_six_method_pilot_v1",
        "diagnostic_only": True,
        "official_benchmark": False,
        "equation_id": EQUATION_ID,
        "domain": DOMAIN,
        "seed": args.seed,
        "samples": args.samples,
        "git_sha": os.environ.get("GITHUB_SHA"),
        "method_records": {
            index: {
                "present": name in results,
                "success": results[name].get("success") if isinstance(results.get(name), dict) else None,
                "error": (
                    results[name].get("error") or results[name].get("failure_reason")
                    if isinstance(results.get(name), dict) else None
                ),
            }
            for index, name in expected_methods.items()
        },
        "protocol_file": protocol_files[0].name,
    }
    summary["all_six_methods_present"] = all(x["present"] for x in summary["method_records"].values())
    (root / "six_method_pilot_summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, allow_nan=False))
    if not summary["all_six_methods_present"]:
        return 1
    audit_path = root / "exp2_protocol_metric_audit.json"
    subprocess.run(
        [
            sys.executable,
            "scripts/ci/audit_exp2_protocol_metrics.py",
            str(protocol_files[0]),
            "--output",
            str(audit_path),
        ],
        cwd=REPO_ROOT,
        env=env,
        check=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
