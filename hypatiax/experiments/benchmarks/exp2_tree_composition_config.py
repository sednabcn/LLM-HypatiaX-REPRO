"""Opt-in switch for fold-subtree candidate composition in Exp2 diagnostics."""
from __future__ import annotations

import os


def fold_subtree_composition_enabled() -> bool:
    """Return true only when the dedicated workflow explicitly opts in."""
    return os.environ.get("HYPATIAX_ENABLE_FOLD_SUBTREE_COMPOSITION", "0").strip() == "1"
