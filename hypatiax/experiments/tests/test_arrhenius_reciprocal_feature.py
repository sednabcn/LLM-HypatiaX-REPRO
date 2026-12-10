"""Leakage-safe reciprocal-temperature feature coverage for Arrhenius search."""
import numpy as np
import pytest

from hypatiax.tools.symbolic.training_validation import FoldCandidateFeaturePipeline


def test_reciprocal_candidate_feature_is_rebuilt_from_fold_fit_transform():
    X_fit = np.array([[280.0], [300.0], [320.0], [340.0]])
    pipeline = FoldCandidateFeaturePipeline(["T"], ["inv_T"]).fit(X_fit)

    X_validation = np.array([[290.0], [360.0]])
    transformed = pipeline.transform(X_validation)

    # FoldFeaturePreprocessor uses identity scaling for ordinary temperature
    # magnitudes; reciprocal is reconstructed from that frozen representation.
    np.testing.assert_allclose(transformed[:, 0], 1.0 / X_validation[:, 0])
    state = pipeline.audit_state()
    assert state["fit_scope"] == "fold_fitting_rows_only"
    assert state["validation_used_for_feature_selection"] is False
    assert state["reciprocal_features"] == "raw_feature_reciprocal_reconstructed_per_fold"


def test_reciprocal_candidate_feature_rejects_nonpositive_validation_temperature():
    pipeline = FoldCandidateFeaturePipeline(["T"], ["inv_T"]).fit(
        np.array([[280.0], [300.0], [320.0], [340.0]])
    )
    with pytest.raises(ValueError, match="reciprocal feature left its positive domain"):
        pipeline.transform(np.array([[0.0]]))


def test_original_space_predictor_rebuilds_reciprocal_temperature_feature():
    sp = pytest.importorskip("sympy")
    hs = pytest.importorskip("hypatiax.tools.symbolic.hybrid_system_v50_2")
    predictor = hs._make_original_space_predictor(
        sp.sympify("exp(-2*inv_T)"),
        ["T"],
        ["T"],
        [False],
        False,
        ["numpy"],
    )
    assert predictor is not None
    X = np.array([[280.0], [320.0], [400.0]])
    np.testing.assert_allclose(predictor(X), np.exp(-2.0 / X[:, 0]))


def test_symbolic_engine_fold_prediction_replays_reciprocal_feature():
    from hypatiax.tools.symbolic.symbolic_engine import SymbolicEngine

    class _CaptureModel:
        def predict(self, X, index=None):
            # First column is raw T; second is the engineered reciprocal.
            assert index == 0
            return X[:, 1]

    engine = SymbolicEngine.__new__(SymbolicEngine)
    engine.model = _CaptureModel()
    engine._last_fold_transform_state = {
        "input_feature_count": 1,
        "x_scales": [1.0],
        "reciprocal_indices": [0],
        "gm_pairs": [],
        "ratio_pairs": [],
        "best_index": 0,
        "y_std": 1.0,
    }
    X_validation = np.array([[280.0], [350.0]])
    np.testing.assert_allclose(
        engine.predict_fold_validation(X_validation),
        1.0 / X_validation[:, 0],
    )


def test_reciprocal_source_is_not_signed_log_transformed():
    X_fit = np.array([[2.0e5], [3.0e5], [4.0e5], [5.0e5]])
    pipeline = FoldCandidateFeaturePipeline(["T"], ["inv_T"]).fit(X_fit)
    assert pipeline.preprocessor.audit_state()["signed_log_columns"] == []
    X_validation = np.array([[2.5e5], [6.0e5]])
    np.testing.assert_allclose(
        pipeline.transform(X_validation)[:, 0],
        1.0 / X_validation[:, 0],
    )


def test_variable_name_validation_returns_owned_list_for_engine_features():
    from hypatiax.tools.symbolic.symbolic_engine import SymbolicEngine

    raw_names = ["T"]
    safe_names, mapping = SymbolicEngine.validate_variable_names(raw_names)

    assert mapping == {}
    safe_names.append("inv_T")
    assert raw_names == ["T"]
