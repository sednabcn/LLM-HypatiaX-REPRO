from types import SimpleNamespace

import pytest

from hypatiax.core import llm_call


class _Messages:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = 0

    def create(self, **kwargs):
        self.calls += 1
        if self.error:
            raise self.error
        return self.response


class _Client:
    def __init__(self, response=None, error=None):
        self.messages = _Messages(response=response, error=error)


def _configure_budget(monkeypatch, tmp_path, amount="1"):
    monkeypatch.setenv("LLM_BUDGET_USD", amount)
    monkeypatch.setenv("LLM_BUDGET_FILE", str(tmp_path / "shared-spend.txt"))


def test_budget_records_provider_usage_in_shared_ledger(monkeypatch, tmp_path):
    _configure_budget(monkeypatch, tmp_path)
    usage = SimpleNamespace(
        input_tokens=1000, output_tokens=100,
        cache_read_input_tokens=0, cache_creation_input_tokens=0,
    )
    client = _Client(response=SimpleNamespace(usage=usage))

    result = llm_call.create_message(
        client, model="claude-sonnet-4-6", messages=[{"role": "user", "content": "x" * 2000}],
        max_tokens=200,
    )

    assert result.usage is usage
    assert client.messages.calls == 1
    assert llm_call.spent_usd() == pytest.approx(0.006)
    assert llm_call.last_call_info()["budget_spent_usd"] == pytest.approx(0.006)


def test_budget_blocks_request_before_provider_call(monkeypatch, tmp_path):
    _configure_budget(monkeypatch, tmp_path, amount="0.000001")
    client = _Client(response=SimpleNamespace(usage=None))

    with pytest.raises(llm_call.BudgetExceeded, match="provider request not sent"):
        llm_call.create_message(
            client, model="claude-sonnet-4-6", messages=[{"role": "user", "content": "x" * 1000}],
            max_tokens=100,
        )

    assert client.messages.calls == 0
    info = llm_call.last_call_info()
    assert info["request_attempted"] is False
    assert info["provider_request_count"] == 0
    assert llm_call.spent_usd() == 0.0


def test_uncertain_provider_error_charges_worst_case_estimate(monkeypatch, tmp_path):
    _configure_budget(monkeypatch, tmp_path)
    client = _Client(error=TimeoutError("connection dropped"))

    with pytest.raises(TimeoutError):
        llm_call.create_message(
            client, model="claude-sonnet-4-6", messages=[{"role": "user", "content": "hello"}],
            max_tokens=100,
        )

    assert client.messages.calls == 1
    assert llm_call.spent_usd() > 0
    assert llm_call.last_call_info()["response_received"] is False
    assert llm_call.last_call_info()["budget_charged_usd"] > 0


@pytest.mark.parametrize("value", ["-1", "nan", "inf", "not-a-number"])
def test_invalid_budget_is_rejected(monkeypatch, tmp_path, value):
    _configure_budget(monkeypatch, tmp_path, amount=value)
    with pytest.raises(ValueError, match="LLM_BUDGET_USD"):
        llm_call.create_message(
            _Client(response=SimpleNamespace(usage=None)),
            model="claude-sonnet-4-6", messages=[], max_tokens=10,
        )



def test_github_ref_backend_reserves_before_provider_call(monkeypatch):
    class Ledger:
        def __init__(self):
            self.calls = []
        def reserve(self, amount, cap, request_id):
            self.calls.append((amount, cap, request_id))
            return amount
    ledger = Ledger()
    monkeypatch.setenv("LLM_BUDGET_USD", "1")
    monkeypatch.setenv("LLM_BUDGET_AGGREGATE_USD", "2")
    monkeypatch.setenv("LLM_BUDGET_BACKEND", "github_git_ref")
    monkeypatch.setattr(llm_call, "_remote_ledger", lambda: ledger)
    client = _Client(response=SimpleNamespace(usage=None))

    llm_call.create_message(
        client, model="claude-sonnet-4-6",
        messages=[{"role": "user", "content": "short"}], max_tokens=100,
    )

    assert len(ledger.calls) == 1
    assert client.messages.calls == 1
    assert llm_call.last_call_info()["budget_backend"] == "github_git_ref"


def test_github_ref_backend_fails_closed_when_aggregate_cap_reached(monkeypatch):
    class Ledger:
        def reserve(self, amount, cap, request_id):
            raise llm_call.AggregateBudgetExceeded("aggregate cap reached")
    monkeypatch.setenv("LLM_BUDGET_USD", "1")
    monkeypatch.setenv("LLM_BUDGET_AGGREGATE_USD", "2")
    monkeypatch.setenv("LLM_BUDGET_BACKEND", "github_git_ref")
    monkeypatch.setattr(llm_call, "_remote_ledger", lambda: Ledger())
    client = _Client(response=SimpleNamespace(usage=None))

    with pytest.raises(llm_call.BudgetExceeded, match="provider request not sent"):
        llm_call.create_message(
            client, model="claude-sonnet-4-6",
            messages=[{"role": "user", "content": "short"}], max_tokens=100,
        )

    assert client.messages.calls == 0
    assert llm_call.last_call_info()["request_attempted"] is False



def test_github_ref_backend_enforces_per_job_cap_before_aggregate_reservation(monkeypatch, tmp_path):
    class Ledger:
        def reserve(self, *args):
            raise AssertionError("aggregate reservation must not be attempted")
    monkeypatch.setenv("LLM_BUDGET_USD", "0.000001")
    monkeypatch.setenv("LLM_BUDGET_AGGREGATE_USD", "2")
    monkeypatch.setenv("LLM_BUDGET_BACKEND", "github_git_ref")
    monkeypatch.setenv("LLM_BUDGET_FILE", str(tmp_path / "job-spend.txt"))
    monkeypatch.setattr(llm_call, "_remote_ledger", lambda: Ledger())
    client = _Client(response=SimpleNamespace(usage=None))

    with pytest.raises(llm_call.BudgetExceeded, match="per-job budget limit"):
        llm_call.create_message(
            client, model="claude-sonnet-4-6",
            messages=[{"role": "user", "content": "short"}], max_tokens=100,
        )
    assert client.messages.calls == 0
