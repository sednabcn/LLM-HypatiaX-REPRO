"""Single LLM call wrapper shared by every arm (hybrids, PureLLM, benchmarks).

Core-15 fixes the requested sampling temperature at 0.25. Every live call sends
that parameter exactly once. If the SDK/model rejects it, the call fails closed:
there is no retry at an implicit provider default that would violate arm parity.
"""
from __future__ import annotations

import math
import os
import tempfile
import threading
import uuid

from hypatiax.core.github_ref_budget_ledger import (
    AggregateBudgetExceeded, GitHubRefBudgetLedger, LedgerError,
)

_state = threading.local()
_LOCAL_BUDGET_LOCK = threading.Lock()


def configured_temperature() -> float:
    """Fixed benchmark sampling temperature shared by every LLM path."""
    return 0.25


def last_call_info() -> dict:
    """Metadata for the most recent single provider request."""
    return dict(getattr(_state, "info", {}) or {})


class BudgetExceeded(RuntimeError):
    """Raised before a request that could take the job past LLM_BUDGET_USD."""


def _usd(model, input_tokens, output_tokens):
    """Conservative USD estimate per million tokens for supported model families.

    Sonnet input is charged at 1.5x the standard input rate to cover cache-write
    pricing conservatively; cache reads are therefore intentionally overcharged.
    """
    inp, out = (4.5, 15) if str(model).startswith("claude-sonnet-4") else (10, 50)
    return (float(input_tokens) * inp + float(output_tokens) * out) / 1_000_000


def _ledger():
    """Shared file path inherited by the pilot's worker subprocesses."""
    return os.environ.get("LLM_BUDGET_FILE") or os.path.join(
        os.environ.get("RUNNER_TEMP") or tempfile.gettempdir(), "llm_spend.txt"
    )


def _read_spent(handle) -> float:
    handle.seek(0)
    total = 0.0
    for line in handle:
        if line.strip():
            try:
                value = float(line.strip())
            except ValueError as exc:
                raise RuntimeError("LLM spend ledger is corrupt; refusing further provider calls") from exc
            if not math.isfinite(value) or value < 0:
                raise RuntimeError("LLM spend ledger contains an invalid amount")
            total += value
    return total


def _remote_ledger():
    """Build the GitHub-ref ledger used for pilot-wide cross-run reservations."""
    required = {
        "repository": os.environ.get("LLM_BUDGET_GITHUB_REPOSITORY"),
        "branch": os.environ.get("LLM_BUDGET_GITHUB_BRANCH"),
        "token": os.environ.get("LLM_BUDGET_GITHUB_TOKEN"),
        "scope_key": os.environ.get("LLM_BUDGET_SCOPE_KEY"),
    }
    missing = [key for key, value in required.items() if not value]
    if missing:
        raise LedgerError("GitHub aggregate ledger configuration missing: " + ", ".join(missing))
    return GitHubRefBudgetLedger(**required)


def spent_usd() -> float:
    """Return the current shared ledger total/reservation amount."""
    if os.environ.get("LLM_BUDGET_BACKEND") == "github_git_ref":
        return _remote_ledger().total_reserved_usd()
    path = _ledger()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a+", encoding="utf-8") as handle:
        try:
            import fcntl
        except ImportError:  # pragma: no cover - non-POSIX local development
            with _LOCAL_BUDGET_LOCK:
                return _read_spent(handle)
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            return _read_spent(handle)
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _budget_limit() -> float:
    raw = os.environ.get("LLM_BUDGET_USD", "0").strip()
    try:
        value = float(raw or 0)
    except ValueError as exc:
        raise ValueError("LLM_BUDGET_USD must be a non-negative USD amount") from exc
    if not math.isfinite(value) or value < 0:
        raise ValueError("LLM_BUDGET_USD must be a finite non-negative USD amount")
    return value


def create_message(client, **kwargs):
    """Make one SDK request, enforcing a shared conservative per-run spend cap.

    The ledger lock is held through the provider request so concurrent worker
    processes cannot all pass the same remaining-budget check. If a request
    errors after it may have reached the provider, its worst-case estimate is
    charged to the ledger conservatively.
    """
    req = configured_temperature()
    kwargs = {**kwargs, "temperature": req}
    _state.info = {
        "temperature_requested": req, "temperature_sent": False,
        "provider_request_count": 1, "request_attempted": True,
        "sdk_max_retries": 0, "sdk_retries_disabled": True,
        "input_tokens": None, "output_tokens": None,
        "cache_read_input_tokens": None, "cache_creation_input_tokens": None,
    }
    budget = _budget_limit()
    remote_backend = os.environ.get("LLM_BUDGET_BACKEND") == "github_git_ref"
    if remote_backend and not budget:
        raise ValueError("LLM_BUDGET_USD must be positive with github_git_ref backend")
    if not budget:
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

    # Intentionally round input upward and assume max_tokens are all generated.
    # This is a preflight estimate, not provider-authoritative tokenization.
    input_estimate = math.ceil(len(str(kwargs.get("messages", ""))) / 2)
    output_estimate = int(kwargs.get("max_tokens") or 0)
    worst = _usd(kwargs.get("model"), input_estimate, output_estimate)
    if remote_backend:
        # Enforce the per-job file cap and pilot-wide GitHub-ref cap. The local
        # lock serializes this job's workers; the Git ref CAS serializes all runs.
        aggregate_raw = os.environ.get("LLM_BUDGET_AGGREGATE_USD", "").strip()
        try:
            aggregate_cap = float(aggregate_raw)
        except ValueError as exc:
            raise ValueError("LLM_BUDGET_AGGREGATE_USD must be a positive USD amount") from exc
        if not math.isfinite(aggregate_cap) or aggregate_cap <= 0:
            raise ValueError("LLM_BUDGET_AGGREGATE_USD must be a positive finite USD amount")

        path = _ledger()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "a+", encoding="utf-8") as handle:
            try:
                import fcntl
            except ImportError:  # pragma: no cover - non-POSIX local development
                fcntl = None
            lock = _LOCAL_BUDGET_LOCK if fcntl is None else None
            if lock is not None:
                lock.acquire()
            try:
                if fcntl is not None:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
                current_job = _read_spent(handle)
                if current_job + worst > budget:
                    _state.info = {
                        **_state.info, "request_attempted": False,
                        "provider_request_count": 0, "budget_blocked": True,
                        "budget_spent_usd": round(current_job, 8),
                        "budget_limit_usd": budget,
                        "budget_preflight_estimate_usd": round(worst, 8),
                    }
                    raise BudgetExceeded(
                        f"per-job budget limit reached: spent ${current_job:.4f} "
                        f"of ${budget:.2f}; provider request not sent"
                    )
                try:
                    total_reserved = _remote_ledger().reserve(
                        worst, aggregate_cap, uuid.uuid4().hex
                    )
                except AggregateBudgetExceeded as exc:
                    _state.info = {
                        **_state.info, "request_attempted": False,
                        "provider_request_count": 0, "budget_blocked": True,
                        "budget_limit_usd": aggregate_cap,
                        "budget_preflight_estimate_usd": round(worst, 8),
                    }
                    raise BudgetExceeded(str(exc) + "; provider request not sent") from exc
                # Any failure after this point may have reached the provider.
                try:
                    resp = client.messages.create(**kwargs)
                except Exception as exc:
                    handle.seek(0, os.SEEK_END)
                    handle.write(f"{worst:.8f}\\n")
                    handle.flush()
                    _state.info = {
                        **_state.info, "response_received": False,
                        "budget_charged_usd": round(worst, 8),
                        "budget_reserved_usd": round(worst, 8),
                        "budget_spent_usd": round(total_reserved, 8),
                        "budget_backend": "github_git_ref",
                        "provider_error": f"{type(exc).__name__}: {exc}"[:500],
                    }
                    raise
                usage = getattr(resp, "usage", None)
                if usage is None:
                    charged = worst
                else:
                    used_in = sum(
                        getattr(usage, key, 0) or 0
                        for key in ("input_tokens", "cache_read_input_tokens",
                                    "cache_creation_input_tokens")
                    )
                    used_out = getattr(usage, "output_tokens", 0) or 0
                    charged = _usd(kwargs.get("model"), used_in, used_out)
                handle.seek(0, os.SEEK_END)
                handle.write(f"{charged:.8f}\\n")
                handle.flush()
                job_total = _read_spent(handle)
                _state.info = {
                    **_state.info, "temperature_sent": True, "response_received": True,
                    "input_tokens": getattr(usage, "input_tokens", None),
                    "output_tokens": getattr(usage, "output_tokens", None),
                    "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", None),
                    "cache_creation_input_tokens": getattr(usage, "cache_creation_input_tokens", None),
                    "budget_charged_usd": round(charged, 8),
                    "budget_reserved_usd": round(worst, 8),
                    "budget_spent_usd": round(job_total, 8),
                    "budget_limit_usd": budget,
                    "budget_aggregate_reserved_usd": round(total_reserved, 8),
                    "budget_aggregate_limit_usd": aggregate_cap,
                    "budget_backend": "github_git_ref",
                    "budget_note": "aggregate ledger retains conservative reservation; no refund",
                }
                print(
                    f"    [llm-budget] job=${job_total:.4f}/${budget:.2f}; "
                    f"pilot reserved=${total_reserved:.4f}/${aggregate_cap:.2f}",
                    flush=True,
                )
                return resp
            finally:
                if fcntl is not None:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
                if lock is not None:
                    lock.release()

    path = _ledger()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a+", encoding="utf-8") as handle:
        try:
            import fcntl
        except ImportError:  # pragma: no cover - non-POSIX local development
            fcntl = None
        lock = _LOCAL_BUDGET_LOCK if fcntl is None else None
        if lock is not None:
            lock.acquire()
        try:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            current = _read_spent(handle)
            if current + worst > budget:
                _state.info = {
                    **_state.info, "request_attempted": False,
                    "provider_request_count": 0, "budget_blocked": True,
                    "budget_spent_usd": round(current, 8),
                    "budget_limit_usd": budget,
                    "budget_preflight_estimate_usd": round(worst, 8),
                }
                raise BudgetExceeded(
                    f"budget limit reached: spent ${current:.4f} of ${budget:.2f}; "
                    f"estimated request ${worst:.4f}; provider request not sent"
                )
            try:
                resp = client.messages.create(**kwargs)
            except Exception as exc:
                # The provider may have received/billed the request despite a
                # transport error; reserve the full estimate to avoid overspend.
                handle.seek(0, os.SEEK_END)
                handle.write(f"{worst:.8f}\n")
                handle.flush()
                _state.info = {
                    **_state.info, "response_received": False,
                    "budget_charged_usd": round(worst, 8),
                    "provider_error": f"{type(exc).__name__}: {exc}"[:500],
                }
                raise
            usage = getattr(resp, "usage", None)
            _state.info = {
                **_state.info, "temperature_sent": True, "response_received": True,
                "input_tokens": getattr(usage, "input_tokens", None),
                "output_tokens": getattr(usage, "output_tokens", None),
                "cache_read_input_tokens": getattr(usage, "cache_read_input_tokens", None),
                "cache_creation_input_tokens": getattr(usage, "cache_creation_input_tokens", None),
            }
            if usage is None:
                charged = worst
            else:
                # Charge all input classes at the conservative 1.5x Sonnet input rate.
                used_in = sum(
                    getattr(usage, key, 0) or 0
                    for key in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
                )
                used_out = getattr(usage, "output_tokens", 0) or 0
                charged = _usd(kwargs.get("model"), used_in, used_out)
            handle.seek(0, os.SEEK_END)
            handle.write(f"{charged:.8f}\n")
            handle.flush()
            total = _read_spent(handle)
            _state.info = {
                **_state.info, "budget_charged_usd": round(charged, 8),
                "budget_spent_usd": round(total, 8), "budget_limit_usd": budget,
                "budget_preflight_estimate_usd": round(worst, 8),
            }
            print(
                f"    [llm-budget] call=${charged:.4f}; run total=${total:.4f}/${budget:.2f}",
                flush=True,
            )
            return resp
        finally:
            if fcntl is not None:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            if lock is not None:
                lock.release()
