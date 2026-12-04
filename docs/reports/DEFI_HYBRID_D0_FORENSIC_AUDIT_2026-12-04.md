# D0 forensic audit: HypatiaX DeFi hybrid routing and fallback provenance

**Audit date:** 2026-12-04  
**Repository baseline:** `master` at `73f94becaaa48eb799d91a43d7b1e962aa4155de`  
**Scope:** source-level audit of the current routing/fallback implementations, cross-checked against the previously analysed DeFi experiment artifacts and the committed catastrophic-case diagnostic reports.  
**Status:** diagnostic audit; no new model predictions were run.

## Executive conclusion

The existing results do **not** isolate the predictive contribution of an LLM–NN blend. The deployed hybrid is a routed system with several possible predictor sources. The NN-side predictor may itself be an MLP, a Ridge-family fallback, a sparse linear fallback, a physics-feature fallback, or a training-mean abstention, depending on the runner version and validation results. In addition, a pure-LLM route is unavailable in the audited 4060 configuration because its LLM-specific degradation estimate is explicitly uncalibrated.

A crucial terminology correction is required:

- The OOD rule `w_LLM(x)=0.3+0.7 p_OOD(x)` is a **query-dependent blend weight**. It is computed from covariates using a training-fitted KDE.
- Ridge/Lasso/ElasticNet `alpha` values are **regularisation hyperparameters** for alternative predictors. In the PCA 80/20 runner, they are selected using an inner training-only validation edge. They are not coefficients estimating how much LLM versus NN to blend.
- The Ridge/Lasso/ElasticNet paths are fallback model selection/replacement paths, not a learned convex LLM–NN stacking model.

Consequently, the historical comparisons cannot answer whether the learned LLM–NN blend improves extrapolation. They also cannot establish that the LLM improves accuracy independently of the NN-side fallback system.

## 1. What the code currently does

### 1.1 LLM formula generation and route availability

The audited 4060 runner constructs the LLM prompt from the equation description, domain, ordered variable names and known constants. The ground-truth expression is deliberately excluded. The prompt does not contain the split's `X_train`, `y_train`, NN predictions or training demonstrations. Therefore, changing the numerical split does not by itself change the prompt content; provider/decoding variation or a changed request configuration can still change the generated formula.

The same runner sets:

```python
llm_degradation_delta = None
llm_degradation_status = "not_calibrated"
```

The shared route policy requires a valid LLM degradation estimate and calibrated threshold `tau` before selecting the pure-LLM route. Missing calibration fails closed to an ensemble. The separately computed extrapolation probe is NN-derived; it is not an estimate of LLM formula degradation.

**Implication:** a hybrid score from this configuration is not an LLM-only score. Formula generation, formula execution, trust-gate acceptance, and the final predictor score must be reported separately.

### 1.2 OOD-dependent blend

The benchmark's OOD score is fitted from training covariates and applied to query covariates. The per-query rule is:

[
w_{LLM}(x)=0.3+0.7p_{OOD}(x),qquad
w_{NN}(x)=1-w_{LLM}(x).
]

The benchmark passes these per-query weights to the ensemble evaluator. This is covariate-adaptive blending, not a weight estimated by Ridge/Lasso/ElasticNet from component residuals.

The evaluation protocol is query-batch-aware: the full query covariate set can influence the OOD reference scores/weights. It does not use query labels, so this is not target leakage, but it is not the same estimand as a strictly inductive one-query-at-a-time deployment. Report the batch-aware and inductive policies separately if both deployment settings matter.

### 1.3 NN-side predictor selection

The legacy 4060 path evaluates an MLP and two Ridge candidates (positive-domain log-Ridge and signed-feature Ridge) on a directional validation edge inside the outer training partition. It may replace the MLP with a Ridge candidate. If the NN validation score is invalid/negative and no eligible Ridge candidate wins, it abstains to a training-mean predictor.

The newer PCA 80/20 runner expands this candidate set. The inspected source includes signed polynomial/physics-feature candidates and Lasso/ElasticNet candidates. Sparse candidate fitting uses inner fit rows; feature and target scalers are fitted on those fit rows; validation predictions are evaluated on the inner directional validation edge. Lasso alpha is searched over `1e-4, 1e-3, 1e-2`; ElasticNet searches those alpha values and `l1_ratio` values `0.25, 0.75`. A selected candidate is then refitted using the outer training partition before the outer test is scored.

The selection rule compares the best eligible alternative candidate against `max(0, NN edge R²)`. If it wins, the alternative replaces the MLP. If no alternative wins and the MLP has invalid/negative edge R², the code uses the training-mean predictor.

**Implication:** “NN-only” in these runs can mean “selected NN-side model”, not necessarily the raw MLP. Raw MLP and selected NN-side predictor must be saved and scored separately.

### 1.4 Version mismatch across historical runs

The historical 40/60 and 80/20 statistical-ablation artifacts previously analysed in this project are not interchangeable with the later PCA 80/20 catastrophic-case run or the current PCA runner source.

- The historical 40/60 result records and its corresponding legacy 4060 path do not contain the later Lasso/ElasticNet candidate set.
- The later PCA 80/20 source includes Lasso/ElasticNet and additional feature candidates. The catastrophic-case report explicitly states that its analysed artifacts predate the Lasso/ElasticNet change; it does not claim that those changes improved results.
- Therefore, do not describe the old 40/60 and 80/20 statistical-ablation results as having used the current fallback candidate registry.

## 2. Evidence already established by the saved experiments

The earlier statistical ablation contained 74 equation cases, five seeds and three arms per split. Its overall Hypatia-versus-noLLM paired R² results were not statistically significant in either split; the paired confidence intervals included zero and medians were zero. Hypatia had modestly higher completion than noLLM, but absolute completion remained low. Those results support no established predictive gain from LLM proposal generation under that experiment.

Separately, the committed PCA 80/20 catastrophic-case diagnostic reports 365 standard records across five seeds (73 standard cases per seed). It documents repeated severe negative R² values and constant/near-constant NN predictions for several extrapolation cases. It also states that the analysed artifacts predate the Lasso/ElasticNet change and that post-change five-seed improvement had not yet been established at the time of that report.

These two evidence streams answer different questions. The first is an LLM proposal ablation; the second is a later upper-tail extrapolation/fallback diagnosis. They must not be pooled or treated as if they used the same code path.

## 3. What cannot be reconstructed from the earlier statistical-ablation CSVs

The earlier 1,110-row statistical-ablation CSVs contain aggregate per-attempt model results, but not the complete internal route provenance required for a genuine per-equation/seed forensic decomposition. In particular, they do not provide all of:

- raw MLP predictions before NN-side fallback;
- each Ridge/Lasso/ElasticNet candidate's validation score and selected regularisation parameters;
- exact per-query LLM/NN weights;
- trust-gate inputs and decisions;
- structural-risk tokens and LLM-specific degradation calibration;
- final predictor-source identity for every observation;
- formula execution diagnostics and symbolic-equivalence adjudication.

The repository's `scripts/analysis/audit_4060_symbolic_routes.py` expects richer JSON records containing `formula_context`, `results.hybrid`, and (where available) `audit_data`. It explicitly labels the LLM degradation estimate as not serialized in the 4060 case record. It cannot recreate missing provenance from the compact statistical-ablation CSVs.

Accordingly, this D0 audit does not invent equation-level route counts or infer which predictor generated a score when the artifact does not record that fact. A machine-readable source-finding matrix accompanies this report; it is not represented as a per-equation empirical route table.

## 4. D0 findings matrix

| Finding | Evidence | Confidence | Consequence |
|---|---|---|---|
| Pure-LLM route unavailable in audited 4060 configuration | LLM degradation delta is explicitly `None/not_calibrated`; route policy fails closed to ensemble | High | Hybrid R² is not LLM-only evidence |
| NN arm is a model-selection pipeline | MLP may be replaced by Ridge or training mean; newer PCA 80/20 adds sparse/physics candidates | High | Save raw MLP and selected NN-side outputs separately |
| Lasso/ElasticNet alpha is not blend alpha | Alpha and l1-ratio are regularisation settings for fallback predictors | High | Do not call this learned LLM–NN mixing |
| OOD weights are covariate-adaptive | Training-fitted KDE and per-query weights are applied to query predictions | High | Distinguish batch-aware from inductive OOD evaluation |
| Historical run/source versions differ | Earlier 40/60 and pre-change PCA 80/20 artifacts predate later candidate registry | High | Do not retroactively attribute newer fallbacks to old results |
| Existing statistical CSVs lack route provenance | Required route and component fields are absent from the summarized CSV schema | High | Cannot produce a valid historical per-case route decomposition from those CSVs |
| Catastrophic extrapolation failures are real in later PCA diagnostic | Saved report records repeated negative R² and flat predictions in named cases | High for observed behaviour | Keep MAE/RMSE, target SD, prediction SD and raw R² together |
| Exact cause of every flat prediction is not proven by scores alone | Diagnostic report itself distinguishes observed output behaviour from inferred internal branch | High | Require predictor-source and abstention fields in next artifact |

The accompanying CSV gives the same findings in machine-readable form.

## 5. Readiness gates before the next main experiment

Do not begin the confirmatory LLM–NN extrapolation experiment until these observability gates are satisfied. They do not require the models to achieve high R²; they require valid attribution and leakage-safe measurement.

### Gate A — Component predictions are independently retained

For every equation, seed and test observation, persist:
- raw LLM formula predictions, when formula execution succeeds;
- raw MLP predictions before any substitution;
- each eligible fallback candidate's validation score and selected hyperparameters;
- selected NN-side predictor predictions;
- final routed/blended predictions.

A route that rejects a component must not erase its independent score.

### Gate B — Route and candidate provenance are complete

Persist:
- formula text/hash, LLM-called status, provider/model, temperature, retry/error status;
- parse/execution status and failure reason;
- trust-gate pass/fail and all gate inputs;
- structural-risk tokens;
- LLM degradation estimate, calibration cohort/version and tau;
- OOD score and exact per-query LLM/NN weights;
- selected predictor source and reason;
- MLP/Ridge/Lasso/ElasticNet/physics/mean candidate eligibility, validation score, alpha, l1 ratio, feature map and scaler provenance;
- outer train, inner fit, validation and test row IDs.

### Gate C — Leakage and estimand are explicit

- Fit scalers, feature maps, regularisation and candidate selection using outer-training/inner-validation data only.
- Never use outer-test labels for alpha, l1 ratio, blend weights, route selection, threshold calibration or candidate selection.
- Keep transductive batch OOD weighting separate from inductive query-wise evaluation.
- Keep the original PCA tail protocol as its own estimand; do not silently replace it with a random split or standardized PCA.

### Gate D — Failures remain in the denominator

Report completion and failure counts alongside predictive metrics. Keep invalid formulas, nonfinite predictions, abstentions and constant-mean fallbacks visible. Report raw R² with MAE, RMSE, target spread, prediction spread and residual bias.

## 6. Recommended next experiment sequence

1. **D0 close-out:** obtain the richer per-case JSON artifacts (or rerun the exact old code with full provenance enabled) and build the true 74-equation × seed route table. The current summary CSVs cannot supply this retrospectively.
2. **D1 execution reliability:** classify and reduce parser/AST, namespace, domain and nonfinite-prediction failures without dropping failed cases.
3. **D2 independent component scoring:** score LLM formula-only and raw MLP-only on identical train/test rows, separately from the selected fallback and final router.
4. **E1 fallback ablation:** compare only candidate families actually present in the chosen runner version. Treat Ridge/Lasso/ElasticNet as alternative predictors, not blend-weight learners.
5. **E2 blend ablation:** compare fixed convex blends with the current OOD-dependent weights while holding the two component prediction arrays fixed.
6. **E3 inductive extrapolation:** evaluate one query at a time and compare with the transductive batch-aware OOD policy.
7. **E4 replication:** retain all 74 equations as the analysis units; use more independent seeds if feasible and report equation-level paired uncertainty.

## 7. Decision

**Do not interpret current hybrid superiority (where observed) as evidence that the LLM–NN combination itself is superior.** The system combines formula generation, trust gating, structural-risk handling, NN-side model selection, fallback substitution and OOD weighting. The earlier statistical ablation does not establish an LLM accuracy benefit, while the later PCA diagnostic establishes serious extrapolation/fallback failures in a different runner lineage.

The next experiment should expose and independently score each component and fallback. Only then can the contribution of LLM information, NN information, fallback regularisation and OOD routing be separated.

## Source files and reports inspected

- [Shared routing implementation](../../hypatiax/core/routing.py)
- [DeFi benchmark v3c](../../hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c.py)
- [Legacy 4060 runner](../../hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c_4060.py)
- [PCA 80/20 runner](../../hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_pca_8020.py)
- [4060 route audit script](../../scripts/analysis/audit_4060_symbolic_routes.py)
- [Catastrophic failure remediation plan](./DEFI_CATASTROPHIC_FAILURE_REMEDIATION_PLAN_2026-11-30.md)
- [PCA 80/20 catastrophic-case report](./PCA_8020_CATASTROPHIC_CASE_DIAGNOSTIC_RUN_46377006258.md)
- Historical statistical ablation report: [HypatiaX hybrid vs neural network statistical evaluation](./hypatiax_hybrid_vs_neural_network_statistical_evaluation.md)

**Reproducibility note:** this is a source/provenance audit plus synthesis of previously committed diagnostic reports. It is not a rerun of the historical workflow artifacts, and it does not claim new model performance results.
