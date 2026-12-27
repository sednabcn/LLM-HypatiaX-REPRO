"""Offline regression coverage for training-only repeated validation."""
import numpy as np
import pytest

from hypatiax.tools.symbolic.training_validation import (
    TrainingFold,
    evaluate_candidate_on_training_folds,
    evaluate_symbolic_candidate_on_training_folds,
    expression_stability,
    make_training_folds,
)


def test_repeated_random_folds_are_seed_deterministic_and_disjoint():
    first = make_training_folds(30, n_splits=4, n_repeats=2, seed=19)
    second = make_training_folds(30, n_splits=4, n_repeats=2, seed=19)
    assert first == second
    for fold in first:
        assert set(fold.train_indices).isdisjoint(fold.validation_indices)
        assert set(fold.train_indices) | set(fold.validation_indices) == set(range(30))


def test_blocked_folds_hold_out_contiguous_ranges():
    folds = make_training_folds(
        20, n_splits=4, n_repeats=1, strategy="blocked"
    )
    for fold in folds:
        validation = list(fold.validation_indices)
        assert validation == list(range(validation[0], validation[-1] + 1))
        assert len(validation) == 4


def test_expanding_window_folds_validate_successive_higher_ranges_without_future_rows():
    folds = make_training_folds(
        160,
        n_splits=3,
        n_repeats=1,
        validation_fraction=0.2,
        strategy="expanding_window",
    )
    assert [len(fold.train_indices) for fold in folds] == [64, 96, 128]
    assert [fold.validation_indices[0] for fold in folds] == [64, 96, 128]
    for fold in folds:
        start = fold.validation_indices[0]
        assert fold.train_indices == tuple(range(start))
        assert fold.validation_indices == tuple(range(start, start + 32))
        assert max(fold.train_indices) < min(fold.validation_indices)
        assert set(fold.train_indices).isdisjoint(fold.validation_indices)


def test_exp2_64_row_expanding_windows_are_three_disjoint_forward_folds():
    # The far-holdout experiment supplies 64 rows to the v50.2 discovery
    # worker. A 0.2 fraction rounds to 13 rows and makes the three generated
    # windows overlap by one row; 0.18 gives 12-row windows at starts 26, 39,
    # and 52, preserving all three forward-only folds without overlap.
    folds = make_training_folds(
        64,
        n_splits=3,
        n_repeats=1,
        validation_fraction=0.18,
        strategy="expanding_window",
    )
    assert [len(fold.train_indices) for fold in folds] == [26, 39, 52]
    assert [len(fold.validation_indices) for fold in folds] == [12, 12, 12]
    assert [fold.validation_indices[0] for fold in folds] == [26, 39, 52]
    for fold in folds:
        assert fold.train_indices == tuple(range(fold.validation_indices[0]))
        assert max(fold.train_indices) < min(fold.validation_indices)
        assert set(fold.train_indices).isdisjoint(fold.validation_indices)
    for previous, current in zip(folds, folds[1:]):
        assert set(previous.validation_indices).isdisjoint(current.validation_indices)


def test_expanding_window_folds_are_accepted_by_shared_candidate_evaluator():
    X = np.arange(160, dtype=float).reshape(-1, 1)
    y = 2.0 * X[:, 0] + 3.0
    folds = make_training_folds(
        160, n_splits=3, n_repeats=1,
        validation_fraction=0.2, strategy="expanding_window",
    )
    observed = []

    def predictor(X_fit, y_fit, X_validation):
        observed.append((len(X_fit), len(X_validation), float(X_fit[-1, 0])))
        return 2.0 * X_validation[:, 0] + 3.0

    summary = evaluate_candidate_on_training_folds(
        "2*x + 3", predictor, X, y, folds, minimum_valid_folds=3,
    )
    assert summary.valid_fold_count == 3
    assert summary.failed_fold_count == 0
    assert [item.validation_size for item in summary.fold_metrics] == [32, 32, 32]
    assert [(fit, valid) for fit, valid, _ in observed] == [(64, 32), (96, 32), (128, 32)]
    assert [last for _, _, last in observed] == [63.0, 95.0, 127.0]
    assert summary.mean_rmse == pytest.approx(0.0)


def test_expanding_window_evaluator_rejects_nonprefix_or_noncontiguous_folds():
    X = np.arange(20, dtype=float).reshape(-1, 1)
    y = X[:, 0]
    malformed = TrainingFold(
        repeat=0, fold=0,
        train_indices=tuple(range(5, 10)),
        validation_indices=tuple(range(10, 14)),
        strategy="expanding_window",
    )
    with pytest.raises(ValueError, match="chronological prefix"):
        evaluate_candidate_on_training_folds(
            "x", lambda X_fit, y_fit, X_valid: X_valid[:, 0],
            X, y, (malformed,), minimum_valid_folds=1,
        )


def test_expanding_window_requires_nonoverlapping_windows_and_one_repeat():
    with pytest.raises(ValueError, match="n_repeats=1"):
        make_training_folds(160, n_splits=3, n_repeats=2, strategy="expanding_window")
    with pytest.raises(ValueError, match="must not overlap"):
        make_training_folds(
            20, n_splits=4, n_repeats=1,
            validation_fraction=0.2, strategy="expanding_window",
        )


def test_fold_metrics_are_aggregated_using_training_target_scale():
    X = np.arange(40, dtype=float).reshape(20, 2)
    y = X[:, 0] * 0.5 + 2.0
    folds = make_training_folds(20, n_splits=4, n_repeats=2, seed=7)
    # Fixed candidate predictor is intentionally simple; the test validates
    # fold aggregation and that normalized error uses each fitting partition.
    summary = evaluate_candidate_on_training_folds(
        "0.5*x", lambda X_fit, y_fit, X_valid: 0.5 * X_valid[:, 0] + 2.25,
        X, y, folds,
    )
    assert summary.valid_fold_count == len(folds)
    assert summary.failed_fold_count == 0
    assert summary.mean_rmse == pytest.approx(0.25)
    assert summary.worst_fold_rmse == pytest.approx(0.25)
    assert summary.mean_normalized_rmse is not None


def test_invalid_prediction_is_counted_and_insufficient_evidence_fails_closed():
    X = np.arange(24, dtype=float).reshape(12, 2)
    y = np.arange(12, dtype=float)
    folds = make_training_folds(12, n_splits=3, n_repeats=1)
    with pytest.raises(ValueError, match="insufficient valid training folds"):
        evaluate_candidate_on_training_folds(
            "x", lambda X_fit, y_fit, X_valid: np.full(len(X_valid), np.nan),
            X, y, folds, minimum_valid_folds=2,
        )


def test_expression_stability_is_auditable_and_does_not_claim_equivalence():
    result = expression_stability(["x ^ 2", "x**2", "x + 1"])
    assert result["expression_count"] == 3
    assert result["unique_expression_count"] == 2
    assert result["dominant_fraction"] == pytest.approx(2 / 3)
    assert "symbolic equivalence" not in result["normalization"]


def test_symbolic_candidate_refits_float_coefficients_inside_each_fold():
    X = np.linspace(1.0, 10.0, 40).reshape(-1, 1)
    y = 3.0 * X[:, 0]
    folds = make_training_folds(40, n_splits=4, n_repeats=2, seed=11)
    summary = evaluate_symbolic_candidate_on_training_folds(
        "2.0*x", ["x"], X, y, folds, max_nfev=100
    )
    assert summary.valid_fold_count == len(folds)
    assert summary.failed_fold_count == 0
    assert summary.mean_rmse < 1e-5
    assert all(item.fitted_expression is not None for item in summary.fold_metrics)


def test_symbolic_refit_uses_restricted_expression_parser():
    X = np.arange(20, dtype=float).reshape(-1, 1)
    y = X[:, 0]
    folds = make_training_folds(20, n_splits=2, n_repeats=1, seed=3)
    with pytest.raises(ValueError):
        evaluate_symbolic_candidate_on_training_folds(
            "__import__('os')", ["x"], X, y, folds
        )


def test_fold_fitted_expressions_can_be_summarized_for_stability():
    X = np.linspace(1.0, 8.0, 24).reshape(-1, 1)
    y = 4.0 * X[:, 0]
    folds = make_training_folds(24, n_splits=3, n_repeats=2, seed=5)
    summary = evaluate_symbolic_candidate_on_training_folds(
        "1.0*x", ["x"], X, y, folds
    )
    stability = expression_stability([
        item.fitted_expression for item in summary.fold_metrics
        if item.fitted_expression is not None
    ])
    assert stability["status"] == "measured"
    assert stability["expression_count"] == len(folds)


def test_fold_preprocessor_learns_log_flags_and_scales_from_fit_rows_only():
    from hypatiax.tools.symbolic.training_validation import FoldFeaturePreprocessor

    X_fit = np.array([
        [1e2, 2.0],
        [1e4, 4.0],
        [1e6, 6.0],
        [1e8, 8.0],
    ])
    preprocessor = FoldFeaturePreprocessor(["wide", "ordinary"])
    X_fit_transformed = preprocessor.fit_transform(X_fit)
    state_before = preprocessor.audit_state()

    # The validation extreme is transformed with frozen fitting-row state.
    X_validation = preprocessor.transform(np.array([[1e12, 10.0]]))
    state_after = preprocessor.audit_state()

    assert state_before == state_after
    assert state_before["fit_scope"] == "fold_fitting_rows_only"
    assert state_before["signed_log_columns"] == ["wide"]
    assert X_fit_transformed.shape == X_fit.shape
    assert X_validation.shape == (1, 2)


def test_fold_preprocessor_preserves_deterministic_raw_feature_schema():
    from hypatiax.tools.symbolic.training_validation import FoldFeaturePreprocessor

    X_fit = np.array([[1.0, 10.0], [2.0, 20.0], [3.0, 30.0]])
    first = FoldFeaturePreprocessor(["mass", "distance"])
    second = FoldFeaturePreprocessor(["mass", "distance"])

    first_out = first.fit_transform(X_fit)
    second_out = second.fit_transform(X_fit)

    assert first.get_feature_names_out() == ("mass", "distance")
    assert first.get_feature_names_out() == second.get_feature_names_out()
    np.testing.assert_allclose(first_out, second_out)


def test_fold_preprocessor_rejects_schema_mismatch_and_unfitted_transform():
    from hypatiax.tools.symbolic.training_validation import FoldFeaturePreprocessor

    preprocessor = FoldFeaturePreprocessor(["x"])
    with pytest.raises(RuntimeError, match="must be fitted"):
        preprocessor.transform(np.ones((2, 1)))
    preprocessor.fit(np.array([[1.0], [2.0]]))
    with pytest.raises(ValueError, match="feature schema"):
        preprocessor.transform(np.ones((2, 2)))


def test_fold_feature_pipeline_selects_engineered_features_from_fit_rows_only():
    from hypatiax.tools.symbolic.training_validation import FoldFeaturePipeline

    X_fit = np.array([
        [1.0, 2.0, 5.0],
        [2.0, 2.5, 7.0],
        [4.0, 3.0, 11.0],
        [8.0, 3.5, 13.0],
        [16.0, 4.0, 17.0],
    ])
    pipeline = FoldFeaturePipeline(
        ["a", "b", "c"],
        include_geometric_means=True,
        include_ratios=True,
        max_ratio_features=2,
    )
    X_fit_augmented = pipeline.fit_transform(X_fit)
    audit_before = pipeline.audit_state()
    X_validation = pipeline.transform(np.array([[1e6, 5.0, 19.0]]))
    audit_after = pipeline.audit_state()

    assert audit_before == audit_after
    assert audit_before["fit_scope"] == "fold_fitting_rows_only"
    assert audit_before["validation_used_for_plan_selection"] is False
    assert len(pipeline.plan_.geometric_mean_pairs) == 3
    assert len(pipeline.plan_.ratio_pairs) == 2
    assert X_fit_augmented.shape[1] == len(pipeline.get_feature_names_out())
    assert X_validation.shape[1] == X_fit_augmented.shape[1]


def test_fold_feature_pipeline_fails_closed_when_derived_feature_leaves_domain():
    from hypatiax.tools.symbolic.training_validation import FoldFeaturePipeline

    X_fit = np.array([[1.0, 2.0], [2.0, 3.0], [3.0, 4.0]])
    pipeline = FoldFeaturePipeline(
        ["a", "b"], include_geometric_means=True, include_ratios=True
    ).fit(X_fit)
    with pytest.raises(ValueError, match="left its positive domain"):
        pipeline.transform(np.array([[0.0, 2.0]]))


def test_fold_target_scaler_fits_on_training_targets_and_inverts_predictions():
    from hypatiax.tools.symbolic.training_validation import FoldTargetScaler

    y_fit = np.array([1e-8, 2e-8, 3e-8, 4e-8])
    scaler = FoldTargetScaler()
    y_scaled = scaler.fit_transform(y_fit)
    state_before = scaler.audit_state()
    y_validation_scaled = scaler.transform(np.array([5e-8]))
    y_validation = scaler.inverse_transform(y_validation_scaled)

    assert state_before == scaler.audit_state()
    assert state_before["fit_scope"] == "fold_fitting_targets_only"
    assert state_before["scale"] == pytest.approx(np.std(y_fit))
    np.testing.assert_allclose(y_scaled * state_before["scale"], y_fit)
    np.testing.assert_allclose(y_validation, np.array([5e-8]))


def test_preprocessed_symbolic_validation_refits_with_fold_local_feature_and_target_plans():
    from hypatiax.tools.symbolic.training_validation import (
        evaluate_preprocessed_symbolic_candidate_on_training_folds,
    )

    X = np.linspace(1.0, 8.0, 40).reshape(-1, 1)
    y = 3e-8 * X[:, 0]
    folds = make_training_folds(40, n_splits=4, n_repeats=2, seed=17)
    summary = evaluate_preprocessed_symbolic_candidate_on_training_folds(
        "2.0*x", ["x"], ["x"], X, y, folds, max_nfev=100
    )
    assert summary.valid_fold_count == len(folds)
    assert summary.failed_fold_count == 0
    assert summary.mean_rmse < 1e-12


def test_preprocessed_symbolic_validation_supports_fold_local_geometric_mean_schema():
    from hypatiax.tools.symbolic.training_validation import (
        evaluate_preprocessed_symbolic_candidate_on_training_folds,
    )

    a = np.linspace(1.0, 5.0, 40)
    b = np.linspace(2.0, 8.0, 40)
    X = np.column_stack([a, b])
    y = 2.5 * np.sqrt(a * b)
    folds = make_training_folds(40, n_splits=4, n_repeats=1, seed=9)
    summary = evaluate_preprocessed_symbolic_candidate_on_training_folds(
        "1.0*gm_a_b", ["a", "b", "gm_a_b"], ["a", "b"], X, y, folds,
        include_geometric_means=True, max_nfev=100,
    )
    assert summary.valid_fold_count == len(folds)
    assert summary.failed_fold_count == 0
    assert summary.mean_rmse < 1e-8



def test_failed_fold_details_are_preserved_when_minimum_evidence_is_not_met():
    X = np.arange(24, dtype=float).reshape(12, 2)
    y = np.arange(12, dtype=float)
    folds = make_training_folds(12, n_splits=3, n_repeats=1)

    def predictor(X_fit, y_fit, X_validation):
        if X_fit.shape[0] % 2:
            raise FloatingPointError("domain produced non-finite values")
        return np.full(len(X_validation), np.nan)

    with pytest.raises(ValueError, match="insufficient valid training folds") as caught:
        evaluate_candidate_on_training_folds(
            "x", predictor, X, y, folds, minimum_valid_folds=3,
        )
    assert len(caught.value.failures) == 3
    assert all(item["exception_type"] == "ValueError" for item in caught.value.failures)
    assert all(item["message"] == "predictor returned invalid or non-finite values" for item in caught.value.failures)
