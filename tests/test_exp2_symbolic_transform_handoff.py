import numpy as np
import pytest

from hypatiax.experiments.benchmarks.exp2_extrapolation_core import (
    build_symbolic_fit_predictor,
)


def test_symbolic_predictor_replays_extreme_input_and_target_scaling():
    state = {
        "input_feature_count": 2,
        "x_scales": [1.0e-23, 1.0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "reciprocal_indices": [],
        "y_std": 5.0,
        "feature_names": ["mu", "B"],
    }
    predictor = build_symbolic_fit_predictor(
        "mu * B",
        ["mu", "B"],
        state,
    )

    raw = np.array([
        [1.0e-23, 2.0],
        [2.0e-23, 4.0],
        [3.0e-23, 6.0],
    ])
    expected = np.array([10.0, 40.0, 90.0])
    np.testing.assert_allclose(predictor(raw), expected, rtol=1e-12, atol=0.0)


def test_symbolic_predictor_replays_engineered_features_in_fit_order():
    state = {
        "input_feature_count": 2,
        "x_scales": [2.0, 4.0],
        "reciprocal_indices": [0],
        "gm_pairs": [[0, 1]],
        "ratio_pairs": [[0, 1]],
        "y_std": 3.0,
        "feature_names": ["a", "b", "inv_a", "gm_ab", "ratio_ab"],
    }
    predictor = build_symbolic_fit_predictor(
        "a + b + inv_a + gm_ab + ratio_ab",
        state["feature_names"],
        state,
    )

    raw = np.array([[4.0, 16.0], [8.0, 36.0]])
    transformed = np.array([
        [2.0, 4.0, 0.5, np.sqrt(8.0), 0.5],
        [4.0, 9.0, 0.25, 6.0, 4.0 / 9.0],
    ])
    expected = 3.0 * transformed.sum(axis=1)
    np.testing.assert_allclose(predictor(raw), expected, rtol=1e-12, atol=1e-12)


def test_symbolic_predictor_fails_closed_on_schema_mismatch():
    state = {
        "input_feature_count": 1,
        "x_scales": [1.0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "reciprocal_indices": [],
        "y_std": 1.0,
        "feature_names": ["different_name"],
    }
    with pytest.raises(ValueError, match="does not match"):
        build_symbolic_fit_predictor("x", ["x"], state)


def test_symbolic_predictor_replays_outer_signed_log_x_and_y_transforms():
    state = {
        "input_feature_count": 1,
        "x_scales": [1.0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "reciprocal_indices": [],
        "y_std": 1.0,
        "feature_names": ["x"],
    }
    predictor = build_symbolic_fit_predictor(
        "0.2*x",
        ["x"],
        state,
        x_log_flags=[True],
        y_log=True,
    )

    raw = np.array([[0.0], [1.0], [9.0], [99.0]])
    expected = np.power(raw[:, 0] + 1.0, 0.2) - 1.0
    np.testing.assert_allclose(predictor(raw), expected, rtol=1e-12, atol=1e-12)


def test_symbolic_predictor_replays_hybrid_transcendental_operators():
    state = {
        "input_feature_count": 1,
        "x_scales": [1.0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "reciprocal_indices": [],
        "y_std": 1.0,
        "feature_names": ["x"],
    }
    raw = np.array([[-2.0], [0.25], [2.0]])
    cases = {
        "safe_asin(x)": np.arcsin(np.clip(raw[:, 0], -1.0, 1.0)),
        "safe_acos(x)": np.arccos(np.clip(raw[:, 0], -1.0, 1.0)),
        "asin_of_sin(x)": np.arcsin(np.clip(np.sin(raw[:, 0]), -1.0, 1.0)),
        "acos_of_cos(x)": np.arccos(np.clip(np.cos(raw[:, 0]), -1.0, 1.0)),
        "atan_of_tan(x)": np.arctan(np.tan(raw[:, 0])),
    }
    for expression, expected in cases.items():
        predictor = build_symbolic_fit_predictor(expression, ["x"], state)
        np.testing.assert_allclose(predictor(raw), expected, rtol=1e-12, atol=1e-12)
