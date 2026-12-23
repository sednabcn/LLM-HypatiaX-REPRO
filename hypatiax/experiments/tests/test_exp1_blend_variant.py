import json

import numpy as np
import pytest

from hypatiax.experiments.benchmarks import exp1_blend_variant as bv

X = np.linspace(0, 3, 120).reshape(-1, 1)
Y = 2.0 * X[:, 0] + 1.0
CASE = ("T", X, Y, ["x"], {"split_index": 80, "stratum": "controls"})


class FakeBench:
    """NN that is off by a constant; formula is whatever `guess` returns."""

    def __init__(self, guess):
        self.guess = guess
        self._generate_llm_formula = "original"

    def _train_and_eval_nn(self, X_fit, y_fit, X_te, y_te, split_metadata=None):
        return {"y_pred_test": 2.0 * X_te[:, 0] + 2.0}

    def _execute_formula(self, code, X_, constants=None):
        return self.guess(X_)

    def _r2_checked(self, y, p):
        return 1.0 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2), "ok"

    def _hybrid_predict_and_eval(self, *a, **k):
        return {"test_r2": 0.5, "decision": "nn"}


def _llm(seen):
    def call(bench, prompt):
        seen.append(prompt)
        return {"python_code": "def formula(x):\n    return x", "llm_called": True}
    return call


def _run(guess, case=CASE):
    seen = []
    bench = FakeBench(guess)
    rec = bv.run_case(bench, case, 42, llm=_llm(seen))
    assert bench._generate_llm_formula == "original"
    return rec, seen[0]


def test_perfect_formula_gets_theta_near_one():
    rec, _ = _run(lambda X_: 2.0 * X_[:, 0] + 1.0)
    assert rec["arms"]["blend_ridge"]["theta"] > 0.95
    assert rec["arms"]["blend_ridge"]["far"] > rec["arms"]["nn"]["far"]


def test_useless_formula_gets_theta_near_zero():
    rec, _ = _run(lambda X_: np.full(len(X_), 100.0))
    assert rec["arms"]["blend_ridge"]["theta"] < 0.05


def test_missing_formula_is_nn_blend_and_undefined_llm():
    rec, _ = _run(lambda X_: None)
    assert rec["arms"]["blend_ridge"]["theta"] == 0.0
    assert rec["arms"]["blend_ridge"]["far"] == rec["arms"]["nn"]["far"]
    assert rec["arms"]["llm"]["far"] is None


def test_far_y_changes_neither_prompt_nor_theta():
    changed = Y.copy()
    changed[80:] = -changed[80:]
    guess = lambda X_: 2.0 * X_[:, 0] + 1.3
    a, prompt_a = _run(guess)
    b, prompt_b = _run(guess, ("T", X, changed, ["x"], CASE[4]))
    assert prompt_a == prompt_b
    for arm in ("blend_ridge", "blend_lasso", "blend_elasticnet"):
        assert a["arms"][arm]["theta"] == b["arms"][arm]["theta"]


def test_splits_are_disjoint_and_edge_is_outermost():
    inner, edge, interp = bv.split_training(X[:80], 42, 0, "high")
    assert len(set(inner) | set(edge) | set(interp)) == len(inner) + len(edge) + len(interp) == 80
    assert X[edge].min() > max(X[inner].max(), X[interp].max())


@pytest.mark.parametrize("error", [None, "APIError: down"])
def test_main_fails_on_llm_error_after_saving(monkeypatch, tmp_path, error):
    record = {"equation_id": "T", "llm": {"error": error},
              "arms": {bv.HEADLINE: {"theta": 0.0, "far": 0.0}}}
    monkeypatch.setattr(bv.base, "load_benchmark", lambda *a: None)
    monkeypatch.setattr(bv.base, "load_cases", lambda strata: (None, [CASE]))
    monkeypatch.setattr(bv, "run_case", lambda *a: dict(record))
    out = tmp_path / "out.json"
    argv = ["--seed", "42", "--out", str(out)]
    if error:
        with pytest.raises(SystemExit, match="1/1 cases: T"):
            bv.main(argv)
    else:
        bv.main(argv)
    assert json.loads(out.read_text())["records"][0]["llm"]["error"] == error


@pytest.mark.parametrize("reply", [
    "def formula(x):\n    return x",
    "```python\ndef formula(x):\n    return x\n```",
    "The data look linear.\n\ndef formula(x):\n    return x\n\nThis fits well.",
])
def test_extract_formula_drops_prose_and_fences(reply):
    assert bv.extract_formula(reply) == "def formula(x):\n    return x"


def test_reply_without_formula_is_recorded_as_rejected():
    bench = FakeBench(lambda X_: None)
    rec = bv.run_case(bench, CASE, 42, llm=lambda b, p: {"python_code": "", "llm_called": True})
    assert rec["llm"]["rejected"]["far"] == "no_formula_in_reply"
