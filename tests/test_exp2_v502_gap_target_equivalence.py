import numpy as np

from scripts.ci.run_exp2_hybrid_discovery_v502_gap_verification import (
    _target_vector_match,
)


def test_target_vector_match_reports_exact_hash_identity():
    values = np.asarray([1.0, 2.0, 3.0], dtype=np.float64)
    baseline = {
        "far_y_true_sha256": __import__("hashlib").sha256(values.tobytes()).hexdigest(),
        "far_y_true_values": values.tolist(),
    }

    audit = _target_vector_match(values, baseline)

    assert audit["matches"] is True
    assert audit["status"] == "exact"
    assert audit["max_abs_delta"] == 0.0


def test_target_vector_match_accepts_only_tightly_bounded_float64_drift():
    baseline_values = np.asarray([9.092046883552615e7, 1.9631689217596823e8], dtype=np.float64)
    observed = baseline_values.copy()
    observed[1] = np.nextafter(np.nextafter(observed[1], np.inf), np.inf)
    baseline = {
        "far_y_true_sha256": __import__("hashlib").sha256(baseline_values.tobytes()).hexdigest(),
        "far_y_true_values": baseline_values.tolist(),
    }

    audit = _target_vector_match(observed, baseline)

    assert audit["matches"] is True
    assert audit["status"] == "numerically_equivalent"
    assert audit["max_abs_delta"] == float(np.max(np.abs(observed - baseline_values)))
    assert audit["max_relative_delta"] < 5e-16


def test_target_vector_match_rejects_material_target_changes():
    baseline_values = np.asarray([1.0e8, 2.0e8], dtype=np.float64)
    observed = baseline_values.copy()
    observed[1] += 1.0
    baseline = {
        "far_y_true_sha256": __import__("hashlib").sha256(baseline_values.tobytes()).hexdigest(),
        "far_y_true_values": baseline_values.tolist(),
    }

    audit = _target_vector_match(observed, baseline)

    assert audit["matches"] is False
    assert audit["status"] == "mismatch"
