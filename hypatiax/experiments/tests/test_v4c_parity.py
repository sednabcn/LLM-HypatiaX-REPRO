import numpy as np

from hypatiax.experiments.benchmarks import exp1_v4c_parity as p


def test_blind_prompt_has_no_far_inputs():
    X = np.array([[1.0], [2.0]])
    y = np.array([3.0, 4.0])
    far = np.array([[987654.0]])
    blind = p.prompt_without_far(["x"], X, y)
    assert "987654" in p.blendlib.build_prompt(["x"], X, y, far)
    assert "987654" not in blind and "you will also be evaluated" not in blind.lower()
    assert "1 -> 3" in blind and "def formula(x)" in blind


def test_guard_drops_a_candidate_that_explodes_on_far_inputs():
    y_fit = np.array([0.0, 1.0])
    cands = [("mean", 1.0, np.array([0.5, 0.5])), ("poly", 0.1, np.array([0.5, 1e6]))]
    assert p.select(cands, y_fit, 1)[0] == "poly"
    assert p.select(cands, y_fit, 1, 10.0)[0] == "mean"


def test_decision_rule():
    assert p.decide({3.0: 0, 10.0: 9, 100.0: 9}) == "A"
    assert p.decide({3.0: 4, 10.0: 4, 100.0: 4}) == "needs the live arm"
    assert p.decide({3.0: 4, 10.0: 4, 100.0: 4}, -4) == "B"
    assert p.decide({3.0: 4, 10.0: 4, 100.0: 4}, 3) == "A"
