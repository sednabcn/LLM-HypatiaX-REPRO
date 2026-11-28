"""Deterministic extreme-scale preprocessing shared by discovery and tests."""
from __future__ import annotations

import numpy as np


def apply_extreme_scale_preprocessing(
    X,
    y,
    *,
    preserve_original_variable_space: bool,
    log_threshold: float = 4,
    abs_mag_threshold: float = 1e5,
):
    """Apply the discovery signed-log transform, unless raw structure is required.

    Returns (X_fit, y_fit, per-feature-log-flags, target-log-flag, any-log-applied).
    For protected physical contracts, input arrays are returned unchanged and all
    transform flags are false. The function has no search, provider, or model calls.
    """
    X_original = np.asarray(X)
    y_original = np.asarray(y)
    flags = [False] * X_original.shape[1]
    if preserve_original_variable_space:
        return X_original, y_original, flags, False, False

    def signed_log10(values):
        return np.sign(values) * np.log10(np.abs(values) + 1.0)

    needs_log = []
    for column in range(X_original.shape[1]):
        values = X_original[:, column]
        finite_abs = np.abs(values[np.isfinite(values) & (values != 0)])
        if len(finite_abs) < 2:
            needs_log.append(False)
            continue
        range_trigger = (
            np.log10(finite_abs.max()) - np.log10(finite_abs.min())
            > log_threshold
        )
        magnitude_trigger = np.median(finite_abs) > abs_mag_threshold
        needs_log.append(bool(range_trigger or magnitude_trigger))

    y_abs = np.abs(y_original[np.isfinite(y_original) & (y_original != 0)])
    y_needs_log = bool(
        len(y_abs) >= 2
        and np.log10(y_abs.max()) - np.log10(y_abs.min()) > log_threshold
    )
    if not any(needs_log) and not y_needs_log:
        return X_original, y_original, flags, False, False

    X_fit = X_original.copy().astype(float)
    for column, do_log in enumerate(needs_log):
        if do_log:
            X_fit[:, column] = signed_log10(X_original[:, column])
    y_fit = signed_log10(y_original) if y_needs_log else y_original
    return X_fit, y_fit, needs_log, y_needs_log, True
