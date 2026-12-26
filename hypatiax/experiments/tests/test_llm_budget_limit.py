"""LLM_BUDGET_USD: stop before a request that could pass the job's limit."""
from types import SimpleNamespace as NS

import pytest

from hypatiax.core import llm_call
from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_v4c as v4c


def client(sent):
    def create(**kw):
        sent.append(kw)
        return NS(usage=NS(input_tokens=1000, output_tokens=1000))
    return NS(messages=NS(create=create))


def call(c):
    return llm_call.create_message(c, model="claude-sonnet-4-6", max_tokens=4000,
                                   messages=[{"role": "user", "content": "x" * 100}])


def test_stops_before_passing_the_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_BUDGET_FILE", str(tmp_path / "spend"))
    monkeypatch.setenv("LLM_BUDGET_USD", "0.10")
    sent = []
    with pytest.raises(llm_call.BudgetExceeded) as err:
        for _ in range(100):
            call(client(sent))
    assert len(sent) == 3 and llm_call.spent_usd() == pytest.approx(0.0585)
    assert v4c.out_of_credit({"llm": {"error": f"BudgetExceeded: {err.value}"}})


def test_no_limit_when_unset(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_BUDGET_FILE", str(tmp_path / "spend"))
    monkeypatch.delenv("LLM_BUDGET_USD", raising=False)
    sent = []
    call(client(sent))
    assert len(sent) == 1 and not (tmp_path / "spend").exists()
