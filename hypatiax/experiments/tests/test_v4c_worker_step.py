"""exp1_v4_failure workers: prior-run reuse, job time limits and parallelism."""
import os
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = yaml.safe_load((ROOT / ".github/workflows/exp1_v4_failure.yml").read_text())
WORKER = WORKFLOW["jobs"]["v4c_run_seeds"]
STEP = next(s for s in WORKER["steps"] if s.get("name") == "Run one seed")


@pytest.mark.parametrize("seed,listing_ok,downloads,rc", [
    ("42", True, True, 0),    # saved results are reused
    ("99", True, False, 0),   # no saved results: start fresh
    ("42", False, False, 1),  # cannot tell: stop rather than pay again
])
def test_prior_run_reuse(tmp_path, seed, listing_ok, downloads, rc):
    log = tmp_path / "gh.log"
    listing = "echo v4c-full-seed42-shard0" if listing_ok else "exit 1"
    (tmp_path / "gh").write_text(
        f'#!/bin/sh\nif [ "$1" = api ]; then {listing}; else echo "$@" >> "{log}"; fi\n')
    (tmp_path / "gh").chmod(0o755)
    (tmp_path / "scripts/ci").mkdir(parents=True)
    (tmp_path / "scripts/ci/run_exp1_named.sh").write_text("exit 0\n")
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}", DRY_RUN="false", PRIOR="1",
               SEED=seed, V4C_SET="full", RESULTS_DIR="results", RUNNER_TEMP=str(tmp_path),
               GITHUB_REPOSITORY="o/r")
    r = subprocess.run(["bash", "-c", STEP["run"]], cwd=tmp_path, env=env, capture_output=True)
    assert r.returncode == rc
    assert log.exists() is downloads


def test_time_limits_and_parallelism():
    budget = int(WORKER["env"]["BUDGET_S"])
    assert budget < STEP["timeout-minutes"] * 60 < WORKER["timeout-minutes"] * 60 < 6 * 3600
    assert WORKER["strategy"]["max-parallel"] < 18
