"""exp1_failure_seeds / exp1_failure_pca_seeds runner: protocol split, metadata, records (stub benchmark)."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("exp1_failure_bench", ROOT / "hypatiax/experiments/benchmarks/exp1_failure_benchmark.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class StubBench:
    """Stands in for the v3c/pca module (no torch / LLM): records what it was given."""
    calls = []

    @staticmethod
    def _train_and_eval_nn(X_tr, y_tr, X_te, y_te, split_metadata=None, **kw):
        StubBench.calls.append(("nn", X_tr.shape, X_te.shape, split_metadata))
        p_tr, p_te = np.full(len(y_tr), y_tr.mean()), np.full(len(y_te), y_tr.mean())
        return {"train_r2": 0.9, "test_r2": 0.5, "success": True, "y_pred_train": p_tr, "y_pred_test": p_te}

    @staticmethod
    def _hybrid_predict_and_eval(desc, domain, X_tr, y_tr, X_te, y_te, var_names, metadata, **kw):
        assert "ground_truth" in metadata  # audit-only; the benchmark prompt builder never reads it
        kw["llm_attempt_state"].update({"llm_called": False, "bypass_kind": "stub"})
        return {"train_r2": 0.99, "test_r2": 0.97, "decision": "ensemble", "llm_code": "def formula(x): return x", "llm_test_r2": 0.2, "llm_train_r2": 0.99, "llm_called": True,
                "bypass_kind": "live", "y_pred_test": np.zeros(3), "success": True}


def test_cases_cover_four_strata_and_341():
    _, cases = mod.load_cases()
    assert len(cases) == 341
    assert {c[4]["stratum"] for c in cases} == {"literature_failures", "controls", "feynman_extrap", "generated_families"}


def test_protocol_split_is_train_then_far_region_not_random():
    _, cases = mod.load_cases(["controls"])
    name, X, y, vn, meta = cases[0]
    X_tr, y_tr, X_te, y_te = mod.protocol_split(X, y, meta)
    assert len(X_tr) == meta["split_index"] and len(X_te) == len(X) - len(X_tr)
    assert X_te[:, 0].min() >= X_tr[:, 0].max() or X_te[:, 0].max() <= X_tr[:, 0].min()   # truly outside


@pytest.mark.parametrize("variant", ["v3c", "pca"])
def test_split_details_and_pca_axis_use_training_covariates(variant):
    _, cases = mod.load_cases(["feynman_extrap"])
    name, X, y, vn, meta = next(c for c in cases if len(c[3]) > 1)
    X_tr, y_tr, X_te, y_te = mod.protocol_split(X, y, meta)
    d = mod.split_details(variant, X_tr, X_te, vn, meta)
    assert d["validation_split_type"] in {"high", "low"} and 0 <= d["validation_split_var_idx"] < len(vn)
    if variant == "pca":
        w = np.array([d["pc1_loadings"][n] for n in vn])
        assert abs(np.linalg.norm(w) - 1) < 1e-9 and (X_te @ w).mean() >= (X_tr @ w).mean()
    else:
        assert "pc1_loadings" not in d


def test_run_case_records_far_region_metrics_and_flags():
    _, cases = mod.load_cases(["controls"])
    rec = mod.run_case(StubBench, "v3c", cases[0], 42)
    assert rec["far_region"]["per_arm"]["hybrid"] == {"far_r2": 0.97, "far_failure": False}
    assert rec["far_region"]["per_arm"]["neural_network"]["far_failure"] is True      # 0.5 < 0.95
    assert "y_pred_test" not in json.dumps(rec["results"])                            # arrays dropped
    assert rec["formula_context"]["ground_truth_excluded_from_prompt"] is True
    assert rec["seed"] == 42 and len(rec["audit_data"]["X_test"]) == len(cases[0][2]) - cases[0][4]["split_index"]
    json.dumps(rec)


def test_smoke_runs_do_not_commit_results():
    wf = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
    seg = wf.split("  failure_aggregate:")[1].split("\n  random_run_exp1_4060:")[0]
    assert '[[ -n "$STRATA" ]]' in seg and "failure_commit_results.sh" in seg
    assert seg.index('[[ -n "$STRATA" ]]') < seg.index("failure_commit_results.sh")
    assert "git push" not in wf.split("  failure_run_seeds:")[1].split("  failure_aggregate:")[0]


def test_workflow_is_plan_chunk_aggregate_within_wall_clock():
    import yaml
    jobs = yaml.safe_load((ROOT / ".github/workflows/ci_runner_repro.yml").read_text())["jobs"]
    run = jobs["failure_run_seeds"]
    assert run["needs"] == ["failure_plan"] and run["timeout-minutes"] <= 340
    assert "fromJSON(needs.failure_plan.outputs.matrix)" in run["strategy"]["matrix"]
    assert jobs["failure_aggregate"]["needs"] == ["failure_run_seeds"]
    env = [st for st in run["steps"] if "env" in st and "CHUNK_SIZE" in st["env"]][0]["env"]
    assert env["CHUNK_SIZE"] == "15" and "STRATA" in env


def test_main_runs_resumes_and_summarises(tmp_path, monkeypatch):
    monkeypatch.setattr(mod, "load_benchmark", lambda variant, seed: StubBench)
    args = ["--variant", "pca", "--seed", "99", "--strata", "controls", "--output-dir", str(tmp_path)]
    assert mod.main(args) == 0
    out = json.loads((tmp_path / mod.result_name("pca", 99)).read_text())
    assert out["experiment"] == "exp1_failure_pca_seeds" and out["n_cases"] == 4
    assert out["summary_by_stratum"]["controls"]["hybrid"]["n_far_failure"] == 0
    StubBench.calls.clear()
    assert mod.main(args + ["--resume"]) == 0
    assert StubBench.calls == []          # everything resumed from the checkpoint


def test_variant_names_match_experiment_ids():
    assert mod.VARIANTS["v3c"]["experiment"] == "exp1_failure_seeds"
    assert mod.VARIANTS["pca"]["experiment"] == "exp1_failure_pca_seeds"


def test_workflow_planner_and_run_all_wiring():
    wf = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
    planner = (ROOT / ".github/scripts/compute_pending_task_matrix.py").read_text()
    run_all = (ROOT / "run_all.sh").read_text()
    for exp in ("exp1_failure_seeds", "exp1_failure_pca_seeds"):
        assert f"- {exp}\n" in wf and exp in wf.split('VALID_IDS="')[1].split('"')[0].split()
        assert f'"{exp}":' in planner
        assert f"\nrun {exp} " in run_all
    assert "  failure_plan:" in wf and "  failure_run_seeds:" in wf and "  failure_aggregate:" in wf
    assert "exp1_failure_benchmark.py" in wf
    assert "ANTHROPIC_API_KEY" in wf.split("  failure_run_seeds:")[1].split("\n  failure_aggregate:")[0]


def test_each_failure_experiment_is_one_seed_per_shard_in_planner(tmp_path):
    import os, subprocess, sys
    for exp in ("exp1_failure_seeds", "exp1_failure_pca_seeds"):
        out = tmp_path / exp
        out.touch()
        env = dict(os.environ, EXP=exp, N_SHARDS="1", OVERRIDE="", EFFECTIVE_SEEDS="42,99,123,777,2024",
                   NOISE_LEVELS="0.0", GITHUB_OUTPUT=str(out))
        r = subprocess.run([sys.executable, str(ROOT / ".github/scripts/compute_pending_task_matrix.py")],
                           env=env, capture_output=True, text=True, cwd=ROOT)
        assert r.returncode == 0, r.stderr[-300:]
        o = dict(l.split("=", 1) for l in out.read_text().splitlines() if "=" in l)
        assert int(o["n_shards"]) == 5
        matrix = json.loads(o["shard_matrix"])
        assert all(len(json.loads(m["ids"])) == mod.n_chunks(341, 15) for m in matrix)   # 23 chunks per seed shard
        assert sorted(m["seed"] for m in matrix) == ["123", "2024", "42", "777", "99"]


def test_strata_override_reaches_the_runner():
    wf = (ROOT / ".github/workflows/ci_runner_repro.yml").read_text()
    plan = wf.split("  failure_plan:")[1].split("\n  failure_run_seeds:")[0]
    run = wf.split("  failure_run_seeds:")[1].split("\n  failure_aggregate:")[0]
    agg = wf.split("  failure_aggregate:")[1].split("\n  random_run_exp1_4060:")[0]
    for seg in (plan, run, agg):
        assert "STRATA: ${{ github.event.inputs.task_ids_override }}" in seg
    assert "--strata $STRATA" in plan and "--strata $STRATA" in agg


def test_planner_chunk_count_matches_protocol_and_runner_plan():
    planner = (ROOT / ".github/scripts/compute_pending_task_matrix.py").read_text()
    n_cases = len(mod.load_cases()[1])
    assert f"FAILURE_CHUNKS = {mod.n_chunks(n_cases, 15)}" in planner
    p = mod.plan("v3c", None, 15)
    assert p["n_jobs"] == 5 * mod.n_chunks(n_cases, 15) == 115
    assert all(i["n_cases"] <= 15 for i in p["include"])
    assert sum(i["n_cases"] for i in p["include"] if i["seed"] == 42) == n_cases   # every case exactly once per seed


def test_chunks_partition_and_merge_reports_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(mod, "load_benchmark", lambda variant, seed: StubBench)
    base = ["--variant", "v3c", "--seed", "42", "--strata", "controls", "--output-dir", str(tmp_path), "--chunk-size", "3"]
    assert mod.main(base + ["--chunk-index", "0"]) == 0          # 3 of the 4 controls; chunk 1 never runs
    rep = mod.merge("v3c", tmp_path, tmp_path / "out", ["controls"], seeds=[42])
    assert rep["seeds"]["42"]["n_cases"] == 3 and rep["all_complete"] is False
    assert len(rep["seeds"]["42"]["missing"]) == 1
    assert mod.main(base + ["--chunk-index", "1"]) == 0
    rep = mod.merge("v3c", tmp_path, tmp_path / "out", ["controls"], seeds=[42])
    assert rep["all_complete"] is True
    out = json.loads((tmp_path / "out" / mod.result_name("v3c", 42)).read_text())
    assert out["n_cases"] == 4 and out["complete"] is True


def test_workflow_file_stays_under_github_size_limit():
    # GitHub rejects workflow files over ~512,000 bytes ("workflow file issue", zero jobs).
    assert len((ROOT / ".github/workflows/ci_runner_repro.yml").read_bytes()) < 510_000


def test_llm_only_arm_and_contribution_summary():
    _, cases = mod.load_cases(["controls"])
    rec = mod.run_case(StubBench, "v3c", cases[0], 42)
    assert rec["far_region"]["per_arm"]["llm_only"] == {"far_r2": 0.2, "far_failure": True}
    assert rec["results"]["llm_only"]["llm_called"] is True and rec["results"]["llm_only"]["has_formula"] is True
    row = mod.summarize([rec])["controls"]
    assert row["llm_called"] == 1 and row["hybrid_minus_nn_far_r2"]["n_llm_helped"] == 1   # 0.97 vs 0.5
    assert row["llm_only"]["n_far_failure"] == 1


def test_llm_contribution_script_on_synthetic_seed_files(tmp_path):
    import importlib.util
    sp = importlib.util.spec_from_file_location("fc", ROOT / "scripts/analysis/exp1_failure_llm_contribution.py")
    fc = importlib.util.module_from_spec(sp); sp.loader.exec_module(fc)
    for seed in (42, 99):
        recs = []
        for i in range(6):
            nn, hy, lo = 0.1 * i, 0.1 * i + 0.3, (None if i == 0 else 0.5)
            recs.append({"stratum": "controls", "equation_id": f"e{i}",
                         "far_region": {"per_arm": {"neural_network": {"far_r2": nn}, "hybrid": {"far_r2": hy},
                                                    "llm_only": {"far_r2": lo}}},
                         "results": {"hybrid": {"decision": "ensemble"}, "llm_only": {"llm_called": True, "has_formula": lo is not None}}})
        (tmp_path / f"exp1_failure_v3c_results_seed{seed}.json").write_text(json.dumps({"seed": seed, "records": recs}))
    res = fc.analyse(tmp_path)
    c = {(r["stratum"], r["contrast"]): r for r in res["contrasts"]}[("ALL", "hybrid - noLLM_nn")]
    assert c["n_pairs"] == 6 and abs(c["mean_diff"] - 0.3) < 1e-9 and c["a_better"] == 6
    lo = {(r["stratum"], r["contrast"]): r for r in res["contrasts"]}[("ALL", "llm_only - noLLM_nn")]
    assert lo["n_pairs"] == 5 and lo["undefined_a"] == 2          # undefined counted, never imputed
    assert fc.main(["--input-dir", str(tmp_path), "--out", str(tmp_path / "o")]) == 0
