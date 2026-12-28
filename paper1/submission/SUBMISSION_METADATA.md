# Submission metadata — author review required

**Title:** Measuring the Incremental Contribution of Large Language Models to Hybrid Symbolic Regression: A Retrospective Evaluation of HDS v50.2 on Core-15

**Running title:** LLM Guidance in Hybrid Symbolic Regression

**Corresponding author:** Ruperto Pedro Bonet Chaple — Independent Researcher, London, United Kingdom — ruperto.bonet@modelphysmat.com (confirm).

**Proposed article type:** Regular research article.

## Abstract

We retrospectively evaluate the incremental predictive contribution of large language model (LLM) guidance in HybridDiscoverySystem (HDS v50.2, internal engine version 5.4) on Core-15. Five seeds yield 75 paired equation–seed trials with identical random 80/20 splits; PySR-only provides descriptive context. Among 58 jointly successful trials spanning 12 of 15 equations, the equation-weighted mean held-out coefficient of determination difference (LLM on minus off) is -0.008336 (95% equation-cluster bootstrap interval [-0.025046,0.000051]). Evaluation succeeds in 63/75 trials with LLM guidance and 61/75 without it. All 75 regenerated datasets match archived fingerprints, and all 128 saved hybrid formulas reproduce corrected held-out R², RMSE and MAE. Training-score exceptions remain; a strict replay sensitivity retains 57 pairs and gives a similar estimate. One Allometric Scaling trial largely explains the negative point estimate; all reported sensitivity intervals include zero. These historical results do not establish an incremental predictive benefit from enabling the LLM. The comparison is conditional on joint success and does not establish equal realized search budgets, equation recovery, or extrapolation. We demonstrate the importance of failure accounting and independent numerical replay for evaluating hybrid discovery systems.

## Keywords

symbolic regression, large language models, interpretable machine learning, paired ablation, reproducibility
