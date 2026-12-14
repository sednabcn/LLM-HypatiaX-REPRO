from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts/ci/archive_exp2_feynman_extrap_state.py"
SPEC = importlib.util.spec_from_file_location("archive_exp2_state", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


def test_archives_only_exp2_feynman_extrap_state(tmp_path):
    repo = tmp_path / "repo"
    results = repo / "hypatiax/data/results"
    active = results / "comparison_results/feynman-tests/exp2_extrap"
    active.mkdir(parents=True)
    (active / "old_result.json").write_text('{"old": true}', encoding="utf-8")

    checkpoint_root = results / "comparison_results"
    target_checkpoint = checkpoint_root / "feynman_extrap_checkpoint_feynman_biology.json"
    target_checkpoint.write_text('{"completed": ["old"]}', encoding="utf-8")
    unrelated_checkpoint = checkpoint_root / "protocol_core_checkpoint.json"
    unrelated_checkpoint.write_text('{"keep": true}', encoding="utf-8")
    unrelated_result = results / "comparison_results/feynman-tests/exp2/exp2_run.log"
    unrelated_result.parent.mkdir(parents=True)
    unrelated_result.write_text("keep", encoding="utf-8")

    archive = MODULE.archive_state(repo, results)

    assert archive is not None
    assert not active.exists()
    assert (archive / "results/old_result.json").read_text(encoding="utf-8") == '{"old": true}'
    assert (archive / "checkpoints" / target_checkpoint.name).read_text(encoding="utf-8") == '{"completed": ["old"]}'
    assert not target_checkpoint.exists()
    assert unrelated_checkpoint.read_text(encoding="utf-8") == '{"keep": true}'
    assert unrelated_result.read_text(encoding="utf-8") == "keep"


def test_archive_is_noop_when_exp2_state_is_absent(tmp_path):
    repo = tmp_path / "repo"
    results = repo / "results"
    results.mkdir(parents=True)
    assert MODULE.archive_state(repo, results) is None
    assert not (results / "archive/exp2_feynman_extrap").exists()
