#!/usr/bin/env python3
"""Offline unit tests for the Paper 1 Core-15 analysis (no model/API calls)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paper1_analyze_core15 as paper1


def fixture():
    data, provenance = {}, {}
    fields = {
        "source_revision": "test-revision",
        "benchmark_script_sha256": "a" * 64,
        "engine_version": "test-engine",
        "populations": 30,
        "niterations": 1000,
        "pysr_timeout_s": 1100,
        "method_timeout_s": 900,
        "hypatia_max_retries": 3,
        "post_process_budget_s": 300,
        "model_string": "test-model",
        "flags": {"strict": True},
        "search_profile": "baseline",
        "search_overrides": {},
        "split_method": "random",
        "split_test_size": 0.2,
        "split_label": "random_80_20",
        "split_protocol_version": "test-v1",
    }
    for seed in paper1.SEEDS:
        provenance[seed] = {"seed": seed, **fields}
        data[seed] = {}
        for eq in range(15):
            data[seed][str(eq)] = {
                "name": f"equation-{eq}", "domain": "test",
                "pysr_only": {"completed": True, "success": True,
                              "test_scope": "untouched_outer_test", "test_r2": 0.5},
                "hypatia": {"completed": True, "success": True,
                            "test_scope": "untouched_outer_test", "test_r2": 0.8,
                            "llm_attempted": True, "llm_called": True},
                "hypatia_nollm": {"completed": True, "success": True,
                                  "test_scope": "untouched_outer_test", "test_r2": 0.7,
                                  "llm_attempted": False, "llm_called": False},
            }
    return data, provenance


class Paper1AnalysisTests(unittest.TestCase):
    def test_paired_equation_level_effect(self):
        data, provenance = fixture()
        result = paper1.analyze(data, provenance, bootstrap_reps=1000)
        self.assertAlmostEqual(result["paired_equation_mean_delta_test_r2"], 0.1)
        self.assertEqual(result["n_equations_with_paired_finite_metrics"], 15)
        self.assertEqual(result["arm_completion"]["hypatia"]["attempted"], 75)
        self.assertEqual(result["llm_execution_telemetry"]["no_llm_arm_calls"], 0)

    def test_fails_if_no_llm_arm_calls_provider(self):
        data, provenance = fixture()
        data[42]["0"]["hypatia_nollm"]["llm_called"] = True
        with self.assertRaisesRegex(ValueError, "LLM-off treatment contract"):
            paper1.analyze(data, provenance, bootstrap_reps=1000)

    def test_fails_if_no_llm_telemetry_is_missing(self):
        data, provenance = fixture()
        del data[42]["0"]["hypatia_nollm"]["llm_attempted"]
        with self.assertRaisesRegex(ValueError, "LLM-off treatment contract"):
            paper1.analyze(data, provenance, bootstrap_reps=1000)


if __name__ == "__main__":
    unittest.main()
