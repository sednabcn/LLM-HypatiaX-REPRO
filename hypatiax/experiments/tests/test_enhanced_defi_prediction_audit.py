import numpy as np

from hypatiax.experiments.benchmarks import run_comparative_suite_benchmark_v2 as benchmark


class _FakeEnhancedDeFi:
    def hybrid_predict(self, description, domain, X, y, var_names, metadata, verbose=False):
        base = np.asarray([1.1, 2.1, 3.1, 4.1], dtype=float)
        return {
            "decision": "llm",
            "llm_called": True,
            "llm_result": {"python_code": "def predict(x): return x"},
            "evaluation": {
                "y_pred": base,
                "r2": 0.99,
                "rmse": 0.1,
            },
        }


def test_enhanced_defi_preserves_base_and_corrected_vectors(monkeypatch):
    X = np.asarray([[1.0], [2.0], [3.0], [4.0]])
    y = np.asarray([1.0, 2.0, 3.0, 4.0])
    base = np.asarray([1.1, 2.1, 3.1, 4.1])
    corrected = np.asarray([1.01, 2.01, 3.01, 4.01])

    monkeypatch.setattr(benchmark, "TORCH_AVAILABLE", True)
    monkeypatch.setattr(
        benchmark,
        "_runner_eval_formula",
        lambda code, x, names: base.copy(),
    )
    monkeypatch.setattr(
        benchmark.HybridAllDomainsMethod,
        "_nn_residual_fit",
        staticmethod(lambda x, target, prediction, description: (
            corrected.copy(),
            lambda x_new, base_pred: np.asarray(base_pred) - 0.09,
        )),
    )

    method = benchmark.HybridDeFiMethod()
    method._system = _FakeEnhancedDeFi()
    result = method.run(
        "linear test equation",
        X,
        y,
        ["x"],
        {"domain": "feynman_mechanics"},
    )

    assert result.success is True
    assert result.metadata["method_path"] == "llm_plus_nn_residual"
    assert result.metadata["telemetry"]["llm_provider_called"] is True
    assert result.metadata["telemetry"]["llm_proposal_accepted"] is None
    assert result.metadata["telemetry"]["nn_correction_applied"] is True

    raw = result.metadata["raw_component_predictions"]
    assert raw["base_prediction"]["available"] is True
    assert raw["nn_corrected_prediction"]["available"] is True
    np.testing.assert_allclose(raw["base_prediction"]["values"], base)
    np.testing.assert_allclose(raw["nn_corrected_prediction"]["values"], corrected)
    assert raw["base_prediction"]["sha256"]
    assert raw["nn_corrected_prediction"]["sha256"]

    audit = result.metadata["nn_correction_audit"]
    assert audit["delta"]["nonzero_delta_count"] == 4
    assert audit["delta"]["exactly_unchanged"] is False
    assert audit["fit_scope"] == "training_rows_only"
    assert audit["generalization_claim"] == "not_established_by_training_residual_fit"


def test_enhanced_defi_marks_missing_base_predictions_unavailable():
    record = benchmark._prediction_component_record(None, "defi_base_prediction")
    assert record["available"] is False
    assert record["values"] is None
    assert record["sha256"] is None
