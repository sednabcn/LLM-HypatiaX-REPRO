# Random DeFi 40/60 provenance closure — 2026-12-05

## Scope

This is a read-only provenance reconstruction for `exp1_4060_seeds` (five seeds, 74 DeFi cases per seed). It does not rerun a benchmark, call an LLM, dispatch a workflow, or alter historical result data.

## Original benchmark workflow

- Workflow: [run #354 / 46021448210](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46021448210)
- Workflow file: `.github/workflows/ci_runner_repro.yml`, Git blob `d6f5639c5c38ad288c2536275b7dbe527fd7f410`
- Dispatch experiment: `exp1_4060_seeds`
- Source revision checked out by all five workers: `0aff07d03c7332b2451cdc3eb51718bc91d8d27f`
- Benchmark runner: `hypatiax/experiments/benchmarks/hypatiax_defi_benchmark_v3c_4060.py`
- Runner Git blob: `6299705f855686d295f27c09a3186936d67a478a`
- Isolated seed helper Git blob: `6ef6e47f4a8afdf17a6a389728b7ab7e477f719b`
- Output validator/aggregator Git blob: `0fc7a2db9073db59cb403755825202c79fc61c79`

The job logs independently show all five seed workers checked out the same source revision. Each ran all 74 cases in a fresh per-seed scratch directory, validated the seed and `random_40_60` split metadata, and pushed its result/log commit. The aggregate job then validated five-seed coverage and committed the summary and split disclosure.

| Seed | Worker job | Result commit | Original result-file Git blob |
|---:|---:|---|---|
| 42 | `140581947309` | `c141788e1ee2f17ab5efa6a25a3676404e3effe8` | `f5bb5c135c4b974fd7801389ad5935be4d22e614` |
| 99 | `140581947466` | `248dd95dd4bf14a2f900923713cb7e32b54f0f1c` | `772b90f44f7b76d05317645a15cfab0bd0b43d35` |
| 123 | `140581947393` | `d71dd73fbe73c6c90998c6dd951ea0d43184a5ea` | `c1458220371c992a1a750762b57bb42fe93a1d8a` |
| 777 | `140581947323` | `9c9374cd7057eb818392f84adc600003e8f63460` | `ee5a4516d10d254636a68b7777d7d52e1d1d06b9` |
| 2024 | `140581947411` | `27833f1eb6962cda70b0464524834b9b38382a40` | `c79ace19f709b2d335f464057b51910c3aa14359` |

- Aggregate job: `140585643556`, succeeded.
- Aggregate commit: `fd199f4a81a4b53ec9dedac2bfc37d843ca487fd`.
- The workflow retained no downloadable Actions artifacts for this run; the per-seed JSON and logs were committed to the repository.

## Protocol and runtime evidence

- Five seeds: 42, 99, 123, 777, 2024.
- 74 cases per seed; 370 records total.
- Outer split: seeded random permutation, 40% train / 60% test. Worker logs show 80 train / 120 test for the standard 200-row cases.
- The disclosure records one seeded permutation per benchmark seed, reused across cases with matching row counts, and `force_fresh=true`.
- Worker logs report Ubuntu 26.04.1, runner image `ubuntu-26.04` version `20261116.202.1`, Actions runner `2.338.2`, Python 3.12.16, and Julia 1.11.9.
- The source pins the LLM model label `claude-sonnet-4-6`. Workflow environment includes strict mode, R² sign-flip disabled, hardcoded answers and prompt hints disabled, holdout metrics enabled, PySR generations 1000, populations 30, population size 33, method timeout 900 s, LLM method timeout 120 s, PySR fit wall timeout 1200 s, fit grace 120 s, and four Julia threads.
- Relevant repository files are pinned by Git blob in the master manifest: workflow, runner helper, validator, `requirements.txt`, `config/repro.yaml`, and `pyproject.toml`.

## Important result-lineage distinction

The original run-output result blobs above are **not** the same as the blobs of the current canonical per-seed JSON files on the default branch at the time of this audit:

| Seed | Original run-output blob | Current canonical blob |
|---:|---|---|
| 42 | `f5bb5c135c4b974fd7801389ad5935be4d22e614` | `7ace28f4a089c2c3a73d2c320bd1ed1ef097a41d` |
| 99 | `772b90f44f7b76d05317645a15cfab0bd0b43d35` | `c5be22c7280ece44c8bb953cf848f319281b16ac` |
| 123 | `c1458220371c992a1a750762b57bb42fe93a1d8a` | `011529bf3572cce086a274f4900868585cceb232` |
| 777 | `ee5a4516d10d254636a68b7777d7d52e1d1d06b9` | `fbe09f31f8fe823d7452c4acf5f4ced382147cd7` |
| 2024 | `c79ace19f709b2d335f464057b51910c3aa14359` | `a4df7972438bd112a8bce93d694a5e145d3678fb` |

The history contains **three distinct committed generations** of the five per-seed JSON result files. Fetching each file at each per-seed result commit establishes the following Git blob lineage:

| Seed | Original run #354 blob (Nov 27 ~15:08–15:10 UTC) | Generation 2 blob (Nov 27 ~19:11–19:13 UTC) | Generation 3 blob (Nov 29 ~04:13–04:15 UTC; current canonical) |
|---:|---|---|---|
| 42 | `f5bb5c135c4b974fd7801389ad5935be4d22e614` | `402a0a5112322d8985a30c0a3365486371877245` | `7ace28f4a089c2c3a73d2c320bd1ed1ef097a41d` |
| 99 | `772b90f44f7b76d05317645a15cfab0bd0b43d35` | `166bf0e15a013161d69e12af07be7a3cb6baef28` | `c5be22c7280ece44c8bb953cf848f319281b16ac` |
| 123 | `c1458220371c992a1a750762b57bb42fe93a1d8a` | `f9617b3d609cbe7a0f71dda3d889ae4fc075ca32` | `011529bf3572cce086a274f4900868585cceb232` |
| 777 | `ee5a4516d10d254636a68b7777d7d52e1d1d06b9` | `4b089b243c707920239a779d8240cdedc56838be` | `fbe09f31f8fe823d7452c4acf5f4ced382147cd7` |
| 2024 | `c79ace19f709b2d335f464057b51910c3aa14359` | `8adf66ec8b893bedc8299ad8b9d08bdb72247057` | `a4df7972438bd112a8bce93d694a5e145d3678fb` |

The per-seed commits are:

- **Generation 1 (original run #354):** 42 `c141788e1ee2f17ab5efa6a25a3676404e3effe8`; 99 `248dd95dd4bf14a2f900923713cb7e32b54f0f1c`; 123 `d71dd73fbe73c6c90998c6dd951ea0d43184a5ea`; 777 `9c9374cd7057eb818392f84adc600003e8f63460`; 2024 `27833f1eb6962cda70b0464524834b9b38382a40`. Aggregate commit: `fd199f4a81a4b53ec9dedac2bfc37d843ca487fd`.
- **Generation 2 (later commits, Nov 27 evening):** 42 `10906e95cc7807792569b581bae7ff176debaa2b`; 99 `cef7f1a0325ef386799280fd331e5efc8194e15c`; 123 `af6f360ba8fe7d865575f68126d12cdf2b874788`; 777 `4ac39dfc2bcb45c33287d11af18ac0fb1c97876a`; 2024 `fb8750ca79d359f4e4bbdd3ef5e9836e2ad0ea39`. Aggregate commit: `1eb268092c21bd5113919e9d38490fcc1bbb82d0`.
- **Generation 3 (later commits, Nov 29 early UTC):** 42 `66ee630688f11405d344e6178c629bf1c153558a`; 99 `35d8dbcc45fc25b2d0067ca2bd03e0786c7d9425`; 123 `091357cd7747ca9a8d1cd7964fc9bc36ba9f65ed`; 777 `89cb3ede6a95c7c31bf70762a19488949811bca1`; 2024 `65390778f108c0abd2018f65c892e0f561f2534e`. Aggregate commit: `ab8c6f44ae863f165546a6e6689b8edb813ddf4c`.

The two later generations are now attributable to successful manual Actions dispatches of the same workflow, `.github/workflows/ci_runner_repro.yml` (workflow ID `315086159`):

| Generation | Actions run | Dispatch / execution | Source revision (`head_sha`) | Evidence tying run to aggregate commit |
|---|---|---|---|---|
| 2 | [run #357 / 46054191107](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46054191107) | `workflow_dispatch`, actor `sednabcn`; Nov 27 19:05:26–19:13:30 UTC | `25e2304977cb033c23dac82a9f223623e9aecace` | All five 74-case seed worker jobs succeeded; aggregate job `140695692937` succeeded. Its log shows the finalize command, commit and push, and Git's resulting commit `1eb2680` at 19:13:25 UTC. |
| 3 | [run #382 / 46223466282](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/46223466282) | `workflow_dispatch`, actor `sednabcn`; Nov 29 04:08:25–04:15:53 UTC | `fcec2654b3075e934cfcb8b1d24d404e5f3f7238` | All five 74-case seed worker jobs succeeded; aggregate job `141224801244` succeeded. Its log shows the finalize command, commit and push, and Git's resulting commit `ab8c6f4` at 04:15:48 UTC. |

The run records establish that generations 2 and 3 were produced by these workflow dispatches; their aggregate-job logs directly show the corresponding aggregate commits being created and pushed. The workflow run records identify the actor and dispatch mechanism, but do not record the human rationale for initiating either dispatch. No inference is made about that rationale.

A record-level comparison of all five JSON arrays (74 records each) found **74/74 records differ between generations 1 and 2, and 74/74 differ between generations 2 and 3, for every seed**. The later generations therefore are not metadata-only additions or byte-preserving rewrites. The third generation's blob SHA for each seed exactly matches the current default-branch canonical file. This resolves the file lineage and identifies the canonical version as generation 3. Actions run records and aggregate-job logs now attribute generation 2 to run #357 (`46054191107`) and generation 3 to run #382 (`46223466282`), respectively. Both were successful `workflow_dispatch` executions of `ci_runner_repro.yml`; the five seed workers and aggregate job succeeded in each run. The retained evidence does not explain the human rationale for initiating either dispatch.

The original run #354 output remains the historically attributable benchmark-generation set. The current canonical files are generation 3 and must not be retroactively attributed to run #354. The SHA-256 values in the 2026-12-04 retrospective reconstruction report identify that audit's input files; they are not substituted for any of these Git blob identities.

## Retrospective reconstruction remains separate

The component reconstruction is workflow [#33 / 47418635008](https://github.com/sednabcn/LLM-HypatiaX-REPRO/actions/runs/47418635008), not the benchmark-generation workflow. It reconstructed 322/322 comparable LLM formula scores and 60/60 ensemble scores within 1e-8 using saved formulas/predictions. Its report and CSV remain distinct from the original run provenance.

## Remaining open provenance gaps

1. Runner raw-file SHA-256 and a contemporaneous protocol/configuration hash were not retained. The Git blob pins exact runner bytes, but is not represented as a SHA-256.
2. Dataset/input identity and hash are not available as a stable manifest.
3. The exact installed Python/Julia package environment was not captured; a pinned requirements file alone does not establish the full resolved runtime.
4. **Generation rationale remains incomplete:** generations 2 and 3 are attributed to successful `workflow_dispatch` runs #357 (`46054191107`) and #382 (`46223466282`), with aggregate-job logs confirming commits `1eb26809` and `ab8c6f44`. The actor is recorded as `sednabcn`; the reason for initiating either dispatch is not recorded. Do not infer that rationale.
5. Continuous predictive metrics should be recomputed from an explicitly selected artifact version; the aggregate summary is a threshold-count summary.

## Evidence handling

- Do not attribute retrospective workflow #33 to benchmark generation.
- Do not use current canonical result-file hashes as if they were the original run-output hashes.
- Do not infer dataset identity from matching case names, seeds, or filenames.
- No benchmark, LLM, or workflow was launched for this audit.
