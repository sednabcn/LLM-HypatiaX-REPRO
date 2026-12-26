import sympy as sp

from scripts.ci.canonicalize_pilot_synthetic_families import (
    canonical_form, compare_candidates,
)


def test_rearranged_exact_identity_is_detected():
    x, a, b = sp.symbols("x a b")
    assert canonical_form(a * sp.exp(-b*x) + x**2 - x**2) == canonical_form(a * sp.exp(-b*x))


def test_screen_reports_all_six_pairs_and_limits_claims():
    report = compare_candidates()
    assert len(report["comparisons"]) == 6
    assert all(row["status"] in {
        "identical_under_shared_symbols", "not_identical_under_shared_symbols"
    } for row in report["comparisons"])
    assert all("parameter re-mappings" in item for item in report["limitations"])


def test_identical_candidate_pair_is_not_misclassified():
    x = sp.symbols("x")
    report = compare_candidates({"A": x + 1, "B": 1 + x})
    assert report["comparisons"][0]["status"] == "identical_under_shared_symbols"
