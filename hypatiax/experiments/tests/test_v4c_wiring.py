"""exp1_v4_failure: results folder, default set, and the no-repeat-spend wiring."""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("seed", ["", "42"])
def test_named_runner_commands(seed):
    env = dict(os.environ, DRY_RUN="1", REPO_ROOT=str(ROOT))
    env.pop("RESULTS_DIR", None)
    env.pop("V4C_SET", None)
    args = ["bash", str(ROOT / "scripts/ci/run_exp1_named.sh"), "exp1_v4_failure"] + ([seed] if seed else [])
    r = subprocess.run(args, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "comparison_results/exp1_v4c/pilot/seed42" in r.stdout
    assert ("--merge" in r.stdout) is (not seed)
    assert r.stdout.count("--out-dir") == (1 if seed else 6)


def test_deferred_in_full_runs():
    s = (ROOT / "run_all.sh").read_text()
    assert "exp1_v4_failure" in s.split('_DEFERRED_STEPS="')[1].split('"')[0].split()


def test_workflow_calls_the_reusable_file():
    main = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
    called = (ROOT / ".github/workflows/exp1_v4_failure.yml").read_text()
    assert "uses: ./.github/workflows/exp1_v4_failure.yml" in main
    assert "workflow_call:" in called and "ANTHROPIC_API_KEY" in called


def test_run_all_sends_reruns_to_a_separate_folder():
    s = (ROOT / "run_all.sh").read_text()
    assert "data/results/reruns/exp1_v4c/local" in s
    assert 'env "RESULTS_DIR=${_V4C_RESULTS_DIR}" bash' in s


def test_workflow_overwrites_the_record_only_on_request():
    text = (ROOT / ".github/workflows/exp1_v4_failure.yml").read_text()
    assert text.count("format('hypatiax/data/results/reruns/exp1_v4c/{0}', github.run_id)") == 2
    assert text.count("overwrite_record == 'true'") == 3  # two result folders and the paper job
