from hypatiax.tools.symbolic.symbolic_engine import DiscoveryConfig


def test_exp_operator_ablation_is_opt_in_and_preserves_default():
    default = DiscoveryConfig()
    assert default.disable_auto_exp_operator is False

    diagnostic = DiscoveryConfig()
    diagnostic.disable_auto_exp_operator = True
    assert diagnostic.disable_auto_exp_operator is True
    # The ablation suppresses only automatic exp injection; log remains
    # available through the domain-aware operator path.
    assert "log" not in diagnostic.unary_operators
    assert "sqrt" in diagnostic.unary_operators
