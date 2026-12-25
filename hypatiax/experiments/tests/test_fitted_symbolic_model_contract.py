"""Offline tests for the fitted symbolic model worker contract."""

import copy
import json

import pytest

from hypatiax.tools.symbolic.fitted_model_contract import (
    FittedSymbolicModel,
    fitted_symbolic_model_from_dict,
)


def _model():
    return FittedSymbolicModel(
        expression="a * x + b",
        input_variable_names=("x",),
        expression_variable_names=("x",),
        fitted_parameters={"a": 2.5, "b": -1.0},
        input_transform={"kind": "identity", "fit_scope": "training_only"},
        output_transform={"kind": "identity"},
        expression_space="raw_input",
        output_space="raw_output",
        candidate_id="candidate-123",
        engine={"name": "synthetic", "version": "1"},
    )


def test_fitted_model_contract_round_trips_as_strict_json():
    original = _model()
    encoded = json.dumps(original.to_dict(), sort_keys=True, allow_nan=False)
    restored = fitted_symbolic_model_from_dict(json.loads(encoded))
    assert restored.to_dict() == original.to_dict()
    assert restored.model_id == original.model_id


def test_model_id_changes_when_prediction_semantics_change():
    original = _model()
    changed = FittedSymbolicModel(
        expression=original.expression,
        input_variable_names=original.input_variable_names,
        expression_variable_names=original.expression_variable_names,
        fitted_parameters=original.fitted_parameters,
        input_transform={"kind": "log10", "fit_scope": "training_only"},
        output_transform=original.output_transform,
        expression_space="transformed_input",
        output_space=original.output_space,
        candidate_id=original.candidate_id,
        engine=original.engine,
    )
    assert changed.model_id != original.model_id


def test_contract_rejects_tampered_model_id():
    payload = _model().to_dict()
    payload["expression"] = "a * x - b"
    with pytest.raises(ValueError, match="model_id does not match"):
        fitted_symbolic_model_from_dict(payload)


def test_contract_rejects_unknown_worker_fields():
    payload = _model().to_dict()
    payload["untracked_prediction_override"] = True
    with pytest.raises(ValueError, match="unknown fitted model fields"):
        fitted_symbolic_model_from_dict(payload)


def test_contract_rejects_non_finite_transform_parameters():
    payload = _model().to_dict()
    payload["input_transform"]["scale"] = float("inf")
    with pytest.raises(ValueError, match="finite numbers"):
        fitted_symbolic_model_from_dict(payload)


def test_contract_rejects_duplicate_or_empty_variable_schemas():
    payload = _model().to_dict()
    payload["input_variable_names"] = ["x", "x"]
    payload["model_id"] = ""
    with pytest.raises(ValueError, match="unique names"):
        fitted_symbolic_model_from_dict(payload)

    payload = _model().to_dict()
    payload["expression_variable_names"] = []
    payload["model_id"] = ""
    with pytest.raises(ValueError, match="non-empty strings"):
        fitted_symbolic_model_from_dict(payload)


def test_contract_is_immutable_and_does_not_retain_caller_mappings():
    source = {"scale": 2.0, "nested": {"offset": 1.0}}
    model = FittedSymbolicModel(
        expression="x",
        input_variable_names=("x",),
        expression_variable_names=("x",),
        input_transform=source,
    )
    source["scale"] = 9.0
    source["nested"]["offset"] = 7.0
    assert model.input_transform["scale"] == 2.0
    assert model.input_transform["nested"]["offset"] == 1.0
    with pytest.raises(TypeError):
        model.input_transform["scale"] = 3.0


def test_contract_rejects_unsupported_prediction_spaces():
    payload = _model().to_dict()
    payload["expression_space"] = "guess_from_variable_names"
    payload["model_id"] = ""
    with pytest.raises(ValueError, match="unsupported expression_space"):
        fitted_symbolic_model_from_dict(payload)


def test_contract_does_not_accept_non_json_runtime_objects():
    with pytest.raises(TypeError, match="non-JSON value"):
        FittedSymbolicModel(
            expression="x",
            input_variable_names=("x",),
            expression_variable_names=("x",),
            fitted_parameters={"opaque": object()},
        )
