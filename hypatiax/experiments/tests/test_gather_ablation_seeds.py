"""Offline contract tests for the five-seed Core-15 gatherer."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts/ci/gather_ablation_seeds.py"
SPEC = importlib.util.spec_from_file_location("gather_ablation_seeds", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def _write_seed(root: Path, seed: int):
    directory = MODULE.seed_dir(root, seed)
    directory.mkdir(parents=True, exist_ok=True)
    results = {}
    for eq_id in range(15):
        equation = {"name": f"Equation {eq_id}", "domain": "Test"}
        for arm in MODULE.ARMS:
            equation[arm] = {
                "condition": arm,
                "completed": True,
                "success": True,
                "fit_status": "success",
                "evaluation_status": "success",
                "test_r2": 0.99,
                "extrap_r2_far": 0.98,
            }
        results[str(eq_id)] = equation
    (directory / "exp1_ablation_results.json").write_text(json.dumps(results))
    (directory / "exp1_rf01_mannwhitney.json").write_text("{}")
    (directory / "exp1_llm_contribution.json").write_text("{}")
    provenance = {
        "seed": seed,
        "source_revision": "deadbeef",
        "benchmark_script_sha256": "a" * 64,
        "engine_version": "5.4",
        "populations": 30,
        "niterations": 1000,
        "pysr_timeout_s": 300,
        "method_timeout_s": 300,
        "hypatia_max_retries": 1,
        "post_process_budget_s": 60,
        "model_string": "test-model",
        "flags": {"clean_run": True},
        "search_profile": "baseline",
        "search_overrides": {
            "Kinetic Energy": {},
            "Gravitational Force": {},
            "Ideal Gas Law": {},
            "Arrhenius": {},
        },
        "github_run_id": str(100000 + seed),
    }
    (directory / "provenance_map_exp1.json").write_text(json.dumps(provenance))
    return directory


def _write_all(root: Path):
    for seed in MODULE.CANONICAL_SEEDS:
        _write_seed(root, seed)


def test_gatherer_requires_exact_canonical_seed_order():
    assert MODULE.parse_seeds("42,99,123,777,2024") == list(MODULE.CANONICAL_SEEDS)
    for raw in ("42,99,123,777", "42,99,123,777,2025", "99,42,123,777,2024"):
        try:
            MODULE.parse_seeds(raw)
        except SystemExit as exc:
            assert "fixed to" in str(exc)
        else:
            raise AssertionError(f"noncanonical seed list accepted: {raw}")


def test_gatherer_validates_all_fifteen_equations_and_three_terminal_arms(tmp_path):
    _write_all(tmp_path)
    manifest_path = tmp_path / MODULE.OUT_SUBDIR / MODULE.MANIFEST_NAME
    status = MODULE.main([
        "--results-root", str(tmp_path),
        "--seeds", "42,99,123,777,2024",
        "--search-profile", "baseline",
    ])
    assert status == 0
    manifest = json.loads(manifest_path.read_text())
    assert manifest["all_complete"] is True
    assert manifest["expected_equations"] == 15
    assert manifest["expected_arms"] == list(MODULE.ARMS)
    assert all(item["status"] == "complete" for item in manifest["per_seed"].values())


def test_gatherer_writes_diagnostic_manifest_for_incomplete_arm(tmp_path):
    _write_all(tmp_path)
    results_path = MODULE.seed_dir(tmp_path, 123) / "exp1_ablation_results.json"
    results = json.loads(results_path.read_text())
    results["4"]["hypatia_nollm"]["completed"] = False
    results_path.write_text(json.dumps(results))

    status = MODULE.main([
        "--results-root", str(tmp_path),
        "--seeds", "42,99,123,777,2024",
        "--search-profile", "baseline",
    ])
    manifest = json.loads((tmp_path / MODULE.OUT_SUBDIR / MODULE.MANIFEST_NAME).read_text())
    assert status == 1
    assert manifest["all_complete"] is False
    assert manifest["per_seed"]["123"]["status"] == "incomplete"
    assert any("not terminal" in problem for problem in manifest["per_seed"]["123"]["problems"])


def test_gatherer_detects_cross_seed_source_and_protocol_mismatch(tmp_path):
    _write_all(tmp_path)
    provenance_path = MODULE.seed_dir(tmp_path, 2024) / "provenance_map_exp1.json"
    provenance = json.loads(provenance_path.read_text())
    provenance["source_revision"] = "different-revision"
    provenance_path.write_text(json.dumps(provenance))

    entries = {
        str(seed): MODULE.gather_seed(tmp_path, seed)
        for seed in MODULE.CANONICAL_SEEDS
    }
    problems = MODULE.cross_seed_problems(entries, MODULE.CANONICAL_SEEDS)
    assert any("source_revision" in problem for problem in problems)





def test_gatherer_detects_cross_seed_runtime_budget_mismatch(tmp_path):
    _write_all(tmp_path)
    path = MODULE.seed_dir(tmp_path, 2024) / "provenance_map_exp1.json"
    provenance = json.loads(path.read_text())
    provenance["hypatia_max_retries"] = 3
    path.write_text(json.dumps(provenance))

    entries = {
        str(seed): MODULE.gather_seed(tmp_path, seed)
        for seed in MODULE.CANONICAL_SEEDS
    }
    problems = MODULE.cross_seed_problems(entries, MODULE.CANONICAL_SEEDS)
    assert any("hypatia_max_retries" in problem for problem in problems)


def test_workflow_configures_exactly_five_single_worker_seed_runs_within_budget():
    workflow = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
    planner = (ROOT / ".github/scripts/compute_pending_task_matrix.py").read_text()
    assert '    "exp1_ablation":      1,' in planner
    assert '-f n_shards=1 \\' in workflow
    assert 'PYSR_TIMEOUT:   ${{ needs.plan.outputs.exp_id == \'exp1_ablation\' && \'300\'' in workflow
    assert 'HYPATIA_MAX_RETRIES: ${{ needs.plan.outputs.exp_id == \'exp1_ablation\' && \'1\'' in workflow
    assert 'PYSR_POST_PROC_BUDGET: ${{ needs.plan.outputs.exp_id == \'exp1_ablation\' && \'60\'' in workflow
    assert 'timeout-minutes: 330' in workflow
    assert 'equations, arms, worker_limit_min, reserve_min = 15, 3, 330, 60' in workflow
    assert '_CAMPAIGN=' in workflow
    assert 'for SEED in "${SEEDS[@]}"; do' in workflow


def test_gatherer_accepts_arrhenius_fold_search_profile_only_with_training_fold_selection(tmp_path):
    directory = _write_seed(tmp_path, 42)
    path = directory / "provenance_map_exp1.json"
    provenance = json.loads(path.read_text())
    provenance["search_profile"] = "arrhenius_fold_search_v1"
    provenance["search_overrides"]["Arrhenius"] = {
        "hypatia_max_retries": 5,
        "llm_n_candidates": 5,
        "select_search_configuration": True,
    }
    path.write_text(json.dumps(provenance))
    assert MODULE.validate_provenance(provenance, 42, "arrhenius_fold_search_v1") == []

def test_gatherer_rejects_missing_or_unexpected_search_profile(tmp_path):
    _write_all(tmp_path)
    path = MODULE.seed_dir(tmp_path, 777) / "provenance_map_exp1.json"
    provenance = json.loads(path.read_text())
    provenance.pop("search_profile")
    path.write_text(json.dumps(provenance))

    status = MODULE.main([
        "--results-root", str(tmp_path),
        "--seeds", "42,99,123,777,2024",
        "--search-profile", "baseline",
    ])
    manifest = json.loads((tmp_path / MODULE.OUT_SUBDIR / MODULE.MANIFEST_NAME).read_text())
    problems = manifest["per_seed"]["777"]["problems"]
    assert status == 1
    assert any("search_profile" in problem for problem in problems)


def test_gatherer_rejects_profile_different_from_requested_profile(tmp_path):
    _write_all(tmp_path)
    status = MODULE.main([
        "--results-root", str(tmp_path),
        "--seeds", "42,99,123,777,2024",
        "--search-profile", "physics_boost",
    ])
    manifest = json.loads((tmp_path / MODULE.OUT_SUBDIR / MODULE.MANIFEST_NAME).read_text())
    assert status == 1
    assert all(
        any("requested 'physics_boost'" in problem for problem in entry["problems"])
        for entry in manifest["per_seed"].values()
    )


def test_gatherer_rejects_missing_search_override_map(tmp_path):
    _write_all(tmp_path)
    path = MODULE.seed_dir(tmp_path, 42) / "provenance_map_exp1.json"
    provenance = json.loads(path.read_text())
    provenance.pop("search_overrides")
    path.write_text(json.dumps(provenance))

    status = MODULE.main([
        "--results-root", str(tmp_path),
        "--seeds", "42,99,123,777,2024",
        "--search-profile", "baseline",
    ])
    manifest = json.loads((tmp_path / MODULE.OUT_SUBDIR / MODULE.MANIFEST_NAME).read_text())
    assert status == 1
    assert any("search_overrides" in problem for problem in manifest["per_seed"]["42"]["problems"])

def test_gatherer_rejects_bad_run_map_entries():
    for raw in ("42", "42:not-a-run", "7:1234", "42:1234,42:5678"):
        try:
            MODULE.parse_run_map(raw)
        except SystemExit:
            pass
        else:
            raise AssertionError(f"invalid run map accepted: {raw}")


def test_workflow_enforces_fixed_seeds_and_gathers_failed_run_diagnostics():
    workflow = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
    assert 'CANONICAL_SEEDS="42,99,123,777,2024"' in workflow
    assert '"ablation_multi_seed":"false"' in workflow
    assert '"ablation_seeds_gather_only":"false"' in workflow
    assert "fromJSON(github.event.inputs.advanced_config || '{}').ablation_seeds_gather_only == 'true'" in workflow
    assert "fromJSON(github.event.inputs.advanced_config || '{}').ablation_seeds_gather_only != 'true'" in workflow
    assert '--search-profile "${SEARCH_PROFILE}"' in workflow
    assert "steps.dispatch.outputs.state == 'failed'" in workflow
    assert "DISPATCH_STATE: ${{ steps.dispatch.outputs.state }}" in workflow
    assert "Gathering diagnostics before returning failure." in workflow
    assert "GATHER_STATUS=$?" in workflow
    assert 'git add -f "${ROOT}/exp1_ablation_seeds"' in workflow


def test_workflow_runs_descriptive_aggregator_only_after_valid_gather():
    workflow = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
    gather = workflow.split("- name: Gather per-seed results", 1)[1].split(
        "  pca_runner:", 1
    )[0]
    assert '--search-profile "${SEARCH_PROFILE}"' in gather
    assert 'if [[ "${GATHER_STATUS}" -eq 0 ]]' in gather
    assert "scripts/ci/aggregate_exp1_ablation_multiseed.py --results-root" in gather
    assert 'git add -f "${ROOT}/exp1_ablation_multiseed"' in gather
    assert '"${DISPATCH_STATE}" == "failed"' in gather


def test_dispatch_run_lookup_is_correlated_with_the_requested_seed():
    workflow = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
    assert "format(' · seed={0}', inputs.seeds || '42')" in workflow
    assert '--arg seed "${SEED}"' in workflow
    assert 'test("seed=" + $seed; "i")' in workflow

    
def test_ablation_seeds_parent_uses_dispatcher_without_duplicate_matrix():
    workflow = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
    pca_gate = workflow.split("  pca_runner:", 1)[1].split("  plan:", 1)[0]
    assert '"exp1_ablation_seeds"' in pca_gate
    assert 'echo "skip_plan=true"' in pca_gate
    dispatcher = workflow.split("  dispatch_exp1_ablation_multi_seed:", 1)[1].split("  pca_runner:", 1)[0]
    assert "github.event.inputs.experiment == 'exp1_ablation_seeds'" in dispatcher



def test_gatherer_requires_fingerprints_when_provenance_declares_schema_v1(tmp_path):
    _write_all(tmp_path)
    directory = MODULE.seed_dir(tmp_path, 42)
    provenance_path = directory / "provenance_map_exp1.json"
    provenance = json.loads(provenance_path.read_text())
    provenance["dataset_fingerprint_schema_version"] = 1
    provenance_path.write_text(json.dumps(provenance))

    results_path = directory / "exp1_ablation_results.json"
    results = json.loads(results_path.read_text())
    for eq_id, equation in results.items():
        equation["dataset_fingerprint"] = {
            "sha256": (str(eq_id) + "a" * 64)[:64],
            "equation_seed": 42 + int(eq_id) * 7,
        }
    results_path.write_text(json.dumps(results))
    assert MODULE.validate_dataset_fingerprints(results, provenance) == []

    results["7"].pop("dataset_fingerprint")
    problems = MODULE.validate_dataset_fingerprints(results, provenance)
    assert any("equation 7" in problem for problem in problems)
