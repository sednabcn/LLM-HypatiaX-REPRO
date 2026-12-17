"""Tests for strict three-arm DeFi aggregation contracts."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PATH = ROOT / "scripts/ci/aggregate_exp1_hypatiax_stats_defi.py"
SPEC = importlib.util.spec_from_file_location("defi_stats_aggregate", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)

SOURCE_PROVENANCE = {
    "git_commit_sha": "test-commit",
    "source_identity_sha256": "test-source-hash",
    "source_file_sha256": {"runner": "abc"},
    "provenance_status": "verified_source_hashes",
}


def _row(equation, arm, seed=42):
    return {
        "equation_id": equation, "arm": arm, "seed": seed,
        "source_provenance": SOURCE_PROVENANCE,
        "status": "completed", "test_r2": 0.9,
        "llm_enabled": arm == "hypatia",
        "llm_called": arm == "hypatia",
        "equation_specific_candidate_shortcut": False,
        "dataset_hash": "data", "feature_hash": "x", "target_hash": "y",
        "train_index_hash": "tr", "validation_fit_index_hash": "fit",
        "validation_index_hash": "val", "test_index_hash": "te",
    }


def test_validator_accepts_complete_matched_arm_unit():
    rows = [_row("eq1", arm) for arm in MODULE.ARMS]
    errors, accepted = MODULE.validate(
        [{"seed": 42, "source_provenance": SOURCE_PROVENANCE, "records": rows}], ["eq1"]
    )
    assert errors == []
    assert len(accepted) == 3



def test_validator_rejects_unknown_or_mixed_source_provenance():
    rows = [_row("eq1", arm) for arm in MODULE.ARMS]
    errors, _ = MODULE.validate([{"seed": 42, "records": rows}], ["eq1"])
    assert any("source-code provenance is missing" in error for error in errors)

    rows = [_row("eq1", arm) for arm in MODULE.ARMS]
    rows[0]["source_provenance"] = {"provenance_status": "unknown"}
    errors, _ = MODULE.validate(
        [{"seed": 42, "source_provenance": SOURCE_PROVENANCE, "records": rows}],
        ["eq1"],
    )
    assert any("source provenance missing or differs" in error for error in errors)


def test_validator_rejects_cross_arm_data_mismatch():
    rows = [_row("eq1", arm) for arm in MODULE.ARMS]
    rows[-1]["dataset_hash"] = "different"
    errors, _ = MODULE.validate([{"seed": 42, "source_provenance": SOURCE_PROVENANCE, "records": rows}], ["eq1"])
    assert any("dataset_hash" in error for error in errors)


def test_validator_rejects_missing_arm_and_enabled_flag_drift():
    rows = [_row("eq1", arm) for arm in MODULE.ARMS[:-1]]
    errors, _ = MODULE.validate([{"seed": 42, "records": rows}], ["eq1"])
    assert any("missing=" in error for error in errors)

    rows = [_row("eq1", arm) for arm in MODULE.ARMS]
    rows[0]["llm_enabled"] = True
    errors, _ = MODULE.validate([{"seed": 42, "records": rows}], ["eq1"])
    assert any("llm_enabled mismatch" in error for error in errors)


def test_cluster_inference_is_deterministic_and_uses_equation_families():
    groups = {
        "eq1": __import__("numpy").array([0.1, 0.2, 0.3]),
        "eq2": __import__("numpy").array([-0.1, 0.0, 0.1]),
        "eq3": __import__("numpy").array([0.2, 0.1, 0.2]),
    }
    a = MODULE.infer(groups, 17, 500, 1000)
    b = MODULE.infer(groups, 17, 500, 1000)
    assert a == b
    assert a["status"] == "estimated"
    assert a["n_equation_families"] == 3
    assert a["n_pairs"] == 9



def test_family_merger_builds_cumulative_a_then_b_checkpoint(tmp_path, monkeypatch):
    from scripts.ci import merge_exp1_hypatiax_stats_defi_families as merger
    from hypatiax.experiments.benchmarks.defi_stats_families import (
        FAMILIES, cases_for_family, manifest_sha256,
    )

    cases = [{"name": f"case-{index}"} for index in range(4)]
    monkeypatch.setattr(merger, "_catalogue", lambda: cases)
    family_results = tmp_path / "family-results"
    checkpoint = tmp_path / "checkpoint"
    split = "4060"
    run_id = "test-cumulative-001"
    digest = manifest_sha256(cases)

    later_commit = {**SOURCE_PROVENANCE, "git_commit_sha": "later-commit"}

    def make_payload(family, seed, provenance=None):
        provenance = provenance or (later_commit if family != "A" else SOURCE_PROVENANCE)
        names = [item["name"] for item in cases_for_family(cases, family)]
        records = []
        for equation in names:
            for arm in MODULE.ARMS:
                row = _row(equation, arm, seed=seed)
                row["source_provenance"] = provenance
                row["model_config"] = {
                    "niterations": 100, "populations": 20, "pysr_timeout_seconds": 300,
                    "llm_model": "test", "llm_temperature": 0.25,
                    "hypatia_max_retries": 2, "llm_n_candidates": 3,
                    "equation_specific_candidate_shortcut": False,
                }
                records.append(row)
        return {
            "schema_version": 1,
            "experiment_id": f"exp1_hypatiax_stats_{split}_seeds",
            "split_protocol": f"pca_{split}_pc1",
            "seed": seed,
            "expected_seeds": list(MODULE.SEEDS),
            "arms": list(MODULE.ARMS),
            "family": family,
            "family_manifest_sha256": digest,
            "run_config": {
                "niterations": 100, "populations": 20, "pysr_timeout_seconds": 300,
                "llm_model": "test", "llm_temperature": 0.25,
                "hypatia_max_retries": 2, "llm_n_candidates": 3,
                "equation_specific_candidate_shortcut": False,
            },
            "environment": {"python": "3.12", "llm_model": "test"},
            "source_provenance": provenance,
            "records": records,
            "equation_count": len(names),
            "record_count": len(records),
        }

    for family in ("A", "B"):
        for seed in MODULE.SEEDS:
            out = family_results / f"seed{seed}" / f"exp1_hypatiax_stats_{split}_seed{seed}.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(__import__("json").dumps(make_payload(family, seed)))
        manifest = merger.merge_family(
            family_results, checkpoint, family, split, run_id, force_rerun=False
        )
        assert manifest["families_completed"] == list(FAMILIES[: FAMILIES.index(family) + 1])

    saved = __import__("json").loads(
        (checkpoint / "seed42" / f"exp1_hypatiax_stats_{split}_seed42.json").read_text()
    )
    assert saved["families_completed"] == ["A", "B"]
    assert saved["equation_count"] == 2
    assert saved["record_count"] == 2 * len(MODULE.ARMS)

    # Same hashed source, different commit label: carried-over records are re-stamped.
    assert saved["source_provenance"] == later_commit
    assert all(row["source_provenance"] == later_commit for row in saved["records"])
    assert saved["family_source_commits"] == {"A": "test-commit", "B": "later-commit"}

    # Genuinely different source code must be refused.
    import pytest
    changed = {**later_commit, "source_identity_sha256": "different-source-hash"}
    for seed in MODULE.SEEDS:
        out = family_results / f"seed{seed}" / f"exp1_hypatiax_stats_{split}_seed{seed}.json"
        out.write_text(__import__("json").dumps(make_payload("C", seed, changed)))
    with pytest.raises(ValueError, match="source code changed between families"):
        merger.merge_family(family_results, checkpoint, "C", split, run_id)


def test_defi_family_config_preflight_rejects_search_budget_drift(tmp_path):
    import json
    import pytest
    from scripts.ci.validate_exp1_defi_family_config import validate

    root = tmp_path / "checkpoint"
    seed_dir = root / "seed42"
    seed_dir.mkdir(parents=True)
    payload = {
        "family": "B",
        "families_completed": ["A", "B"],
        "defi_stats_run_id": "campaign-1",
        "run_config": {
            "niterations": 100,
            "populations": 20,
            "pysr_timeout_seconds": 300,
        },
    }
    (seed_dir / "exp1_hypatiax_stats_8020_seed42.json").write_text(
        json.dumps(payload), encoding="utf-8"
    )

    result = validate(root, "C", "8020", 42, "campaign-1", 100, 20, 300)
    assert result["validated"] is True
    with pytest.raises(ValueError, match="iterations: requested 200, checkpoint 100"):
        validate(root, "C", "8020", 42, "campaign-1", 200, 100, 300)
    with pytest.raises(ValueError, match="run_id mismatch"):
        validate(root, "C", "8020", 42, "other-campaign", 100, 20, 300)


def test_defi_family_config_preflight_requires_immediate_predecessor(tmp_path):
    import json
    import pytest
    from scripts.ci.validate_exp1_defi_family_config import validate

    seed_dir = tmp_path / "seed42"
    seed_dir.mkdir(parents=True)
    (seed_dir / "exp1_hypatiax_stats_8020_seed42.json").write_text(
        json.dumps({
            "family": "A",
            "families_completed": ["A"],
            "defi_stats_run_id": "campaign-1",
            "run_config": {
                "niterations": 100, "populations": 20,
                "pysr_timeout_seconds": 300,
            },
        }),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="requires predecessor B"):
        validate(tmp_path, "C", "8020", 42, "campaign-1", 100, 20, 300)


def test_workflow_preflights_family_budget_before_expensive_setup():
    import yaml
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    workflow = yaml.safe_load(
        (root / ".github/workflows/ci_runner_repro.yml").read_text(encoding="utf-8")
    )
    steps = workflow["jobs"]["defi_stats_worker"]["steps"]
    names = [step.get("name") for step in steps]
    preserve = names.index("Preserve DeFi preflight validator before checkpoint checkout")
    preserve_checkpoint = names.index("Preserve cumulative predecessor checkpoint before per-seed checkout")
    checkpoint_checkout = names.index("Prepare per-seed Git case checkpoint branch")
    preflight = names.index("Preflight DeFi family search-budget continuity")
    setup_python = names.index("Set up Python")
    install = names.index("Install Python dependencies")
    assert preserve < preserve_checkpoint < checkpoint_checkout < preflight < setup_python < install
    assert "validate_exp1_defi_family_config.py" in steps[preserve]["run"]
    assert "benchmark/defi-stats/${RUN_ID}-${SPLIT}" in steps[preserve_checkpoint]["run"]
    assert "git show" in steps[preserve_checkpoint]["run"]
    assert "defi_stats_checkpoints/${RUN_ID}/${SPLIT}/seed${SEED}" in steps[preserve_checkpoint]["run"]
    assert "${RUNNER_TEMP}/defi-checkpoints/${RUN_ID}/${SPLIT}" in steps[preflight]["run"]
    assert "validate_exp1_defi_family_config.py" in steps[preflight]["run"]

    # The worker-side force-rerun path can create a Git commit before the
    # later aggregation job's own Git identity setup.
    worker_checkout = steps[checkpoint_checkout]["run"]
    assert 'git config user.name "github-actions[bot]"' in worker_checkout
    assert 'git config user.email "41898282+github-actions[bot]@users.noreply.github.com"' in worker_checkout
    run_benchmark = names.index("Run DeFi three-arm benchmark")
    assert checkpoint_checkout < run_benchmark

    aggregate_steps = workflow["jobs"]["defi_stats_aggregate"]["steps"]
    aggregate_names = [step.get("name") for step in aggregate_steps]
    aggregate_preserve = aggregate_names.index(
        "Preserve DeFi finalizer and strict aggregator before checkpoint checkout"
    )
    aggregate_commit = aggregate_names.index("Validate and commit cumulative family checkpoint")
    assert aggregate_preserve < aggregate_commit
    assert "finalize_exp1_hypatiax_stats_defi.py" in aggregate_steps[aggregate_preserve]["run"]
    assert "aggregate_exp1_hypatiax_stats_defi.py" in aggregate_steps[aggregate_preserve]["run"]
    assert "${RUNNER_TEMP}/defi-finalizer" in aggregate_steps[aggregate_preserve]["run"]
    assert "${RUNNER_TEMP}/defi-finalizer/finalize_exp1_hypatiax_stats_defi.py" in aggregate_steps[aggregate_commit]["run"]


def test_primary_contrast_is_explicitly_not_estimable_without_completed_pairs():
    result = MODULE.infer({}, seed=17, n_boot=100, n_perm=100)
    assert result["status"] == "not_estimable"
    assert result["n_equation_families"] == 0
    assert result["n_pairs"] == 0
    assert result["mean"] is None
    assert result["sign_flip_p"] is None
    assert "no equation-seed pairs" in result["reason"]
