"""Regression tests for the exp1_ablation audit fixes.

These checks are offline: they parse the runner and exercise only pure metric
helpers. They must not launch PySR or call an LLM provider.
"""
import ast
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
SOURCE_PATH = ROOT / "hypatiax/experiments/benchmarks/exp1_ablation.py"
SOURCE = SOURCE_PATH.read_text(encoding="utf-8")


def _load_source_function(name):
    tree = ast.parse(SOURCE)
    node = next(
        item for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == name
    )
    isolated = ast.Module(body=[node], type_ignores=[])
    namespace = {"np": np}
    exec(compile(isolated, str(SOURCE_PATH), "exec"), namespace)
    return namespace[name]


def test_runner_parses_as_valid_python():
    ast.parse(SOURCE, filename=str(SOURCE_PATH))


def test_rmse_rejects_broadcastable_shape_mismatch_and_nonfinite_values():
    safe_rmse = _load_source_function("_safe_rmse")
    assert safe_rmse([1.0, 2.0], [1.0, 2.0]) == 0.0
    assert safe_rmse([1.0, 2.0], [1.0]) is None
    assert safe_rmse([1.0, np.nan], [1.0, 2.0]) is None
    assert safe_rmse([1.0, 2.0], [1.0, np.inf]) is None


def test_checkpoint_reuse_is_bound_to_source_and_protocol_fingerprint():
    assert "def _checkpoint_protocol_signature()" in SOURCE
    assert '"sources_sha256"' in SOURCE
    assert 'entry.get("_protocol_signature") != protocol_signature' in SOURCE
    assert '"search_profile": SEARCH_PROFILE' in SOURCE
    assert '"conditions": list(CONDITIONS)' in SOURCE
    assert '"holdout_fraction": 0.2' in SOURCE
    assert '"HYPATIAX_HOLDOUT"' in SOURCE


def test_failed_terminal_rows_can_only_be_retried_explicitly():
    assert 'os.environ.get("HYPATIAX_RETRY_FAILED", "0") == "1"' in SOURCE
    assert 'entry[c].get("completed") is True' in SOURCE


def test_hypatia_llm_arm_never_silently_runs_without_credentials():
    assert 'if condition == "hypatia" and not _use_llm:' in SOURCE
    assert "use the explicit hypatia_nollm arm" in SOURCE


def test_method_timeout_and_fast_wall_clock_budgets_are_wired():
    assert "timeout_secs=TIMEOUT_SECS" in SOURCE
    assert "HYPATIA_WALL_CLOCK = _HYPATIA_MAX_RETRIES * PYSR_TIMEOUT_SECS + _POST_PROC_BUDGET" in SOURCE
    assert "PYSR_ONLY_WALL_CLOCK = PYSR_TIMEOUT_SECS + _POST_PROC_BUDGET" in SOURCE


def test_paper_statistics_require_scientific_validation():
    assert 'p.get("scientific_status") == "pass"' in SOURCE
    assert 'h.get("scientific_status") == "pass"' in SOURCE
    assert 'arm.get("scientific_status") == "pass"' in SOURCE


def test_timeout_rows_are_excluded_from_table_time_means():
    assert 'if metric == "time" and d.get("excluded_from_timing", False):' in SOURCE


def test_checkpoint_writes_flush_before_atomic_replace():
    assert "f.flush()" in SOURCE
    assert "os.fsync(f.fileno())" in SOURCE
    assert "os.replace(tmp, path)" in SOURCE


def test_holdout_and_scientific_readiness_are_explicit():
    assert "C4 independent holdout coverage" in SOURCE
    assert "C5 scientific validation coverage" in SOURCE
    assert '"test_scope":            "untouched_outer_test"' in SOURCE
