from types import SimpleNamespace

import pytest

from hypatiax.core.llm_call import create_message, last_call_info


class FakeMessages:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


class FakeClient:
    def __init__(self, messages):
        self.messages = messages


def test_create_message_records_single_provider_request_and_usage():
    response = SimpleNamespace(
        usage=SimpleNamespace(
            input_tokens=321,
            output_tokens=45,
            cache_read_input_tokens=12,
            cache_creation_input_tokens=7,
        )
    )
    messages = FakeMessages(response=response)
    result = create_message(
        FakeClient(messages),
        model="test-model",
        max_tokens=100,
        temperature=0.9,
        messages=[{"role": "user", "content": "test"}],
    )

    assert result is response
    assert len(messages.calls) == 1
    assert messages.calls[0]["temperature"] == 0.25
    assert last_call_info() == {
        "temperature_requested": 0.25,
        "temperature_sent": True,
        "provider_request_count": 1,
        "request_attempted": True,
        "sdk_max_retries": 0,
        "sdk_retries_disabled": True,
        "response_received": True,
        "input_tokens": 321,
        "output_tokens": 45,
        "cache_read_input_tokens": 12,
        "cache_creation_input_tokens": 7,
    }


def test_create_message_records_one_attempt_when_provider_raises():
    messages = FakeMessages(error=RuntimeError("provider unavailable"))
    with pytest.raises(RuntimeError, match="provider unavailable"):
        create_message(FakeClient(messages), model="test-model", messages=[])

    assert len(messages.calls) == 1
    info = last_call_info()
    assert info["provider_request_count"] == 1
    assert info["request_attempted"] is True
    assert info["sdk_max_retries"] == 0
    assert info["sdk_retries_disabled"] is True
    assert info["response_received"] is False
    assert info["temperature_requested"] == 0.25
    assert info["temperature_sent"] is False
    assert info["input_tokens"] is None


def test_anthropic_sdk_retries_are_disabled(monkeypatch):
    from hypatiax.tools.symbolic import symbolic_engine

    constructed = []

    def fake_anthropic(**kwargs):
        constructed.append(kwargs)
        return object()

    monkeypatch.setattr(symbolic_engine, "HAS_ANTHROPIC", True)
    monkeypatch.setattr(symbolic_engine, "Anthropic", fake_anthropic)
    symbolic_engine.IntegratedLLMEngine(
        symbolic_engine.LLMConfig(enabled=True, api_key="test-key")
    )

    assert constructed == [{"api_key": "test-key", "max_retries": 0}]
