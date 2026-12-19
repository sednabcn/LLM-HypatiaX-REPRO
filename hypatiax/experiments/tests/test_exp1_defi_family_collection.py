"""Regression tests for the no-compute DeFi family/seed collector."""
import json
from pathlib import Path

from scripts.ci import collect_exp1_hypatiax_stats_defi as collector
from hypatiax.experiments.benchmarks.defi_stats_families import (
    FAMILIES, cases_for_family, manifest_sha256,
)


def _payload(cases, family, seed, split="8020"):
    names = [str(item["name"]) for item in cases_for_family(cases, family)]
    records = []
    for equation in names:
        for arm in collector.ARMS:
            records.append({
                "equation_id": equation,
                "arm": arm,
                "seed": seed,
                "status": "completed",
                "equation_specific_candidate_shortcut": False,
                "llm_enabled": arm == "hypatia",
                "test_r2": 0.5,
            })
    return {
        "schema_version": 1,
        "experiment_id": f"exp1_hypatiax_stats_{split}_seeds",
        "split_protocol": f"pca_{split}_pc1",
        "seed": seed,
        "expected_seeds": list(collector.SEEDS),
        "arms": list(collector.ARMS),
        "family": family,
        "family_case_names": names,
        "family_manifest_sha256": manifest_sha256(cases),
        "campaign_id": "test-campaign",
        "source_commit_sha": f"{seed:040x}",
        "source_provenance": {
            "provenance_status": "verified_source_hashes",
            "git_commit_sha": f"{seed:040x}",
            "source_identity_sha256": "b" * 64,
            "source_file_sha256": {"benchmark.py": "c" * 64},
        },
        "workflow_run_id": "12345",
        "workflow_run_attempt": "1",
        "equation_count": len(names),
        "record_count": len(records),
        "run_config": {"niterations": 100, "populations": 20},
        "environment": {"catalogue_sha256": "catalogue-sha"},
        "records": records,
    }


def _write(root, cases, family, seed, split="8020"):
    root.mkdir(parents=True, exist_ok=True)
    path = root / collector._filename(split, seed, family)
    path.write_text(json.dumps(_payload(cases, family, seed, split)), encoding="utf-8")
    return path


def test_collector_selects_one_seed_across_all_four_families(tmp_path):
    cases = [{"name": f"case-{i}"} for i in range(8)]
    source = tmp_path / "family_results"
    for family in FAMILIES:
        _write(source, cases, family, 42)
    manifest = collector.collect(
        source, tmp_path / "collected", "8020",
        seeds=[42], families=None, catalogue=cases,
    )
    assert manifest["complete"] is True
    assert manifest["collected_combinations"] == 4
    assert manifest["record_count"] == 8 * len(collector.ARMS)
    combined = json.loads((tmp_path / "collected" / "collected_records.json").read_text())
    assert {row["seed"] for row in combined} == {42}
    assert {row["equation_id"] for row in combined} == {f"case-{i}" for i in range(8)}


def test_collector_selects_one_family_across_seeds(tmp_path):
    cases = [{"name": f"case-{i}"} for i in range(8)]
    source = tmp_path / "family_results"
    for seed in collector.SEEDS:
        _write(source, cases, "D", seed, split="4060")
    manifest = collector.collect(
        source, tmp_path / "collected", "4060",
        seeds=None, families=["D"], catalogue=cases,
    )
    assert manifest["complete"] is True
    assert manifest["collected_combinations"] == 5
    assert manifest["selected_families"] == ["D"]
    assert {item["source_commit_sha"] for item in manifest["files"]} == {f"{seed:040x}" for seed in collector.SEEDS}
    assert all(item["source_provenance_status"] == "verified_source_hashes" for item in manifest["files"])
    assert all(item["source_identity_sha256"] == "b" * 64 for item in manifest["files"])
    assert all(item["source_file_sha256"] == {"benchmark.py": "c" * 64} for item in manifest["files"])


def test_collector_reports_missing_files_without_recomputing_or_failing(tmp_path):
    cases = [{"name": f"case-{i}"} for i in range(8)]
    source = tmp_path / "family_results"
    _write(source, cases, "A", 42)
    manifest = collector.collect(
        source, tmp_path / "collected", "8020",
        seeds=[42], families=list(FAMILIES), catalogue=cases,
    )
    assert manifest["validated"] is True
    assert manifest["complete"] is False
    assert manifest["collected_combinations"] == 1
    assert {(item["seed"], item["family"]) for item in manifest["missing_combinations"]} == {
        (42, "B"), (42, "C"), (42, "D")
    }


def test_collector_rejects_wrong_family_or_arm_coverage(tmp_path):
    cases = [{"name": f"case-{i}"} for i in range(8)]
    source = tmp_path / "family_results"
    path = _write(source, cases, "A", 42)
    payload = json.loads(path.read_text())
    payload["records"].pop()
    path.write_text(json.dumps(payload))
    manifest = collector.collect(
        source, tmp_path / "collected", "8020",
        seeds=[42], families=["A"], catalogue=cases,
    )
    assert manifest["validated"] is False
    assert manifest["invalid_combinations"][0]["family"] == "A"


def test_worker_uses_required_seed_family_filename_for_family_runs():
    source = (
        Path(__file__).resolve().parents[3]
        / "hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py"
    ).read_text(encoding="utf-8")
    assert 'f"exp1_hypatiax_stats_{split}-seed-{seed}--family-{family}.json"' in source


def test_collection_mode_is_integrated_into_main_runner_and_gates_all_experiment_jobs():
    workflow = (
        Path(__file__).resolve().parents[3]
        / ".github/workflows/ci_runner_repro.yml"
    ).read_text(encoding="utf-8")
    assert "campaign_action" in workflow
    assert "collect_defi_campaign:" in workflow
    assert "collect_exp1_hypatiax_stats_defi.py" in workflow
    assert "Collect committed DeFi family results (no experiment workers)" in workflow
    assert "campaign_action == 'validate'" in workflow
    assert "campaign_action == 'recovery_manifest'" in workflow
    assert "no experiment workers" in workflow
    assert "Recover committed per-seed family files" in workflow
    assert "Run DeFi three-arm benchmark" in workflow


def test_collector_rejects_cross_campaign_and_manifest_mismatch(tmp_path):
    import pytest

    cases = [{"name": f"case-{i}"} for i in range(8)]
    source = tmp_path / "family_results"
    path = _write(source, cases, "A", 42)
    payload = json.loads(path.read_text())
    payload["campaign_id"] = "different-campaign"
    path.write_text(json.dumps(payload))
    manifest = collector.collect(
        source, tmp_path / "collected", "8020",
        seeds=[42], families=["A"], catalogue=cases,
        campaign_id="expected-campaign",
    )
    assert manifest["validated"] is False
    assert "campaign_id mismatch" in manifest["invalid_combinations"][0]["error"]


def test_worker_commits_per_seed_results_and_campaign_archives_them():
    workflow = (
        Path(__file__).resolve().parents[3]
        / ".github/workflows/ci_runner_repro.yml"
    ).read_text(encoding="utf-8")
    assert "Commit immutable family result to its seed branch" in workflow
    assert 'git push origin "HEAD:refs/heads/benchmark/defi-stats/${RUN_ID}-${SPLIT}-seed-${SEED}"' in workflow
    assert 'git add -f "${CHECKPOINT_ROOT}" "${CHECKPOINT_ROOT%/*}/family_results"' in workflow
    assert "Invalidate stale family results before an explicit rerun" in workflow


def test_catalogue_is_lightweight_and_available_to_collection_without_ml_stack():
    source = (
        Path(__file__).resolve().parents[2]
        / "experiments/benchmarks/defi_stats_catalogue.py"
    ).read_text(encoding="utf-8")
    assert "import numpy" not in source
    assert "import torch" not in source
    assert "import scipy" not in source
    cases = collector._catalogue()
    assert len(cases) == 74
    assert len({item["name"] for item in cases}) == 74


def test_legacy_checkpoint_inventory_distinguishes_data_from_campaign_provenance():
    from scripts.ci.inventory_exp1_hypatiax_stats_defi_checkpoints import inspect_checkpoint

    payload = {
        "schema_version": 1,
        "seed": 42,
        "split": "8020",
        "family": "A",
        "case_name": "case-a",
        "family_manifest_sha256": "manifest",
        "run_config": {"niterations": 100},
        "source_provenance": {
            "provenance_status": "verified_source_hashes",
            "git_commit_sha": "a" * 40,
            "source_file_sha256": {"runner": "b" * 64},
        },
        "records": [
            {
                "equation_id": "case-a",
                "arm": arm,
                "seed": 42,
                "status": "completed",
                "equation_specific_candidate_shortcut": False,
            }
            for arm in ("pysr_only", "hypatia", "hypatia_nollm")
        ],
    }
    problems, missing_campaign = inspect_checkpoint(
        payload, 42, "8020", "A", "case-a", "manifest"
    )
    assert problems == []
    assert missing_campaign == ["campaign_id", "workflow_run_id", "workflow_run_attempt"]


def test_defi_arm_failures_preserve_candidate_and_prediction_stage_diagnostics():
    source = (
        Path(__file__).resolve().parents[2]
        / "experiments/benchmarks/exp1_hypatiax_stats_defi.py"
    ).read_text(encoding="utf-8")
    assert '"candidate_diagnostics"' in source
    assert '"fit_transform_state": result.get("fit_transform_state")' in source
    assert '"fit_expression": result.get("fit_expression")' in source
    assert 'record["failure_stage"] = stage' in source
    assert '"training_only_validation_prediction"' in source
    assert '"legacy_raw_expression_fallback"' in source


def test_collection_workflow_runs_read_only_checkpoint_inventory():
    workflow = (
        Path(__file__).resolve().parents[3]
        / ".github/workflows/ci_runner_repro.yml"
    ).read_text(encoding="utf-8")
    inventory = (
        Path(__file__).resolve().parents[3]
        / "scripts/ci/inventory_exp1_hypatiax_stats_defi_checkpoints.py"
    ).read_text(encoding="utf-8")
    assert "Inventory legacy per-case checkpoints for safe recovery" in workflow
    assert "git ls-tree -r --name-only" in workflow
    assert '[[ "${CASE_PATH}" == *.json ]]' in workflow
    assert "experiment_execution_performed" in inventory
    assert "campaign_provenance_complete" in inventory
    assert "missing_campaign_provenance" in inventory



def test_targeted_family_c_retry_preserves_sibling_arms_and_requires_failed_checkpoint_rows():
    source = (
        Path(__file__).resolve().parents[2]
        / "experiments/benchmarks/exp1_hypatiax_stats_defi.py"
    ).read_text(encoding="utf-8")
    assert '"Funding rate cost": {"hypatia"}' in source
    assert '"Collateral ratio": {"hypatia", "hypatia_nollm"}' in source
    assert '"Expected Shortfall at 99%": {"hypatia"}' in source
    assert 'prior_row.get("status") != "failed"' in source
    assert 'arms_to_run = retry_targets[str(tc["name"])] if retry_c_failures else set(ARMS)' in source
    assert 'records.extend(row for row in cached if str(row.get("arm")) not in wanted_arms)' in source
    assert '"result_scope": "targeted_arm_retry" if retry_c_failures else "complete_family"' in source


def test_targeted_family_c_retry_isolated_in_existing_workflow_without_family_archive_commit():
    workflow = (
        Path(__file__).resolve().parents[3]
        / ".github/workflows/ci_runner_repro.yml"
    ).read_text(encoding="utf-8")
    assert "- retry_c_failures" in workflow
    assert "DEFI_STATS_RETRY_C_FAILURES: \"${{ inputs.campaign_action == 'retry_c_failures' }}\"" in workflow
    assert 'OUT="${OUT}/retry-c-failures-${GITHUB_RUN_ID}"' in workflow
    assert 'if [[ "${RETRY_C_FAILURES}" == "true" ]]; then' in workflow
    assert "no finalized family archive is committed" in workflow
    assert "Targeted C retries require the 8020 DeFi experiment" in workflow
    assert "inputs.campaign_action != 'retry_c_failures'" in workflow
    assert "no finalized family archive is committed" in workflow

def test_targeted_retry_restores_workflow_revision_sources_after_seed_branch_checkout():
    workflow = (
        Path(__file__).resolve().parents[3]
        / ".github/workflows/ci_runner_repro.yml"
    ).read_text(encoding="utf-8")
    preserve = workflow.index("Preserve DeFi execution source from workflow revision")
    checkout = workflow.index("Prepare per-seed Git case checkpoint branch")
    restore = workflow.index("Restore and verify DeFi execution source after checkpoint checkout")
    preflight = workflow.index("Preflight DeFi family search-budget continuity")
    execute = workflow.index("Run DeFi three-arm benchmark")
    assert preserve < checkout < restore < preflight < execute
    assert "if: inputs.aggregate_run_id != ''" in workflow[preserve:checkout]
    assert "run_all.sh" in workflow[preserve:checkout]
    assert 'git show "${WORKFLOW_SHA}:${SOURCE}"' in workflow
    assert 'cp "${SOURCE_DIR}/${SOURCE}" "${SOURCE}"' in workflow
    assert 'sha256sum "${SOURCE}"' in workflow
    assert "run_all.sh does not forward the selected family" in workflow


def test_targeted_retry_selector_is_exactly_three_cases_and_four_arms():
    source = (
        Path(__file__).resolve().parents[2]
        / "experiments/benchmarks/exp1_hypatiax_stats_defi.py"
    ).read_text(encoding="utf-8")
    expected = {
        '"Funding rate cost": {"hypatia"}',
        '"Collateral ratio": {"hypatia", "hypatia_nollm"}',
        '"Expected Shortfall at 99%": {"hypatia"}',
    }
    assert expected.issubset(set(line.strip().rstrip(",") for line in source.splitlines()))
    assert 'cases = [case for case in cases if str(case["name"]) in retry_targets]' in source


def test_family_c_cumulative_restore_is_artifact_only_and_strictly_scoped():
    workflow = (Path(__file__).resolve().parents[3] / ".github" / "workflows" / "ci_runner_repro.yml").read_text(encoding="utf-8")
    assert "- restore_family_c_checkpoint" in workflow
    assert "restore_family_c_cumulative_checkpoint:" in workflow
    assert "if: ${{ inputs.campaign_action == 'restore_family_c_checkpoint' }}" in workflow
    assert "exp1_hypatiax_stats_8020_seeds" in workflow
    assert "collect:8020:all:C:false" in workflow
    assert "--family C --split 8020 --run-id" in workflow
    assert "Prepared five original C archives and five verified A+B predecessors" in workflow
    assert "no experiment workers" in workflow.lower()


def test_validation_and_recovery_manifest_are_distinct_non_execution_stages():
    workflow = (
        Path(__file__).resolve().parents[3]
        / ".github/workflows/ci_runner_repro.yml"
    ).read_text(encoding="utf-8")
    assert "- validate" in workflow
    assert "- recovery_manifest" in workflow
    assert "defi_campaign_validation:" in workflow
    assert "defi_recovery_manifest:" in workflow
    assert "needs: [defi_campaign_validation]" in workflow
    assert 'path: "validation/${{ steps.scope.outputs.campaign_id }}"' in workflow
    assert 'root = Path("validation")' in workflow
    assert 'root = Path("validation") / os.environ["CAMPAIGN_ID"]' not in workflow
    assert "if: ${{ always() && inputs.campaign_action == 'recovery_manifest' && needs.defi_campaign_validation.result == 'success' }}" in workflow
    assert "experiment_execution_performed" in workflow
    assert "recovery_manifest requires collect:<split>:all:all:false" in workflow
    assert "!contains(fromJSON('[\"collect\",\"validate\",\"recovery_manifest\",\"import_family_c_artifacts\",\"restore_family_c_checkpoint\"]'), inputs.campaign_action)" in workflow
    assert 'family == "D" and os.environ["CAMPAIGN_ID"] == "defi74-auto-8020-49876785523"' in workflow



def test_family_c_restore_merger_validation_imports_without_ml_dependencies(monkeypatch):
    import builtins
    import importlib.util

    root = Path(__file__).resolve().parents[3]
    merger_path = root / "scripts/ci/merge_exp1_hypatiax_stats_defi_families.py"
    aggregate_path = root / "scripts/ci/aggregate_exp1_hypatiax_stats_defi.py"
    merger_source = merger_path.read_text(encoding="utf-8")
    aggregate_source = aggregate_path.read_text(encoding="utf-8")

    assert "defi_stats_catalogue.py" in merger_source
    assert "hypatiax_defi_benchmark_v3c.py" not in merger_source
    assert "_load_script(" in merger_source
    assert "from hypatiax.experiments.benchmarks.defi_stats_families import" not in merger_source
    assert "import numpy as np" not in aggregate_source.split("def finite", 1)[0]

    original_import = builtins.__import__

    def reject_numpy(name, *args, **kwargs):
        if name == "numpy" or name.startswith("numpy."):
            raise ModuleNotFoundError("numpy intentionally unavailable in restore test")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", reject_numpy)
    spec = importlib.util.spec_from_file_location("restore_aggregate_no_numpy", aggregate_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    verified_source = {
        "git_commit_sha": "a" * 40,
        "source_file_sha256": {"runner": "b" * 64},
        "source_identity_sha256": "c" * 64,
        "provenance_status": "verified_source_hashes",
    }
    errors, rows = module.validate(
        [{"seed": 42, "records": [], "source_provenance": verified_source}], []
    )
    assert errors == []
    assert rows == []

    merger_spec = importlib.util.spec_from_file_location("restore_merger_no_numpy", merger_path)
    merger = importlib.util.module_from_spec(merger_spec)
    merger_spec.loader.exec_module(merger)
    assert len(merger._catalogue()) == 74
    assert merger.FAMILIES == ("A", "B", "C", "D")


def test_family_aggregate_preserves_commit_provenance_but_compares_source_fingerprints():
    import importlib.util

    root = Path(__file__).resolve().parents[3]
    aggregate_path = root / "scripts/ci/aggregate_exp1_hypatiax_stats_defi.py"
    spec = importlib.util.spec_from_file_location("defi_source_fingerprint_aggregate", aggregate_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def provenance(commit, file_digest="d" * 64):
        return {
            "git_commit_sha": commit,
            "source_file_sha256": {"runner": file_digest},
            "source_identity_sha256": "c" * 64,
            "provenance_status": "verified_source_hashes",
        }

    payload_provenance = provenance("a" * 40)
    records = []
    for arm in ("pysr_only", "hypatia", "hypatia_nollm"):
        records.append({
            "equation_id": "case-1",
            "arm": arm,
            "source_provenance": provenance("b" * 40),
            "equation_specific_candidate_shortcut": False,
            "llm_enabled": arm == "hypatia",
            "llm_called": False,
            "status": "failed",
            "model_config": {"niterations": 1},
            "dataset_hash": "e" * 64,
            "feature_hash": "f" * 64,
            "target_hash": "1" * 64,
            "train_index_hash": "2" * 64,
            "validation_fit_index_hash": "3" * 64,
            "validation_index_hash": "4" * 64,
            "test_index_hash": "5" * 64,
        })
    payload = {
        "seed": 42,
        "environment": {"python": "3.12"},
        "source_provenance": payload_provenance,
        "records": records,
    }

    import copy

    payloads = []
    for index, seed in enumerate((42, 99, 123, 777, 2024)):
        seed_payload = copy.deepcopy(payload)
        seed_payload["seed"] = seed
        seed_payload["source_provenance"] = provenance(f"{index + 1:040x}")
        for record in seed_payload["records"]:
            record["source_provenance"] = provenance(f"{index + 6:040x}")
        payloads.append(seed_payload)

    errors, _ = module.validate(payloads, ["case-1"])
    assert errors == []

    payloads[0]["records"][0]["source_provenance"] = provenance("b" * 40, "9" * 64)
    errors, _ = module.validate(payloads, ["case-1"])
    assert any("benchmark source identity/file hashes differ" in error for error in errors)

    payloads[0]["records"][0]["source_provenance"] = None
    errors, _ = module.validate(payloads, ["case-1"])
    assert any("record source provenance is missing or unverified" in error for error in errors)


def test_defi_aggregate_restores_workflow_revision_merger_after_campaign_checkout():
    workflow = (
        Path(__file__).resolve().parents[3]
        / ".github/workflows/ci_runner_repro.yml"
    ).read_text(encoding="utf-8")
    preserve = workflow.index("Preserve DeFi finalizer, merger, and strict aggregator before checkpoint checkout")
    checkout = workflow.index('git checkout -B "${BRANCH}" "refs/remotes/origin/${BRANCH}"', preserve)
    restore = workflow.index("# Restore and verify workflow-revision DeFi aggregation sources", checkout)
    execute = workflow.index("python scripts/ci/merge_exp1_hypatiax_stats_defi_families.py", restore)
    assert preserve < checkout < restore < execute
    for source in (
        "merge_exp1_hypatiax_stats_defi_families.py",
        "aggregate_exp1_hypatiax_stats_defi.py",
        "defi_stats_families.py",
        "defi_stats_catalogue.py",
    ):
        assert source in workflow[workflow.index("Preserve DeFi finalizer", preserve):restore]
    assert 'CAMPAIGN_ID}" == "defi74-auto-8020-49876785523"' in workflow
    assert 'EXPECTED_SOURCE_RUN="50466505038"' in workflow
    worker = workflow.index("defi_stats_worker:")
    worker_condition = workflow[worker:workflow.index("runs-on:", worker)]
    assert "aggregate_only == true" in worker_condition
