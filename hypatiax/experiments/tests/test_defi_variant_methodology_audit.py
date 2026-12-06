from __future__ import annotations

import ast
import re
from pathlib import Path

import numpy as np

from hypatiax.experiments.benchmarks.defi_benchmark_shared import (
    pca_outer_split,
    random_outer_split,
)


ROOT = Path(__file__).resolve().parents[3]
BENCHMARKS = ROOT / "hypatiax" / "experiments" / "benchmarks"

RUNNERS = {
    "random_8020": BENCHMARKS / "hypatiax_defi_benchmark_v3c.py",
    "random_4060": BENCHMARKS / "hypatiax_defi_benchmark_v3c_4060.py",
    "pca_4060": BENCHMARKS / "hypatiax_defi_benchmark_pca.py",
    "pca_8020": BENCHMARKS / "hypatiax_defi_benchmark_pca_8020.py",
}


def _source(key: str) -> str:
    return RUNNERS[key].read_text(encoding="utf-8")


def _function_source(source: str, name: str) -> str:
    tree = ast.parse(source)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(source, node) or ""
    raise AssertionError(f"missing function: {name}")


def _equation_candidate_branches(source: str, function_name: str) -> set[str]:
    body = _function_source(source, function_name)
    return set(re.findall(r'(?:if|elif)\s+"([^"]+)"\s+in equation', body))


def test_random_holdout_is_nested_for_same_rows_and_seed():
    X = np.arange(300, dtype=float).reshape(100, 3)
    y = np.arange(100, dtype=float)
    random_4060 = random_outer_split(
        X, y, test_fraction=0.6, random_state=123, return_metadata=True,
        include_indices=True,
    )
    random_8020 = random_outer_split(
        X, y, test_fraction=0.2, random_state=123, return_metadata=True,
        include_indices=True,
    )
    test_4060 = set(random_4060[-1]["test_indices"])
    test_8020 = set(random_8020[-1]["test_indices"])
    assert test_8020 < test_4060


def test_pca_holdout_is_nested_for_same_rows_and_seed():
    row = np.arange(100, dtype=float)
    X = np.column_stack((row, np.sin(row / 7.0), np.cos(row / 11.0)))
    y = 0.5 * row + 2.0
    pca_4060 = pca_outer_split(
        X, y, test_fraction=0.6, random_state=42,
        return_metadata=False, validation_split_realized_method="audit",
    )
    pca_8020 = pca_outer_split(
        X, y, test_fraction=0.2, random_state=42,
        return_metadata=False, validation_split_realized_method="audit",
    )
    test_4060 = set(pca_4060[2][:, 0].astype(int))
    test_8020 = set(pca_8020[2][:, 0].astype(int))
    assert test_8020 < test_4060


def test_protocol_wrappers_preserve_declared_split_parameters():
    expected = {
        "random_4060": ("_random_split_random_40_60", "test_fraction=0.6", "include_indices=True"),
        "random_8020": ("_random_split_80_20", "test_fraction=0.2", "include_indices=False"),
        "pca_4060": ("_pca_directed_split_40_60", "test_fraction=0.6", "include_validation_axis=True"),
        "pca_8020": ("_pca_directed_split_80_20", "test_fraction=0.2", "enforce_fraction=True"),
    }
    for key, (function_name, fraction, protocol_flag) in expected.items():
        body = _function_source(_source(key), function_name)
        assert "_shared_random_outer_split" in body or "_shared_pca_outer_split" in body
        assert fraction in body
        assert protocol_flag in body


def test_pca_equation_candidate_coverage_difference_is_explicitly_tracked():
    pca_4060 = _equation_candidate_branches(_source("pca_4060"), "_equation_specific_candidate")
    pca_8020 = _equation_candidate_branches(_source("pca_8020"), "_equation_specific_candidate")

    assert len(pca_4060) == 14  # 15 conditional branches; funding-rate label repeats
    assert len(pca_8020) == 6  # 7 conditional branches; funding-rate label repeats
    assert pca_8020 < pca_4060
    assert {
        "position margin ratio",
        "portfolio sharpe ratio",
        "required collateral",
        "liquidation price for leveraged short",
        "incremental var",
        "impermanent loss percentage",
        "information ratio",
    } <= (pca_4060 - pca_8020)


def test_pca_validation_policy_difference_is_explicitly_tracked():
    pca_4060 = _function_source(_source("pca_4060"), "_train_and_eval_nn")
    pca_8020 = _function_source(_source("pca_8020"), "_train_and_eval_nn")

    assert "validation_cutoff_metrics" in pca_4060
    assert '"edge_10pct"' in pca_4060
    assert '"edge_20pct"' in pca_4060
    assert "0.95 * item[\"train_mean_baseline_mae\"]" in pca_4060

    # This is an audit snapshot of a known method difference, not a preferred policy.
    assert "validation_cutoff_metrics" not in pca_8020
    assert "minimum_edge_score" in pca_8020


def test_symbolic_alias_validation_difference_is_explicitly_tracked():
    random_4060 = _function_source(_source("random_4060"), "_hybrid_predict_and_eval")
    random_8020 = _function_source(_source("random_8020"), "_hybrid_predict_and_eval")
    pca_4060 = _function_source(_source("pca_4060"), "_hybrid_predict_and_eval")
    pca_8020 = _function_source(_source("pca_8020"), "_hybrid_predict_and_eval")

    assert "ground_truth_aliases" in random_4060
    assert "ground_truth_aliases" in random_8020
    assert '"ground_truth_expression": metadata.get("ground_truth")' in _source("random_8020")
    assert "ground_truth_aliases" in pca_4060
    # PCA 80/20 now uses the shared symbolic gate and forwards aliases when
    # the saved case metadata provides them; this is no longer a runner gap.
    assert "ground_truth_aliases" in pca_8020
    assert "validate_generated_formula" in pca_8020


def test_runner_sources_remain_syntactically_valid():
    for path in RUNNERS.values():
        source = path.read_text(encoding="utf-8")
        compile(ast.parse(source), str(path), "exec")
