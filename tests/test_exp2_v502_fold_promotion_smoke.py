"""Isolated, deterministic smoke test for the v50.2 fold-promotion repair.

This exercises promotion extraction, composed-candidate handoff, and
restricted symbolic replay without PySR, Julia, an LLM API, or benchmark data.
"""
from __future__ import annotations

from types import MappingProxyType

import numpy as np
import sympy as sp

from hypatiax.tools.symbolic.hybrid_fold_search import (
    build_fold_promotion_candidate_result,
    extract_identity_safe_fold_promotions,
)
from hypatiax.tools.symbolic.expression_tree_composition import (
    compose_fold_subtree_candidates,
)
from hypatiax.tools.symbolic.hybrid_system_v50_2 import (
    _predict_selected_fit_space_candidate,
    selected_candidate_uses_identity_raw_space,
)
from hypatiax.tools.symbolic.symbolic_engine import SymbolicEngineWithLLM


def test_v502_fold_promotion_preserves_transform_contract_through_replay():
    state = {
        "input_feature_count": 2,
        "x_scales": [1.0, 1.0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "reciprocal_indices": [],
        "y_std": 1.0,
        "feature_names": ["x0", "V"],
    }
    fold_searches = [
        {
            "fit_expression": "x0 * V",
            "fit_variable_names": ["x0", "V"],
            "fit_transform_state": state,
            "outer_x_log_flags": [False, False],
            "outer_y_log": False,
            "seed": 42,
            "repeat": 0,
            "fold": fold,
            "fit_rows": 64,
            "validation_rows": 16,
        }
        for fold in range(3)
    ]

    promotions = extract_identity_safe_fold_promotions(
        fold_searches, ["x0", "V"]
    )
    assert len(promotions) == 1
    promotion = promotions[0]
    assert promotion["fit_transform_state"] == state
    assert promotion["fit_transform_state"] is not state
    assert promotion["fit_variable_names"] == ["x0", "V"]
    assert promotion["outer_x_log_flags"] == [False, False]
    assert promotion["outer_y_log"] is False
    assert promotion["recurrence_count"] == 3
    assert promotion["far_test_data_used"] is False

    composed = compose_fold_subtree_candidates(
        promotions,
        ["x0", "V"],
        minimum_subtree_recurrence=2,
        max_candidates=32,
    )
    x0, V = sp.symbols("x0 V", real=True)
    expected_structure = (x0 * V) ** 2
    candidate = next(
        item
        for item in composed
        if sp.simplify(
            sp.sympify(
                item["fit_expression"],
                locals={"x0": x0, "V": V},
            ) / expected_structure - 1
        ) == 0
    )
    assert candidate["fit_variable_names"] == ["x0", "V"]
    assert candidate["fit_transform_state"] == state
    assert candidate["fit_transform_state"] is not promotion["fit_transform_state"]
    assert candidate["far_test_data_used"] is False

    # Exercise the exact packaging helper used by HybridDiscoverySystem v50.2
    # before the promoted candidate is appended to the candidate-attempt pool.
    promotion_result = build_fold_promotion_candidate_result(
        candidate, seed=42, search_strategy="fold_subtree_composed"
    )
    assert promotion_result["fit_expression"] == candidate["fit_expression"]
    assert promotion_result["fit_variable_names"] == ["x0", "V"]
    assert promotion_result["fit_transform_state"] == state
    assert promotion_result["fit_transform_state"] is not candidate["fit_transform_state"]
    assert promotion_result["outer_x_log_flags"] == [False, False]
    assert promotion_result["outer_y_log"] is False
    assert promotion_result["fold_local_promotion"]["far_test_data_used"] is False

    # Replay only the selected symbolic expression on deterministic synthetic
    # data. No far/test observations participate in promotion or selection.
    X_replay = np.array([[2.5, 2.2], [5.5, 4.2]])
    expected = (X_replay[:, 0] * X_replay[:, 1]) ** 2

    # Use the production frozen-fit-space replay path. The generic coefficient
    # refitter does not consume fit_transform_state and therefore cannot test
    # the handoff repaired in HybridDiscoverySystem v50.2.
    engine = object.__new__(SymbolicEngineWithLLM)
    prediction, replay_audit = _predict_selected_fit_space_candidate(
        engine,
        promotion_result,
        X_replay,
        ["x0", "V"],
        x_log_flags=[False, False],
        y_log=False,
    )
    assert replay_audit["status"] == "frozen_fit_transform_replay"
    assert replay_audit["x_scales"] == [1.0, 1.0]
    np.testing.assert_allclose(prediction, expected, rtol=1e-12, atol=1e-12)


def test_identity_raw_promotion_uses_raw_fold_coordinates_and_refits_scale():
    from hypatiax.tools.symbolic.training_validation import (
        evaluate_engine_candidate_on_training_folds,
        make_training_folds,
        make_symbolic_refit_predictor,
    )

    X = np.column_stack((
        np.linspace(0.001, 0.01, 120),
        np.linspace(10.0, 1000.0, 120),
    ))
    y = 0.5 * X[:, 0] * X[:, 1] ** 2
    folds = make_training_folds(
        len(y), n_splits=3, n_repeats=1,
        validation_fraction=0.2, seed=42,
        strategy="expanding_window",
    )
    expression = "1.0 * x0 * V**2"
    summary = evaluate_engine_candidate_on_training_folds(
        expression, ["x0", "V"], ["x0", "V"], X, y, folds,
        minimum_valid_folds=3, identity_raw_space=True,
    )
    assert summary.valid_fold_count == 3
    assert summary.mean_normalized_rmse < 1e-8

    # Final coefficient fitting occurs only after the candidate has been
    # selected; it uses all training rows and never sees far-region rows.
    refit = make_symbolic_refit_predictor(expression, ["x0", "V"])
    prediction, fitted_expression = refit(X, y, X)
    np.testing.assert_allclose(prediction, y, rtol=1e-8, atol=1e-8)
    assert "0.5" in fitted_expression or "0.500" in fitted_expression


def test_identity_raw_promotion_replay_ignores_inherited_engine_transforms():
    from hypatiax.experiments.benchmarks.exp2_extrapolation_core import (
        build_symbolic_fit_predictor,
    )

    engine = object.__new__(SymbolicEngineWithLLM)
    X = np.array([[0.002, 20.0], [0.004, 40.0], [0.008, 80.0]])
    expected = 0.5 * X[:, 0] * X[:, 1] ** 2
    candidate = {
        "fit_expression": "0.5 * x0 * V**2",
        "fit_variable_names": ["x0", "V"],
        # This inherited source-engine state is deliberately non-identity.
        # The explicit identity-raw contract must take precedence over it.
        "fit_transform_state": {
            "input_feature_count": 2,
            "x_scales": [1000.0, 0.01],
            "y_std": 1e20,
            "feature_names": ["x0", "V"],
        },
    }
    worker_prediction, worker_audit = _predict_selected_fit_space_candidate(
        engine, candidate, X, ["x0", "V"], identity_raw_space=True,
    )
    np.testing.assert_allclose(worker_prediction, expected, rtol=1e-12, atol=1e-12)
    assert worker_audit["status"] == "identity_raw_space_replay"

    parent_predictor = build_symbolic_fit_predictor(
        candidate["fit_expression"],
        candidate["fit_variable_names"],
        candidate["fit_transform_state"],
        identity_raw_space=True,
    )
    parent_prediction = parent_predictor(X)
    np.testing.assert_allclose(parent_prediction, expected, rtol=1e-12, atol=1e-12)



def test_subprocess_handoff_resolves_identity_raw_contract_by_selected_candidate_id():
    report = {
        "selected_candidate_id": "candidate-raw",
        "candidates": [
            {
                "candidate_id": "candidate-other",
                "metrics": {
                    "fold_local_promotion": {
                        "promotion_contract": "identity_raw_space_v1"
                    }
                },
            },
            {
                "candidate_id": "candidate-raw",
                "metrics": {
                    "fold_local_promotion": {
                        "promotion_contract": "identity_raw_space_v1"
                    }
                },
            },
        ],
    }
    assert selected_candidate_uses_identity_raw_space(report) is True
    assert selected_candidate_uses_identity_raw_space(
        report, "candidate-other"
    ) is True
    assert selected_candidate_uses_identity_raw_space(
        report, "missing-candidate"
    ) is False

    report["candidates"][1]["metrics"]["fold_local_promotion"][
        "promotion_contract"
    ] = "frozen_fit_transform_v1"
    assert selected_candidate_uses_identity_raw_space(report) is False
    assert selected_candidate_uses_identity_raw_space(
        {"selected_candidate_id": "x", "candidates": []}
    ) is False


def test_parent_worker_predictor_handoff_honors_identity_raw_contract():
    from hypatiax.experiments.benchmarks.exp2_extrapolation_core import (
        build_symbolic_fit_predictor_from_worker_result,
    )

    X = np.array([[0.002, 20.0], [0.004, 40.0], [0.008, 80.0]])
    expected = 0.5 * X[:, 0] * X[:, 1] ** 2
    worker_result = {
        "fit_expression": "0.5 * x0 * V**2",
        "fit_variable_names": ["x0", "V"],
        # Deliberately conflicting inherited transforms: identity-raw must win.
        "fit_transform_state": {
            "input_feature_count": 2,
            "x_scales": [1000.0, 0.01],
            "y_std": 1e20,
            "feature_names": ["x0", "V"],
        },
        "x_log_flags": [True, True],
        "y_log": True,
        "identity_raw_space": True,
    }
    predictor, audit = build_symbolic_fit_predictor_from_worker_result(worker_result)
    np.testing.assert_allclose(predictor(X), expected, rtol=1e-12, atol=1e-12)
    assert audit == {
        "status": "identity_raw_space_replay",
        "identity_raw_space": True,
    }

    worker_result["identity_raw_space"] = False
    _, ordinary_audit = build_symbolic_fit_predictor_from_worker_result(worker_result)
    assert ordinary_audit["status"] == "frozen_fit_transform_replay"


def test_versioned_fitted_model_contract_drives_worker_prediction_replay():
    from hypatiax.experiments.benchmarks.exp2_extrapolation_core import (
        build_symbolic_fit_predictor_from_worker_result,
    )
    from hypatiax.tools.symbolic.fitted_model_contract import FittedSymbolicModel

    X = np.array([[2.5, 2.2], [5.5, 4.2]])
    expected = (X[:, 0] * X[:, 1]) ** 2
    model = FittedSymbolicModel(
        expression="(x0 * V)**2",
        input_variable_names=("x0", "V"),
        expression_variable_names=("x0", "V"),
        input_transform={
            "identity_raw_space": False,
            "x_log_flags": [False, False],
            "fit_transform_state": {
                "input_feature_count": 2,
                "x_scales": [1.0, 1.0],
                "gm_pairs": [],
                "ratio_pairs": [],
                "reciprocal_indices": [],
                "feature_names": ["x0", "V"],
            },
        },
        output_transform={"y_std": 1.0, "y_log": False},
        expression_space="transformed_input",
        output_space="raw_output",
        candidate_id="candidate-parity",
        engine={"name": "test"},
    )
    worker_result = {
        "fitted_symbolic_model": model.to_dict(),
        "variable_names": ["x0", "V"],
    }
    predictor, audit = build_symbolic_fit_predictor_from_worker_result(worker_result)
    np.testing.assert_allclose(predictor(X), expected, rtol=1e-12, atol=1e-12)
    assert audit["model_id"] == model.model_id
    assert audit["contract_version"] == "1.0"

    # Old artifacts still reconstruct through the compatibility envelope.
    legacy_result = {
        "fit_expression": "(x0 * V)**2",
        "fit_variable_names": ["x0", "V"],
        "fit_transform_state": MappingProxyType({
            **model.input_transform["fit_transform_state"],
            "y_std": model.output_transform["y_std"],
        }),
        "x_log_flags": [False, False],
        "y_log": False,
    }
    legacy_predictor, legacy_audit = build_symbolic_fit_predictor_from_worker_result(
        legacy_result
    )
    np.testing.assert_allclose(legacy_predictor(X), expected, rtol=1e-12, atol=1e-12)
    assert "contract_version" not in legacy_audit


def test_versioned_fitted_model_contract_rejects_inconsistent_prediction_space():
    from hypatiax.experiments.benchmarks.exp2_extrapolation_core import (
        build_symbolic_fit_predictor_from_worker_result,
    )
    from hypatiax.tools.symbolic.fitted_model_contract import FittedSymbolicModel

    model = FittedSymbolicModel(
        expression="x0 * V",
        input_variable_names=("x0", "V"),
        expression_variable_names=("x0", "V"),
        input_transform={"identity_raw_space": True, "x_log_flags": [False, False],
                         "fit_transform_state": {}},
        expression_space="transformed_input",
        output_space="raw_output",
    )
    with np.testing.assert_raises_regex(ValueError, "expression_space"):
        build_symbolic_fit_predictor_from_worker_result(
            {"fitted_symbolic_model": model.to_dict(), "variable_names": ["x0", "V"]}
        )
