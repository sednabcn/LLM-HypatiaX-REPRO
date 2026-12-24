import time

from hypatiax.experiments.benchmarks import exp1_failure_benchmark as fb

CASE = ("A", None, None, None, {"stratum": "controls"})


def test_hanging_case_is_killed_and_recorded(monkeypatch):
    monkeypatch.setattr(fb, "run_case", lambda *a: time.sleep(60))
    start = time.monotonic()
    rec = fb.run_case_limited(None, "v3c", CASE, 42, 1.0)
    assert time.monotonic() - start < 30
    assert rec["timed_out"] and rec["equation_id"] == "A"
    row = fb.summarize([rec])["controls"]
    assert row["n_timed_out"] == 1 and row["neural_network"]["n_far_failure"] == 0


def test_finished_case_passes_through(monkeypatch):
    monkeypatch.setattr(fb, "run_case", lambda *a: {"equation_id": "A", "blob": "x" * 10**6})
    assert len(fb.run_case_limited(None, "v3c", CASE, 42, 30.0)["blob"]) == 10**6


def test_plan_can_select_chunks(monkeypatch):
    monkeypatch.setattr(fb, "load_cases", lambda strata=None: (None, list(range(40))))
    jobs = fb.plan("v3c", None, 15, seeds=(42,), only_chunks="1")["include"]
    assert [(j["seed"], j["chunk"]) for j in jobs] == [(42, 1)]
