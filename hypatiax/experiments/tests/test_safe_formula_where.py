import numpy as np
import pytest

from hypatiax.safe_formula import parse_formula


@pytest.mark.parametrize("prefix", ["np.", ""])
def test_where_with_comparison_guards_a_singularity(prefix):
    func = parse_formula(
        f"def formula(x):\n    return {prefix}where(np.abs(x) < 1e-10, 1.0, np.sin(x) / x)"
    )
    np.testing.assert_allclose(func(np.array([0.0, 1.0])), [1.0, np.sin(1.0)])


@pytest.mark.parametrize("source", [
    "def formula(x):\n    return np.where(x > 0)",
    "def formula(x):\n    return np.where(0 < x < 1, x, 0)",
    "def formula(x):\n    return np.where(x in x, x, 0)",
])
def test_other_forms_stay_rejected(source):
    with pytest.raises((TypeError, ValueError)):
        parse_formula(source)(np.array([0.5, 2.0]))
