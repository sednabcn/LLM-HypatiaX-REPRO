"""v4c worker plan: shard cover, time budget, retry, prior records and merge."""
import json
import sys
from pathlib import Path

import pytest

from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_v4c as v4c

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/ci"))
import v4c_plan  # noqa: E402


def case(name):
    return (name, None, None, None, {"stratum": "feynman_extrap"})


NAMES = [f"eq{i}" for i in range(5)]


def record(name, seed, error=None):
    return {"equation_id": name, "stratum": "feynman_extrap", "seed": seed, "llm": {"error": None},
            "far_r2": {a: None if error else 1.0 for a in v4c.ARMS}, "errors": {"case": error} if error else {}}


@pytest.fixture
def fake(monkeypatch):
    calls, slow = [], {}

    def run(bench, c, seed, limit, **kw):
        calls.append((c[0], limit))
        hung = limit < slow.get(c[0], 0)
        return record(c[0], seed, f"timed out after {limit:g} s" if hung else None)

    monkeypatch.setattr(v4c.base, "load_cases", lambda: (None, [case(n) for n in NAMES]))
    monkeypatch.setattr(v4c.base, "load_benchmark", lambda *a: None)
    monkeypatch.setattr(v4c, "run_limited", run)
    monkeypatch.delenv("CASE_TIMEOUT_S", raising=False)
    return calls, slow


def run(out, *extra):
    return v4c.main(["--set", "full", "--seeds", "42", "--out-dir", str(out), *extra])


def test_plan_matches_the_protocol():
    _, cases = v4c.base.load_cases()
    full = [c for c in cases if not v4c.excluded(c[0])]
    assert v4c_plan.EQUATIONS == {"full": len(full), "pilot": len(v4c.pilot_cases(cases))}
    assert not any("feynman-iii.8.54" in c[0] for c in full)
    assert [p["shard"] for p in v4c_plan.plan("full", [42])["include"]] == [0, 1, 2]


def test_shards_then_merge(fake, tmp_path):
    for i in range(2):
        run(tmp_path / "parts" / f"p{i}", "--shard", f"{i}/2")
    run(tmp_path / "out", "--merge", str(tmp_path / "parts"))
    merged = json.loads((tmp_path / "out/seed42/v4c_full_records.json").read_text())["records"]
    assert sorted(r["equation_id"] for r in merged) == NAMES
    assert len(fake[0]) == len(NAMES)


def test_prior_records_are_not_called_again(fake, tmp_path):
    v4c.write_records(tmp_path / "v4c_full_records.json", "full",
                      [record(n, 42) for n in NAMES[:-1]] + [record(NAMES[-1], 42, "timed out after 600 s")])
    run(tmp_path / "out", "--prior", str(tmp_path))
    assert fake[0] == [(NAMES[-1], 600.0)]


def test_time_budget_stops_before_the_limit(fake, tmp_path):
    with pytest.raises(SystemExit, match="Out of time budget: 5"):
        run(tmp_path, "--budget-s", "100")
    assert fake[0] == []


@pytest.mark.parametrize("needs, gave_up", [(1000, False), (10**6, True)])
def test_timeout_is_retried_last_then_counted_as_failed(fake, tmp_path, needs, gave_up):
    calls, slow = fake
    slow[NAMES[0]] = needs
    run(tmp_path / "w", "--retry-timeout-s", "3600")
    assert calls[-1] == (NAMES[0], 3600.0) and len(calls) == len(NAMES) + 1
    run(tmp_path / "out", "--merge", str(tmp_path / "w"))
    assert ("counted as a failure" in (tmp_path / "out/v4c_full_summary.md").read_text()) is gave_up


def test_timeout_without_retry_blocks_the_merge(fake, tmp_path):
    fake[1][NAMES[0]] = 1000
    with pytest.raises(SystemExit, match="No LLM result"):
        run(tmp_path / "w")
    with pytest.raises(SystemExit, match="Incomplete: 1/5"):
        run(tmp_path / "out", "--merge", str(tmp_path / "w"))
