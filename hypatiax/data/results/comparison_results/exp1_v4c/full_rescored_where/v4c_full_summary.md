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
| llm | 31/340 | 0/4 | 27/113 | 4/200 | 0/23 |
| router | 19/340 | 2/4 | 16/113 | 1/200 | 0/23 |
| blend_nn | 40/340 | 2/4 | 34/113 | 3/200 | 1/23 |
| blend_base | 74/340 | 4/4 | 46/113 | 21/200 | 3/23 |

Primary, blend_base vs baseline_selected: 15 wins, 3 losses, exact sign test p = 0.00754
Records with an error: 0
Replies without a usable formula: 2
Formulas usable on the edge rows but not in the far region: 0
Constant formulas, counted as a miss for the llm arm: Synthetic physics-style target feynman-bonus.1, Synthetic physics-style target feynman-ii.11.28
