"""
experiment_protocol_literature_failures.py

A benchmark built from equations on which published methods (PySR, LLM-based
and neural) were reported to FAIL far-region extrapolation (far R^2 < 0.95).
Same interface and layout as experiment_protocol_defi_llm_sensitive.py.

Strata (each reported separately, never pooled):
  literature_failures  23 targets reported as failures in the literature (failure_basis="reported")
  controls              4 easy targets (pipeline check)
  feynman_extrap      ~110 SRSD-Feynman laws with an extrapolation split (failure_basis="to_be_measured")
  generated_families  200 instances of 8 function families (failure_basis="to_be_measured";
                      instances in a family are correlated, the cluster is the unit)
A fifth stratum, 198 systems-biology ODEs, lives in experiment_protocol_sysbio_ode.py
because its data are trajectories, not scalar functions.

Design levers (all fixed BEFORE running any arm):

  1. Targets come from the literature failure dataset
     (literature_failure_dataset.csv), mainly Fall & Gaba (arXiv 2611.38355):
     an 18-target 1D family with exact published coefficients, the noisy-quadratic
     witness, and the 2022 GECCO extrapolation target. Every equation carries
     provenance in meta["source"].
  2. Spec status is explicit. "exact" = form, coefficients and train range are in
     the paper. "form_from_paper_ranges_ours" = the form is described in the
     paper but the ranges and noise were chosen here. "ours" = controls.
  3. Small noisy training sets, clean far-region test set. Test windows lie
     strictly outside the training range ([b, 2b-a] unless the source says
     otherwise).
  4. CONTROLS: low-complexity targets that any competent method should
     extrapolate (far R^2 >= 0.95). A control below 0.95 means a pipeline
     fault, not a method effect.
  5. Neutral names. Names do not contain the ground truth, so passing them to
     an LLM prompt does not leak the equation. `description_named` is False
     everywhere because these are synthetic targets.

Failure criterion: far-region R^2 < 0.95 (report raw and clipped at 0).

Not included (pending check against the source supplement): P2 and P3 of the
Fall & Gaba polynomial family, because the published table was garbled in the
text we retrieved. Do not add them from memory.

Do not add, drop or edit equations after seeing results from any arm.
Departure from the sibling protocol: num_samples is the number of TRAIN points
(default 50, as in the source); the test grid is fixed at N_TEST points.
Recommended LLM seeds {42, 7, 101, 2024, 1337}; seeds reduce variance per
equation, they do not add independent units -- equations do.
"""
from __future__ import annotations

import os as _os
import pathlib as _pathlib
import sys as _sys

# ── sys.path bootstrap (same as experiment_protocol_defi.py) ──────────────
_PROTO_DIR  = _pathlib.Path(__file__).resolve().parent
_REPO_ROOT  = _pathlib.Path(_os.environ.get("REPRO_ROOT", str(_PROTO_DIR.parent)))
for _p in [str(_REPO_ROOT), str(_REPO_ROOT / "hypatiax")]:
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
del _os, _pathlib, _sys, _PROTO_DIR, _REPO_ROOT, _p


import json
import math
import os
import re
import numpy as np

try:
    from scipy.special import erf as _erf
except Exception:  # pragma: no cover
    _erf = np.vectorize(math.erf)

try:  # only used to inherit generate_experiment_report; everything else is self-contained
    from hypatiax.protocols.experiment_protocol_defi import DeFiExperimentProtocol as _Base
except Exception:
    try:
        from experiment_protocol_defi import DeFiExperimentProtocol as _Base
    except Exception:  # pragma: no cover
        _Base = object


# true functions keyed by ground-truth string; EVALUATOR SIDE ONLY (never pass to an LLM prompt).
# Filled when cases are generated (load_test_data), so rebuild cases to populate it.
FUNCS: dict = {}

FAILURE_R2 = 0.95
N_TEST = 100
DDEP = "fall2026ddep"
SRSD = "matsubara2022srsd"
SRSD_SPEC_PATH = os.environ.get(
    "HYPATIAX_SRSD_SPEC",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "srsd_feynman_spec.json"))
N_FAMILY_INSTANCES = 25


PREREGISTRATION = {
    "unit_of_analysis": "cluster-mean far-region R^2 per arm: cluster = law (feynman_extrap, "
                        "Feynman equation id without variant letter), family (generated_families, "
                        "literature_failures), equation (controls)",
    "failure_definition": "far-region R^2 < 0.95; report raw and clipped at 0",
    "strata": ["literature_failures", "controls", "feynman_extrap", "generated_families"],
    "headline_stratum": "feynman_extrap (largest number of independent units); fixed before running",
    "pooling": "strata are never pooled; generated_families is descriptive-only for inference "
               "because it has 8 clusters",
    "primary": "H (full HypatiaX, training-only selector) vs N (no-LLM), headline stratum, "
               "paired Wilcoxon signed-rank on cluster means, one-sided H>N",
    "secondary": ["H vs P (PySR only), headline stratum", "N vs P, headline stratum",
                  "the same three comparisons in literature_failures (descriptive)"],
    "control_check": "all arms on controls stratum; any arm below 0.95 on a control "
                     "flags a pipeline fault and blocks interpretation of the other strata",
    "spec_status_split": "report exact-spec targets separately from the other spec statuses",
    "memorisation_note": "feynman_extrap uses named physics laws, so LLM recall is possible; "
                         "compare with generated_families and literature_failures (neutral names)",
    "correction": "Holm across the 3 headline-stratum comparisons",
    "tie_threshold": 0.01,
    "failures": "report both: survivors-only and failures-as-worst",
    "exclusions": "equations that are non-finite on train or test, or have no continuous variable, "
                  "are excluded by a rule fixed before running; the list is in "
                  "LiteratureFailureProtocol.excluded",
    "no_tuning": "no selector, prompt or threshold may be tuned on this benchmark",
    "report_regardless_of_outcome": True,
}


def min_informative_pairs(alpha: float = 0.05, k: int = 3) -> int:
    """Smallest n of same-direction informative pairs with exact one-sided
    Wilcoxon p = 2**-n below alpha/k (Holm's strictest step)."""
    n = 1
    while 2.0 ** -n >= alpha / k:
        n += 1
    return n   # alpha=0.05, k=3 -> 6


def far_region_r2(y_true, y_pred) -> float:
    """Far-region R^2 on the clean test rows (rows from split_index onward)."""
    y_true = np.asarray(y_true, float)
    y_pred = np.asarray(y_pred, float)
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    ss_tot = float(np.sum((y_true - y_true.mean()) ** 2))
    return 1.0 - ss_res / ss_tot


def is_failure(r2: float) -> bool:
    return (not np.isfinite(r2)) or r2 < FAILURE_R2


def cluster_key(meta: dict) -> str:
    return str(meta.get("cluster") or meta.get("family") or meta.get("ground_truth"))


def effective_units(cases) -> int:
    """Number of independent clusters; use this, not len(cases), for power."""
    return len({cluster_key(c[4]) for c in cases})


def cluster_means(scores: dict, cases) -> dict:
    """scores: {case_name: far R^2}. Returns {cluster: mean R^2} (the unit for the paired tests)."""
    by = {}
    for c in cases:
        if c[0] in scores:
            by.setdefault(cluster_key(c[4]), []).append(scores[c[0]])
    return {k: float(np.mean(v)) for k, v in by.items()}


class LiteratureFailureProtocol(_Base):
    """Same interface as DeFiExperimentProtocol."""

    def __init__(self):
        if _Base is not object:
            super().__init__()
        self.domains = {
            "literature_failures": self._generate_failure_tests,
            "controls": self._generate_control_tests,
            "feynman_extrap": self._generate_feynman_tests,
            "generated_families": self._generate_family_tests,
        }
        self.excluded: dict = {}

    @staticmethod
    def _apply_shard_ids(domains: list[str]) -> list[str]:
        """Filter *domains* to those listed in SHARD_IDS (space/comma separated);
        unset, empty or non-matching -> full list (same contract as the DeFi protocol)."""
        raw = os.environ.get("SHARD_IDS", "").replace(",", " ").split()
        if not raw:
            return domains
        filtered = [d for d in domains if d in set(raw)]
        return filtered or domains

    def get_all_domains(self) -> list[str]:
        return self._apply_shard_ids(list(self.domains.keys()))

    def load_test_data(self, domain: str, num_samples: int = 50) -> list[tuple]:
        if domain not in self.domains:
            raise ValueError(f"Unknown domain: {domain}")
        return self.domains[domain](num_samples)

    # ------------------------------------------------------------------
    @staticmethod
    def _make(name, fn, tr_range, te_range, n_train, seed, stratum, truth,
              noise, source, family, n_test=N_TEST, named=False, cluster=None,
              failure_basis="reported"):
        """noise = (kind, level): ("sd_frac", 0.05) -> sigma = level*sd(clean train y);
        ("abs", 0.05) -> sigma = level; (None, 0.0) -> noiseless. Train only."""
        rng = np.random.default_rng(seed)
        xtr = rng.uniform(tr_range[0], tr_range[1], n_train)
        xte = np.linspace(te_range[0], te_range[1], n_test + 1)[1:]   # open at the left edge
        assert te_range[0] >= tr_range[1] or te_range[1] <= tr_range[0], name
        ytr_clean = fn(xtr)
        yte = fn(xte)
        kind, level = noise
        if kind == "sd_frac":
            sigma = level * float(np.std(ytr_clean))
        elif kind == "abs":
            sigma = level
        else:
            sigma = 0.0
        ytr = ytr_clean + sigma * rng.standard_normal(n_train)
        X = np.concatenate([xtr, xte])[:, None]
        y = np.concatenate([ytr, yte])
        assert np.all(np.isfinite(X)) and np.all(np.isfinite(y)), name
        FUNCS[truth] = fn
        meta = {
            "domain": stratum, "stratum": stratum, "ground_truth": truth,
            "family": family,
            "extrapolation_test": True,
            "split_index": n_train,          # rows [:n_train] train (noisy), rest test (clean)
            "noise_spec": {"kind": kind, "level": level, "sigma": sigma},
            "noise_frac_train": level if kind == "sd_frac" else 0.0,
            "train_range": f"x {tr_range[0]:g} to {tr_range[1]:g}",
            "test_range": f"x {te_range[0]:g} to {te_range[1]:g}",
            "train_ranges": [[float(tr_range[0]), float(tr_range[1])]],
            "test_range_extrapolated_var": {"var": "x", "range": [float(te_range[0]), float(te_range[1])]},
            "description_named": named,
            "seed": seed,
            "source": source,
            "cluster": cluster or family,
            "failure_basis": failure_basis,
        }
        return (name, X, y, ["x"], meta)

    # ------------------------------------------------------------------
    def _generate_failure_tests(self, n: int) -> list[tuple]:
        S = "literature_failures"
        M = self._make
        ex = lambda tbl: {"paper": DDEP, "table": tbl, "spec_status": "exact"}
        ours = lambda tbl: {"paper": DDEP, "table": tbl, "spec_status": "form_from_paper_ranges_ours"}
        sd5 = ("sd_frac", 0.05)

        # (id, family, fn, truth, train [a,b])  -> test window [b, 2b-a]; Fall & Gaba Table 7
        fam = [
            ("P1", "polynomial", lambda x: -1.793 + 0.125 * x + 0.163 * x ** 2,
             "-1.793 + 0.125*x + 0.163*x**2", (-2, 2)),
            ("P4", "polynomial", lambda x: 2 + 0.5 * x - 0.3 * x ** 2,
             "2 + 0.5*x - 0.3*x**2", (0, 3)),
            ("P5", "polynomial", lambda x: 0.1 * x ** 3 + 0.5 * x ** 2 - 0.5 * x - 1,
             "0.1*x**3 + 0.5*x**2 - 0.5*x - 1", (-2, 2)),
            ("S1", "sin+poly", lambda x: 1.5 * np.sin(0.8 * x) + 0.3 * x ** 2 - 0.5,
             "1.5*sin(0.8*x) + 0.3*x**2 - 0.5", (-2, 2)),
            ("S2", "sin+poly", lambda x: 0.8 * np.sin(1.5 * x) + 0.1 * x ** 2 + x,
             "0.8*sin(1.5*x) + 0.1*x**2 + x", (-2, 2)),
            ("S3", "sin+poly", lambda x: 2 * np.sin(0.5 * x) - 0.4 * x ** 2 + 1,
             "2*sin(0.5*x) - 0.4*x**2 + 1", (-3, 3)),
            ("S4", "sin+poly", lambda x: np.sin(x + 0.3) + 0.2 * x ** 2,
             "sin(x + 0.3) + 0.2*x**2", (-2, 2)),
            ("R1", "rational", lambda x: (1 + x) / (1 + x ** 2),
             "(1 + x)/(1 + x**2)", (-3, 3)),
            ("R2", "rational", lambda x: (2 + 0.5 * x) / (1 + 0.2 * x ** 2),
             "(2 + 0.5*x)/(1 + 0.2*x**2)", (-2, 2)),
            ("R3", "rational", lambda x: x / (1 + 0.3 * x ** 2),
             "x/(1 + 0.3*x**2)", (-3, 3)),
            ("R4", "rational", lambda x: (1 - x) / (2 + x ** 2),
             "(1 - x)/(2 + x**2)", (-2.5, 2.5)),
            ("E1", "exp+linear", lambda x: 0.5 * np.exp(0.4 * x) - x,
             "0.5*exp(0.4*x) - x", (-2, 2)),
            ("E2", "exp+linear", lambda x: 0.8 * np.exp(-0.5 * x) + 0.3 * x,
             "0.8*exp(-0.5*x) + 0.3*x", (-2, 2)),
            ("E3", "exp+linear", lambda x: np.exp(0.3 * x) - 0.5 * x - 1,
             "exp(0.3*x) - 0.5*x - 1", (-2, 2)),
            ("E4", "exp+linear", lambda x: 0.3 * np.exp(0.6 * x) + x,
             "0.3*exp(0.6*x) + x", (-2, 2)),
            ("L1", "log", lambda x: np.log(1 + x ** 2),
             "log(1 + x**2)", (-2, 2)),
            ("L2", "log", lambda x: np.log(2 + x),
             "log(2 + x)", (-1, 3)),
            ("L3", "log", lambda x: 0.5 * np.log(1 + x ** 2) + 0.3 * x,
             "0.5*log(1 + x**2) + 0.3*x", (-2, 2)),
        ]
        c = []
        for k, (tid, f, fn, truth, (a, b)) in enumerate(fam):
            c.append(M(f"Synthetic {f} target {tid}", fn, (a, b), (b, 2 * b - a), n, 301 + k,
                       S, truth, sd5, ex("Table 7 (supplement S1)"), f))
        # witness: noisy quadratic, absolute noise 0.05, test window [3, 5] (Table 1, Section 2)
        c.append(M("Synthetic polynomial witness W1", fam[0][2], (-2, 2), (3, 5), n, 330,
                   S, "W1: -1.793 + 0.125*x + 0.163*x**2 on [3,5]", ("abs", 0.05),
                   {"paper": DDEP, "table": "Table 1 / Section 2", "spec_status": "exact"},
                   "polynomial"))
        # GECCO 2022 extrapolation replay (Section 5.7); noise not stated in what we read -> noiseless
        c.append(M("Synthetic oscillatory target G1", lambda x: _erf(0.22 * x) + 0.17 * np.sin(5.5 * x),
                   (-15, 15), (15, 40), max(n, 300), 331, S,
                   "erf(0.22*x) + 0.17*sin(5.5*x)", (None, 0.0),
                   {"paper": DDEP, "table": "Table 5 / Section 5.7 (GECCO 2022)",
                    "spec_status": "exact", "note": "noise not stated in source; set to 0 here; n_train>=300"},
                   "oscillatory"))
        # form described in the paper, ranges and noise chosen here
        c.append(M("Synthetic saturating target M1", lambda x: 0.2 * x / (1 + x ** 10),
                   (0.0, 1.5), (1.5, 3.0), n, 332, S, "0.2*x/(1 + x**10)", sd5,
                   ours("Table 18 (ST_mackey_1)"), "saturating"))
        c.append(M("Synthetic rational resonance target F1", lambda x: 1 / (1 + (x - 2) ** 2),
                   (0.0, 3.0), (3.0, 6.0), n, 333, S, "1/(1 + (x - 2)**2)", sd5,
                   ours("Table 18 (F_I_14_3)"), "rational"))
        c.append(M("Synthetic Hill-type target B1", lambda x: x ** 2 / (1 + x ** 4),
                   (0.0, 1.5), (1.5, 3.0), n, 334, S, "x**2/(1 + x**4)", sd5,
                   ours("Table 18 (ST_bio_1)"), "saturating"))
        return c

    # ------------------------------------------------------------------
    def _generate_control_tests(self, n: int) -> list[tuple]:
        S = "controls"
        M = self._make
        src = {"paper": None, "table": None, "spec_status": "ours"}
        sd5 = ("sd_frac", 0.05)
        defs = [
            ("K1", lambda x: 2.0 * x + 1.0, "2*x + 1", (-2, 2)),
            ("K2", lambda x: x ** 2 + 0.5, "x**2 + 0.5", (-2, 2)),
            ("K3", lambda x: 0.5 * x ** 3 - x, "0.5*x**3 - x", (-2, 2)),
            ("K4", lambda x: 3.0 - 0.7 * x, "3 - 0.7*x", (0, 3)),
        ]
        return [
            M(f"Synthetic control target {tid}", fn, (a, b), (b, 2 * b - a), n, 401 + i, S, truth,
              sd5, dict(src), "control", cluster=tid, failure_basis="control")
            for i, (tid, fn, truth, (a, b)) in enumerate(defs)
        ]

    # ------------------------------------------------------------------
    @staticmethod
    def _make_nd(name, fn, names, train_draw, test_draw, n_train, n_test, seed, stratum,
                 truth, noise, source, family, cluster, extra_meta):
        """N-d variant of _make. train_draw/test_draw: callables (rng, k) -> (k, d) array."""
        rng = np.random.default_rng(seed)
        Xtr = train_draw(rng, n_train)
        Xte = test_draw(rng, n_test)
        with np.errstate(all="ignore"):
            ytr_clean = np.asarray(fn(*Xtr.T), float)
            yte = np.asarray(fn(*Xte.T), float)
        if not (np.all(np.isfinite(Xtr)) and np.all(np.isfinite(Xte))
                and np.all(np.isfinite(ytr_clean)) and np.all(np.isfinite(yte))):
            return None, "non-finite values on train or test"
        if float(np.std(yte)) <= 0.0 or float(np.std(ytr_clean)) <= 0.0:
            return None, "zero variance on train or test"
        kind, level = noise
        sigma = level * float(np.std(ytr_clean)) if kind == "sd_frac" else (level if kind == "abs" else 0.0)
        ytr = ytr_clean + sigma * rng.standard_normal(n_train)
        X = np.vstack([Xtr, Xte])
        y = np.concatenate([ytr, yte])
        FUNCS[truth] = fn
        meta = {
            "domain": stratum, "stratum": stratum, "ground_truth": truth, "family": family,
            "extrapolation_test": True, "split_index": n_train,
            "noise_spec": {"kind": kind, "level": level, "sigma": sigma},
            "noise_frac_train": level if kind == "sd_frac" else 0.0,
            "description_named": False, "seed": seed, "source": source,
            "cluster": cluster,
        }
        meta.update(extra_meta)
        return (name, X, y, list(names), meta), None

    # ------------------------------------------------------------------
    def _load_srsd_spec(self):
        with open(SRSD_SPEC_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    def _generate_feynman_tests(self, n: int) -> list[tuple]:
        """SRSD-Feynman equations (Matsubara et al.). Equation and sampling ranges are from SRSD;
        the extrapolation window is ours: the first continuous variable is sampled on its stated
        range for training and beyond its upper end for testing. Log-sampled variables are
        extended by the same log-width, linearly sampled ones by the same linear width."""
        import sympy
        S = "feynman_extrap"
        spec = self._load_srsd_spec()
        cases, excluded = [], []
        for idx, e in enumerate(spec):
            nv = e["num_vars"]
            syms = sympy.symbols(f"x0:{nv}", real=True)
            expr = sympy.sympify(e["sympy"], locals={f"x{i}": syms[i] for i in range(nv)})
            fn = sympy.lambdify(syms, expr, "numpy")
            vs = e["vars"]
            ext = next((i for i, v in enumerate(vs)
                        if v["type"] in ("DefaultSampling", "SimpleSampling")), None)
            if ext is None:
                excluded.append((e["eq_name"], "no continuous variable"))
                continue

            def sign(v):
                return 1.0 if v["pos"] else -1.0

            def draw_one(rng, v, k):
                lo, hi = v["min"], v["max"]
                if v["type"] == "DefaultSampling":
                    return sign(v) * 10 ** rng.uniform(np.log10(abs(lo)), np.log10(abs(hi)), k)
                if v["type"] == "SimpleSampling":
                    return sign(v) * rng.uniform(lo, hi, k)
                return sign(v) * rng.integers(int(lo), int(hi), k).astype(float)

            def train_draw(rng, k, vs=vs):
                return np.column_stack([draw_one(rng, v, k) for v in vs])

            def test_draw(rng, k, vs=vs, ext=ext):
                cols = []
                for i, v in enumerate(vs):
                    if i != ext:
                        cols.append(draw_one(rng, v, k))
                        continue
                    lo, hi = v["min"], v["max"]
                    if v["type"] == "DefaultSampling":
                        top = np.log10(abs(hi)) + (np.log10(abs(hi)) - np.log10(abs(lo)))
                        cols.append(sign(v) * 10 ** rng.uniform(np.log10(abs(hi)), top, k))
                    else:
                        cols.append(sign(v) * rng.uniform(hi, 2 * hi - lo, k))
                return np.column_stack(cols)

            root = re.sub(r"[a-z]$", "", e["eq_name"])
            lo_e, hi_e = vs[ext]["min"], vs[ext]["max"]
            if vs[ext]["type"] == "DefaultSampling":
                te_rng = [hi_e, hi_e * (hi_e / lo_e)]
            else:
                te_rng = [hi_e, 2 * hi_e - lo_e]
            names = [f"x{i}" for i in range(nv)]
            case, why = self._make_nd(
                f"Synthetic physics-style target {e['eq_name']}", fn, names, train_draw, test_draw,
                n, N_TEST, 5000 + idx, S, e["sympy"], ("sd_frac", 0.05),
                {"paper": SRSD, "table": f"SRSD-Feynman {e['set']} set ({e['eq_name']})",
                 "spec_status": "equation_exact_split_ours"},
                "feynman", root,
                {"failure_basis": "to_be_measured", "srsd_set": e["set"], "num_vars": nv,
                 "eq_name": e["eq_name"],
                 "train_range": f"{names[ext]} {vs[ext]['min']:g} to {vs[ext]['max']:g}",
                 "test_range": f"{names[ext]} {te_rng[0]:g} to {te_rng[1]:g}",
                 "train_ranges": [[float(v["min"]), float(v["max"])] for v in vs],
                 "test_range_extrapolated_var": {"var": names[ext], "range": [float(te_rng[0]), float(te_rng[1])]}})
            if case is None:
                excluded.append((e["eq_name"], why))
            else:
                cases.append(case)
        self.excluded["feynman_extrap"] = excluded
        return cases

    # ------------------------------------------------------------------
    def _generate_family_tests(self, n: int) -> list[tuple]:
        """200 generated instances = 8 families x N_FAMILY_INSTANCES. Parameter priors are fixed
        here, before any run. Instances of a family share structure, so the cluster is the family:
        use cluster_means() for inference; instance-level numbers are descriptive."""
        S = "generated_families"
        M = self._make
        sd5 = ("sd_frac", 0.05)
        src = {"paper": None, "table": None, "spec_status": "ours"}
        g = lambda v: float(f"{v:.4g}")
        cases = []
        for fam_i, fam in enumerate(["polynomial", "sin+poly", "rational", "exp+linear",
                                     "log", "hill", "gaussian", "damped_osc"]):
            for j in range(N_FAMILY_INSTANCES):
                seed = 10000 + 1000 * fam_i + j
                r = np.random.default_rng(seed)
                if fam == "polynomial":
                    d = int(r.integers(2, 5))
                    while True:
                        c = np.round(r.normal(0, 1, d + 1), 3)
                        if abs(c[-1]) >= 0.2:
                            break
                    fn = (lambda x, c=c: np.polyval(c[::-1], x))
                    truth = "poly(" + ",".join(str(g(v)) for v in c) + ")"
                    ctr = r.uniform(-1, 1); h = r.uniform(1.5, 3.0)
                    tr = (ctr - h, ctr + h)
                elif fam == "sin+poly":
                    A, w, ph = r.uniform(0.5, 2), r.uniform(0.3, 1.8), r.uniform(0, 2 * np.pi)
                    B, C, D = r.uniform(-0.5, 0.5), r.uniform(-1, 1), r.uniform(-1, 1)
                    fn = (lambda x, A=A, w=w, ph=ph, B=B, C=C, D=D: A * np.sin(w * x + ph) + B * x ** 2 + C * x + D)
                    truth = f"{g(A)}*sin({g(w)}*x+{g(ph)})+{g(B)}*x**2+{g(C)}*x+{g(D)}"
                    h = r.uniform(2.0, 3.0); tr = (-h, h)
                elif fam == "rational":
                    a0, a1 = r.uniform(-2, 2, 2); b0, b1 = r.uniform(0.5, 2), r.uniform(0.1, 1)
                    fn = (lambda x, a0=a0, a1=a1, b0=b0, b1=b1: (a0 + a1 * x) / (b0 + b1 * x ** 2))
                    truth = f"({g(a0)}+{g(a1)}*x)/({g(b0)}+{g(b1)}*x**2)"
                    h = r.uniform(2.0, 3.0); tr = (-h, h)
                elif fam == "exp+linear":
                    a = r.choice([-1, 1]) * r.uniform(0.3, 1.0)
                    b = r.choice([-1, 1]) * r.uniform(0.2, 0.7)
                    c, d = r.uniform(-1, 1, 2)
                    fn = (lambda x, a=a, b=b, c=c, d=d: a * np.exp(b * x) + c * x + d)
                    truth = f"{g(a)}*exp({g(b)}*x)+{g(c)}*x+{g(d)}"
                    h = r.uniform(1.5, 2.5); tr = (-h, h)
                elif fam == "log":
                    a, s, c = r.uniform(0.5, 2), r.uniform(0.5, 2), r.uniform(-0.5, 0.5)
                    d = r.uniform(-1, 1)
                    fn = (lambda x, a=a, s=s, c=c, d=d: a * np.log(1 + s * x ** 2) + c * x + d)
                    truth = f"{g(a)}*log(1+{g(s)}*x**2)+{g(c)}*x+{g(d)}"
                    h = r.uniform(1.5, 2.5); tr = (-h, h)
                elif fam == "hill":
                    A, K, D = r.uniform(0.5, 2), r.uniform(0.5, 2), r.uniform(-0.5, 0.5)
                    nn = int(r.integers(1, 5))
                    fn = (lambda x, A=A, K=K, D=D, nn=nn: A * x ** nn / (K ** nn + x ** nn) + D)
                    truth = f"{g(A)}*x**{nn}/({g(K)}**{nn}+x**{nn})+{g(D)}"
                    tr = (0.0, r.uniform(2, 4))
                elif fam == "gaussian":
                    A, m, s, D = r.uniform(0.5, 2), r.uniform(-1, 1), r.uniform(0.5, 1.5), r.uniform(-0.5, 0.5)
                    fn = (lambda x, A=A, m=m, s=s, D=D: A * np.exp(-(x - m) ** 2 / (2 * s ** 2)) + D)
                    truth = f"{g(A)}*exp(-(x-{g(m)})**2/(2*{g(s)}**2))+{g(D)}"
                    h = r.uniform(2.0, 3.0); tr = (-h, h)
                else:
                    A, k, w, D = r.uniform(0.5, 2), r.uniform(0.1, 0.5), r.uniform(0.8, 2.5), r.uniform(-0.5, 0.5)
                    fn = (lambda x, A=A, k=k, w=w, D=D: A * np.exp(-k * x) * np.cos(w * x) + D)
                    truth = f"{g(A)}*exp(-{g(k)}*x)*cos({g(w)}*x)+{g(D)}"
                    tr = (0.0, r.uniform(4, 8))
                tr = (float(tr[0]), float(tr[1]))
                te = (tr[1], 2 * tr[1] - tr[0])
                c = M(f"Synthetic generated {fam} instance {j:02d}", fn, tr, te, n, seed, S,
                      f"{fam}:{truth}", sd5, dict(src), fam, cluster=fam,
                      failure_basis="to_be_measured")
                cases.append(c)
        return cases


if __name__ == "__main__":
    # Sanity only: a plain cubic-polynomial fit on the noisy train rows (1-D strata) is NOT a method
    # under test. It shows the benchmark can produce failures and that the controls are easy.
    p = LiteratureFailureProtocol()
    tot = 0
    for d in p.get_all_domains():
        cases = p.load_test_data(d, 50)
        tot += len(cases)
        line = f"{d}: {len(cases)} cases, {effective_units(cases)} clusters"
        if all(len(c[3]) == 1 for c in cases):
            fails = 0
            for name, X, y, names, meta in cases:
                k = meta["split_index"]
                coef = np.polyfit(X[:k, 0], y[:k], 3)
                fails += is_failure(far_region_r2(y[k:], np.polyval(coef, X[k:, 0])))
            line += f" | cubic-polynomial sanity baseline fails (<{FAILURE_R2}) on {fails}"
        if d in p.excluded:
            line += f" | excluded {len(p.excluded[d])}"
        print(line)
    print("total", tot, "| min same-direction informative pairs for Holm(3):", min_informative_pairs())
