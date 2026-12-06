from hypatiax.experiments.symbolic_equivalence import adjudicate_symbolic_equivalence


def test_exact_equivalence_with_reordered_algebra():
    result = adjudicate_symbolic_equivalence(
        "def formula(a):\n    return (a*a - 1)/(a - 1)",
        "x + 1", ["x"], {"a": "x"},
    )
    assert result["status"] == "exact_symbolic_equivalent"
    assert result["symbolically_equivalent"] is True


def test_non_equivalent_formula_is_not_a_predictive_pass():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return x**2", "x", ["x"]
    )
    assert result["status"] == "not_symbolically_equivalent"
    assert result["symbolically_equivalent"] is False


def test_aliases_must_be_explicit():
    result = adjudicate_symbolic_equivalence(
        "def formula(reserve_x):\n    return reserve_x",
        "x", ["reserve_x"],
    )
    assert result["status"] == "not_assessable"


def test_numeric_protocol_constants_are_substituted_on_both_sides():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return x * SCALE",
        "x * SCALE", ["x"], constants={"SCALE": 0.25},
    )
    assert result["status"] == "exact_symbolic_equivalent"


def test_numpy_functions_and_numeric_constants_are_supported():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return np.sqrt(x) * PERIODS",
        "sqrt(x) * 252", ["x"], constants={"PERIODS": 252},
    )
    assert result["status"] == "exact_symbolic_equivalent"


def test_unsafe_or_unapproved_formula_is_never_executed():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return __import__('os').system('echo unsafe')",
        "x", ["x"],
    )
    assert result["status"] == "not_assessable"


def test_missing_llm_and_answer_key_are_separate_states():
    assert adjudicate_symbolic_equivalence(None, "x", ["x"])["status"] == "no_llm_formula"
    assert adjudicate_symbolic_equivalence(
        "def formula(x):\n    return x", None, ["x"]
    )["status"] == "ground_truth_missing"


def test_common_piecewise_and_distribution_helpers_are_supported():
    clipped = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return np.clip(x, 0, 1)",
        "clip(x, 0, 1)", ["x"],
    )
    assert clipped["status"] == "exact_symbolic_equivalent"
    cdf = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return norm_cdf(x)",
        "(1 + erf(x / sqrt(2))) / 2", ["x"],
    )
    assert cdf["status"] == "exact_symbolic_equivalent"


def test_ground_truth_expression_is_parsed_and_compared():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return x * x + 2 * x + 1",
        "(x + 1)**2", ["x"],
    )
    assert result["status"] == "exact_symbolic_equivalent"
    assert result["symbolically_equivalent"] is True


def test_invalid_ground_truth_expression_is_not_assessable():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return x", "x +", ["x"],
    )
    assert result["status"] == "not_assessable"
    assert result["symbolically_equivalent"] is None


def test_log10_uses_base_ten_not_natural_log():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return np.log10(x)",
        "log(x, 10)", ["x"],
    )
    assert result["status"] == "exact_symbolic_equivalent"


def test_duplicate_variable_schema_is_not_assessable():
    result = adjudicate_symbolic_equivalence(
        "def formula(x, y):\n    return x + y",
        "x + y", ["x", "x"],
    )
    assert result["status"] == "variable_schema_missing"


def test_sequential_assignment_to_parameter_is_symbolically_adjudicated():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    x = x + 1\n    return x * 2",
        "2 * (x + 1)", ["x"],
    )
    assert result["status"] == "exact_symbolic_equivalent"
    assert result["symbolically_equivalent"] is True


def test_sequential_local_reassignment_uses_latest_binding():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    adjusted = x + 1\n    adjusted = adjusted * 2\n    return adjusted",
        "2 * (x + 1)", ["x"],
    )
    assert result["status"] == "exact_symbolic_equivalent"
    assert result["symbolically_equivalent"] is True


def test_declared_constants_remain_immutable_during_local_assignment():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    SCALE = 2\n    return x * SCALE",
        "x * SCALE", ["x"], constants={"SCALE": 3},
    )
    assert result["status"] == "not_assessable"
    assert "assignment shadows a declared constant" in result["reason"]


def test_ground_truth_alias_cannot_shadow_declared_variable():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return x",
        "x", ["x"], ground_truth_aliases={"x": "x"},
    )
    assert result["status"] == "not_assessable"
    assert "collides with a reserved name" in result["reason"]


def test_ground_truth_alias_cannot_shadow_declared_constant():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return x * SCALE",
        "x * SCALE", ["x"], ground_truth_aliases={"SCALE": "x"},
        constants={"SCALE": 2},
    )
    assert result["status"] == "not_assessable"
    assert "collides with a reserved name" in result["reason"]


def test_ground_truth_alias_cannot_shadow_symbolic_function_or_builtin():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return x",
        "sqrt + x", ["x"], ground_truth_aliases={"sqrt": "x"},
    )
    assert result["status"] == "not_assessable"
    assert "collides with a reserved name" in result["reason"]


def test_ground_truth_alias_requires_an_existing_canonical_identifier():
    result = adjudicate_symbolic_equivalence(
        "def formula(x):\n    return x",
        "x", ["x"], ground_truth_aliases={"alias": "missing"},
    )
    assert result["status"] == "not_assessable"
    assert "invalid ground-truth alias" in result["reason"]
