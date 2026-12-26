Equations reaching far-region R^2 >= 0.95 (each counted once)

| Method | all | controls | feynman_extrap | generated_families | literature_failures |
|---|---|---|---|---|---|
| mean | 0/340 | 0/4 | 0/113 | 0/200 | 0/23 |
| linear | 16/340 | 2/4 | 14/113 | 0/200 | 0/23 |
| poly | 45/340 | 4/4 | 14/113 | 24/200 | 3/23 |
| power | 1/340 | 0/4 | 1/113 | 0/200 | 0/23 |
| sparse | 44/340 | 3/4 | 34/113 | 7/200 | 0/23 |
| baseline_selected | 62/340 | 4/4 | 35/113 | 21/200 | 2/23 |
| nn | 12/340 | 2/4 | 10/113 | 0/200 | 0/23 |
| llm | 24/340 | 1/4 | 19/113 | 4/200 | 0/23 |
| router | 16/340 | 2/4 | 14/113 | 0/200 | 0/23 |
| blend_nn | 33/340 | 2/4 | 27/113 | 4/200 | 0/23 |
| blend_base | 70/340 | 4/4 | 42/113 | 21/200 | 3/23 |

Primary, blend_base vs baseline_selected: 10 wins, 2 losses, exact sign test p = 0.0386
Records with an error: 0
Replies without a usable formula: 10
Formulas usable on the edge rows but not in the far region: 1
Constant formulas, counted as a miss for the llm arm: Synthetic exp+linear target E2, Synthetic physics-style target feynman-i.41.16, Synthetic physics-style target feynman-ii.11.28
