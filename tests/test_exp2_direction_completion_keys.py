from hypatiax.experiments.benchmarks.exp2_extrapolation_core import (
    protocol_test_completion_key,
)


def test_extrapolation_completion_keys_distinguish_each_feature_and_joint_direction():
    base = {"equation_name": "Rabi frequency of two-level atom in magnetic field"}
    mu = {**base, "extrap_direction": "feature_0", "extrap_feature_index": 0}
    magnetic_field = {**base, "extrap_direction": "feature_1", "extrap_feature_index": 1}
    joint = {**base, "extrap_direction": "joint_mean_percentile", "extrap_feature_index": None}

    keys = {
        protocol_test_completion_key(meta, "feynman_quantum")
        for meta in (mu, magnetic_field, joint)
    }

    assert len(keys) == 3
    assert all(key.startswith("feynman_quantum::Rabi frequency") for key in keys)


def test_non_extrapolation_completion_key_remains_equation_scoped():
    metadata = {"equation_name": "Arrhenius equation"}
    assert protocol_test_completion_key(metadata, "feynman_chemistry") == (
        "feynman_chemistry::Arrhenius equation"
    )


def test_legacy_equation_only_checkpoint_key_does_not_skip_directional_case():
    metadata = {
        "equation_name": "Rabi frequency of two-level atom in magnetic field",
        "extrap_direction": "feature_0",
        "extrap_feature_index": 0,
    }
    directional_key = protocol_test_completion_key(metadata, "feynman_quantum")
    legacy_key = "feynman_quantum::Rabi frequency of two-level atom in magnetic field"
    assert directional_key != legacy_key


def test_extrapolation_completion_key_rejects_invalid_feature_index_type():
    metadata = {
        "equation_name": "Rabi frequency",
        "extrap_direction": "feature_0",
        "extrap_feature_index": True,
    }
    try:
        protocol_test_completion_key(metadata, "feynman_quantum")
    except ValueError as exc:
        assert "extrap_feature_index" in str(exc)
    else:
        raise AssertionError("boolean feature indices must be rejected")
