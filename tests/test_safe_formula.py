import numpy as np
import pytest

from hypatiax.safe_formula import evaluate_expression


def test_evaluate_expression_interprets_caret_as_mathematical_power():
    x = np.array([1.0, 2.0, 3.0])
    result = evaluate_expression("x^2 + 2*x + 1", {"x": x})
    np.testing.assert_allclose(result, x**2 + 2*x + 1)


def test_evaluate_expression_keeps_arithmetic_ast_nodes_supported():
    x = np.array([2.0, 4.0, 8.0])
    result = evaluate_expression("(x + 2) / 2 - 1", {"x": x})
    np.testing.assert_allclose(result, (x + 2) / 2 - 1)


def test_evaluate_expression_rejects_unsupported_ast_nodes():
    with pytest.raises(ValueError, match="Unsupported expression element"):
        evaluate_expression("x[0]", {"x": np.array([1.0, 2.0])})
