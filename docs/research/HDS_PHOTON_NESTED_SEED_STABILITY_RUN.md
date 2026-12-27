# HDS Photon nested seed-stability run

Manual, bounded diagnostic for the existing HDS v50.2 nested pure-PySR path.
It generates the registered Photon equation (data seed 42, 80 noiseless rows),
sorts by feature 0, and passes only the first 64 training rows to search. The
16 far rows are excluded before fold creation and never enter the helper.

Three search seeds (42, 43, 44) use the same three disjoint expanding-window
folds. Within-seed recurrence remains at least 2/3 folds and 50%; cross-seed
recurrence is reported separately at 2/3 seeds and 50%. No threshold is
relaxed and no candidate is promoted.

The manual workflow has a shared 900-second wall-clock budget, 20-second
per-fold PySR timeout, 20 iterations, five populations, and no provider
credentials. CI checks fold geometry only; it does not launch PySR. This is
not the six-method benchmark or 48-block pilot.

## Power-operator ablation

The manual workflow exposes `allow_pow_mode` with `auto` (default, unchanged
adapter behavior), `on`, and `off`. Set it to `off` for the diagnostic
ablation that removes `pow` from the fold-search binary grammar. The selected
mode is recorded in the artifact, and each fold's effective operator list is
recorded in search telemetry. This changes only the diagnostic search grammar;
it does not change HDS v50.2 production defaults, recurrence gates, or candidate
promotion. Compare the same seeds, folds, and budgets; do not use far-target
labels for grammar selection.
