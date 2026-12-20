"""Format and integrity checks for the literature failure protocol and dataset."""
import csv
import re
from pathlib import Path

import numpy as np
import pytest

from hypatiax.protocols.experiment_protocol_literature_failures import (
    FAILURE_R2, LiteratureFailureProtocol, far_region_r2, effective_units)

ROOT = Path(__file__).resolve().parents[1]
DS = ROOT / "reports/exp2_extrap_eval/literature_failure_dataset"
COUNTS = {"literature_failures": 23, "controls": 4, "feynman_extrap": 114, "generated_families": 200}


@pytest.fixture(scope="module")
def proto():
    return LiteratureFailureProtocol()


def test_domains_and_counts(proto):
    assert set(proto.get_all_domains()) == set(COUNTS)
    for d, n in COUNTS.items():
        assert len(proto.load_test_data(d, 50)) == n
    assert len(proto.excluded["feynman_extrap"]) == 6   # 114 + 6 = 120 SRSD-Feynman equations


@pytest.mark.parametrize("domain", list(COUNTS))
def test_defi_tuple_format_and_split(proto, domain):
    for name, X, y, names, meta in proto.load_test_data(domain, 50):
        assert X.ndim == 2 and X.shape[0] == len(y) and X.shape[1] == len(names)
        assert np.all(np.isfinite(X)) and np.all(np.isfinite(y))
        k = meta["split_index"]
        assert k >= 50 and X.shape[0] > k   # G1 uses >=300 train points
        assert meta["extrapolation_test"] is True and meta["domain"] == domain
        assert meta["ground_truth"] and meta["train_range"] and meta["test_range"]
        assert meta["description_named"] is False
        assert "source" in meta and "failure_basis" in meta
        if X.shape[1] == 1:   # 1-D: test window strictly outside the training window
            assert X[k:, 0].min() >= X[:k, 0].max() or X[k:, 0].max() <= X[:k, 0].min()


def test_deterministic(proto):
    a = proto.load_test_data("literature_failures", 50)
    b = LiteratureFailureProtocol().load_test_data("literature_failures", 50)
    for ca, cb in zip(a, b):
        assert np.array_equal(ca[1], cb[1]) and np.array_equal(ca[2], cb[2])


def test_literature_cases_carry_source(proto):
    for c in proto.load_test_data("literature_failures", 50):
        assert c[4]["source"]["spec_status"] in {"exact", "form_from_paper_ranges_ours"}
        assert c[4]["source"]["paper"] == "fall2026ddep"
    assert effective_units(proto.load_test_data("generated_families", 50)) == 8


def test_controls_are_easy(proto):
    for name, X, y, names, meta in proto.load_test_data("controls", 50):
        k = meta["split_index"]
        coef = np.polyfit(X[:k, 0], y[:k], 3)
        assert far_region_r2(y[k:], np.polyval(coef, X[k:, 0])) >= FAILURE_R2, name


def test_shard_ids(proto, monkeypatch):
    monkeypatch.setenv("SHARD_IDS", "controls,generated_families")
    assert LiteratureFailureProtocol().get_all_domains() == ["controls", "generated_families"]
    monkeypatch.setenv("SHARD_IDS", "no_such_domain")
    assert len(LiteratureFailureProtocol().get_all_domains()) == 4


def test_dataset_rows_are_sourced_and_below_threshold():
    rows = list(csv.DictReader(open(DS / "literature_failure_dataset.csv", encoding="utf-8")))
    bib = (DS / "references.bib").read_text()
    keys = set(re.findall(r"@\w+\{(\w+),", bib))
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids)) and len(rows) == 62
    for r in rows:
        assert r["source_url"].startswith("https://arxiv.org/")
        assert r["ref_key"].split()[0] in keys, r["id"]
        assert r["verification"] and r["tier"] in {"A", "A-secondary", "B", "C"}
        if r["r2_far_numeric"] != "":
            assert float(r["r2_far_numeric"]) < FAILURE_R2, r["id"]
            if r["r2_basis"].startswith("derived"):
                assert r["tier"] == "B"   # derived values are never tier A
