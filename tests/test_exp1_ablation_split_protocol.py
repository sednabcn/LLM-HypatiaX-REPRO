"""Focused regression tests for the Core-15 split protocol primitives."""
import numpy as np
import pytest
from sklearn.model_selection import train_test_split

from hypatiax.tools.utils.pca_split_utils import pca_directed_split


@pytest.mark.parametrize(("test_size", "expected_train", "expected_test"), [
    (0.2, 160, 40),
    (0.6, 80, 120),
])
def test_pca_split_has_requested_fraction_and_is_target_independent(
    test_size, expected_train, expected_test
):
    rng = np.random.RandomState(91)
    x = rng.normal(size=(200, 3))
    y_a = 2.0 * x[:, 0] - x[:, 1]
    y_b = rng.normal(size=200)

    xa_train, xa_test, ya_train, ya_test, meta_a = pca_directed_split(
        x, y_a, test_size=test_size, random_state=123,
        feature_names=("a", "b", "c"), return_metadata=True,
    )
    xb_train, xb_test, yb_train, yb_test, meta_b = pca_directed_split(
        x, y_b, test_size=test_size, random_state=123,
        feature_names=("a", "b", "c"), return_metadata=True,
    )

    assert xa_train.shape == (expected_train, 3)
    assert xa_test.shape == (expected_test, 3)
    # The split indices depend on X only, not on target values.
    np.testing.assert_array_equal(xa_train, xb_train)
    np.testing.assert_array_equal(xa_test, xb_test)
    assert len(ya_train) == len(yb_train) == expected_train
    assert len(ya_test) == len(yb_test) == expected_test
    assert meta_a["split_is_transductive"] is True
    assert meta_a["split_protocol"] == meta_b["split_protocol"]


def test_random_split_is_deterministic_at_both_holdout_fractions():
    rng = np.random.RandomState(42)
    x = rng.uniform(-1.0, 1.0, size=(200, 2))
    y = x[:, 0] + 3.0 * x[:, 1]
    for test_size, expected_train, expected_test in ((0.2, 160, 40), (0.6, 80, 120)):
        first = train_test_split(x, y, test_size=test_size, random_state=42)
        second = train_test_split(x, y, test_size=test_size, random_state=42)
        for got, repeat in zip(first, second):
            np.testing.assert_array_equal(got, repeat)
        assert first[0].shape == (expected_train, 2)
        assert first[1].shape == (expected_test, 2)


def test_pca_split_metadata_distinguishes_8020_and_4060():
    x = np.arange(600, dtype=float).reshape(200, 3)
    y = x[:, 0] - x[:, 1]
    _, _, _, _, meta_8020 = pca_directed_split(
        x, y, test_size=0.2, random_state=7, return_metadata=True
    )
    _, _, _, _, meta_4060 = pca_directed_split(
        x, y, test_size=0.6, random_state=7, return_metadata=True
    )
    assert meta_8020["split_protocol"] == "pca_80_20_pc1"
    assert meta_4060["split_protocol"] == "pca_40_60_pc1"
    assert meta_8020["n_train"] == 160 and meta_8020["n_test"] == 40
    assert meta_4060["n_train"] == 80 and meta_4060["n_test"] == 120
