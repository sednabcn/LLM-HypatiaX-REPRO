"""Regression contracts for the shared Exp2 far-extrapolation scorer.

These tests are offline: they exercise only deterministic formula evaluation and
metric reporting, without loading benchmark backends or calling an LLM.
"""
from types import SimpleNamespace

import numpy as np
import pytest

from hypatiax.experiments.benchmarks.run_comparative_suite_benchmark_v2 import (
    _prediction_component_record,
    _require_exp2_hds_nested_selection_gate,
)

from hypatiax.experiments.benchmarks.exp2_extrapolation_core import (
    _runner_eval_formula,
    build_symbolic_fit_predictor,
    build_extrap_split,
    compute_extrap_r2_far,
)


def test_runner_formula_evaluator_imports_regex_and_scores_expression():
    X = np.array([[1.0], [2.0], [3.0]])
    predicted = _runner_eval_formula("x + 1", X, ["x"])
    np.testing.assert_allclose(predicted, [2.0, 3.0, 4.0])




def test_def_formula_uses_named_columns_when_holdout_has_extra_engineered_features():
    X = np.array([
        [2.0, 3.0, 5.0, 99.0],
        [4.0, 7.0, 2.0, 88.0],
    ])
    formula = """def formula(m1, m2, r):
    return m1 * m2 / r**2
"""
    predicted = _runner_eval_formula(formula, X, ["m1", "m2", "r", "ratio_m1_m2"])
    np.testing.assert_allclose(predicted, [0.24, 7.0])


def test_def_formula_maps_named_parameters_independent_of_feature_column_order():
    X = np.array([
        [5.0, 2.0, 3.0],
        [2.0, 4.0, 7.0],
    ])
    formula = """def formula(m1, m2, r):
    return m1 * m2 / r**2
"""
    predicted = _runner_eval_formula(formula, X, ["r", "m1", "m2"])
    np.testing.assert_allclose(predicted, [0.24, 7.0])


def test_far_rmse_is_preserved_when_far_r2_is_catastrophic():
    X_far = np.array([[1.0], [2.0], [3.0]])
    y_far = np.array([1.0, 2.0, 3.0])
    result = SimpleNamespace(success=True, formula="1000 * x")

    r2, rmse, error_pct = compute_extrap_r2_far(
        {"symbolic": result},
        X_far,
        y_far,
        ["x"],
    )

    assert r2["symbolic"] is None
    assert rmse["symbolic"] == pytest.approx(
        np.sqrt(np.mean((y_far - 1000.0 * X_far[:, 0]) ** 2))
    )
    assert error_pct["symbolic"] is None


def test_extrap_split_is_disjoint_and_reports_expected_coverage():
    X = np.arange(200, dtype=float).reshape(-1, 1)
    y = X[:, 0] ** 2
    X_train, y_train, X_far, y_far, metadata = build_extrap_split(
        X, y, train_frac=0.8, multiplier=2.0
    )
    assert len(X_train) == 160
    assert len(X_far) == 40
    assert X_train[:, 0].max() < X_far[:, 0].min()
    assert metadata["extrap_n_train"] == 160
    assert metadata["extrap_n_test"] == 40


def test_extrap_split_moves_boundary_to_keep_tied_feature_values_together():
    X = np.repeat(np.arange(10, dtype=float), 4).reshape(-1, 1)
    y = X[:, 0] ** 2
    X_train, _, X_far, _, metadata = build_extrap_split(
        X, y, train_frac=0.55, multiplier=2.0
    )
    assert X_train[:, 0].max() < X_far[:, 0].min()
    assert metadata["extrap_n_train"] % 4 == 0
    assert metadata["extrap_split_adjustment_rows"] != 0


def test_joint_direction_uses_tie_aware_percentiles_and_keeps_identical_rows_together():
    # Duplicate rows must have identical joint scores; input row order must not
    # assign different percentile ranks to otherwise identical observations.
    X = np.array([
        [0.0, 0.0], [0.0, 0.0], [1.0, 1.0], [1.0, 1.0],
        [2.0, 2.0], [2.0, 2.0], [3.0, 3.0], [3.0, 3.0],
        [4.0, 4.0], [4.0, 4.0], [5.0, 5.0], [5.0, 5.0],
    ])
    y = X[:, 0] + X[:, 1]
    X_train, _, X_far, _, _ = build_extrap_split(
        X, y, train_frac=0.5, multiplier=2.0, feature_index=None
    )
    assert np.all(X_train.max(axis=0) < X_far.min(axis=0))


def test_extrap_split_rejects_direction_without_any_strict_boundary():
    X = np.ones((12, 2), dtype=float)
    y = np.arange(12, dtype=float)
    with pytest.raises(ValueError, match="no strict train/far boundary"):
        build_extrap_split(X, y, train_frac=0.5, multiplier=2.0, feature_index=0)
    with pytest.raises(ValueError, match="no strict train/far boundary"):
        build_extrap_split(X, y, train_frac=0.5, multiplier=2.0, feature_index=None)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"train_frac": 0.0},
        {"train_frac": 1.0},
        {"train_frac": float("nan")},
        {"multiplier": 0.0},
        {"multiplier": -1.0},
    ],
)
def test_extrap_split_rejects_invalid_protocol_parameters(kwargs):
    X = np.arange(20, dtype=float).reshape(-1, 1)
    y = X[:, 0] ** 2
    with pytest.raises(ValueError):
        build_extrap_split(X, y, **kwargs)


def test_extrap_split_rejects_empty_or_too_small_far_region():
    X = np.arange(200, dtype=float).reshape(-1, 1)
    y = X[:, 0] ** 2
    with pytest.raises(ValueError, match="far region"):
        build_extrap_split(X, y, train_frac=0.8, multiplier=0.001)


def test_both_active_feynman_runners_fail_closed_on_invalid_extrapolation_splits():
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    bench = root / "hypatiax" / "experiments" / "benchmarks"
    core_source = (bench / "exp2_extrapolation_core.py").read_text()
    assert "if split < 2 or n - split < 2:" in core_source
    assert "if len(X_far) < 2:" in core_source
    assert "rmse_far = _far_rmse(y_far, y_far_pred)" in core_source
    for filename in (
        "run_comparative_suite_benchmark_v2.py",
        "run_comparative_suite_benchmark_pca.py",
    ):
        source = (bench / filename).read_text()
        assert "raise RuntimeError(" in source
        assert "refusing an in-sample fallback" in source
        assert "build_extrap_split(" in source


def test_feynman_output_identity_includes_domain_and_timestamp_precision():
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    for filename in (
        "run_comparative_suite_benchmark_v2.py",
        "run_comparative_suite_benchmark_pca.py",
    ):
        source = (root / "hypatiax/experiments/benchmarks" / filename).read_text()
        assert '_new_keys = {(r.get("domain"), r["test"], r["method"])' in source
        assert '_ext_new_keys = {(r.get("domain"), r["test"], r["method"])' in source
        assert 'datetime.now().strftime("%Y%m%d_%H%M%S_%f")' in source


def _load_exp2_worker_validator():
    import importlib.util
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    script = root / "scripts/ci/validate_exp2_extrap_worker.py"
    spec = importlib.util.spec_from_file_location("validate_exp2_extrap_worker", script)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_synthetic_extrap_worker_outputs(tmp_path):
    import json
    import os
    from pathlib import Path

    methods = [f"method-{index}" for index in range(6)]
    tests = []
    rows = []
    for equation in ("equation-A", "equation-B"):
        tests.append({
            "description": equation,
            "domain": "domain-A",
            "results": {method: {"success": True} for method in methods},
            "extrap_r2_far": {method: 0.9 for method in methods},
            "extrap_rmse_far": {method: 0.1 for method in methods},
            "extrap_n_train": 8,
            "extrap_n_test": 2,
        })
        for method in methods:
            rows.append({
                "test": equation,
                "domain": "domain-A",
                "method": method,
                "success": True,
                "extrap_r2_far": 0.9,
                "extrap_rmse_far": 0.1,
            })
    marker = tmp_path / "run-start.marker"
    marker.touch()
    protocol = tmp_path / "protocol_core_extrap_test.json"
    protocol.write_text(json.dumps({
        "total_tests": len(tests),
        "methods": methods,
        "tests": tests,
    }))
    benchmark = tmp_path / "benchmark_results_extrap.json"
    benchmark.write_text(json.dumps(rows))
    future_ns = marker.stat().st_mtime_ns + 1_000_000
    os.utime(protocol, ns=(future_ns, future_ns))
    os.utime(benchmark, ns=(future_ns, future_ns))
    return marker, methods, rows


def test_exp2_worker_validator_accepts_complete_method_equation_coverage(tmp_path):
    module = _load_exp2_worker_validator()
    marker, methods, rows = _write_synthetic_extrap_worker_outputs(tmp_path)
    summary = module.validate_worker_outputs(tmp_path, marker, ["domain-A"])
    assert summary["worker_outputs_complete"] is True
    assert summary["method_count"] == 6
    assert summary["equation_count"] == 2
    assert summary["expected_method_equation_rows"] == 12


def test_exp2_worker_validator_rejects_missing_method_rows(tmp_path):
    import json
    import pytest

    module = _load_exp2_worker_validator()
    marker, methods, rows = _write_synthetic_extrap_worker_outputs(tmp_path)
    rows.pop()
    (tmp_path / "benchmark_results_extrap.json").write_text(json.dumps(rows))
    future_ns = marker.stat().st_mtime_ns + 2_000_000
    import os
    os.utime(tmp_path / "benchmark_results_extrap.json", ns=(future_ns, future_ns))
    with pytest.raises(ValueError, match="missing"):
        module.validate_worker_outputs(tmp_path, marker, ["domain-A"])


def test_retained_predictor_supplies_training_baseline_on_training_rows_only():
    X_train = np.array([[0.0], [1.0], [2.0]])
    y_train = np.array([1.1, 2.1, 3.1])
    X_far = np.array([[3.0], [4.0], [5.0]])
    y_far = np.array([5.0, 6.0, 7.0])
    seen = []

    def predict(X):
        values = np.asarray(X, dtype=float).copy()
        seen.append(values)
        return values[:, 0] + 1.0

    result = SimpleNamespace(success=True, formula="N/A", _predict_fn=predict)
    diagnostics = {}
    _, _, error_pct = compute_extrap_r2_far(
        {"retained": result},
        X_far,
        y_far,
        ["x"],
        y_train=y_train,
        X_train_predictor=X_train,
        verbose=False,
        diagnostics=diagnostics,
    )

    assert error_pct["retained"] == pytest.approx(1000.0)
    np.testing.assert_array_equal(seen[0], X_far)
    np.testing.assert_array_equal(seen[1], X_train)
    assert diagnostics["retained"]["error_pct_status"] == "available"


def test_far_prediction_audit_persists_aligned_targets_predictions_and_source():
    X_far = np.array([[3.0], [4.0], [5.0]])
    y_far = np.array([4.0, 5.0, 6.0])
    result = SimpleNamespace(
        success=True,
        formula="N/A",
        _predict_fn=lambda X: np.asarray(X, dtype=float)[:, 0] + 1.0,
    )
    audit = {}
    compute_extrap_r2_far(
        {"retained": result},
        X_far,
        y_far,
        ["x"],
        verbose=False,
        prediction_audit=audit,
    )
    assert audit["retained"]["verification_status"] == "recomputed_from_aligned_far_predictions"
    assert audit["retained"]["prediction_source"] == "retained_final_predictor"
    assert audit["retained"]["row_count"] == 3
    assert audit["retained"]["y_true"] == [4.0, 5.0, 6.0]
    assert audit["retained"]["y_pred"] == [4.0, 5.0, 6.0]
    assert audit["retained"]["rmse"] == pytest.approx(0.0)


def test_unavailable_far_prediction_audit_is_explicit():
    result = SimpleNamespace(success=False, formula="N/A")
    audit = {}
    compute_extrap_r2_far(
        {"failed": result},
        np.array([[3.0], [4.0]]),
        np.array([4.0, 5.0]),
        ["x"],
        verbose=False,
        prediction_audit=audit,
    )
    assert audit["failed"]["verification_status"] == "predictions_unavailable"
    assert audit["failed"]["y_true"] is None
    assert audit["failed"]["y_pred"] is None


def test_zero_training_rmse_keeps_ratio_undefined_with_explicit_status():
    X_train = np.array([[0.0], [1.0], [2.0]])
    X_far = np.array([[3.0], [4.0], [5.0]])
    predict = lambda X: np.asarray(X)[:, 0] + 1.0
    result = SimpleNamespace(success=True, formula="N/A", _predict_fn=predict)
    diagnostics = {}
    _, _, error_pct = compute_extrap_r2_far(
        {"retained": result},
        X_far,
        np.array([4.0, 5.0, 6.0]),
        ["x"],
        y_train=np.array([1.0, 2.0, 3.0]),
        X_train_predictor=X_train,
        verbose=False,
        diagnostics=diagnostics,
    )
    assert error_pct["retained"] is None
    assert diagnostics["retained"]["error_pct_status"] == "zero_training_rmse"


def test_extrap_split_supports_each_feature_without_dropping_other_columns():
    X = np.column_stack([
        np.arange(100, dtype=float),
        np.arange(100, dtype=float)[::-1],
        np.arange(100, dtype=float) * 3.0,
    ])
    y = X[:, 0] + X[:, 1]
    for feature_index, feature_name in enumerate(("a", "b", "c")):
        X_train, y_train, X_far, y_far, metadata = build_extrap_split(
            X, y, train_frac=0.8, multiplier=2.0, feature_index=feature_index
        )
        assert X_train.shape[1] == X.shape[1]
        assert X_far.shape[1] == X.shape[1]
        assert metadata["extrap_direction"] == f"feature_{feature_index}"
        assert metadata["extrap_feature_index"] == feature_index
        assert X_train[:, feature_index].max() < X_far[:, feature_index].min()
        assert len(y_train) == len(X_train)
        assert len(y_far) == len(X_far)


def test_joint_extrap_split_uses_all_feature_percentile_ranks():
    X = np.column_stack([
        np.arange(100, dtype=float),
        np.arange(100, dtype=float) * 10.0,
        np.arange(100, dtype=float) * 2.0,
    ])
    y = X.sum(axis=1)
    X_train, y_train, X_far, y_far, metadata = build_extrap_split(
        X, y, train_frac=0.8, multiplier=2.0, feature_index=None
    )
    assert metadata["extrap_direction"] == "joint_mean_percentile"
    assert metadata["extrap_direction_score"] == "mean_empirical_percentile"
    assert X_train.shape[1] == X.shape[1] == X_far.shape[1]
    assert len(y_train) == len(X_train)
    assert len(y_far) == len(X_far)


def test_extrap_split_rejects_out_of_range_feature_index():
    X = np.arange(40, dtype=float).reshape(20, 2)
    y = X.sum(axis=1)
    with pytest.raises(ValueError, match="feature_index"):
        build_extrap_split(X, y, feature_index=2)


def test_low_training_rmse_uses_target_scale_normalized_far_rmse():
    X_train = np.array([[0.0], [1.0], [2.0]])
    X_far = np.array([[3.0], [4.0], [5.0]])
    y_train = np.array([1.0, 2.0, 3.0])
    predict = lambda X: np.asarray(X)[:, 0] + 1.0 + 5e-13
    result = SimpleNamespace(success=True, formula="N/A", _predict_fn=predict)
    diagnostics = {}
    _, far_rmse, error_pct = compute_extrap_r2_far(
        {"retained": result}, X_far,
        np.array([4.0, 5.0, 6.0]) + 1e-14, ["x"],
        y_train=y_train, X_train_predictor=X_train,
        verbose=False, diagnostics=diagnostics,
    )
    diag = diagnostics["retained"]
    assert error_pct["retained"] is None
    assert diag["error_pct_status"] == "below_training_rmse_epsilon"
    assert diag["extrap_nrmse_far"] == pytest.approx(far_rmse["retained"] / np.std(y_train))
    assert diag["extrapolation_score"] == diag["extrap_nrmse_far"]
    assert diag["extrap_nrmse_far_status"] == "available"


def test_normalized_extrapolation_score_does_not_require_training_predictions():
    X_far = np.array([[3.0], [4.0], [5.0]])
    y_far = np.array([10.0, 11.0, 12.0])
    y_train = np.array([1.0, 2.0, 3.0])
    result = SimpleNamespace(success=True, formula="x + 1")
    diagnostics = {}

    _, far_rmse, error_pct = compute_extrap_r2_far(
        {"formula_only": result},
        X_far,
        y_far,
        ["x"],
        y_train=y_train,
        verbose=False,
        diagnostics=diagnostics,
    )

    diag = diagnostics["formula_only"]
    assert error_pct["formula_only"] is None
    assert diag["error_pct_status"] == "training_predictor_unavailable"
    assert diag["extrapolation_score"] == pytest.approx(
        far_rmse["formula_only"] / np.std(y_train)
    )
    assert diag["extrap_nrmse_far_status"] == "available"


def test_low_training_rmse_fallback_is_unavailable_for_constant_training_targets():
    X_train = np.array([[0.0], [1.0], [2.0]])
    X_far = np.array([[3.0], [4.0], [5.0]])
    predict = lambda X: np.asarray(X)[:, 0] + 1.0
    result = SimpleNamespace(success=True, formula="N/A", _predict_fn=predict)
    diagnostics = {}
    compute_extrap_r2_far(
        {"retained": result}, X_far, np.array([4.0, 5.0, 6.0]), ["x"],
        y_train=np.array([2.0, 2.0, 2.0]), X_train_predictor=X_train,
        verbose=False, diagnostics=diagnostics,
    )
    assert diagnostics["retained"]["extrap_nrmse_far"] is None
    assert diagnostics["retained"]["extrap_nrmse_far_status"] == "zero_training_target_scale"


def test_exp2_hybrid_discovery_uses_llm_hybrid_and_repro_search_config():
    """Keep the Exp2 HybridDiscovery arm distinct from the pure-PySR baseline."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    source = (
        root / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"
    ).read_text(encoding="utf-8")

    from hypatiax.experiments.benchmarks.exp2_llm_mode import (
        resolve_exp2_hybrid_llm_settings,
    )

    # The default remains hybrid, while the explicit environment contract can
    # disable the provider for controlled no-LLM arms.
    assert resolve_exp2_hybrid_llm_settings({}) == (True, "hybrid")
    assert resolve_exp2_hybrid_llm_settings(
        {"HYPATIAX_EXP2_HYBRID_USE_LLM": "0"}
    ) == (False, "none")
    assert '"use_llm": _exp2_use_llm' in source
    assert '"llm_mode": _exp2_llm_mode' in source
    assert '"llm_temperature": 0.25' in source
    assert '"use_transcendental_compositions": True' in source
    assert 'kwargs.get("use_transcendental_compositions", True)' in source
    assert 'kwargs.get("unary_operators", ["exp", "log", "sin", "cos", "sqrt"])' in source
    assert 'domain=_domain' in source
    assert '"llm_mode_active": system.llm_mode' in source
    assert '"paired_training_fold_mean_normalized_rmse_then_final_training_r2"' in source
    assert '"training_only_search_selection": _training_selection_audit' in source
    assert '"fold_search_llm_enabled": False' in source
    assert '"candidate_selection": "prefer_non_overfit_then_training_r2_with_simplicity_tiebreak"' in source
    assert '"extrapolation_metric_used_for_selection": False' in source
    assert '"training_acceptance_threshold": 0.97' in source
    assert '"nested_structure_evidence": {' in source
    assert '"promote_fold_candidates": True' in source
    assert '"require_for_selection": True' in source
    assert "resolve_exp2_hybrid_timeout_budget" in source
    from hypatiax.experiments.benchmarks.exp2_timeout_budget import (
        resolve_exp2_hybrid_timeout_budget,
    )
    timeout_budget = resolve_exp2_hybrid_timeout_budget(
        method_timeout_seconds=1020, pysr_timeout_seconds=180
    )
    assert timeout_budget["fold_validation_reserve_seconds"] == 360
    assert timeout_budget["per_attempt_timeout_seconds"] == 180
    assert '"physics_fallback_enabled": system.enable_physics_fallback' in source



def test_hybrid_llm_engine_survives_discovery_retries_and_selection_is_complexity_aware():
    """Guard the retry lifecycle and prevent flagged expressions winning by R² alone."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    symbolic_source = (
        root / "hypatiax/tools/symbolic/symbolic_engine.py"
    ).read_text(encoding="utf-8")
    hybrid_source = (
        root / "hypatiax/tools/symbolic/hybrid_system_v50_2.py"
    ).read_text(encoding="utf-8")

    discover_start = symbolic_source.index("    def discover(", symbolic_source.index("class SymbolicEngineWithLLM"))
    discover_end = symbolic_source.index("    def _discover_with_llm_seed(", discover_start)
    discover_body = symbolic_source[discover_start:discover_end]
    assert "self.llm_engine = None" not in discover_body
    assert "Keep the LLM client alive for the lifetime" in discover_body

    retry_start = hybrid_source.index("    def _discover_with_retry(")
    retry_end = hybrid_source.index("    @staticmethod", retry_start)
    retry_body = hybrid_source[retry_start:retry_end]
    assert "prefer_non_overfit_then_training_r2_with_simplicity_tiebreak" in retry_body
    assert "all_candidates_flagged_by_complexity_screen" in retry_body
    assert "flagged_result" in retry_body
    assert "candidate_complexity < current_complexity" in retry_body


def test_physics_informed_discovery_contracts_are_immutable_and_serializable():
    from hypatiax.tools.symbolic.discovery_contracts import (
        CandidateRecord,
        ConstraintOutcome,
        ConstraintSpec,
        DiscoveryBudget,
        DiscoveryProblem,
        DiscoveryReport,
    )

    problem = DiscoveryProblem(
        target_name="force",
        variable_names=("mass", "acceleration"),
        target_unit="N",
        variable_units={"mass": "kg", "acceleration": "m/s^2"},
        variable_domains={"mass": {"minimum": 0, "strict": True}},
        constraints=(
            ConstraintSpec(
                constraint_id="force-dimensions",
                kind="dimensional_consistency",
                severity="hard",
                source="declared_equation_contract",
            ),
        ),
        budget=DiscoveryBudget(max_search_attempts=3, max_llm_calls=1, seed=17),
        split_protocol={"selection_region": "training_only", "far_region": "sealed"},
    )
    with pytest.raises(TypeError):
        problem.variable_units["mass"] = "g"

    candidate = CandidateRecord(
        expression="mass * acceleration",
        source="pysr_search",
        search_strategy="operator_constrained",
        seed=17,
        constraint_outcomes=(
            ConstraintOutcome("force-dimensions", "pass", evidence={"unit": "N"}),
        ),
        eligible=True,
    )
    report = DiscoveryReport(
        status="accepted",
        candidates=(candidate,),
        selected_candidate_id=candidate.candidate_id,
        pareto_candidate_ids=(candidate.candidate_id,),
        provenance={"selector": "phase-a-contract"},
        far_evaluation={"rmse": 0.2},
    )
    payload = report.to_dict()
    assert payload["schema_version"] == "1.0"
    assert payload["candidates"][0]["candidate_id"] == candidate.candidate_id
    assert payload["far_evaluation_used_for_selection"] is False
    assert payload["far_evaluation"]["rmse"] == 0.2


def test_discovery_contracts_reject_undeclared_or_invalid_states():
    from hypatiax.tools.symbolic.discovery_contracts import (
        CandidateRecord,
        ConstraintOutcome,
        DiscoveryProblem,
        DiscoveryReport,
    )

    with pytest.raises(ValueError, match="unique"):
        DiscoveryProblem(target_name="y", variable_names=("x", "x"))
    with pytest.raises(ValueError, match="unknown variables"):
        DiscoveryProblem(
            target_name="y",
            variable_names=("x",),
            variable_units={"z": "m"},
        )
    with pytest.raises(ValueError, match="unsupported constraint status"):
        ConstraintOutcome("positivity", "passed")
    with pytest.raises(ValueError, match="unsupported candidate source"):
        CandidateRecord(
            expression="x",
            source="magic",
            search_strategy="test",
            seed=1,
        )


def test_candidate_identity_is_stable_and_report_rejects_duplicate_candidates():
    from hypatiax.tools.symbolic.discovery_contracts import CandidateRecord, DiscoveryReport

    kwargs = {
        "expression": "x + y",
        "normalized_expression": "x+y",
        "source": "pysr_search",
        "search_strategy": "baseline",
        "seed": 42,
    }
    first = CandidateRecord(**kwargs)
    second = CandidateRecord(**kwargs)
    assert first.candidate_id == second.candidate_id
    with pytest.raises(ValueError, match="unique"):
        DiscoveryReport(status="provisional", candidates=(first, second))


def test_exp2_v50_2_search_selection_uses_three_paired_training_only_folds():
    """Keep the V50.2 strategy selector adequately evidenced within its method budget."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    source = (
        root / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"
    ).read_text(encoding="utf-8")
    method = source.split("class HybridSystemV50_2Method", 1)[1].split(
        "class ProtocolBenchmarkSuite", 1
    )[0]

    assert '"n_splits": 3' in method
    assert '"minimum_valid_folds": 3' in method
    assert '"fold_strategy": "expanding_window"' in method
    assert '"fold_iterations": 30' in method
    assert '"fold_timeout_seconds": 30' in method
    assert "resolve_exp2_hybrid_timeout_budget" in method
    from hypatiax.experiments.benchmarks.exp2_timeout_budget import (
        resolve_exp2_hybrid_timeout_budget,
    )
    budget = resolve_exp2_hybrid_timeout_budget(
        method_timeout_seconds=1020, pysr_timeout_seconds=180
    )
    assert budget["reserved_overhead_seconds"] == 300
    assert budget["fold_validation_reserve_seconds"] == 360
    assert budget["per_attempt_timeout_seconds"] == 180
    assert '"binary_operators": _exp2_binary_operators(X)' in method
    assert '_meta["training_acceptance_threshold"] = 0.97' in method


def test_exp2_power_operator_is_enabled_only_for_finite_nonnegative_training_features():
    import ast
    from pathlib import Path
    import numpy as np

    root = Path(__file__).resolve().parents[3]
    source = (
        root / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"
    ).read_text(encoding="utf-8")
    tree = ast.parse(source)
    helper = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_exp2_binary_operators"
    )
    namespace = {"np": np}
    exec(compile(ast.Module(body=[helper], type_ignores=[]), "<exp2-operator-policy>", "exec"), namespace)
    choose = namespace["_exp2_binary_operators"]

    assert choose(np.array([[1.0, 2.0], [3.0, 4.0]])) == ["+", "-", "*", "/", "pow"]
    assert choose(np.array([[-1.0, 2.0]])) == ["+", "-", "*", "/"]
    assert choose(np.array([[np.nan, 2.0]])) == ["+", "-", "*", "/"]


def test_v50_2_enforces_explicit_training_acceptance_threshold():
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    source = (
        root / "hypatiax/tools/symbolic/hybrid_system_v50_2.py"
    ).read_text(encoding="utf-8")

    assert 'metadata["training_acceptance_threshold"]' not in source
    assert "metadata['training_acceptance_threshold']" in source
    assert "TRAINING_ACCEPTANCE_FAILED" in source
    assert "best_r2 < _acceptance_threshold" in source




def test_final_training_acceptance_failure_downgrades_report_to_provisional():
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _mark_discovery_report_provisional_after_failure,
    )

    report = {
        "schema_version": "1.0",
        "status": "accepted",
        "selected_candidate_id": "candidate-1",
        "candidates": [{"candidate_id": "candidate-1", "eligible": True}],
        "failure_reasons": [],
        "provenance": {"selection_data_scope": "training_region_only"},
    }

    updated = _mark_discovery_report_provisional_after_failure(
        report,
        failure_stage="final_training_acceptance",
        failure_reason="training R2=0.91 below threshold=0.97",
        threshold=0.97,
        observed_r2=0.91,
    )

    assert updated["status"] == "provisional"
    assert updated["selected_candidate_id"] == "candidate-1"
    assert updated["candidates"] == report["candidates"]
    final_gate = updated["provenance"]["final_predictor_acceptance"]
    assert final_gate["status"] == "failed"
    assert final_gate["failure_stage"] == "final_training_acceptance"
    assert final_gate["observed_training_r2"] == pytest.approx(0.91)
    assert final_gate["required_training_r2"] == pytest.approx(0.97)
    assert final_gate["far_test_data_used"] is False
    assert final_gate["predictor_published"] is False
    assert "final_training_acceptance" in updated["failure_reasons"][0]
    # The helper returns a new envelope; source evidence is not mutated.
    assert report["status"] == "accepted"


def test_final_training_acceptance_failure_does_not_relabel_nonaccepted_reports():
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _mark_discovery_report_provisional_after_failure,
    )

    report = {
        "status": "no_credible_candidate",
        "selected_candidate_id": None,
        "failure_reasons": ["no candidate passed"],
        "provenance": {},
    }
    updated = _mark_discovery_report_provisional_after_failure(
        report,
        failure_stage="top_level_discover_exception",
        failure_reason="ValueError: failed",
        threshold=0.97,
        observed_r2=float("nan"),
    )
    assert updated == report

def test_discovery_report_extraction_preserves_nested_worker_envelopes():
    from hypatiax.experiments.benchmarks.exp2_extrapolation_core import (
        extract_discovery_report,
    )

    report = {
        "schema_version": "1.0",
        "status": "no_credible_candidate",
        "candidates": [],
    }
    assert extract_discovery_report({"discovery_report": report}) is report
    assert extract_discovery_report({"metadata": {"discovery_report": report}}) is report
    assert extract_discovery_report({"discovery": {"discovery_report": report}}) is report
    assert extract_discovery_report({"discovery": {}}) is None


def test_v2_hybrid_adapter_preserves_nested_discovery_report_on_handoff_failure():
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    source = (
        root / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"
    ).read_text(encoding="utf-8")
    assert source.count('"discovery_report": extract_discovery_report(result)') == 2
    assert '"predictor_handoff_traceback": _traceback.format_exc(limit=8)' in source
    assert '"predictor_handoff_failure"' in source
    assert '_mark_discovery_report_provisional_after_failure' in source


def test_hybrid_replay_accepts_exact_r2_with_sentinel_or_fit_space_rmse():
    from hypatiax.experiments.benchmarks.run_comparative_suite_benchmark_v2 import (
        _hybrid_replay_consistent,
    )

    # Observed in run 50367383115: R2 identical, worker RMSE a 1e149 sentinel.
    assert _hybrid_replay_consistent("ok", 1.0, 1.0, 2.7e-12, 8.8e149) == (
        True, "replay_rmse_authoritative")
    # Worker RMSE in different units (0.039 vs 5e-6) with identical R2.
    assert _hybrid_replay_consistent("ok", 0.99999994, 0.99999994, 5.0e-6, 0.039)[0]
    assert _hybrid_replay_consistent("ok", 0.9, 0.9, 1.0, 1.0) == (
        True, "worker_rmse_agrees")


def test_hybrid_replay_still_fails_closed_on_r2_mismatch_or_bad_replay():
    from hypatiax.experiments.benchmarks.run_comparative_suite_benchmark_v2 import (
        _hybrid_replay_consistent,
    )

    # Observed: replay R2 1.0 vs worker 0.997 must stay rejected.
    assert _hybrid_replay_consistent("ok", 1.0, 0.9972, 0.0, 0.0) == (False, "r2_mismatch")
    assert _hybrid_replay_consistent("failed", 1.0, 1.0, 0.1, 0.1)[0] is False
    assert _hybrid_replay_consistent("ok", float("nan"), 1.0, 0.1, 0.1)[0] is False


def test_llm_only_symbolic_result_publishes_fit_contract_and_builds_predictor():
    import numpy as np
    import pytest
    pytest.importorskip("psutil")
    pytest.importorskip("sympy")
    from hypatiax.tools.symbolic.symbolic_engine import publish_llm_fit_contract
    from hypatiax.experiments.benchmarks.exp2_extrapolation_core import build_symbolic_fit_predictor

    # "LLM solution excellent, skipping PySR" exit: previously no fit contract.
    result = {"expression": "m*g*h", "llm_mode": "hybrid_llm_only", "variable_names": ["m", "g", "h"]}
    assert publish_llm_fit_contract(result, ["m", "g", "h"]) is True
    pred = build_symbolic_fit_predictor(
        result["fit_expression"], result["fit_variable_names"], result["fit_transform_state"])
    X = np.array([[2.0, 9.8, 3.0], [1.0, 9.8, 1.0]])
    assert np.allclose(pred(X), [58.8, 9.8])

    # Unrelated modes and existing contracts are untouched.
    assert publish_llm_fit_contract({"expression": "x", "llm_mode": "seed"}, ["x"]) is False
    assert publish_llm_fit_contract({"fit_expression": "x", "llm_mode": "hybrid_llm_only"}, ["x"]) is False


def test_handoff_diagnostic_is_one_unwrapped_line(capsys):
    import json
    from hypatiax.experiments.benchmarks.run_comparative_suite_benchmark_v2 import (
        _emit_handoff_diagnostic,
    )
    _emit_handoff_diagnostic("SymbolicEngine", ValueError("a\nb  c"),
                             {"llm_mode": "x", "fit_transform_state": {"x_scales": [1.0]}})
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 1 and out[0].startswith("[HANDOFF-DIAG] ")
    d = json.loads(out[0].split(" ", 1)[1])
    assert d["error"] == "a b c" and d["has_fit_expression"] is False and d["n_x_scales"] == 1
    _emit_handoff_diagnostic("X", ValueError("e"), None)  # never raises



def test_base_symbolic_engine_replays_selected_candidate_equations():
    import numpy as np
    import pytest
    pytest.importorskip("sympy")
    from hypatiax.tools.symbolic.symbolic_engine import SymbolicEngine

    # The no-LLM path constructs the base class, so it must expose the same
    # safe expression evaluator used by SymbolicEngineWithLLM during replay.
    engine = SymbolicEngine.__new__(SymbolicEngine)
    X = np.array([[2.0, 3.0], [4.0, 5.0]])
    got = engine._predict_from_equation("a * b", X, ["a", "b"])
    np.testing.assert_allclose(got, X[:, 0] * X[:, 1])
    constant = engine._predict_from_equation("k_B", X[:, :1], ["a"])
    np.testing.assert_array_equal(constant, np.full(2, 1.380649e-23))


def test_base_symbolic_engine_replays_bare_inverse_trig_candidate():
    import numpy as np
    from hypatiax.tools.symbolic.symbolic_engine import SymbolicEngine

    engine = SymbolicEngine.__new__(SymbolicEngine)
    theta1 = np.array([0.1, 0.3, 0.5, 0.7], dtype=float)
    n1 = np.full(theta1.shape, 1.0)
    n2 = np.full(theta1.shape, 1.5)
    X = np.column_stack([n1, theta1, n2])

    # Exact bare-asin spelling emitted by the PySR Snell candidate.
    got = engine._predict_from_equation(
        "asin(n1*sin(theta1/1)/n2)", X, ["n1", "theta1", "n2"]
    )
    expected = np.arcsin((n1 / n2) * np.sin(theta1))
    np.testing.assert_allclose(got, expected, rtol=1e-13, atol=1e-15)



def test_dataset_variable_shadows_injected_physical_constant():
    import numpy as np
    import pytest
    pytest.importorskip("psutil")
    pytest.importorskip("sympy")
    from hypatiax.tools.symbolic.symbolic_engine import SymbolicEngineWithLLM

    # I.24.6: variable `k` (spring constant) must not be replaced by Boltzmann's k.
    rng = np.random.default_rng(0)
    X = rng.uniform(0.5, 2.0, size=(20, 4))
    expected = 0.5 * X[:, 0] * X[:, 1] ** 2 + 0.5 * X[:, 2] * X[:, 3] ** 2
    engine = SymbolicEngineWithLLM.__new__(SymbolicEngineWithLLM)
    got = engine._predict_from_equation("0.5*k*x**2 + 0.5*m*v**2", X, ["k", "x", "m", "v"])
    assert np.allclose(got, expected)
    # Constants still resolve when no variable uses the name.
    kb = engine._predict_from_equation("k_B*x", X[:, :1], ["x"])
    assert np.allclose(kb, 1.380649e-23 * X[:, 0])



def test_hybrid_discovery_identity_transform_handoff_replays_validated_raw_formula():
    """LLM/raw-space candidates need no invented scaler state to become predictors."""
    predictor = build_symbolic_fit_predictor(
        "a * b + 2",
        ["a", "b"],
        {},
    )
    X = np.array([[1.0, 3.0], [2.0, 4.0], [5.0, 6.0]])
    np.testing.assert_allclose(predictor(X), [5.0, 10.0, 32.0])


def test_identity_transform_handoff_rejects_wrong_raw_feature_width():
    predictor = build_symbolic_fit_predictor(
        "a * b",
        ["a", "b"],
        {},
    )
    with pytest.raises(ValueError, match="identity symbolic predictor input"):
        predictor(np.array([[1.0], [2.0]]))



@pytest.mark.parametrize(
    "provenance, expected_path, expected_pysr, expected_reason",
    [
        ({"selected_route": "llm_only"}, "llm_only", False, "explicit_llm_only_route"),
        (
            {"selected_route": "pysr_selected_after_llm"},
            "pysr_selected_after_llm", True, "explicit_pysr_selection_route",
        ),
        (
            {"selected_route": "llm_selected_after_pysr"},
            "llm_selected_after_pysr", False, "explicit_llm_selection_route",
        ),
        (
            {"selected_route": "pysr_fallback_after_llm_failure"},
            "pysr_fallback_after_llm_failure", True, "explicit_pysr_fallback_route",
        ),
        (
            {
                "selected_route": "pysr_only_or_llm_unavailable",
                "llm_mode_active": "none",
                "pysr_search_used": True,
            },
            "pysr_only", True, "llm_inactive_and_pysr_search_reported",
        ),
        (
            {
                "selected_route": "failed_required_pysr_refinement_budget_exhausted",
            },
            "failed_required_pysr_refinement_budget_exhausted", None,
            "required_pysr_refinement_did_not_complete",
        ),
        (
            {"selected_route": "route_unclassified"},
            "unclassified_prediction_path", None,
            "route_evidence_missing_inconsistent_or_unrecognized",
        ),
        (
            {
                "selected_route": "pysr_only_or_llm_unavailable",
                "llm_mode_active": "hybrid",
                "pysr_search_used": None,
            },
            "unclassified_prediction_path", None,
            "route_evidence_missing_inconsistent_or_unrecognized",
        ),
    ],
)
def test_hybrid_discovery_route_classification_is_evidence_based(
    provenance, expected_path, expected_pysr, expected_reason
):
    from hypatiax.experiments.benchmarks.run_comparative_suite_benchmark_v2 import (
        _classify_hybrid_discovery_route,
    )

    result = _classify_hybrid_discovery_route(provenance)
    assert result["method_path"] == expected_path
    assert result["pysr_selected"] is expected_pysr
    assert result["route_classification_reason"] == expected_reason


@pytest.mark.parametrize(
    "candidate_source, candidate_sources, llm_attempts, llm_mode, expected_route",
    [
        ("llm_proposal", ["llm_proposal"], [{"llm_called": True}], "hybrid", "llm_only"),
        ("llm_proposal", ["llm_proposal", "pysr_search"], [{"llm_called": True}], "hybrid", "llm_selected_after_pysr"),
        ("pysr_search", ["pysr_search"], [{"llm_attempted": True, "llm_called": True}], "hybrid", "pysr_selected_after_llm"),
        ("pysr_search", ["pysr_search"], [{"llm_attempted": True, "llm_called": False}], "hybrid", "pysr_fallback_after_llm_failure"),
        ("pysr_search", ["pysr_search"], [], "none", "pysr_only_or_llm_unavailable"),
        ("domain_template", ["domain_template"], [], "hybrid", "route_unclassified"),
    ],
)
def test_selected_hybrid_discovery_route_uses_winner_and_attempt_evidence(
    candidate_source, candidate_sources, llm_attempts, llm_mode, expected_route
):
    from types import SimpleNamespace
    from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
        _attach_selected_route_provenance,
    )

    candidate_attempts = [
        (SimpleNamespace(source=source), {}) for source in candidate_sources
    ]
    result = _attach_selected_route_provenance(
        {"candidate_source": candidate_source},
        candidate_attempts,
        llm_attempts,
        llm_mode,
    )
    assert result["selected_route"] == expected_route
    assert result["selected_candidate_source"] == candidate_source
    assert result["pysr_search_used"] is ("pysr_search" in candidate_sources)

def test_raw_component_prediction_record_preserves_values_and_digest():
    values = np.array([1.25, -2.0, 3.5], dtype=float)
    record = _prediction_component_record(values, "unit_test")
    assert record["available"] is True
    assert record["values"] == [1.25, -2.0, 3.5]
    assert record["row_count"] == 3
    assert len(record["sha256"]) == 64


def test_raw_component_prediction_record_marks_unavailable_without_fabrication():
    record = _prediction_component_record(None, "unit_test")
    assert record["available"] is False
    assert record["values"] is None
    assert record["sha256"] is None


def test_raw_component_prediction_record_rejects_nonfinite_values():
    with pytest.raises(ValueError, match="finite"):
        _prediction_component_record(np.array([1.0, np.nan]), "unit_test")


def test_frozen_predictor_resolves_physical_constants_but_variables_win():
    import numpy as np
    from hypatiax.experiments.benchmarks.exp2_extrapolation_core import build_symbolic_fit_predictor

    # Pilot 50532324676 (quantum): replay failed with "Unknown expression name: h"/"q_e".
    state = {"input_feature_count": 1, "x_scales": [1.0], "y_std": 1.0, "feature_names": ["f"],
             "gm_pairs": [], "ratio_pairs": []}
    pred = build_symbolic_fit_predictor("h*f", ["f"], state)
    f = np.array([[1.0e14], [2.0e14]])
    assert np.allclose(pred(f), 6.62607015e-34 * f[:, 0], rtol=1e-12)
    pred2 = build_symbolic_fit_predictor("q_e*f", ["f"], state)
    assert np.allclose(pred2(f), 1.602176634e-19 * f[:, 0], rtol=1e-12)

    # A dataset variable named like a constant is not replaced.
    state_k = dict(state, feature_names=["k"])
    pred3 = build_symbolic_fit_predictor("2*k", ["k"], state_k)
    assert np.allclose(pred3(np.array([[3.0]])), [6.0])


def test_protocol_method_telemetry_has_explicit_unavailable_reasons_and_verified_replay():
    """Audit adapter-boundary telemetry without changing scientific selection."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    source = (
        root / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"
    ).read_text(encoding="utf-8")

    # Each route label is derived from a backend decision/selected_route, never
    # from aggregate metrics. Missing evidence remains explicitly unclassified.
    assert '"backend_decision_missing_or_unrecognized"' in source
    assert '"selected_route_missing_or_unrecognized"' in source
    assert '"backend_does_not_expose_acceptance_event"' in source

    # Raw vectors are retained only from actual predictor/formula replay and
    # carry a row-alignment + finite-value gate before hashing.
    assert '"symbolic_engine_fit_replay"' in source
    assert '"llm_formula_replay"' in source
    assert '"no_verified_row_aligned_component_predictor_available"' in source
    assert '"validated_formula_replay_unavailable_or_not_row_aligned"' in source
    assert '"symbolic_predictor_callable_not_retained"' in source


def test_selected_predictor_replay_failure_is_distinguished_from_r2_rejection():
    """Replay exceptions remain auditable and are not mislabeled as low R2."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    source = (
        root / "hypatiax/tools/symbolic/hybrid_system_v50_2.py"
    ).read_text(encoding="utf-8")
    assert '"failure_stage": "selected_candidate_predictor_replay"' in source
    assert '"error_type": type(_diagnostic_exc).__name__' in source
    assert '"candidate_id": best_result.get("candidate_id")' in source
    assert '"selected_candidate_formula_sha256"' in source
    assert "SELECTED_CANDIDATE_PREDICTOR_REPLAY_FAILED:" in source
    assert '_failure_stage = (' in source
    assert '"final_training_acceptance"' in source


def test_runner_formula_evaluator_accepts_bare_asin_alias():
    X = np.array([[0.2], [0.5], [-0.4]], dtype=float)
    predicted = _runner_eval_formula("asin(x)", X, ["x"])
    np.testing.assert_allclose(predicted, np.arcsin(X[:, 0]))


def test_selected_candidate_route_evidence_uses_report_selected_candidate_id():
    from hypatiax.experiments.benchmarks.run_comparative_suite_benchmark_v2 import (
        _selected_candidate_route_evidence,
        _classify_hybrid_discovery_route,
    )

    report = {
        "status": "accepted",
        "selected_candidate_id": "winner",
        "candidates": [
            {"candidate_id": "other", "source": "llm_proposal", "eligible": True},
            {"candidate_id": "winner", "source": "pysr_search", "eligible": True},
        ],
    }
    source, pysr_search_used = _selected_candidate_route_evidence(report)
    assert source == "pysr_search"
    assert pysr_search_used is True
    route = _classify_hybrid_discovery_route({
        "selected_route": "pysr_only_or_llm_unavailable",
        "llm_mode_active": "none",
        "pysr_search_used": pysr_search_used,
    })
    assert route["method_path"] == "pysr_only"
    assert route["pysr_selected"] is True


def test_selected_candidate_route_evidence_fails_closed_on_ambiguous_or_unknown_reports():
    from hypatiax.experiments.benchmarks.run_comparative_suite_benchmark_v2 import (
        _selected_candidate_route_evidence,
    )

    duplicate = {
        "status": "accepted",
        "selected_candidate_id": "winner",
        "candidates": [
            {"candidate_id": "winner", "source": "pysr_search"},
            {"candidate_id": "winner", "source": "llm_proposal", "eligible": True},
        ],
    }
    assert _selected_candidate_route_evidence(duplicate) == (None, None)

    unknown_source = {
        "status": "accepted",
        "selected_candidate_id": "winner",
        "candidates": [{"candidate_id": "winner", "source": "domain_template", "eligible": True}],
    }
    assert _selected_candidate_route_evidence(unknown_source) == (None, None)

    provisional = {
        "status": "provisional",
        "selected_candidate_id": "winner",
        "candidates": [{"candidate_id": "winner", "source": "pysr_search"}],
    }
    assert _selected_candidate_route_evidence(provisional) == (None, None)


def test_exp2_subprocess_worker_imports_route_evidence_resolver():
    from hypatiax.experiments.benchmarks.run_comparative_suite_benchmark_v2 import (
        _SUBPROCESS_WORKER,
    )

    assert "selected_candidate_route_evidence as _selected_candidate_route_evidence" in _SUBPROCESS_WORKER


def test_exp2_adapter_uses_selected_discovery_report_as_route_evidence():
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    source = (
        root / "hypatiax/experiments/benchmarks/run_comparative_suite_benchmark_v2.py"
    ).read_text(encoding="utf-8")
    assert "_selected_candidate_route_evidence(_selected_discovery_report)" in source
    assert "or _report_candidate_source" in source
    assert "else _report_pysr_search_used" in source



def test_exp2_hds_nested_structure_gate_cannot_be_downgraded():
    settings = {
        "n_splits": 3,
        "nested_structure_evidence": {
            "enabled": True,
            "require_for_selection": True,
            "minimum_recurrence": 2,
        },
    }
    resolved = _require_exp2_hds_nested_selection_gate(settings)
    assert resolved["n_splits"] == 3
    assert resolved["nested_structure_evidence"]["enabled"] is True
    assert resolved["nested_structure_evidence"]["require_for_selection"] is True
    assert resolved["nested_structure_evidence"]["minimum_recurrence"] == 2


@pytest.mark.parametrize(
    "nested, message",
    [
        ({"enabled": False, "require_for_selection": True}, "search to be enabled"),
        ({"enabled": True, "require_for_selection": False}, "for candidate selection"),
        (True, None),
        (False, "enabled mapping"),
        (None, "enabled mapping"),
    ],
)
def test_exp2_hds_nested_structure_gate_rejects_audit_only_or_missing_config(
    nested, message
):
    if nested is True:
        resolved = _require_exp2_hds_nested_selection_gate(
            {"nested_structure_evidence": nested}
        )
        assert resolved["nested_structure_evidence"]["require_for_selection"] is True
        return
    with pytest.raises(ValueError, match=message):
        _require_exp2_hds_nested_selection_gate(
            {"nested_structure_evidence": nested}
        )
