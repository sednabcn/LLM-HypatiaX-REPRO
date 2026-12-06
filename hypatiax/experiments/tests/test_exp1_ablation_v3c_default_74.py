"""Contract tests for the DeFi-74-default ablation runner."""
from pathlib import Path

SOURCE = Path(__file__).parents[1] / "benchmarks" / "exp1_ablation_v3c.py"


def test_deFi74_is_default_and_core15_is_opt_in():
    source = SOURCE.read_text(encoding="utf-8")
    assert 'parser.add_argument("--core15"' in source
    assert 'if not args.core15:' in source
    assert 'payload = run_v3c_74_experiment(args.task_ids)' in source
    assert 'all canonical DeFi-74 catalogue' in source


def test_default_runner_uses_all_catalogue_cases_and_matched_holdout():
    source = SOURCE.read_text(encoding="utf-8")
    assert 'cases = list(V3C_CASE_CATALOGUE)' in source
    assert 'stats_adapter._split_indices(X, 0.2, SEED + ordinal)' in source
    assert 'stats_adapter._validation_indices(' in source
    assert 'arm_result["test_scope"] = "untouched_outer_test"' in source
    assert '"ood_metrics": None' in source


def test_default_runner_does_not_fabricate_ood_targets():
    source = SOURCE.read_text(encoding="utf-8")
    assert 'Near/medium/far OOD scores are not defined' in source
    assert 'generate_extrap_data(' not in source[source.index('def run_v3c_74_experiment'):source.index('# =============================================================================\n# §24')]
