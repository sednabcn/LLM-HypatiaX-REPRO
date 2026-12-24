"""Tests for bounded fold-local symbolic tree composition."""
import pytest
import sympy as sp

from hypatiax.tools.symbolic.expression_tree_composition import (
    ExpressionTree,
    compose_fold_subtree_candidates,
)
from hypatiax.tools.validation.safe_sympy_parser import parse_sympy_expression


def _fold_promotion(expression, fold):
    return {
        "expression": expression,
        "fit_expression": expression,
        "variable_names": ["x0", "V"],
        "fit_variable_names": ["x0", "V"],
        "fit_transform_state": {
            "input_feature_count": 2,
            "x_scales": [1.0, 1.0],
            "gm_pairs": [],
            "ratio_pairs": [],
            "reciprocal_indices": [],
            "y_std": 1.0,
            "feature_names": ["x0", "V"],
        },
        "fold_origins": [{
            "repeat": 0,
            "fold": fold,
            "seed": 42,
            "fit_rows": 64 + fold,
            "validation_rows": 16,
        }],
        "far_test_data_used": False,
    }


def test_expression_tree_fingerprint_canonicalizes_commutative_products():
    left = parse_sympy_expression("x0 * V", ["x0", "V"])
    right = parse_sympy_expression("V * x0", ["x0", "V"])

    assert ExpressionTree.from_sympy(left).fingerprint == ExpressionTree.from_sympy(right).fingerprint


def test_fold_subtree_composition_builds_joint_power_expression_from_recurrent_atoms():
    promotions = [
        _fold_promotion("x0 * V", 0),
        _fold_promotion("V * x0", 1),
        _fold_promotion("x0 * (V + 1e-6)", 2),
    ]

    candidates = compose_fold_subtree_candidates(
        promotions,
        ["x0", "V"],
        minimum_subtree_recurrence=2,
        max_candidates=64,
    )

    expected = parse_sympy_expression("x0 * V**2", ["x0", "V"])
    parsed = [
        parse_sympy_expression(item["expression"], ["x0", "V"])
        for item in candidates
    ]
    assert any(sp.simplify(candidate / expected - 1) == 0 for candidate in parsed)
    composed = next(
        item for item in candidates
        if sp.simplify(
            parse_sympy_expression(item["expression"], ["x0", "V"]) / expected - 1
        ) == 0
    )
    assert composed["promotion_kind"] == "fold_subtree_composition"
    assert composed["recurrence_count"] >= 2
    assert composed["far_test_data_used"] is False
    assert composed["promotion_contract"] == "identity_raw_space_v1"
    assert composed["fit_expression"] == composed["expression"]
    assert composed["fit_variable_names"] == ["x0", "V"]
    assert composed["fit_transform_state"] == promotions[0]["fit_transform_state"]
    assert composed["expression_tree"]["operator"] in {"multiply", "power"}


def test_subtree_composition_requires_recurrent_fold_support():
    candidates = compose_fold_subtree_candidates(
        [_fold_promotion("x0 * V", 0)],
        ["x0", "V"],
        minimum_subtree_recurrence=2,
    )
    assert candidates == []


def test_subtree_composition_is_bounded_and_rejects_unknown_operators():
    promotions = [_fold_promotion("x0 * V", fold) for fold in range(3)]
    candidates = compose_fold_subtree_candidates(
        promotions, ["x0", "V"], max_candidates=3
    )
    assert len(candidates) <= 3

    with pytest.raises(ValueError, match="operators"):
        compose_fold_subtree_candidates(promotions, ["x0", "V"], operators=("**", "eval"))
