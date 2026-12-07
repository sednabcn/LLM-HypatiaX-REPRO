"""Single LLM call wrapper shared by every arm (hybrids, PureLLM, benchmarks).

Core-15 fixes the requested sampling temperature at 0.25. Every live call sends
that parameter exactly once. If the SDK/model rejects it, the call fails closed:
there is no retry at an implicit provider default that would violate arm parity.
"""
from __future__ import annotations

import threading

_state = threading.local()


def configured_temperature() -> float:
    """Fixed benchmark sampling temperature shared by every LLM path."""
    return 0.25


def last_call_info() -> dict:
    """Metadata for the most recent single provider request."""
    return dict(getattr(_state, "info", {}) or {})


def create_message(client, **kwargs):
    """Make exactly one SDK request; SDK retries are disabled by client construction."""
    req = configured_temperature()
    kwargs = {**kwargs, "temperature": req}
    _state.info = {
        "temperature_requested": req, "temperature_sent": False,
        "provider_request_count": 1, "request_attempted": True,
        "sdk_max_retries": 0, "sdk_retries_disabled": True,
        "input_tokens": None, "output_tokens": None,
        "cache_read_input_tokens": None, "cache_creation_input_tokens": None,
    }
    try:
        resp = client.messages.create(**kwargs)
    except Exception as exc:
        _state.info = {**_state.info, "response_received": False,
                       "provider_error": f"{type(exc).__name__}: {exc}"[:500]}
        raise
    usage = getattr(resp, "usage", None)
    _state.info = {
        **_state.info, "temperature_sent": True, "response_received": True,
        "input_tokens": getattr(usage, "input_tokens", None),
        "output_tokens": getattr(usage, "output_tokens", None),
        "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", None),
        "cache_creation_input_tokens": getattr(usage, "cache_creation_input_tokens", None),
    }
    return resp
