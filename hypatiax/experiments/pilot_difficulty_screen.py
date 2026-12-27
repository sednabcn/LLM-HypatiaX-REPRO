"""Is a candidate pilot equation too easy to show any LLM benefit?

Rule, fixed here before it is applied to any candidate:
  * Fit the v4c non-LLM baselines (mean, linear, polynomial, power law, sparse
    terms) on training rows only, chosen on the outer 20% of them.
  * Repeat on 20 independent noise draws whose seeds no pilot run may use.
  * A draw is solved if far-region R^2 >= 0.95 and RMSE / std(y_far) <= 0.10.
  * An instance is TOO EASY if more than half of the draws are solved.

No LLM, PySR or HypatiaX call. It does read evaluator-side far targets, so it
may only be used on screening draws, never to tune an arm. Passing does not show
that PySR will fail, and a screened cohort supports claims only about equations
that this simple library does not already solve.
"""
from __future__ import annotations

import numpy as np

from hypatiax.experiments.benchmarks import exp1_v4c_parity as parity
from hypatiax.experiments.benchmarks import hypatiax_defi_benchmark_v4c as v4c

SCREEN_SEEDS = tuple(range(900001, 900021))
R2_MIN, NRMSE_MAX = 0.95, 0.10


def solved(x_train, y_train, x_far, y_far, direction_var=0):
    fit, edge = v4c.split_fit_edge(x_train, direction_var, "high")
    x_all = np.vstack([x_train[edge], x_far])
    with np.errstate(all="ignore"):
        cands = parity.candidates(x_train[fit], y_train[fit], x_train[edge], y_train[edge], x_all)
        _, pred = parity.select(cands, y_train[fit], len(edge))
        err = y_far - pred[len(edge):]
        if not np.all(np.isfinite(err)) or np.std(y_far) == 0:
            return False
        r2 = 1 - np.sum(err ** 2) / np.sum((y_far - y_far.mean()) ** 2)
        nrmse = np.sqrt(np.mean(err ** 2)) / np.std(y_far)
    return bool(r2 >= R2_MIN and nrmse <= NRMSE_MAX)


def screen(law, x_train, x_far, noise):
    """law(X) -> y. Multiplicative Gaussian noise on training targets only."""
    wins = 0
    for seed in SCREEN_SEEDS:
        y = law(x_train) * (1 + noise * np.random.default_rng(seed).standard_normal(len(x_train)))
        wins += solved(x_train, y, x_far, law(x_far))
    return {"solved_draws": wins, "draws": len(SCREEN_SEEDS), "too_easy": wins > len(SCREEN_SEEDS) / 2}
