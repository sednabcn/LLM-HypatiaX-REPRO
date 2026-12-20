# References

Numbered list for the literature failure dataset (`literature_failure_dataset.csv`) and the protocol (`experiment_protocol_literature_failures.py`). BibTeX keys match the `ref_key` column. Preprints are listed with arXiv IDs; I do not know the peer-review status of any of the 2026 papers.

**Read in full text (numbers transcribed)**

1. T. Fall and Y. U. Gaba. *Data-derived extrapolation priors for post-hoc Pareto reranking in symbolic regression.* arXiv:2611.38355, 2026. `fall2026ddep`. PySR far-region R² rows A01–A08; the 20 exact-spec targets in the protocol.
2. H. Rao, D. Gao, B. J. Hoffman, Y. Gu, Z. Liu, G. Yu, Y. Cao, M. Chen. *SysBio-SR: Benchmarking Symbolic Regression for Trajectory Fidelity and Mechanism Recovery in Systems Biology.* arXiv:2611.34106, 2026. `rao2026sysbiosr`. Rows D01–D06 (PySR, LLM-SR, ODEFormer OOD R²).
3. M. Merler, K. Haitsiukevich, N. Dainese, P. Marttinen. *In-Context Symbolic Regression: Leveraging Large Language Models for Function Discovery.* arXiv:2404.19094, 2024. `merler2024icsr`. Row C01 (qualitative).

**Read as search snippets only (verify before citing)**

4. W. Zhao et al. *A-SR: Self-Evolving Agentic LLMs for Symbolic Regression via Hierarchical Coordination.* arXiv:2608.04872, 2026. `asr2026`. Rows B01 (OOD NMSE, Table 10 re-read in full text; the NMSE normalisation is not stated on the page, so no R² is derived). Remaining authors not retrieved.
5. *Machine Collective Intelligence for Explainable Scientific Discovery.* arXiv:2604.27297, 2026. `mci2026`. Rows B02–B03 (OOD WMAPE). Authors not retrieved.
6. *How Neural Networks Extrapolate: From Feedforward to Graph Neural Networks.* ICLR 2021, arXiv:2009.11848. `xu2021extrapolate`. Row C02. Authors not retrieved.
7. *The Neural Compiler: Program-to-Network Translation for Hybrid Scientific Machine Learning.* arXiv:2605.22498, 2026. `neuralcompiler2026`. Row C03. Authors not retrieved.
8. *Extrapolation across Phase Transitions with Polynomial and Kernel Regression: Error Bounds and Power-Law Scaling.* arXiv:2611.38278, 2026. `phasetransitions2026`. Row C04. Authors not retrieved.

**Taken from the bibliographies of the papers above (not fetched)**

9. F. O. de França, M. Virgolin, M. Kommenda, M. S. Majumder, M. Cranmer, G. Espada, L. Ingelse, et al. *Interpretable Symbolic Regression for Data Science: Analysis of the 2022 Competition.* arXiv:2304.01117, 2023. `defranca2023gecco`. Row A09 (secondary).
10. M. Cranmer. *Interpretable Machine Learning for Science with PySR and SymbolicRegression.jl.* arXiv:2305.01582, 2023. `cranmer2023pysr`.
11. P. Shojaee, K. Meidani, S. Gupta, A. Barati Farimani, C. K. Reddy. *LLM-SR: Scientific Equation Discovery via Programming with Large Language Models.* arXiv:2404.18400, 2024. `shojaee2024llmsr`. Table 1 (OOD NMSE of PySR, DSR, uDSR, LLM-SR) read from the fetched page: rows E01–E11; NMSE formula not printed there.
12. S. d'Ascoli, S. Becker, A. Mathis, P. Schwaller, N. Kilbertus. *ODEFormer: Symbolic Regression of Dynamical Systems with Transformers.* arXiv:2310.05573, 2023. `dascoli2023odeformer`.
13. W. La Cava, B. Burlacu, M. Virgolin, M. Kommenda, P. Orzechowski, F. O. de França, Y. Jin, J. H. Moore. *Contemporary Symbolic Regression Methods and their Relative Performance.* arXiv:2107.14351, 2021. `lacava2021srbench`.
