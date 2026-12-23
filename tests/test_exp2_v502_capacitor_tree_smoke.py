"""Tests for capacitor tree-smoke protocol provenance extraction."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CI_DIR = ROOT / "scripts" / "ci"
if str(CI_DIR) not in sys.path:
    sys.path.insert(0, str(CI_DIR))

from run_exp2_hybrid_discovery_v502_capacitor_tree_smoke import _extract_runtime_audits


def test_extract_runtime_audits_finds_nested_engine_and_worker_provenance():
    method_result = {
        "metadata": {"unrelated": True},
        "discovery": {
            "provenance": {
                "fold_local_candidate_promotion": {
                    "enabled": True,
                    "discovered": 3,
                    "unique_identity_safe_expressions": 2,
                    "subtree_composition": {
                        "enabled": True,
                        "candidate_count": 4,
                        "promoted_to_candidate_pool": 2,
                        "far_test_data_used": False,
                    },
                }
            }
        },
        "benchmark_provenance": {
            "llm_requested": True,
            "llm_mode_requested": "hybrid",
            "llm_mode_active": "hybrid",
            "llm_attempted": True,
            "llm_called": True,
            "llm_source": "delegate",
            "llm_attempts": [{"llm_called": True}],
        },
    }
    promotion, llm = _extract_runtime_audits(method_result)
    assert promotion["enabled"] is True
    assert promotion["subtree_composition"]["candidate_count"] == 4
    assert promotion["subtree_composition"]["far_test_data_used"] is False
    assert llm["llm_requested"] is True
    assert llm["llm_mode_requested"] == "hybrid"
    assert llm["llm_called"] is True


def test_extract_runtime_audits_fails_closed_when_audit_is_absent():
    promotion, llm = _extract_runtime_audits({"metadata": {}})
    assert promotion == {}
    assert llm == {}



def test_far_test_use_audit_preserves_false_true_and_unknown():
    from run_exp2_hybrid_discovery_v502_capacitor_tree_smoke import (
        _far_test_data_used_for_generation_or_selection,
    )

    assert _far_test_data_used_for_generation_or_selection(
        {"far_test_data_used": False}
    ) is False
    assert _far_test_data_used_for_generation_or_selection(
        {"far_test_data_used": True}
    ) is True
    assert _far_test_data_used_for_generation_or_selection({}) is None
    assert _far_test_data_used_for_generation_or_selection(None) is None
