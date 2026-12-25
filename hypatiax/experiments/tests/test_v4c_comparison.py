import ast
import json
from pathlib import Path

import numpy as np
import pytest

from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_v4c as v4c


class Bench:
    """Stand-in for the v3c module."""

    def __init__(self, nn_fails=False):
        self.nn_fails = nn_fails
        self._generate_llm_formula = None

    def _train_and_eval_nn(self, X, y, Xt, yt, split_metadata=None):
        if self.nn_fails:
            raise TimeoutError("nn")
        return {"y_pred_test": np.full(len(yt), y.mean())}

    def _execute_formula(self, code, X, constants=None):
        return 3 * X[:, 0] ** 2

    def _r2_checked(self, y, p):
        return 1 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2), None

    def _hybrid_predict_and_eval(self, *a, **k):
        return {"test_r2": 0.5, "decision": "nn"}


def case(far_y=None):
    x = np.linspace(1, 3, 70)
    y = 3 * x ** 2
    if far_y is not None:
        y = np.concatenate([y[:50], far_y])
    return ("eq", x[:, None], y, ["x"], {"stratum": "s", "split_index": 50})


def llm(bench, prompt):
    return {"python_code": "def formula(x):\n    return 3*x**2", "error": None}


def test_same_data_and_shared_formula():
    rec = v4c.run_case(Bench(), case(), 42, llm=llm)
    assert rec["n_rows"] == {"fit": 40, "edge": 10, "far": 20}
    assert rec["far_r2"]["llm"] > 0.999
    assert rec["far_r2"]["power"] > 0.999


def test_far_labels_change_no_choice():
    a = v4c.run_case(Bench(), case(), 42, llm=llm)
    b = v4c.run_case(Bench(), case(far_y=np.arange(20.0)), 42, llm=llm)
    assert (a["selected_baseline"], a["theta"]) == (b["selected_baseline"], b["theta"])


def test_prompt_has_no_edge_or_far_labels():
    seen = []

    def spy(bench, prompt):
        seen.append(prompt)
        return llm(bench, prompt)

    v4c.run_case(Bench(), case(far_y=np.full(20, 98765.0)), 42, llm=spy)
    assert seen[0].count("->") == 41  # header + 40 fit rows
    assert "98765" not in seen[0]


def test_nn_failure_keeps_other_arms():
    rec = v4c.run_case(Bench(nn_fails=True), case(), 42, llm=llm)
    assert rec["far_r2"]["nn"] is None and "nn" in rec["errors"]
    assert rec["far_r2"]["llm"] > 0.999


def test_each_equation_counted_once():
    def rec(seed, v):
        return {"equation_id": "eq", "stratum": "s", "seed": seed,
                "far_r2": {a: v if a == "blend_base" else None for a in v4c.ARMS}}

    s = v4c.summarize([rec(1, 1.0), rec(2, 1.0), rec(3, None)])["all"]
    assert s["n_equations"] == 1 and s["successes"]["blend_base"] == 1
    assert s["primary"]["wins"] == 1


def test_pilot_set_is_fixed_and_excludes_controls():
    cases = [(f"{st}-{i}", None, None, None, {"stratum": st})
             for st in v4c.PILOT_STRATA + ("controls",) for i in range(20)]
    first = [c[0] for c in v4c.pilot_cases(cases)]
    assert first == [c[0] for c in v4c.pilot_cases(cases[::-1])]
    assert len(first) == 24 and not any(n.startswith("controls") for n in first)


def test_unusable_reply_fails_the_run(tmp_path, monkeypatch):
    def prose(bench, prompt):
        return {"python_code": "", "error": None}

    real = v4c.run_case
    monkeypatch.setattr(v4c.base, "load_cases", lambda *a: (None, [case()]))
    monkeypatch.setattr(v4c.base, "load_benchmark", lambda *a: Bench())
    monkeypatch.setattr(v4c, "pilot_cases", lambda cases: cases)
    monkeypatch.setattr(v4c, "run_limited", lambda b, c, s, t: real(b, c, s, llm=prose))
    with pytest.raises(SystemExit, match="no formula in reply"):
        v4c.main(["--out-dir", str(tmp_path)])
    # Resume keeps the record: no second LLM call, and the run still fails.
    monkeypatch.setattr(v4c, "run_limited", lambda *a: pytest.fail("called again"))
    with pytest.raises(SystemExit, match="no formula in reply"):
        v4c.main(["--out-dir", str(tmp_path), "--resume"])


def test_constant_reply_is_a_miss_and_does_not_fail_the_run(tmp_path, monkeypatch):
    class Constant(Bench):
        def _execute_formula(self, code, X, constants=None):
            return None

        def _execute_formula_diagnostic(self, code, X, **kwargs):
            return {"ok": False, "failure_reason": "constant_predictions"}

    real = v4c.run_case
    monkeypatch.setattr(v4c.base, "load_cases", lambda *a: (None, [case()]))
    monkeypatch.setattr(v4c.base, "load_benchmark", lambda *a: Constant())
    monkeypatch.setattr(v4c, "pilot_cases", lambda cases: cases)
    monkeypatch.setattr(v4c, "run_limited", lambda b, c, s, t: real(b, c, s, llm=llm))
    assert v4c.main(["--out-dir", str(tmp_path)]) == 0
    rec = json.loads((tmp_path / "v4c_pilot_records.json").read_text())["records"][0]
    assert rec["far_r2"]["llm"] is None
    assert "counted as a miss for the llm arm: eq" in (tmp_path / "v4c_pilot_summary.md").read_text()


def test_far_only_rejection_does_not_fail_the_run():
    class FarBreaks(Bench):
        def _execute_formula(self, code, X, constants=None):
            return None if X.max() > 2.9 and len(X) == 20 else 3 * X[:, 0] ** 2

    rec = v4c.run_case(FarBreaks(), case(), 42, llm=llm)
    assert set(rec["llm_rejected"]) == {"far"} and v4c.unusable_reply(rec) is None


def test_replay_uses_saved_formulas(tmp_path, monkeypatch):
    monkeypatch.setattr(v4c.base, "load_cases", lambda *a: (None, [case()]))
    monkeypatch.setattr(v4c.base, "load_benchmark", lambda *a: Bench())
    monkeypatch.setattr(v4c, "pilot_cases", lambda cases: cases)
    old = tmp_path / "old.json"
    old.write_text(json.dumps({"records": [{"equation_id": "eq", "seed": 42, "errors": {},
                                            "formula": "def formula(x):\\n    return 3*x**2",
                                            "llm": {"error": None}}]}))
    monkeypatch.setattr(v4c.blendlib, "ask_llm", lambda *a: pytest.fail("LLM called"))
    v4c.main(["--out-dir", str(tmp_path / "new"), "--replay", str(old)])
    rec = json.loads((tmp_path / "new" / "v4c_pilot_records.json").read_text())["records"][0]
    assert rec["far_r2"]["llm"] > 0.999


def test_constant_check_is_relative():
    src = Path(v4c.__file__).with_name("hypatiax_defi_benchmark_v3c.py").read_text()
    fn = next(n for n in ast.parse(src).body if getattr(n, "name", "") == "_execute_formula_diagnostic")
    ns = {"np": np}
    exec("from __future__ import annotations\n" + ast.get_source_segment(src, fn), ns)
    X = np.linspace(1, 3, 10)[:, None]

    def ok(body, **kw):
        return ns["_execute_formula_diagnostic"](f"def formula(x):\n    return {body}", X, **kw)["ok"]

    assert ok("1e-25*x", relative_constant_check=True) and not ok("1e-25*x")
    assert not ok("5.0 + 0*x", relative_constant_check=True)
    assert not ok("0*x", relative_constant_check=True)


def test_merge_needs_every_seed(tmp_path, monkeypatch):
    monkeypatch.setattr(v4c.base, "load_cases", lambda *a: (None, [case()]))
    monkeypatch.setattr(v4c, "pilot_cases", lambda cases: cases)
    monkeypatch.setattr(v4c.base, "load_benchmark", lambda *a: pytest.fail("merge must not run cases"))
    rec = v4c.run_case(Bench(), case(), 42, llm=llm)
    (tmp_path / "seed42").mkdir()
    (tmp_path / "seed42" / "v4c_pilot_records.json").write_text(json.dumps(v4c.base.json_safe({"records": [rec]})))
    args = ["--merge", str(tmp_path), "--out-dir", str(tmp_path)]
    assert v4c.main(args + ["--seeds", "42"]) == 0
    with pytest.raises(SystemExit, match="Incomplete"):
        v4c.main(args + ["--seeds", "42", "99"])
