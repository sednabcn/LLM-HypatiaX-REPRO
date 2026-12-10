"""Regression contracts for the Core-15 Exp1 ablation runner.

These tests are intentionally offline: they exercise deterministic data and
statistical helpers, and statically verify the CI completion contract. They
must not launch PySR or call an LLM provider.
"""
import ast
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SOURCE_PATH = ROOT / "hypatiax/experiments/benchmarks/exp1_ablation.py"
RUNNER_PATH = ROOT / "run_all.sh"
WORKFLOW_PATH = ROOT / ".github/workflows/ci_runner_repro.yml"
SOURCE = SOURCE_PATH.read_text(encoding="utf-8")


def _load_source_function(name):
    tree = ast.parse(SOURCE)
    node = next(
        item for item in tree.body
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == name
    )
    isolated = ast.Module(body=[node], type_ignores=[])
    namespace = {"np": np, "Path": Path}
    exec(compile(isolated, str(SOURCE_PATH), "exec"), namespace)
    return namespace[name]



def test_shard_instability_readiness_defers_nonzero_index_to_aggregate(tmp_path):
    helper = _load_source_function("_instability_readiness_ok")
    csv_path = tmp_path / "instability.csv"
    csv_path.write_text(
        "equation,extrap_r2_near,extrap_r2_far,instability_index\n"
        "Price Impact,1.0,1.0,0.0\n"
        "Constant Product,0.999,0.999,0.0\n",
        encoding="utf-8",
    )
    # A shard with valid finite measurements is ready even if its domain's
    # instability indices are all zero; the full aggregate retains the gate.
    assert helper(csv_path, shard_mode=True) is True
    assert helper(csv_path, shard_mode=False) is False

    csv_path.write_text(
        "equation,extrap_r2_near,extrap_r2_far,instability_index\n"
        "Arrhenius,0.8,0.4,0.4\n",
        encoding="utf-8",
    )
    assert helper(csv_path, shard_mode=False) is True


def test_hybrid_discover_receives_equation_specific_seed():
    assert '"random_seed":             eq_seed' in SOURCE
    assert SOURCE.index('"random_seed":             eq_seed') < SOURCE.index('res = hybrid.discover(')


def test_portfolio_ood_rho_remains_a_valid_correlation():
    generator = _load_source_function("generate_extrap_data")
    eq = {
        "name": "Portfolio Std Dev",
        "vars": ["s1", "s2", "rho"],
        "train_range": [(0.01, 0.2), (0.01, 0.2), (-0.8, 0.8)],
        "extrap_range": [(0.2, 0.5), (0.2, 0.5), (-0.9, 0.9)],
        "extrapolation_ranges": {
            "near": [(0.2, 0.3), (0.2, 0.3), (-0.9, 0.9)],
            "far": [(0.8, 1.2), (0.8, 1.2), (-0.99, 0.99)],
        },
        "fn": lambda s1, s2, rho: np.sqrt(s1**2 + s2**2 + 2 * rho * s1 * s2),
    }
    for regime in ("near", "far"):
        X, y = generator(eq, regime=regime, N=128, seed=777, domain_validated=True)
        assert np.all(np.abs(X[:, 2]) <= 1.0)
        assert np.all(np.isfinite(y))
    assert np.all((generator(eq, "far", N=128, seed=777, domain_validated=True)[0][:, :2]) > 0.2)


def test_pysr_evaluation_failure_is_not_marked_successful():
    assert '"evaluation_status":     "success" if (_evaluation_error is None and _primary_eval_ok) else "failed"' in SOURCE
    assert '"success":               bool(_evaluation_error is None and _primary_eval_ok)' in SOURCE
    assert '"completed":' in SOURCE


def test_terminal_failure_is_distinct_from_missing_work():
    assert '"fit_status":           "timeout"' in SOURCE
    assert '"fit_status":           "error"' in SOURCE
    assert '"evaluation_status":    "not_run"' in SOURCE
    assert 'entry[c].get("completed") is True' in SOURCE


def test_rf01_effect_size_is_paired_signed_rank():
    helper = _load_source_function("_paired_rank_biserial")
    assert helper([1.0, 2.0, 3.0]) == 1.0
    assert helper([-1.0, -2.0, -3.0]) == -1.0
    assert helper([0.0, 0.0]) == 0.0
    assert '"rank_biserial_method": "paired_signed_rank"' in SOURCE
    assert '"wilcoxon_unavailable"' in SOURCE
    assert "else float(p_gt)" not in SOURCE


def test_ci_requires_terminal_records_and_preserves_tables():
    runner = RUNNER_PATH.read_text(encoding="utf-8")
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert 'v[a].get("completed") is not True' in runner
    # The worker's assigned-equation completion gate now lives in the shared
    # Exp1 contract helper; the workflow invokes that helper instead of
    # duplicating the older inline all-rows expression.
    assert "validate_shard_checkpoint" in workflow
    assert "expected_equation_ids(shard_ids)" in workflow
    assert 'data[key][arm].get("completed") is not True' in workflow
    assert "retained ${ntex} generated .tex table artifact(s)" in runner
    assert "find \"${abl_dir}\" -maxdepth 1 -name '*.tex' -delete" not in runner


def test_recovery_validator_prefers_canonical_worker_checkpoint_over_nested_backups(tmp_path):
    import importlib.util

    validator_path = ROOT / "scripts/ci/validate_exp1_ablation_artifacts.py"
    spec = importlib.util.spec_from_file_location("exp1_recovery_validator", validator_path)
    validator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validator)

    artifact = tmp_path / "results-exp1_ablation-shard2"
    artifact.mkdir()
    name = "exp1_ablation_checkpoint_shard2.json"
    canonical = artifact / name
    canonical.write_text("{}", encoding="utf-8")
    backup = artifact / "checkpoint_backups" / "old" / name
    backup.parent.mkdir(parents=True)
    backup.write_text('{"historical": true}', encoding="utf-8")

    selected, nested = validator._select_canonical_checkpoint(artifact, name)
    assert selected == canonical
    assert nested == [backup]


def test_recovery_validator_fails_closed_without_canonical_worker_checkpoint(tmp_path):
    import importlib.util

    validator_path = ROOT / "scripts/ci/validate_exp1_ablation_artifacts.py"
    spec = importlib.util.spec_from_file_location("exp1_recovery_validator_missing", validator_path)
    validator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validator)

    artifact = tmp_path / "results-exp1_ablation-shard2"
    backup = artifact / "checkpoint_backups" / "old" / "exp1_ablation_checkpoint_shard2.json"
    backup.parent.mkdir(parents=True)
    backup.write_text("{}", encoding="utf-8")

    selected, nested = validator._select_canonical_checkpoint(
        artifact, "exp1_ablation_checkpoint_shard2.json"
    )
    assert selected is None
    assert nested == [backup]


def test_exp1_preserve_step_never_copies_master_checkpoint_over_shard_checkpoint():
    runner = RUNNER_PATH.read_text(encoding="utf-8")
    preserve = runner.split("# exp1_ablation: full run", 1)[1].split("# exp1_ablation_aggregate:", 1)[0]
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
    step = workflow.split("- name: Preserve shard-specific exp1_ablation output", 1)[1].split(
        "- name: Diagnostic - locate result files on disk", 1
    )[0]

    assert 'if [[ "${bn}" == "exp1_ablation_checkpoint.json" ]]; then' in step
    assert "Leaving shared master checkpoint untouched" in step
    assert step.index('if [[ "${bn}" == "exp1_ablation_checkpoint.json" ]]') < step.index(
        'if [[ "${bn}" == "exp1_ablation_checkpoint_shard${SHARD_INDEX}.json" ]]'
    )
    assert 'checkpoint_override="${abl_dir}/exp1_ablation_checkpoint_shard${SHARD_INDEX}.json"' in preserve


def test_portfolio_seed_sweep_is_explicit_not_implicit_readiness_blocker():
    assert "optional diagnostic not run" in SOURCE
    assert 'checks.append(("C4 Portfolio seed sweep"' not in SOURCE
    assert 'parser.add_argument("--seed-sweep"' in SOURCE


def test_exp1_juliacall_bootstrap_is_mandatory_before_shard_work():
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
    warmup = workflow.split("- name: Precompile Julia / SymbolicRegression (if needed)", 1)[1].split(
        "- name: Verify Julia threads", 1
    )[0]
    assert 'from juliacall import Main as jl' in warmup
    assert 'using PythonCall' in warmup
    assert 'model.fit(X, y)' in warmup
    assert 'os.environ.get("EXPERIMENT") == "exp1_ablation"' in warmup
    assert 'sys.exit(result.returncode or 1)' in warmup
    assert "refusing to start shards" in warmup


def test_julia_depot_cache_does_not_restore_unversioned_fallback():
    workflow = WORKFLOW_PATH.read_text(encoding="utf-8")
    worker_cache = workflow.split("- name: Cache Julia depot", 1)[1].split(
        "- name: Install Python dependencies", 1
    )[0]
    assert "key: julia-depot-" in worker_cache
    assert "restore-keys:" not in worker_cache


def test_core15_dataset_bundle_is_deterministic_and_fingerprinted():
    import hashlib

    namespace = {
        "np": np,
        "hashlib": hashlib,
        "EQ_ID": {"Toy": 2},
        "EXTRAP_REGIMES": [("near", 1.2), ("far", 5.0)],
        "generate_data": lambda eq, N, noise_level, seed: (
            np.full((2, 1), seed, dtype=float),
            np.full((1, 1), seed + 1, dtype=float),
            np.full(2, noise_level, dtype=float),
            np.full(1, noise_level + 1, dtype=float),
            np.full((3, 1), seed + 2, dtype=float),
            np.full(3, noise_level + 2, dtype=float),
        ),
        "generate_extrap_data": lambda eq, regime, N, seed, domain_validated: (
            np.full((N, 1), seed + (10 if regime == "near" else 20), dtype=float),
            np.full(N, 1.0 if regime == "near" else 2.0, dtype=float),
        ),
    }
    tree = ast.parse(SOURCE)
    node = next(item for item in tree.body if isinstance(item, ast.FunctionDef)
                and item.name == "build_core15_dataset_override")
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE_PATH), "exec"), namespace)
    build = namespace["build_core15_dataset_override"]

    eq = {"name": "Toy"}
    first_data, first_meta = build(eq, 42)
    second_data, second_meta = build(eq, 42)
    changed_data, changed_meta = build(eq, 43)
    assert first_meta == second_meta
    assert first_meta["equation_seed"] == 56
    assert len(first_meta["sha256"]) == 64
    assert first_meta["sha256"] == second_meta["sha256"]
    assert first_meta["sha256"] != changed_meta["sha256"]
    assert set(first_data["extrapolation"]) == {"near", "far"}
    assert all(np.array_equal(a, b) for a, b in zip(first_data["train"], second_data["train"]))


def test_runner_persists_shared_dataset_fingerprint_and_fails_closed_on_legacy_resume():
    assert 'entry["dataset_fingerprint"] = dataset_fingerprint' in SOURCE
    assert 'dataset_override=dataset_override' in SOURCE
    assert "Existing completed results" in SOURCE
    assert '_lack.append("dataset_fingerprint")' in SOURCE



def test_archived_manifest_validation_is_host_independent_and_content_addressed():
    import importlib.util

    contracts_path = ROOT / "hypatiax/experiments/benchmarks/exp1_ablation_contracts.py"
    spec = importlib.util.spec_from_file_location("exp1_archived_manifest_contracts", contracts_path)
    contracts = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(contracts)

    payload = {
        "model_identifier": "test-model",
        "prompt_template_sha256": "a" * 64,
        "dependency_manifest_sha256": "b" * 64,
        "runtime": {"python_version": "3.12.1"},
        "installed_packages": {"numpy": "2.0.0"},
        "experiment_config": {"seed": 2024, "search_profile": "arrhenius_fold_search_v1"},
        "sources_sha256": {"benchmark": "c" * 64},
    }
    manifest = contracts.build_core15_reproducibility_manifest(payload)
    checkpoint = {"__reproducibility_manifest__": manifest}

    # The archive validates from its own recorded identity; no current-host
    # package inventory or runtime is needed to certify an aggregation.
    assert contracts.validate_archived_core15_reproducibility_manifest(checkpoint) == []

    tampered = dict(manifest)
    tampered["installed_packages"] = {"numpy": "different-host-version"}
    assert contracts.validate_archived_core15_reproducibility_manifest(
        {"__reproducibility_manifest__": tampered}
    ) == ["archived Core-15 reproducibility manifest fingerprint is invalid"]


def test_aggregate_only_uses_archived_manifest_not_recovery_environment():
    aggregate = SOURCE.split("if args.aggregate_only:", 1)[1].split("\n    else:", 1)[0]
    assert "validate_archived_core15_reproducibility_manifest(all_results)" in aggregate
    assert "_archived_fingerprint" in aggregate
    assert "_checkpoint_reproducibility_manifest()" not in aggregate
    # Normal resume remains bound to the current execution environment.
    assert "validate_core15_reproducibility_manifest(all_results, reproducibility_manifest)" in SOURCE
