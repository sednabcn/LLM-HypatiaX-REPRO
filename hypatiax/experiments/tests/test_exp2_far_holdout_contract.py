"""Contract tests for the bounded Exp2 Photon far-target holdout."""
import numpy as np

from hypatiax.experiments.benchmarks.exp2_extrapolation_core import build_extrap_split


def test_registered_80_sample_split_is_exactly_64_train_and_16_far():
    x = np.arange(1.0, 81.0, dtype=float).reshape(-1, 1)
    y = 6.62607015e-34 * x[:, 0]

    x_train, y_train, x_far, y_far, metadata = build_extrap_split(
        x,
        y,
        description="Photon energy",
        train_frac=0.8,
        multiplier=2.0,
        feature_index=0,
    )

    assert x_train.shape == (64, 1)
    assert y_train.shape == (64,)
    assert x_far.shape == (16, 1)
    assert y_far.shape == (16,)
    assert metadata["extrap_n_train"] == 64
    assert metadata["extrap_n_test"] == 16
    assert metadata["extrap_train_frac"] == 0.8
    assert metadata["extrap_multiplier"] == 2.0
    assert metadata["extrap_direction"] == "feature_0"
    assert np.max(x_train[:, 0]) < np.min(x_far[:, 0])


def test_far_holdout_targets_are_not_present_in_training_rows():
    x = np.arange(1.0, 81.0, dtype=float).reshape(-1, 1)
    y = 6.62607015e-34 * x[:, 0]

    x_train, y_train, x_far, y_far, _ = build_extrap_split(
        x, y, train_frac=0.8, multiplier=2.0, feature_index=0
    )

    assert not np.intersect1d(x_train[:, 0], x_far[:, 0]).size
    assert not np.intersect1d(y_train, y_far).size
