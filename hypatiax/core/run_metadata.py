"""Reproducibility metadata recorded in every benchmark output (task 8).

Records what is needed to re-run or audit a result: code revision, library
versions, LLM model and sampling settings, HYPATIAX_* flags, and SHA-256 of the
source files that define the prompts. Prompt text lives in code, so the file
hashes act as prompt-template hashes: any prompt edit changes them.
"""
from __future__ import annotations

import hashlib
import importlib
import os
import platform
import subprocess
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
REQUIRED_KEYS = ("schema_version", "git_sha", "python", "packages", "llm", "prompt_source_sha256")

_PACKAGES = ("numpy", "scipy", "pandas", "sklearn", "sympy", "torch", "pysr", "anthropic")
_REPO = Path(__file__).resolve().parents[2]
_PROMPT_SOURCES = (
    "hypatiax/core/base_pure_llm/baseline_pure_llm_defi_discovery.py",
    "hypatiax/core/generation/hybrid_all_domains_llm_nn/hybrid_system_llm_nn_all_domains.py",
    "hypatiax/core/generation/hybrid_defi_system/hybrid_system_nn_defi_domain.py",
    "hypatiax/tools/symbolic/symbolic_engine.py",
    "hypatiax/tools/symbolic/hybrid_system_v50_2.py",
)


def _git_sha() -> str | None:
    sha = os.environ.get("GITHUB_SHA")
    if sha:
        return sha
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=_REPO, capture_output=True,
            text=True, timeout=10, check=True,
        ).stdout.strip() or None
    except Exception:
        return None


def _version(name: str) -> str | None:
    try:
        return str(getattr(importlib.import_module(name), "__version__", "unknown"))
    except Exception:
        return None


def _sha256_file(rel: str) -> str | None:
    try:
        return hashlib.sha256((_REPO / rel).read_bytes()).hexdigest()
    except OSError:
        return None


def collect_run_metadata() -> dict[str, Any]:
    try:
        from hypatiax.core.llm_call import configured_temperature
        temperature = configured_temperature()
    except Exception:
        temperature = None
    return {
        "schema_version": SCHEMA_VERSION,
        "git_sha": _git_sha(),
        "github_run_id": os.environ.get("GITHUB_RUN_ID"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {name: _version(name) for name in _PACKAGES},
        "llm": {
            "model": os.environ.get("HYPATIAX_LLM_MODEL", "claude-sonnet-4-6"),
            "temperature_requested": temperature,
            "provider": "anthropic",
        },
        "hypatiax_env": {k: v for k, v in sorted(os.environ.items())
                         if k.startswith("HYPATIAX_") and "KEY" not in k and "TOKEN" not in k},
        "prompt_source_sha256": {rel: _sha256_file(rel) for rel in _PROMPT_SOURCES},
    }


def missing_required(meta: Any) -> list[str]:
    """Return required keys that are absent or empty (for validators)."""
    if not isinstance(meta, dict):
        return list(REQUIRED_KEYS)
    out = [k for k in REQUIRED_KEYS if not meta.get(k)]
    if isinstance(meta.get("llm"), dict) and not meta["llm"].get("model"):
        out.append("llm.model")
    return out
