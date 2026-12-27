"""Tests for strict three-arm DeFi aggregation contracts."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PATH = ROOT / "scripts/ci/aggregate_exp1_hypatiax_stats_defi.py"
SPEC = importlib.util.spec_from_file_location("defi_stats_aggregate", PATH)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(MODULE)


def _row(equation, arm, seed=42):
    return {
        "equation_id": equation, "arm": arm, "seed": seed,
        "source_provenance": {
            "provenance_status": "verified_source_hashes",
            "git_commit_sha": "a" * 40,
            "source_identity_sha256": "c" * 64,
            "source_file_sha256": {"benchmark.py": "d" * 64},
        },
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
        [{
            "seed": 42,
            "source_provenance": {
                "provenance_status": "verified_source_hashes",
                "git_commit_sha": "a" * 40,
                "source_identity_sha256": "c" * 64,
                "source_file_sha256": {"benchmark.py": "d" * 64},
            },
            "records": rows,
        }], ["eq1"]
    )
    assert errors == []
    assert len(accepted) == 3


def test_validator_rejects_cross_arm_data_mismatch():
    rows = [_row("eq1", arm) for arm in MODULE.ARMS]
    rows[-1]["dataset_hash"] = "different"
    errors, _ = MODULE.validate([{"seed": 42, "records": rows}], ["eq1"])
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
    assert a["n_equation_families"] == 3
    assert a["n_pairs"] == 9



def test_family_merger_builds_cumulative_a_through_c_checkpoint(tmp_path, monkeypatch):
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

    def make_payload(family, seed):
        names = [item["name"] for item in cases_for_family(cases, family)]
        source_provenance = {
            "provenance_status": "verified_source_hashes",
            "git_commit_sha": "b" * 40 if seed == 123 else "a" * 40,
            "source_identity_sha256": "c" * 64,
            "source_file_sha256": {
                "hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py": "d" * 64,
                "hypatiax/experiments/benchmarks/exp1_hypatiax_stats_defi.py": "e" * 64,
            },
        }
        records = []
        for equation in names:
            for arm in MODULE.ARMS:
                row = _row(equation, arm, seed=seed)
                row["source_provenance"] = dict(source_provenance)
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
            "source_provenance": source_provenance,
            "records": records,
            "equation_count": len(names),
            "record_count": len(records),
        }

    for family in ("A", "B", "C"):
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
    assert saved["families_completed"] == ["A", "B", "C"]
    assert saved["equation_count"] == 3
    assert saved["record_count"] == 3 * len(MODULE.ARMS)
    archive_root = checkpoint.parent / "family_results"
    for family in ("A", "B", "C"):
        for seed in MODULE.SEEDS:
            archived = archive_root / f"exp1_hypatiax_stats_{split}-seed-{seed}--family-{family}.json"
            assert archived.is_file()
            assert __import__("json").loads(archived.read_text())["family"] == family

    # A changed source fingerprint must fail before force_rerun deletes or
    # replaces any existing immutable family archive.
    changed = family_results / "seed123" / f"exp1_hypatiax_stats_{split}_seed123.json"
    changed_payload = __import__("json").loads(changed.read_text())
    changed_payload["source_provenance"]["source_file_sha256"]["benchmark.py"] = "f" * 64
    for record in changed_payload["records"]:
        record["source_provenance"]["source_file_sha256"]["benchmark.py"] = "f" * 64
    changed.write_text(__import__("json").dumps(changed_payload))
    preserved = archive_root / f"exp1_hypatiax_stats_{split}-seed-42--family-C.json"
    original_archive = preserved.read_text()
    import pytest
    with pytest.raises(ValueError, match="benchmark source provenance differs"):
        merger.merge_family(
            family_results, checkpoint, "C", split, run_id, force_rerun=True
        )
    assert preserved.read_text() == original_archive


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
    assert "hypatiax/data/results/ablation/exp1_hypatiax_stats_defi/${RUN_ID}/${SPLIT}/seed${SEED}" in steps[preserve_checkpoint]["run"]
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
        "Preserve DeFi finalizer, merger, and strict aggregator before checkpoint checkout"
    )
    aggregate_commit = aggregate_names.index("Validate and commit cumulative family checkpoint")
    assert aggregate_preserve < aggregate_commit
    assert "finalize_exp1_hypatiax_stats_defi.py" in aggregate_steps[aggregate_preserve]["run"]
    assert "aggregate_exp1_hypatiax_stats_defi.py" in aggregate_steps[aggregate_preserve]["run"]
    assert "${RUNNER_TEMP}/defi-finalizer" in aggregate_steps[aggregate_preserve]["run"]
    assert "${RUNNER_TEMP}/defi-finalizer/finalize_exp1_hypatiax_stats_defi.py" in aggregate_steps[aggregate_commit]["run"]


def test_family_d_preflight_explains_legacy_case_checkpoints_are_not_predecessors(tmp_path):
    import json
    import pytest
    from scripts.ci.validate_exp1_defi_family_config import validate

    seed_dir = tmp_path / "seed42"
    seed_dir.mkdir(parents=True)
    (seed_dir / "exp1_hypatiax_stats_8020_seed42.json").write_text(
        json.dumps({
            "family": "B",
            "families_completed": ["A", "B"],
            "defi_stats_run_id": "campaign-1",
            "run_config": {
                "niterations": 100, "populations": 20,
                "pysr_timeout_seconds": 300,
            },
        }),
        encoding="utf-8",
    )
    with pytest.raises(
        ValueError,
        match=r"cumulative campaign checkpoint identifies family 'B'.*Legacy per-case checkpoints are not valid substitutes",
    ):
        validate(tmp_path, "D", "8020", 42, "campaign-1", 100, 20, 300)


def test_failed_defi_workers_are_reported_without_automatic_retry_dispatch():
    import yaml
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/ci_runner_repro.yml").read_text(encoding="utf-8")
    )
    recovery = workflow["jobs"]["defi_stats_worker_recovery_dispatch"]
    assert "manual recovery only" in recovery["name"]
    script = recovery["steps"][0]["run"]
    assert "Preflight DeFi family search-budget continuity" in script
    assert "PREFLIGHT_BLOCKED" in script
    assert "No automatic retry was dispatched" in script
    assert "gh workflow run" not in script
    assert "DISPATCH_PAT" not in script


def test_cross_seed_source_provenance_allows_workflow_only_commit_difference():
    from scripts.ci.merge_exp1_hypatiax_stats_defi_families import (
        _validate_cross_seed_source_provenance,
    )

    source_files = {"benchmark.py": "d" * 64, "runner.py": "e" * 64}
    payloads = [
        {
            "seed": seed,
            "source_provenance": {
                "provenance_status": "verified_source_hashes",
                "git_commit_sha": ("b" if seed == 123 else "a") * 40,
                "source_identity_sha256": "c" * 64,
                "source_file_sha256": source_files,
            },
        }
        for seed in MODULE.SEEDS
    ]
    audit = _validate_cross_seed_source_provenance(payloads)
    assert audit["source_identity_sha256"] == "c" * 64
    assert audit["seed_git_commit_shas"]["123"] == "b" * 40
    assert audit["seed_git_commit_shas"]["42"] == "a" * 40


def test_cross_seed_source_provenance_rejects_changed_benchmark_file_hash():
    import pytest
    from scripts.ci.merge_exp1_hypatiax_stats_defi_families import (
        _validate_cross_seed_source_provenance,
    )

    payloads = [
        {
            "seed": seed,
            "source_provenance": {
                "provenance_status": "verified_source_hashes",
                "git_commit_sha": "a" * 40,
                "source_identity_sha256": "c" * 64,
                "source_file_sha256": {
                    "benchmark.py": ("f" if seed == 123 else "d") * 64,
                },
            },
        }
        for seed in MODULE.SEEDS
    ]
    with pytest.raises(ValueError, match="benchmark source provenance differs"):
        _validate_cross_seed_source_provenance(payloads)


def test_cross_seed_source_provenance_rejects_missing_or_unverified_provenance():
    import pytest
    from scripts.ci.merge_exp1_hypatiax_stats_defi_families import (
        _validate_cross_seed_source_provenance,
    )

    payloads = [
        {
            "seed": seed,
            "source_provenance": {
                "provenance_status": "verified_source_hashes",
                "git_commit_sha": "a" * 40,
                "source_identity_sha256": "c" * 64,
                "source_file_sha256": {"benchmark.py": "d" * 64},
            },
        }
        for seed in MODULE.SEEDS
    ]
    payloads[-1]["source_provenance"]["provenance_status"] = "unknown"
    with pytest.raises(ValueError, match="not verified_source_hashes"):
        _validate_cross_seed_source_provenance(payloads)


def test_collector_source_provenance_allows_workflow_only_commit_difference_and_multiple_families():
    import importlib.util
    collector_path = ROOT / "scripts/ci/collect_exp1_hypatiax_stats_defi.py"
    spec = importlib.util.spec_from_file_location("defi_collector_provenance_test", collector_path)
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    source_files = {"benchmark.py": "d" * 64, "runner.py": "e" * 64}
    payloads = []
    for seed in MODULE.SEEDS:
        provenance = {
            "provenance_status": "verified_source_hashes",
            "git_commit_sha": ("b" if seed == 123 else "a") * 40,
            "source_identity_sha256": "c" * 64,
            "source_file_sha256": source_files,
        }
        payloads.extend([
            {"seed": seed, "source_commit_sha": provenance["git_commit_sha"],
             "source_provenance": provenance},
            {"seed": seed, "source_commit_sha": provenance["git_commit_sha"],
             "source_provenance": provenance.copy()},
        ])
    commits = collector._validate_source_provenance(payloads, MODULE.SEEDS)
    assert commits["123"] == "b" * 40
    assert commits["42"] == "a" * 40


def test_collector_source_provenance_rejects_changed_benchmark_hash():
    import importlib.util
    import pytest
    collector_path = ROOT / "scripts/ci/collect_exp1_hypatiax_stats_defi.py"
    spec = importlib.util.spec_from_file_location("defi_collector_provenance_reject_test", collector_path)
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    payloads = [{
        "seed": seed,
        "source_commit_sha": "a" * 40,
        "source_provenance": {
            "provenance_status": "verified_source_hashes",
            "git_commit_sha": "a" * 40,
            "source_identity_sha256": "c" * 64,
            "source_file_sha256": {"benchmark.py": ("f" if seed == 123 else "d") * 64},
        },
    } for seed in MODULE.SEEDS]
    with pytest.raises(ValueError, match="benchmark source provenance differs"):
        collector._validate_source_provenance(payloads, MODULE.SEEDS)


def test_holm_steps_down_by_p_value_not_contrast_name():
    adjusted = MODULE.holm({"a_minus_c": 0.04, "b_minus_c": 0.001, "missing": None})
    assert adjusted == {"b_minus_c": 0.002, "a_minus_c": 0.04}
