# Paper 2 — Core-15 extrapolation evidence and next question

**Status:** exploratory evidence, not a new experiment or a confirmatory result. Source: [expanded scoring audit](../paper1/EXPANDED_CORE15_AUDIT.md), campaign 49381716759. Paper 1 remains the in-domain random-80/20 study; do not duplicate its primary results.

| Guarded far R² measure | PySR | HDS off | HDS on |
|---|---:|---:|---:|
| Attempts | 300 | 300 | 300 |
| Finite scores | 276 | 237 | 246 |
| Median of finite scores | 0.999392 | 0.998961 | 0.999850 |
| Negative finite scores | 26 | 8 | 11 |
| Near-exact fits (>0.999999) | 38 | 20 | 100 |

The independent numerical audit reproduces all 494 saved hybrid test/far score values or unavailable status, and the eight known corrections; PySR far results are archived only, not independently rescored. Under raw finite scores, the negative counts are 44/10/18 (including catastrophic cases omitted by the guarded-score policy). Evaluation success 300/229/250 is separate from far accuracy; the eleven missing training RMSE records are a sensitivity, not reclassified successes.

A post-hoc, pooled raw-finite paired comparison (227 pairs, floor -1, tie tolerance 1e-4) shows 67 wins, 21 losses and 139 ties for LLM-on, with median equation-mean difference +0.00027610. Finite guarded pairs yield 223 comparisons (66/19/138), and joint-success finite guarded pairs yield 214 (61/19/134). Repeated splits and seeds are dependent; no population significance or causal superiority claim follows. The existing split-specific inferential analyses did not establish robust incremental benefit.

**Memorisation hypothesis:** 89 of the 100 near-exact LLM-arm far scores are recorded with selected route `llm_proposal`, 11 with `pysr_search`. These familiar textbook equations may be recalled by a pretrained LLM. Numerical fit does not establish recall or new discovery; route selection does not identify the causal effect of pretraining.

## Bounded prospective follow-up (not executed)

1. Freeze an evaluation protocol with a small independent set of newly generated, disjoint equation families and sealed formulas.
2. Pair identical data/seeds and HDS config; record realized search effort and LLM model identity. Test named/descriptive, anonymised and no-description prompts, separating the primary unfamiliar-equation contrast from exploratory familiar-law results.
3. Evaluate far prediction by prespecified domain bins, exact/algebraic/numerical recovery separately, failure denominators, and mandatory replay of formula and fitted state (with explicit tolerances).
4. Report equation-level paired estimates, uncertainty, cost, failure and route provenance; compare familiar versus unfamiliar conditions, avoiding claims about empirical financial regimes from synthetic equations.

This is a proposal for a separate paper, not authorization to run experiments. Keep evidence distinct from the wider financial-risk demonstrator.
