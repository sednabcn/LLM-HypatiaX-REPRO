import numpy as np

from hypatiax.safe_formula import parse_formula


def test_cbrt_is_allowed_and_handles_negative_inputs():
    func = parse_formula("def formula(x):\n    return np.cbrt(x)")
    np.testing.assert_allclose(func(np.array([-8.0, 0.0, 27.0])), [-2.0, 0.0, 3.0])


def test_log1p_is_allowed():
    func = parse_formula("def formula(x):\n    return np.log1p(np.abs(x))")
    np.testing.assert_allclose(func(np.array([-1.0, 0.0])), [np.log(2.0), 0.0])
