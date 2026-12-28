#!/usr/bin/env python3
"""Replay archived formulas on regenerated Core-15 random-80/20 arrays only.
No imports of model/search code; extract pure functions from hash-pinned sources.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import sympy as sp
from sklearn.model_selection import train_test_split
import importlib.metadata as metadata

import paper1_prepare_core15_archive as adapter

SOURCE_HASHES = {
    "exp1_ablation.py": "bd8a3136648a05c7f85cd7c8464b05fac88b6df48d35dd0157701f4306e2f8f3",
    "hybrid_system_v50_2.py": "a92af6d61869e17f4984d36048307865e11f431729191ee2f265a426526e8ba4",
    "constants.py": "43b734a173e284b91a50a7826b7c1631a3b31e8bc020507bc827f61d9bbe488d",
    "extreme_scale_preprocessing.py": "984550eb56d3c56797a27c0db2d92ddb8b8fab92a3f805272f913188be6cd304",
    "r2_canonical.py": "994ed7a4a08b1ad73dd6121a946c2c0e1cf3548fadd22455dc25ac549f8e2a01",
}
COMMIT = "3f94940af77c7040b73208a65a711f02a92a863e"
FUNCTIONS = {"log", "sqrt", "sign", "Abs", "exp"}


def extract(tree, names, namespace, filename):
    nodes = []
    for node in tree.body:
        assigned = (
            isinstance(node, ast.Assign) and
            any(isinstance(t, ast.Name) and t.id in names for t in node.targets)
        )
        if assigned or (isinstance(node, ast.FunctionDef) and node.name in names):
            nodes.append(node)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, "exec"), namespace)
    if not names.issubset(namespace):
        raise ValueError(f"missing expected definitions: {names - namespace.keys()}")


def parse_formula(expression, names):
    # Archive formulas are data, not arbitrary Python. Only arithmetic,
    # whitelisted elementary functions and input/engineered-feature names.
    tree = ast.parse(expression, mode="eval")
    allowed = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name,
               ast.Load, ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div,
               ast.Pow, ast.UAdd, ast.USub)
    for node in ast.walk(tree):
        if not isinstance(node, allowed):
            raise ValueError(f"unsupported expression syntax: {type(node).__name__}")
        if isinstance(node, ast.Constant) and type(node.value) not in (int, float):
            raise ValueError("non-numeric formula constant")
        if isinstance(node, ast.Call) and (not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS):
            raise ValueError("unsupported formula function")
        if isinstance(node, ast.Name) and node.id not in names and node.id not in FUNCTIONS and not node.id.startswith(("ratio_", "gm_", "inv_")):
            raise ValueError(f"unexpected formula symbol: {node.id}")
    return sp.sympify(expression, locals={n: sp.Symbol(n) for n in names})


def close(recorded, replayed):
    if recorded is None or replayed is None:
        return None
    return math.isfinite(recorded) and math.isfinite(replayed) and math.isclose(recorded, replayed, rel_tol=1e-8, abs_tol=1e-12)


def replay(archive, ledger, source):
    for name, sha in SOURCE_HASHES.items():
        if adapter.digest(source / name) != sha:
            raise ValueError(f"source hash mismatch: {name}")
    data, _, audit = adapter.prepare(archive, ledger)
    bench = {"np": np, "hashlib": hashlib, "train_test_split": train_test_split,
             "EXP1_SPLIT_METHOD": "random", "EXP1_TEST_SIZE": 0.2, "dbg": lambda *_: None}
    tree = ast.parse((source / "exp1_ablation.py").read_text())
    extract(tree, {"EXTRAP_REGIMES", "CORE_15", "EQ_ID", "generate_data",
                   "generate_extrap_data", "build_core15_dataset_override", "_safe_rmse", "_safe_mae"},
            bench, "exp1_ablation.py")
    engine = {"np": np, "Any": Any}
    et = ast.parse((source / "hybrid_system_v50_2.py").read_text())
    extract(et, {"_make_original_space_predictor", "ENGINE_VERSION"}, engine, "hybrid_system_v50_2.py")
    # The historical correction script uses the same pure predictor; no trig
    # overrides are needed for the checked, whitelisted Core-15 formulas.
    deps = {}
    for name in ("constants.py", "extreme_scale_preprocessing.py", "r2_canonical.py"):
        # These small, hash-pinned sources contain only constants and pure numerical utilities.
        exec(compile((source / name).read_text(), name, "exec"), deps)
    corrected = {(x["seed"], x["equation_id"], x["arm"]) for x in audit["corrections"]}
    comparisons = []
    datasets = 0
    for seed, equations in data.items():
        for key, eq in sorted(equations.items(), key=lambda p: int(p[0])):
            definition = bench["CORE_15"][int(key)]
            bundle, fp = bench["build_core15_dataset_override"](definition, seed)
            if fp != eq["dataset_fingerprint"]:
                raise ValueError(f"regenerated fingerprint mismatch: {seed}/{key}")
            datasets += 1
            xt, xv, yt, yv = bundle["train"][:4]
            for arm in ("hypatia_nollm", "hypatia"):
                row = eq[arm]
                expression = row.get("best_expression")
                if expression in (None, "", "N/A", "None"):
                    continue
                names = definition["vars"]
                x_flags, y_log = [False] * len(names), False
                if row.get("scale_log") and (seed, key, arm) not in corrected:
                    _, _, x_flags, y_log, _ = deps["apply_extreme_scale_preprocessing"](
                        xt, yt, preserve_original_variable_space=False, log_threshold=4, abs_mag_threshold=1e5)
                expr = parse_formula(expression, names)
                predict = engine["_make_original_space_predictor"](expr, names, names, x_flags, y_log,
                               ["numpy"], constants=deps["PHYSICAL_CONSTANTS"])
                if predict is None:
                    raise ValueError(f"predictor unavailable: {seed}/{key}/{arm}")
                with np.errstate(all="ignore"):
                    pt = np.asarray(predict(xt), dtype=float).reshape(-1)
                    pv = np.asarray(predict(xv), dtype=float).reshape(-1)
                test_r2 = deps["r2_scored"](yv, pv, sign_flip=False)[0]
                test_rmse = bench["_safe_rmse"](yv, pv)
                test_mae = bench["_safe_mae"](yv, pv)
                train_r2 = deps["r2_scored"](yt, pt, sign_flip=False)[0]
                train_rmse = bench["_safe_rmse"](yt, pt)
                rec = {"seed": seed, "equation_id": int(key), "equation": eq["name"], "arm": arm,
                       "success": row["success"], "corrected_transform": (seed, key, arm) in corrected}
                for k,v in (("test_r2", test_r2), ("test_rmse", test_rmse), ("test_mae", test_mae),
                            ("train_r2", train_r2), ("train_rmse", train_rmse)):
                    saved = row.get(k)
                    rec[k] = {"recorded": saved, "replayed": adapter.json_safe(v), "match": close(saved, v)}
                comparisons.append(rec)
    summary = {"source_commit": COMMIT, "source_hashes": SOURCE_HASHES,
               "source_engine_version": engine["ENGINE_VERSION"], "archive_sha256": adapter.SHA,
               "runtime": {n: metadata.version(n) for n in ("numpy", "scipy", "scikit-learn", "sympy")},
               "datasets_exact": datasets, "hybrid_formulas_replayed": len(comparisons),
               "metric_counts": {k: {str(v): sum(rec[k]["match"] is v for rec in comparisons)
                                      for v in (True, False, None)}
                                 for k in ("test_r2", "test_rmse", "test_mae", "train_r2", "train_rmse")},
               "comparison_tolerance": {"relative": 1e-8, "absolute": 1e-12},
               "method": "Pure source functions executed in isolation; corrected original-space predictions; train metrics diagnostic, not necessarily same internal fit objective.",
               "records": comparisons}
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--artifact-zip", type=Path, required=True)
    p.add_argument("--correction-ledger", type=Path, default=adapter.LEDGER)
    p.add_argument("--source-dir", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    result = replay(args.artifact_zip, args.correction_ledger, args.source_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k:v for k,v in result.items() if k != "records"}, indent=2))


if __name__ == "__main__":
    main()
