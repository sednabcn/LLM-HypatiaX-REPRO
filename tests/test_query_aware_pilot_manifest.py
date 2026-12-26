import copy
import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts/ci/validate_query_aware_pilot_manifest.py"
SPEC = importlib.util.spec_from_file_location("pilot_manifest", MODULE_PATH)
pilot_manifest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pilot_manifest)

HASH = "a" * 64


def valid_manifest():
    families = []
    for index in range(8):
        stratum = "familiar_physical" if index < 4 else "novel_synthetic"
        instances = []
        for j in range(2):
            instances.append({
                "instance_id": f"family-{index}-instance-{j}",
                "parameterization_id": f"parameterization-{j}",
                "arrays": {
                    "train_x_sha256": HASH,
                    "train_y_sha256": HASH,
                    "query_x_sha256": HASH,
                    "query_y_sha256": HASH,
                    "train_rows": 64,
                    "query_rows": 16,
                },
            })
        families.append({
            "family_id": f"family-{index}",
            "stratum": stratum,
            "novelty_audit": {"status": "pending", "search_scope": ["repository history", "artifacts", "prompts"]},
            "instances": instances,
        })
    common = {
        "system": "hypatia_v50_2",
        "engine_version": "v50.2",
        "search_budget": {"pysr_seconds": 180, "method_seconds": 1020},
        "timeout_policy": "same",
        "retry_policy": "same",
        "selection_policy": "nested_fresh_structure_search",
        "llm_proposals_enabled": False,
    }
    h = copy.deepcopy(common)
    h["llm_proposals_enabled"] = True
    return {
        "schema_version": 1,
        "protocol_id": "query_aware_far_extrapolation_pilot",
        "status": "draft",
        "seeds": [42, 99, 123],
        "families": families,
        "arms": {
            "P": {"config": {"system": "pysr_only", "search_budget": {"pysr_seconds": 180, "method_seconds": 1020}, "timeout_policy": "same", "retry_policy": "same"}},
            "N": {"config": common},
            "H": {"config": h},
        },
        "information_contract": {
            "same_training_arrays_for_all_arms": True,
            "same_query_coordinates_for_all_arms": True,
            "query_coordinates_unlabeled": True,
            "query_targets_sealed_until_predictions_frozen": True,
            "selection_uses_training_rows_only": True,
            "fresh_structure_search_per_inner_fold": True,
            "equation_identity_withheld_from_all_arms": True,
            "query_targets_used_for_selection": False,
            "query_targets_in_llm_prompt": False,
        },
        "budget": {
            "aggregate_cap_usd": 2.0,
            "per_job_cap_usd": 1.0,
            "aggregate_enforcement": "shared_atomic_ledger",
            "ledger_scope_key": "query-aware-pilot-v1",
            "provider_calls_authorized": False,
        },
    }


class TestPilotManifest(unittest.TestCase):
    def test_valid_draft_passes_with_warning(self):
        warnings = pilot_manifest.validate_manifest(valid_manifest())
        self.assertTrue(any("draft manifest" in warning for warning in warnings))

    def test_rejects_unbalanced_strata(self):
        manifest = valid_manifest()
        manifest["families"][4]["stratum"] = "familiar_physical"
        with self.assertRaises(pilot_manifest.ManifestError):
            pilot_manifest.validate_manifest(manifest)

    def test_rejects_h_n_configuration_drift(self):
        manifest = valid_manifest()
        manifest["arms"]["H"]["config"]["search_budget"]["pysr_seconds"] = 60
        with self.assertRaises(pilot_manifest.ManifestError):
            pilot_manifest.validate_manifest(manifest)

    def test_rejects_p_budget_mismatch(self):
        manifest = valid_manifest()
        manifest["arms"]["P"]["config"]["search_budget"]["pysr_seconds"] = 60
        with self.assertRaises(pilot_manifest.ManifestError):
            pilot_manifest.validate_manifest(manifest)

    def test_rejects_query_target_leakage(self):
        manifest = valid_manifest()
        manifest["information_contract"]["query_targets_in_llm_prompt"] = True
        with self.assertRaises(pilot_manifest.ManifestError):
            pilot_manifest.validate_manifest(manifest)

    def test_rejects_per_job_cap_above_aggregate(self):
        manifest = valid_manifest()
        manifest["budget"]["per_job_cap_usd"] = 3.0
        with self.assertRaises(pilot_manifest.ManifestError):
            pilot_manifest.validate_manifest(manifest)

    def test_rejects_provider_authorization_in_preflight(self):
        manifest = valid_manifest()
        manifest["budget"]["provider_calls_authorized"] = True
        with self.assertRaises(pilot_manifest.ManifestError):
            pilot_manifest.validate_manifest(manifest)

    def test_prompt_cost_estimate_is_offline_and_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            prompt_dir = Path(tmp)
            (prompt_dir / "one.txt").write_text("abcdefgh", encoding="utf-8")
            estimate = pilot_manifest.estimate_prompt_cost(prompt_dir, 100, 1.0, 2.0)
        self.assertEqual(estimate["estimated_input_tokens"], 4)
        self.assertEqual(estimate["assumed_max_output_tokens"], 100)
        self.assertEqual(estimate["estimate_type"],
                         "offline_character_heuristic_not_provider_usage")


if __name__ == "__main__":
    unittest.main()
