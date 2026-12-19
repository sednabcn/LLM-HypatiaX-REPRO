import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "ci_runner_repro.yml"
FINALIZER_PATH = ROOT / "scripts" / "ci" / "finalize_exp1_hypatiax_stats_defi.py"


def _load_finalizer():
    spec = importlib.util.spec_from_file_location("defi_campaign_finalizer", FINALIZER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_automatic_defi_family_d_uses_single_finalizer_and_uploads_status():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "finalize_exp1_hypatiax_stats_defi.py" in workflow
    assert "--checkpoint-root \"${CHECKPOINT_ROOT}\"" in workflow
    assert "--run-id \"${RUN_ID}\"" in workflow
    assert "Verify strict aggregate report for completed automatic DeFi campaign" not in workflow
    assert "Verify completed DeFi family checkpoint before advancing" in workflow
    assert workflow.index("Verify completed DeFi family checkpoint before advancing") < workflow.index("Dispatch next family in automatic A-D campaign")
    assert "campaign_status.json" in workflow
    assert "Upload validated automatic DeFi aggregate" in workflow
    assert "retention-days: 90" in workflow
    preserve_finalizer = workflow.index('cp scripts/ci/finalize_exp1_hypatiax_stats_defi.py "${FINALIZER_DIR}/finalize_exp1_hypatiax_stats_defi.py"')
    preserve_aggregator = workflow.index('cp scripts/ci/aggregate_exp1_hypatiax_stats_defi.py "${FINALIZER_DIR}/aggregate_exp1_hypatiax_stats_defi.py"')
    preserve_catalogue = workflow.index('cp hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py "${FINALIZER_DIR}/hypatiax_defi_benchmark_v3c.py"')
    preserve_source = workflow.index('git archive HEAD hypatiax | tar -x -C "${SOURCE_DIR}"')
    campaign_checkout = workflow.index('git checkout -B "${BRANCH}" "${GH_SHA}"', preserve_finalizer)
    assert preserve_finalizer < campaign_checkout
    assert preserve_aggregator < campaign_checkout
    assert preserve_catalogue < campaign_checkout
    assert preserve_source < campaign_checkout
    assert 'PYTHONPATH="${RUNNER_TEMP}/defi-source${PYTHONPATH:+:${PYTHONPATH}}"' in workflow
    assert 'HYPATIAX_DEFI_CATALOGUE="${RUNNER_TEMP}/defi-finalizer/hypatiax_defi_benchmark_v3c.py"' in workflow
    assert 'python "${RUNNER_TEMP}/defi-finalizer/finalize_exp1_hypatiax_stats_defi.py"' in workflow


def _make_checkpoint(root):
    split = "4060"
    run_id = "defi74-auto-test-123"
    families = ("A", "B", "C", "D")
    case_map = {
        "A": [f"case-{i:02d}" for i in range(18)],
        "B": [f"case-{i:02d}" for i in range(18, 36)],
        "C": [f"case-{i:02d}" for i in range(36, 55)],
        "D": [f"case-{i:02d}" for i in range(55, 74)],
    }
    manifest = {
        "validated": True,
        "defi_stats_run_id": run_id,
        "split_protocol": "pca_4060_pc1",
        "families_completed": list(families),
        "expected_seeds": [42, 99, 123, 777, 2024],
        "expected_total_cases": 74,
        "expected_case_count": 74,
        "family_case_names": case_map,
        "family_manifest_sha256": "catalogue-hash",
    }
    (root / f"checkpoint_manifest_{split}.json").write_text(json.dumps(manifest))
    for seed in (42, 99, 123, 777, 2024):
        seed_dir = root / f"seed{seed}"
        seed_dir.mkdir()
        payload = {
            "seed": seed,
            "split_protocol": "pca_4060_pc1",
            "family": "D",
            "families_completed": list(families),
            "family_case_names": case_map,
            "defi_stats_run_id": run_id,
            "family_manifest_sha256": "catalogue-hash",
            "equation_count": 74,
            "record_count": 222,
            "arms": ["pysr_only", "hypatia", "hypatia_nollm"],
        }
        (seed_dir / f"exp1_hypatiax_stats_{split}_seed{seed}.json").write_text(json.dumps(payload))
    return split, run_id, "exp1_hypatiax_stats_4060_seeds"


def test_finalizer_runs_aggregate_and_marks_campaign_complete(tmp_path, monkeypatch):
    finalizer = _load_finalizer()
    split, run_id, experiment = _make_checkpoint(tmp_path)

    class FakeAggregator:
        @staticmethod
        def aggregate(root, split, experiment_id=None):
            manifest = {
                "validated": True,
                "experiment_id": experiment_id,
                "expected_seeds": [42, 99, 123, 777, 2024],
                "expected_equations": 74,
                "expected_arm_records": 1110,
                "observed_arm_records": 1110,
                "validation_errors": [],
            }
            (root / f"exp1_hypatiax_stats_{split}_manifest.json").write_text(json.dumps(manifest))
            out = root / f"exp1_hypatiax_stats_{split}_multiseed"
            out.mkdir()
            (out / "summary.json").write_text(json.dumps(manifest))
            (out / "report.md").write_text("validated report")
            (out / "case_seed_records.csv").write_text("seed,equation,arm\n")
            return manifest

    monkeypatch.setattr(finalizer, "_load_aggregator", lambda: FakeAggregator)
    result = finalizer.finalize(tmp_path, split, run_id, experiment)

    assert result["state"] == "campaign_complete"
    assert result["aggregate_validated"] is True
    status = json.loads((tmp_path / "campaign_status.json").read_text())
    assert status["state"] == "campaign_complete"


def test_finalizer_persists_failure_state_for_incomplete_checkpoint(tmp_path):
    finalizer = _load_finalizer()
    with pytest.raises(ValueError, match="checkpoint_manifest"):
        finalizer.finalize(tmp_path, "4060", "defi74-auto-missing", "exp1_hypatiax_stats_4060_seeds")
    status = json.loads((tmp_path / "campaign_status.json").read_text())
    assert status["state"] == "aggregate_failed"
    assert status["state_history"][-1] == "aggregate_failed"



def test_aggregator_uses_preserved_catalogue_path(tmp_path, monkeypatch):
    aggregator_path = ROOT / "scripts" / "ci" / "aggregate_exp1_hypatiax_stats_defi.py"
    spec = importlib.util.spec_from_file_location("defi_catalogue_path_test", aggregator_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    catalogue = tmp_path / "preserved_catalogue.py"
    catalogue.write_text("# preserved source\n", encoding="utf-8")
    monkeypatch.setenv("HYPATIAX_DEFI_CATALOGUE", str(catalogue))
    monkeypatch.delenv("GITHUB_WORKSPACE", raising=False)
    assert module._catalogue_path() == catalogue.resolve()


def test_aggregate_only_recovery_is_pinned_to_current_family_d_artifact_run():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert 'defi74-auto-8020-49876785523' in workflow
    assert 'EXPECTED_SOURCE_RUN="50466505038"' in workflow
    assert 'fromJSON(inputs.experiments).aggregate_only == true' in workflow
    assert 'Verify archived DeFi source run and five seed artifacts' in workflow
    assert '.success_seeds == "42,99,123,777,2024"' in workflow
    assert '.retry_seeds == []' in workflow
    preserve_start = workflow.index("Preserve DeFi finalizer, merger, and strict aggregator before checkpoint checkout")
    preserve_end = workflow.index("Validate aggregate-only recovery request", preserve_start)
    preserve_block = workflow[preserve_start:preserve_end]
    assert 'cp scripts/ci/merge_exp1_hypatiax_stats_defi_families.py "${RUNNER_TEMP}/defi-finalizer/merge_exp1_hypatiax_stats_defi_families.py"' in preserve_block
    assert 'cp hypatiax/experiments/benchmarks/defi_stats_catalogue.py "${RUNNER_TEMP}/defi-finalizer/defi_stats_catalogue.py"' in preserve_block
    assert 'git archive HEAD hypatiax | tar -x -C "${SOURCE_DIR}"' in preserve_block
    import yaml
    workflow_data = yaml.safe_load(workflow)
    assert workflow_data["jobs"]["defi_stats_worker"]["name"] == "DeFi matched ablation worker"
    assert "aggregate_only == true" in workflow_data["jobs"]["defi_stats_worker"]["if"]

