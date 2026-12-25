import json, os, sys

EXP          = os.environ["EXP"]
N_SHARDS_RAW = int(os.environ["N_SHARDS"])
FOUR_WAY_SMOKE = os.environ.get("FOUR_WAY_SMOKE", "false").lower() == "true"
FOUR_WAY_SMOKE_CASE = os.environ.get("FOUR_WAY_SMOKE_CASE", "3")
if FOUR_WAY_SMOKE and EXP != "exp1_four_way_matched":
    print("ERROR: four_way_smoke is valid only for exp1_four_way_matched.", file=sys.stderr)
    sys.exit(1)

EXP_SHARD_TABLE = {
    "exp1":               1,
    "exp1_five":          5,   # one isolated Core-15 worker per seed
    "exp1-provenance":    5,   # fixed five-seed protocol: one seed per worker
    "exp1b":              5,
    "portfolio":          5,   # one shard per seed, same rule as exp1b
    "portfolio_random_holdout": 1, # five partitions are evaluated inside one validation runner
    "portfolio_bootstrap_pca":  1, # bootstrap replicates are evaluated inside one validation runner
    "portfolio_feature_ranking": 1, # one descriptive diagnostic report
    "portfolio_pca_tail_error": 1, # one NN tail-error diagnostic report
    "exp1b_seeds":        4,   # documented default; enforced below as one shard per seed
    "exp1_pca_seeds":    5,   # PCA 40/60: all five seeds, one seed per worker
    "exp1c":              5,
    "exp1_ablation":      1,   # one worker runs all 15 Core-15 equations for one seed
    "exp1_ablation_pca":  1,   # same Core-15 ablation under a PCA-directed split
    "exp1_ablation_seeds": 1,   # legacy seed dispatcher
    "exp1_ablation_matrix_pysr_only": 5, "exp1_ablation_matrix_hypatia_nollm": 5, "exp1_ablation_matrix_hypatia": 5, # one Actions worker per seed
     "exp1_llm_sens":      6,   # one shard per preregistered arm/description condition
    "exp1_four_way_matched": 5, # Core-15 equation IDs partitioned into five isolated workers
    "exp2_protocol30_random_8020": 5, # 30 manuscript equations, five isolated workers
    "exp2_protocol30_pca_4060": 5, # same registry, separate PCA split and aggregate
    "exp2_protocol30_smoke_random_8020": 1, # bounded 3-5 equation smoke run, artifact-only
    "exp2_protocol30_smoke_pca_4060": 1, # bounded 3-5 equation smoke run, artifact-only
    "exp2_feynman":        1,
    "exp2_feynman_extrap": 3,
    "exp2_route_smoke":   1, # three fixed Feynman equations, one isolated diagnostic worker
    "exp2_v502_closure": 1, # six fixed directions, one artifact-only diagnostic worker
    "exp2_v502_bose_smoke": 1, # one fixed Bose-Einstein direction, artifact-only diagnostic worker
    "exp2_v502_gap_verify": 1, # three fixed gap cases, one artifact-only worker
    "exp2_v502_coulomb_diagnostic": 1, # one fixed Coulomb direction, artifact-only search trace
    "exp2_v502_capacitor_tree_smoke": 1, # one fixed capacitor case, artifact-only worker
    "exp2_feynman_pca":    1,  # mirrors exp2_feynman (same FEYNMAN_DOMAINS registry, single shard)
    "exp2":               1,
    "exp3":               1,
    "exp3b":              4,
    "suppA":              1,
    "suppB":              5,
    "suppB_sc":           6,
    "instability":        1,
    "hybrid_all_domains": 1,
    "extrap":             1,
}
N_SHARDS_DEFAULT = 1 if FOUR_WAY_SMOKE else EXP_SHARD_TABLE.get(EXP, 1)
if N_SHARDS_DEFAULT == 1:
    N_SHARDS = 1
    if N_SHARDS_RAW not in (1,):
        print(f"::warning::n_shards={N_SHARDS_RAW} dispatch input IGNORED for '{EXP}' "
              f"— this experiment is single-shard only (table=1). "
              f"Using N_SHARDS=1.")
elif N_SHARDS_DEFAULT > 4:
    N_SHARDS = N_SHARDS_DEFAULT
    if N_SHARDS_RAW != N_SHARDS_DEFAULT:
        print(f"::warning::n_shards={N_SHARDS_RAW} dispatch input IGNORED for '{EXP}' "
              f"— this experiment requires an exact shard count "
              f"(table={N_SHARDS_DEFAULT}) for correct noise-level/"
              f"sample-size alignment. Using N_SHARDS={N_SHARDS_DEFAULT}.")
else:
    N_SHARDS = max(N_SHARDS_DEFAULT, min(4, N_SHARDS_RAW))
    if N_SHARDS != N_SHARDS_RAW:
        print(f"::notice::n_shards: input={N_SHARDS_RAW} "
              f"table={N_SHARDS_DEFAULT} using={N_SHARDS} "
              f"(table default enforced as minimum)")
OVERRIDE     = os.environ["OVERRIDE"].split() if os.environ["OVERRIDE"].strip() else []
if FOUR_WAY_SMOKE:
    if FOUR_WAY_SMOKE_CASE not in {str(i) for i in range(15)}:
        print(f"ERROR: invalid four_way_smoke_case={FOUR_WAY_SMOKE_CASE!r}; expected 0..14.", file=sys.stderr)
        sys.exit(1)
    if OVERRIDE:
        print("ERROR: Core-15 smoke case must be the configured equation ID 3.", file=sys.stderr)
        sys.exit(1)
    OVERRIDE = [FOUR_WAY_SMOKE_CASE]
SEEDS        = [s.strip() for s in os.environ["EFFECTIVE_SEEDS"].split(",") if s.strip()]
NOISE_LEVELS = [l.strip() for l in os.environ["NOISE_LEVELS"].split(",") if l.strip()]

if EXP in ("exp1-provenance", "exp1_ablation_seeds", "exp1_five", "exp1_ablation_matrix_pysr_only", "exp1_ablation_matrix_hypatia_nollm", "exp1_ablation_matrix_hypatia", "exp1_hypatiax_stats_4060_seeds", "exp1_hypatiax_stats_8020_seeds", "exp1_failure_seeds", "exp1_failure_pca_seeds", "exp1_v4_failure"):
    required_seeds = ["42", "99", "123", "777", "2024"]
    if SEEDS != required_seeds:
        print(f"ERROR: {EXP} requires the fixed seed set {required_seeds}; got {SEEDS}", file=sys.stderr)
        sys.exit(1)
    N_SHARDS = 5
elif EXP in ("exp1b_seeds", "exp1_pca_seeds", "exp1_pca_8020_seeds"):
    # One shard == one runner == one seed (each runs all 74 tasks for that seed).
    # Anything else means several seeds share one 330-min job.
    _is_pca = EXP in ("exp1_pca_seeds", "exp1_pca_8020_seeds")
    _base_exp, _base_dir = {
        "exp1_pca_seeds":      ("exp1_pca", "defi_pca"),
        "exp1_pca_8020_seeds": ("exp1_pca_8020_seeds", "defi_pca_8020"),
    }.get(EXP, ("exp1", "defi"))
    _normal = "42,99,123,777,2024"
    if N_SHARDS_RAW != len(SEEDS):
        print(f"::notice::{EXP}: n_shards={N_SHARDS_RAW} input ignored — "
              f"using one shard per seed ({len(SEEDS)}).")
    N_SHARDS = max(1, len(SEEDS))
    if "42" in SEEDS and os.environ.get("ORIG_EXP") not in ("exp1_pca", "exp1_pca_seeds", "exp1_pca_8020_seeds"):
        print(f"::warning::{EXP}: seed 42 belongs to {_base_exp} ({_base_dir}/). Including it here "
              f"writes a duplicate seed-42 run into {_base_dir}/multi-seeds/.")
    if N_SHARDS != 5:
        print(f"::notice::{EXP} is normally 5 seeds ({_normal}) -> 5 shards; "
              f"this dispatch has {N_SHARDS}.")

FEYNMAN_DOMAINS = [
    "feynman_biology",
    "feynman_chemistry",
    "feynman_electrochemistry",
    "feynman_electromagnetism",
    "feynman_electrostatics",
    "feynman_magnetism",
    "feynman_mechanics",
    "feynman_optics",
    "feynman_probability",
    "feynman_quantum",
    "feynman_thermodynamics",
]

EXP2_DOMAINS = [
    "mechanics", "thermodynamics", "electromagnetism", "fluid_dynamics",
    "optics", "quantum", "chemistry", "biology", "mathematics", "economics",
]

MULTI30 = [f"M.{i:02d}" for i in range(1, 31)]

NGUYEN12 = [f"N{i}" for i in range(1, 13)]
DEFI_TASKS = [
    "amm", "risk_var", "liquidity", "expected_shortfall",
    "liquidation", "risk", "lending", "staking", "trading", "derivatives",
]
SUPP_A_IDS = [
    "amm", "risk_var", "liquidity", "expected_shortfall",
    "liquidation", "risk", "lending", "staking", "trading", "derivatives",
]

HYBRID_ALL_DOMAINS_IDS = [
    "mechanics", "thermodynamics", "electromagnetism", "fluid_dynamics",
    "optics", "quantum", "chemistry", "biology", "mathematics", "economics",
]

SUPPB_SC_SAMPLE_COUNTS = ["50", "100", "200", "500", "750", "1000"]
SUPPB_SC_IDS = [f"sc_n{n}__{eq}" for n in SUPPB_SC_SAMPLE_COUNTS
                for eq in FEYNMAN_DOMAINS]

ABLATION_DOMAINS = ["chemistry", "defi_risk", "biology", "physics", "defi_amm"]
DEFI_STATS_FAMILIES = ["A", "B", "C", "D"]
# Literature-failure protocol: 341 equations, CI jobs of 15 cases (5 h 40 min limit) -> 23 chunks per seed.
# Keep in step with exp1_failure_benchmark.n_chunks(341, 15) (tests assert it).
FAILURE_CHUNKS = 23

registry = {
    "exp1":              DEFI_TASKS,
    # Seed-major order gives exactly 10 domain tasks (all 74 cases) to each seed shard.
    "exp1-provenance":   [f"{d}_seed{s}" for s in SEEDS for d in DEFI_TASKS],
    "exp1b":             [f"portfolio_seed{s}" for s in SEEDS],
    "portfolio":         [f"portfolio_seed{s}" for s in SEEDS],
    "portfolio_random_holdout": ["validation"],
    "portfolio_bootstrap_pca":  ["validation"],
    "portfolio_feature_ranking": ["diagnostic"],
    "portfolio_pca_tail_error": ["diagnostic"],
    # seed-major order so the block partition gives exactly one seed per shard
    "exp1b_seeds":       [f"{d}_seed{s}" for s in SEEDS for d in DEFI_TASKS],
    "exp1_pca_seeds":   [f"{d}_seed{s}" for s in SEEDS for d in DEFI_TASKS],
    "exp1_pca_8020_seeds": [f"{d}_seed{s}" for s in SEEDS for d in DEFI_TASKS],
    # DeFi matched stats benchmark: families A-D per seed, seed-major so the block
    # partition gives exactly one seed (four family units) to each of the five shards.
    "exp1_hypatiax_stats_4060_seeds": [f"{f}_seed{s}" for s in SEEDS for f in DEFI_STATS_FAMILIES],
    "exp1_hypatiax_stats_8020_seeds": [f"{f}_seed{s}" for s in SEEDS for f in DEFI_STATS_FAMILIES],
    # Failure-dataset experiments: one unit per (seed, 15-case chunk), seed-major -> one seed per shard.
    "exp1_failure_seeds":     [f"chunk{c:03d}_seed{s}" for s in SEEDS for c in range(FAILURE_CHUNKS)],
    "exp1_failure_pca_seeds": [f"chunk{c:03d}_seed{s}" for s in SEEDS for c in range(FAILURE_CHUNKS)],
    "exp1_v4_failure":   [f"seed{s}" for s in SEEDS],
    "exp1c":             [f"seed{s}" for s in SEEDS],
    "exp1_ablation":     ABLATION_DOMAINS,
    "exp1_ablation_pca": ABLATION_DOMAINS,
    "exp1_ablation_seeds": [f"{d}_seed{s}" for s in SEEDS for d in ABLATION_DOMAINS],
    "exp1_ablation_matrix_pysr_only": [f"seed{s}" for s in SEEDS], "exp1_ablation_matrix_hypatia_nollm": [f"seed{s}" for s in SEEDS], "exp1_ablation_matrix_hypatia": [f"seed{s}" for s in SEEDS],
     "exp1_llm_sens":     ["pysr_only__na", "hypatia_nollm__na", "pure_llm__named", "pure_llm__neutral", "hypatia__named", "hypatia__neutral"],
    "exp1_four_way_matched": [str(i) for i in range(15)],
    "exp2_protocol30_random_8020": MULTI30,
    "exp2_protocol30_pca_4060": MULTI30,
    "exp2_protocol30_smoke_random_8020": [],
    "exp2_protocol30_smoke_pca_4060": [],
    "exp1_five":         [f"seed{s}" for s in SEEDS],
    "exp2_feynman":       FEYNMAN_DOMAINS,
    "exp2_feynman_extrap": FEYNMAN_DOMAINS,
    "exp2_route_smoke": ["snell_law", "nernst_equation", "double_slit"],
    "exp2_v502_closure": ["photon_energy_f", "photon_energy_joint", "rabi_frequency_B", "rabi_frequency_joint", "bose_einstein_f", "snell_law_n2"],
    "exp2_v502_bose_smoke": ["bose_einstein_f"],
    "exp2_v502_gap_verify": ["capacitor_energy_joint", "stefan_boltzmann_T", "coulomb_q1"],
    "exp2_v502_coulomb_diagnostic": ["coulomb_q1"],
    "exp2_v502_capacitor_tree_smoke": ["capacitor_energy_joint"],
    "exp2_feynman_pca":   FEYNMAN_DOMAINS,
    "exp1_pca":          DEFI_TASKS,
    "exp1_4060_seeds":   DEFI_TASKS,
    "exp1_8020_seeds":   DEFI_TASKS,
    "exp1b_pca":         [f"portfolio_seed{s}" for s in SEEDS],
    "exp2":              EXP2_DOMAINS,
    "exp2_five":         EXP2_DOMAINS,
    "exp3":              [f"{eq}_seed{s}" for eq in NGUYEN12 for s in SEEDS],
    "exp3b":             [f"{eq}_seed{s}" for s in SEEDS for eq in NGUYEN12],
    "suppA":             SUPP_A_IDS,
    "suppB":             [f"noise{nl}__{eq}" for nl in NOISE_LEVELS
                          for eq in FEYNMAN_DOMAINS],
    "suppB_sc":          SUPPB_SC_IDS,
    "instability":        DEFI_TASKS,
    "hybrid_all_domains": HYBRID_ALL_DOMAINS_IDS,
    "extrap":            FEYNMAN_DOMAINS,
}

if EXP == "exp1_ablation_seeds" and OVERRIDE:
    print("ERROR: exp1_ablation_seeds does not allow task_ids_override; all five domains are required for every seed.", file=sys.stderr)
    sys.exit(1)
all_ids = OVERRIDE if OVERRIDE else registry.get(EXP, [])
if EXP in ("exp2_v502_closure", "exp2_v502_bose_smoke", "exp2_v502_gap_verify", "exp2_v502_capacitor_tree_smoke", "exp2_v502_coulomb_diagnostic") and OVERRIDE:
    print(f"ERROR: {EXP} is a fixed diagnostic; task_ids_override is not allowed.", file=sys.stderr)
    sys.exit(1)
if EXP == "exp2_v502_closure":
    required = ["photon_energy_f", "photon_energy_joint", "rabi_frequency_B", "rabi_frequency_joint", "bose_einstein_f", "snell_law_n2"]
    if all_ids != required:
        print(f"ERROR: exp2_v502_closure requires the exact fixed six-direction task set; got {all_ids}.", file=sys.stderr)
        sys.exit(1)
if EXP == "exp2_v502_bose_smoke" and all_ids != ["bose_einstein_f"]:
    print(f"ERROR: exp2_v502_bose_smoke requires exactly ['bose_einstein_f']; got {all_ids}.", file=sys.stderr)
    sys.exit(1)
if EXP == "exp2_v502_coulomb_diagnostic" and all_ids != ["coulomb_q1"]:
    print(f"ERROR: exp2_v502_coulomb_diagnostic requires exactly ['coulomb_q1']; got {all_ids}.", file=sys.stderr)
    sys.exit(1)
if EXP == "exp2_v502_gap_verify":
    required = ["capacitor_energy_joint", "stefan_boltzmann_T", "coulomb_q1"]
    if all_ids != required:
        print(f"ERROR: exp2_v502_gap_verify requires the exact fixed three-case manifest; got {all_ids}.", file=sys.stderr)
        sys.exit(1)
if EXP == "exp2_v502_capacitor_tree_smoke" and all_ids != ["capacitor_energy_joint"]:
    print("ERROR: exp2_v502_capacitor_tree_smoke requires exactly ['capacitor_energy_joint'].", file=sys.stderr)
    sys.exit(1)
if EXP == "exp2_route_smoke":
    required = ["snell_law", "nernst_equation", "double_slit"]
    if all_ids != required:
        print(f"ERROR: exp2_route_smoke is a fixed three-case diagnostic; expected {required}, got {all_ids}.", file=sys.stderr)
        sys.exit(1)
if EXP == "exp1_four_way_matched":
    if FOUR_WAY_SMOKE:
        valid_core15_ids = {str(i) for i in range(15)}
        if len(all_ids) != 1 or all_ids[0] not in valid_core15_ids:
            print("ERROR: Core-15 smoke requires exactly one four_way_smoke_case ID from 0..14.", file=sys.stderr)
            sys.exit(1)
    elif all_ids != [str(i) for i in range(15)]:
        print("ERROR: exp1_four_way_matched requires the complete Core-15 task set 0..14; partial task_ids_override is not aggregatable.", file=sys.stderr)
        sys.exit(1)
if EXP in ("exp2_protocol30_random_8020", "exp2_protocol30_pca_4060") and all_ids != MULTI30:
    print(f"ERROR: {EXP} requires the complete Protocol-30 task set M.01..M.30; partial task_ids_override is not aggregatable.", file=sys.stderr)
    sys.exit(1)
if EXP in ("exp2_protocol30_smoke_random_8020", "exp2_protocol30_smoke_pca_4060"):
    # Allow true targeted smoke reruns of a single previously failing
    # equation.  This remains smoke-only and never enters the official
    # 30-equation aggregate; keep the upper bound to five IDs.
    if not 1 <= len(all_ids) <= 5 or len(set(all_ids)) != len(all_ids) or any(t not in MULTI30 for t in all_ids):
        print("ERROR: Protocol-30 smoke runs require 1-5 unique IDs from M.01..M.30 in task_ids_override.", file=sys.stderr)
        sys.exit(1)
if not all_ids:
    if EXP in ("exp1_pca", "exp1b_pca"):
        print(f"ERROR: no task IDs for experiment '{EXP}' — this experiment's "
              f"task-ID scheme is not yet confirmed in the `registry` dict above "
              f"(see the comment there). Either confirm and add a real registry "
              f"entry, or dispatch with task_ids_override set explicitly.",
              file=sys.stderr)
    else:
        print(f"ERROR: no task IDs for experiment '{EXP}'", file=sys.stderr)
    sys.exit(1)

done = set()
ckpt_path = "checkpoint_plan.json"
if os.path.exists(ckpt_path):
    try:
        with open(ckpt_path) as f:
            done = set(json.load(f).get("completed", []))
        print(f"Checkpoint: {len(done)} already completed")
    except Exception as e:
        print(f"Warning: could not read checkpoint: {e}")

# Core-15 has its own per-equation resumable checkpoints in isolated shard
# directories. The planner checkpoint is not authoritative for this protocol;
# dispatch all 15 equation IDs so the aggregate can prove full coverage.
if EXP in ("exp1_four_way_matched", "exp2_protocol30_random_8020", "exp2_protocol30_pca_4060", "exp2_protocol30_smoke_random_8020", "exp2_protocol30_smoke_pca_4060", "exp1_4060_seeds", "exp1_8020_seeds", "exp1_pca_8020_seeds", "exp1_hypatiax_stats_4060_seeds", "exp1_hypatiax_stats_8020_seeds", "exp1_failure_seeds", "exp1_failure_pca_seeds", "exp1_v4_failure"):
    # These protocols have no resumable per-equation checkpoint contract in this
    # workflow. Every dispatch must execute the full assigned registry exactly.
    done = set()
if EXP == "exp2_feynman_extrap":
    # The experiment runner owns the per-domain checkpoint; the planner
    # must keep all three shard assignments stable on each retry.
    done = set()
pending = [t for t in all_ids if t not in done]
print(f"Total={len(all_ids)}  Done={len(done)}  Pending={len(pending)}")

if not pending:
    print("Nothing pending - all tasks already complete.")
    with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
        fh.write("shard_matrix=[]\n")
        fh.write("all_pending=[]\n")
    sys.exit(0)

def _block_shards(all_ids, n_shards):
    N = len(all_ids)
    chunk, r = divmod(N, n_shards)
    shards, start = [], 0
    for j in range(n_shards):
        size = chunk + (1 if j < r else 0)
        shards.append(all_ids[start : start + size])
        start += size
    return shards

pending_set = set(pending)
if EXP == "exp2_feynman_extrap":
    # Runtime-aware LPT assignment. The helper uses rounded observed
    # domain wall times and a documented median fallback for unseen
    # domains. It is deterministic and keeps each domain indivisible.
    import importlib.util
    from pathlib import Path
    helper_path = Path("scripts/ci/exp2_extrap_dispatch.py")
    spec = importlib.util.spec_from_file_location("exp2_extrap_dispatch", helper_path)
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    raw_shards_all, estimated_loads = helper.balance_domains(all_ids, N_SHARDS)
    print("[exp2-extrap-dispatch] algorithm=stable-LPT "
          f"fallback_minutes={helper.FALLBACK_MINUTES:.1f}")
    for shard_index, (assigned, load) in enumerate(zip(raw_shards_all, estimated_loads)):
        print(f"[exp2-extrap-dispatch] shard {shard_index}: "
              f"estimated_minutes={load:.1f} domains={assigned}")
else:
    raw_shards_all = _block_shards(all_ids, N_SHARDS)
raw_shards = [[t for t in shard if t in pending_set]
              for shard in raw_shards_all]
raw_shards_indexed = [(orig_j, s)
                      for orig_j, s in enumerate(raw_shards)
                      if s]

global_index = {task: i for i, task in enumerate(all_ids)}

matrix = [
    {
        "shard":    orig_j,
        "shard_id": orig_j + 1,
        "ids":      json.dumps(s),
        "seed":     (s[0].rsplit("_seed", 1)[1] if EXP in ("exp1_hypatiax_stats_4060_seeds", "exp1_hypatiax_stats_8020_seeds", "exp1_failure_seeds", "exp1_failure_pca_seeds") and s and all(t.rsplit("_seed", 1)[1] == s[0].rsplit("_seed", 1)[1] for t in s) else s[0][4:] if EXP in ("exp1_five", "exp1_ablation_matrix_pysr_only", "exp1_ablation_matrix_hypatia_nollm", "exp1_ablation_matrix_hypatia", "exp1_v4_failure") and len(s) == 1 and s[0].startswith("seed") else ""),
        "run_ids":  json.dumps([f"{EXP}-{global_index[t]}" for t in s]),
    }
    for orig_j, s in raw_shards_indexed
]
N_SHARDS = len(matrix)  # actual number of non-empty shards dispatched

with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
    fh.write(f"shard_matrix={json.dumps(matrix)}\n")
    fh.write(f"all_pending={json.dumps(pending)}\n")
    fh.write(f"n_shards={N_SHARDS}\n")

print("Shard assignment (runtime-balanced LPT):" if EXP == "exp2_feynman_extrap" else "Shard assignment (block-partition):")
for s in matrix:
    ids = json.loads(s["ids"])
    rids = json.loads(s["run_ids"])
    print(f"  shard {s['shard']}: {len(ids)} tasks"
          f" | IDs: {ids[:3]}{'...' if len(ids)>3 else ''}"
          f" | run_ids: {rids[:2]}{'...' if len(rids)>2 else ''}")
