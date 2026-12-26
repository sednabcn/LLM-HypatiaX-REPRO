"""Single LLM call wrapper shared by every arm (hybrids, PureLLM, benchmarks).

Core-15 fixes the requested sampling temperature at 0.25. Every live call sends
that parameter exactly once. If the SDK/model rejects it, the call fails closed:
there is no retry at an implicit provider default that would violate arm parity.
"""
from __future__ import annotations

import os
import tempfile
import threading

_state = threading.local()


def configured_temperature() -> float:
    """Fixed benchmark sampling temperature shared by every LLM path."""
    return 0.25


def last_call_info() -> dict:
    """Metadata for the most recent single provider request."""
    return dict(getattr(_state, "info", {}) or {})


class BudgetExceeded(RuntimeError):
    """Raised before a request that could take the job past LLM_BUDGET_USD."""


def _usd(model, input_tokens, output_tokens):
    # USD per million tokens; unlisted models are priced high on purpose
    inp, out = (3, 15) if str(model).startswith("claude-sonnet-4") else (10, 50)
    return (input_tokens * inp + output_tokens * out) / 1e6


def _ledger():
    """A file, so the total survives the forked process used for each case."""
    return os.environ.get("LLM_BUDGET_FILE") or os.path.join(
        os.environ.get("RUNNER_TEMP") or tempfile.gettempdir(), "llm_spend.txt")


def spent_usd() -> float:
    try:
        with open(_ledger()) as f:
            return sum(float(line) for line in f if line.strip())
    except FileNotFoundError:
        return 0.0


def _record(usd):
    with open(_ledger(), "a") as f:
        f.write(f"{usd:.8f}\n")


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
    budget = float(os.environ.get("LLM_BUDGET_USD") or 0)  # 0 or unset: no limit
    worst = 0.0
    if budget:
        # worst case for this call: about 2 characters per input token, full max_tokens out
        worst = _usd(kwargs.get("model"), len(str(kwargs.get("messages"))) / 2,
                     kwargs.get("max_tokens", 0))
        if spent_usd() + worst > budget:
            _state.info = {**_state.info, "request_attempted": False, "provider_request_count": 0}
            raise BudgetExceeded(
                f"budget limit reached: spent ${spent_usd():.4f} of ${budget:.2f}; request not sent")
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
    if budget:
        used_in = sum(getattr(usage, k, 0) or 0 for k in
                      ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        used_out = getattr(usage, "output_tokens", 0) or 0
        usd = _usd(kwargs.get("model"), used_in, used_out) if usage else worst
        _record(usd)
        print(f"    [spend] call ${usd:.4f} ({used_in} in, {used_out} out), "
              f"job total ${spent_usd():.4f} of ${budget:.2f}", flush=True)
    return resp
