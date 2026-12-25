"""Explicit LLM-mode contract for the Exp2 HybridDiscovery method."""

from __future__ import annotations

from collections.abc import Mapping
import os


def resolve_exp2_hybrid_llm_settings(environ: Mapping[str, str] | None = None) -> tuple[bool, str]:
    """Return (use_llm, llm_mode); reject ambiguous environment values.

    The default preserves the registered hybrid benchmark. Diagnostic callers
    may set HYPATIAX_EXP2_HYBRID_USE_LLM=0 to request a genuine PySR-only arm.
    This is deliberately separate from HYPATIAX_NOLLM_ARM, which is an Exp1
    ablation-arm selector and does not control Exp2.
    """
    source = os.environ if environ is None else environ
    raw = str(source.get("HYPATIAX_EXP2_HYBRID_USE_LLM", "1")).strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return True, "hybrid"
    if raw in {"0", "false", "no", "off"}:
        return False, "none"
    raise ValueError(
        "HYPATIAX_EXP2_HYBRID_USE_LLM must be one of "
        "1/true/yes/on or 0/false/no/off"
    )
