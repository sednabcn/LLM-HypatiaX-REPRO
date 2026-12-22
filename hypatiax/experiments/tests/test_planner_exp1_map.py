"""Every planner exp1* experiment: mapped, runnable with defaults, results under hypatiax/data/results."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
CFG = ROOT / ".github/config/planner_exp1_map.json"
PLANNER = ROOT / ".github/scripts/compute_pending_task_matrix.py"
WF = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
sys.path.insert(0, str(ROOT / ".github/scripts"))
import result_subdir_map as rsm  # noqa: E402

EXPS = json.loads(CFG.read_text())["experiments"]
IDS = [e["experiment_id"] for e in EXPS]


def planner_registry_ids():
    src = PLANNER.read_text()
    reg = src[src.index("registry = {"):]
    reg = reg[: reg.index("\n}\n")]
    return set(re.findall(r'"(exp1[\w-]*)"\s*:', reg))


def test_every_planner_exp1_is_mapped_and_nothing_extra():
    assert set(IDS) == planner_registry_ids()
    assert len(IDS) == len(set(IDS))


@pytest.mark.parametrize("e", EXPS, ids=IDS)
def test_runs_with_defaults_and_matches_planner(e, tmp_path):
    out = tmp_path / "go"
    out.touch()
    env = dict(os.environ, EXP=e["experiment_id"], N_SHARDS="1", OVERRIDE="",
               EFFECTIVE_SEEDS=e["default_seeds"], NOISE_LEVELS="0.0", GITHUB_OUTPUT=str(out))
    r = subprocess.run([sys.executable, str(PLANNER)], env=env, capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr[-300:]
    o = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l)
    assert int(o["n_shards"]) == e["planner"]["n_shards"]
    assert len(json.loads(o["all_pending"])) == e["planner"]["n_units"]


@pytest.mark.parametrize("e", EXPS, ids=IDS)
def test_result_dir_is_relative_and_resolves(e):
    sub = e["result_subdir"]
    assert not sub.startswith("/") and not sub.startswith("hypatiax") and ".." not in sub
    assert rsm.resolve_result_subdir(e["experiment_id"])   # non-empty, under results root
    assert (ROOT / e["script"]).exists(), e["script"]


@pytest.mark.parametrize("e", [x for x in EXPS if x.get("dispatchable", True)], ids=lambda e: e["experiment_id"])
def test_dispatchable_ids_are_workflow_choices(e):
    assert f"- {e['experiment_id']}\n" in WF
    valid = re.search(r'VALID_IDS="([^"]*)', WF).group(1).split()
    assert e["experiment_id"] in valid


def test_run_all_has_a_step_for_every_dispatchable_id():
    s = (ROOT / "run_all.sh").read_text()
    order = re.search(r'_STEP_ORDER="([^"]*)"', s).group(1).split()
    for e in EXPS:
        if e.get("dispatchable", True) and e["run_all_step"]:
            assert e["run_all_step"] in order, e["experiment_id"]


def test_stats_results_live_under_results_root():
    assert "defi_stats_checkpoints" not in WF.replace("hypatiax/data/results/ablation/exp1_hypatiax_stats_defi", "")
    assert (ROOT / "hypatiax/data/results/ablation/exp1_hypatiax_stats_defi").is_dir()
    assert not (ROOT / "defi_stats_checkpoints").exists()


def test_backups_exist():
    assert (ROOT / ".github/workflows/ci_runner_repro.yml.backup").exists()
    assert (ROOT / "run_all.sh.backup").exists()
