"""Versioned, JSON-safe contract for a fitted symbolic predictor.

The contract describes a model handoff; it does not execute expressions or
infer transformations. Worker implementations must interpret the declared
prediction semantics explicitly and fail closed on unsupported contracts.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
import json
import math
from types import MappingProxyType
from typing import Any, Mapping


FITTED_MODEL_CONTRACT_VERSION = "1.0"
EXPRESSION_SPACES = frozenset({"raw_input", "transformed_input"})
OUTPUT_SPACES = frozenset({"raw_output", "transformed_output"})


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze(item) for key, item in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_freeze(item) for item in value)
    return value


def _plain(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    return value


def _validate_json(value: Any, path: str) -> None:
    if value is None or isinstance(value, (str, bool, int)):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{path} must contain only finite numbers")
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"{path} mapping keys must be strings")
            _validate_json(item, f"{path}.{key}")
        return
    if isinstance(value, (tuple, list)):
        for index, item in enumerate(value):
            _validate_json(item, f"{path}[{index}]")
        return
    raise TypeError(f"{path} contains non-JSON value of type {type(value).__name__}")


@dataclass(frozen=True)
class FittedSymbolicModel:
    """Immutable description of the exact fitted symbolic predictor.

    Transform specifications are declarative JSON data. This class does not
    execute them, infer them from variable names, or carry training/far rows.
    """

    expression: str
    input_variable_names: tuple[str, ...]
    expression_variable_names: tuple[str, ...]
    fitted_parameters: Mapping[str, Any] = field(default_factory=dict)
    input_transform: Mapping[str, Any] = field(default_factory=dict)
    output_transform: Mapping[str, Any] = field(default_factory=dict)
    expression_space: str = "raw_input"
    output_space: str = "raw_output"
    candidate_id: str | None = None
    engine: Mapping[str, Any] = field(default_factory=dict)
    schema_version: str = FITTED_MODEL_CONTRACT_VERSION
    model_id: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.expression, str) or not self.expression.strip():
            raise ValueError("expression must be a non-empty string")
        for field_name in ("input_variable_names", "expression_variable_names"):
            names = tuple(getattr(self, field_name))
            if not names or any(not isinstance(name, str) or not name.strip() for name in names):
                raise ValueError(f"{field_name} must contain non-empty strings")
            if len(set(names)) != len(names):
                raise ValueError(f"{field_name} must contain unique names")
            object.__setattr__(self, field_name, names)
        if self.expression_space not in EXPRESSION_SPACES:
            raise ValueError(f"unsupported expression_space: {self.expression_space}")
        if self.output_space not in OUTPUT_SPACES:
            raise ValueError(f"unsupported output_space: {self.output_space}")
        if self.schema_version != FITTED_MODEL_CONTRACT_VERSION:
            raise ValueError(f"unsupported fitted model schema_version: {self.schema_version}")
        if self.candidate_id is not None and (
            not isinstance(self.candidate_id, str) or not self.candidate_id.strip()
        ):
            raise ValueError("candidate_id must be a non-empty string or None")
        for field_name in ("fitted_parameters", "input_transform", "output_transform", "engine"):
            value = getattr(self, field_name)
            if not isinstance(value, Mapping):
                raise TypeError(f"{field_name} must be a mapping")
            _validate_json(value, field_name)
            object.__setattr__(self, field_name, _freeze(dict(value)))
        expected_id = self._calculate_model_id()
        if self.model_id and self.model_id != expected_id:
            raise ValueError("model_id does not match fitted model contract")
        object.__setattr__(self, "model_id", expected_id)

    def _identity_payload(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "expression": self.expression.strip(),
            "input_variable_names": list(self.input_variable_names),
            "expression_variable_names": list(self.expression_variable_names),
            "fitted_parameters": _plain(self.fitted_parameters),
            "input_transform": _plain(self.input_transform),
            "output_transform": _plain(self.output_transform),
            "expression_space": self.expression_space,
            "output_space": self.output_space,
            "candidate_id": self.candidate_id,
            "engine": _plain(self.engine),
        }

    def _calculate_model_id(self) -> str:
        encoded = json.dumps(
            self._identity_payload(), sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
        return sha256(encoded).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return {**self._identity_payload(), "model_id": self.model_id}


def fitted_symbolic_model_from_dict(spec: Mapping[str, Any]) -> FittedSymbolicModel:
    """Strictly deserialize a model contract at a worker/process boundary."""
    if not isinstance(spec, Mapping):
        raise TypeError("fitted model specification must be a mapping")
    _validate_json(spec, "fitted_model")
    allowed = {
        "schema_version", "expression", "input_variable_names",
        "expression_variable_names", "fitted_parameters", "input_transform",
        "output_transform", "expression_space", "output_space",
        "candidate_id", "engine", "model_id",
    }
    unknown = set(spec) - allowed
    if unknown:
        raise ValueError(f"unknown fitted model fields: {sorted(unknown)}")
    for field_name in ("input_variable_names", "expression_variable_names"):
        value = spec.get(field_name)
        if not isinstance(value, (list, tuple)) or isinstance(value, str):
            raise TypeError(f"{field_name} must be a list of strings")
        if any(not isinstance(item, str) for item in value):
            raise TypeError(f"{field_name} must contain only strings")
    for field_name in ("fitted_parameters", "input_transform", "output_transform", "engine"):
        if field_name in spec and not isinstance(spec[field_name], Mapping):
            raise TypeError(f"{field_name} must be a mapping")
    for field_name in ("expression", "expression_space", "output_space", "schema_version"):
        if field_name in spec and not isinstance(spec[field_name], str):
            raise TypeError(f"{field_name} must be a string")
    if spec.get("candidate_id") is not None and not isinstance(spec.get("candidate_id"), str):
        raise TypeError("candidate_id must be a string or null")
    if "model_id" in spec and not isinstance(spec["model_id"], str):
        raise TypeError("model_id must be a string")
    return FittedSymbolicModel(
        expression=spec["expression"],
        input_variable_names=tuple(spec["input_variable_names"]),
        expression_variable_names=tuple(spec["expression_variable_names"]),
        fitted_parameters=spec.get("fitted_parameters", {}),
        input_transform=spec.get("input_transform", {}),
        output_transform=spec.get("output_transform", {}),
        expression_space=spec.get("expression_space", "raw_input"),
        output_space=spec.get("output_space", "raw_output"),
        candidate_id=spec.get("candidate_id"),
        engine=spec.get("engine", {}),
        schema_version=spec.get("schema_version", FITTED_MODEL_CONTRACT_VERSION),
        model_id=spec.get("model_id", ""),
    )


__all__ = [
    "FITTED_MODEL_CONTRACT_VERSION",
    "FittedSymbolicModel",
    "fitted_symbolic_model_from_dict",
]
