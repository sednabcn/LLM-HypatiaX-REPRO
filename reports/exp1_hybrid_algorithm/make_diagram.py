import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

W, H = 20, 15
fig, ax = plt.subplots(figsize=(W, H), dpi=110)
ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

C = {"in": "#E8EEF7", "llm": "#FFF1D6", "gate": "#FDE2E2", "route": "#DDF0E3",
     "nn": "#E7E0F5", "out": "#E8EEF7", "ridge": "#F3F3F3"}
EDGE = "#333333"


def box(x, y, w, h, text, fc, fs=11, bold=False, ec=EDGE):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15",
                                fc=fc, ec=ec, lw=1.4))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.35)


def diamond(cx, cy, w, h, text, fc, fs=10.5):
    ax.add_patch(plt.Polygon([(cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2), (cx - w / 2, cy)],
                             fc=fc, ec=EDGE, lw=1.4))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs, linespacing=1.3)


def arrow(p, q, label=None, lx=0.0, ly=0.12, color=EDGE, ls="-"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=16, lw=1.5, color=color, linestyle=ls))
    if label:
        ax.text((p[0] + q[0]) / 2 + lx, (p[1] + q[1]) / 2 + ly, label, ha="center", va="bottom",
                fontsize=9.5, color=color, style="italic")


ax.text(W / 2, 14.55, "HypatiaX hybrid algorithm (hypatiax_defi_benchmark_v3c.py / _pca.py)",
        ha="center", fontsize=18, fontweight="bold")
ax.text(W / 2, 14.15, "per-case router between an LLM formula and a neural network; routing uses TRAINING data only, "
        "held-out R\u00b2 is reported, never used to choose", ha="center", fontsize=11.5, color="#444")

# 1 input and 2 LLM formula
box(0.6, 12.4, 4.6, 1.2, "INPUT\nX_train, y_train, X_test, y_test\ncase description, variable names", C["in"], bold=False)
box(6.2, 12.4, 4.8, 1.2, "1  LLM writes  def formula(...)\n(prompt: description, variables,\nconstants; ground truth never shown)", C["llm"])
box(12.0, 12.4, 3.5, 1.2, "audit only:\nsymbolic check vs ground\ntruth (never routes)", C["ridge"], fs=10)
arrow((5.2, 13.0), (6.2, 13.0))
arrow((11.0, 13.0), (12.0, 13.0), ls="--")

# 3 trust gate
diamond(8.6, 10.55, 5.6, 2.0, "2  TRUST GATE (train only)\nformula missing / fails / non-finite\ntrain R\u00b2 < 0.5 / pathological ?", C["gate"])
arrow((8.6, 12.4), (8.6, 11.55))

# 4 structural risk
diamond(8.6, 8.15, 5.2, 1.7, "3  structural-risk tokens\nin the formula ?", C["gate"])
arrow((8.6, 9.55), (8.6, 9.0), "pass", lx=0.45, ly=-0.05)

# 5 probe
diamond(8.6, 5.85, 5.6, 1.9, "4  DEGRADATION PROBE\ntrain R\u00b2 \u2265 0.95  and\ndegradation \u2264 \u03c4 ?", C["gate"])
arrow((8.6, 7.3), (8.6, 6.8), "no risk", lx=0.5, ly=-0.05)

# routes
box(0.6, 3.1, 4.6, 1.5, "ROUTE: LLM only\nprediction = formula(X)\n(v3c: degradation 'not_calibrated'\n\u2192 this route is effectively closed)", C["route"], fs=10)
box(6.3, 3.1, 4.6, 1.5, "ROUTE: ENSEMBLE\nw_LLM = 0.3 + 0.7\u00b7p_OOD(x)  (KDE on train)\nŷ = w\u00b7formula + (1\u2212w)\u00b7NN\nblend fitted on train residuals", C["route"], fs=10)
box(12.0, 3.1, 4.2, 1.5, "ROUTE: NN only\n(LLM formula discarded)\nreason: trust_gate_failed or\nformula could not be evaluated", C["route"], fs=10)

arrow((6.0, 5.85), (2.9, 4.6), "yes", lx=-0.3, ly=0.05)
arrow((8.6, 4.9), (8.6, 4.6), "no / unavailable", lx=1.25, ly=0.0)
ax.text(13.35, 5.5, "", fontsize=9)
# trust fail -> NN route, risk tokens -> ensemble
arrow((11.4, 10.55), (16.9, 10.55), "fail", lx=0.0, ly=0.08)
ax.add_patch(FancyArrowPatch((16.9, 10.55), (16.9, 4.6), arrowstyle="-", lw=1.5, color=EDGE))
arrow((16.9, 4.6), (16.2, 3.85))
ax.add_patch(FancyArrowPatch((11.2, 8.15), (11.9, 8.15), arrowstyle="-", lw=1.5, color=EDGE))
ax.add_patch(FancyArrowPatch((11.9, 8.15), (11.9, 4.0), arrowstyle="-", lw=1.5, color=EDGE))
arrow((11.9, 4.0), (10.9, 3.9))
ax.text(11.55, 8.22, "yes", fontsize=9.5, style="italic", ha="center", va="bottom")
ax.text(11.0, 5.2, "", fontsize=9)

# NN detail panel
ax.add_patch(FancyBboxPatch((0.4, 0.2), 19.2, 2.25, boxstyle="round,pad=0.02,rounding_size=0.15",
                            fc="#FAF8FF", ec="#7A5FC0", lw=1.4, ls="--"))
ax.text(0.7, 2.2, "NN component (used by the NN route and inside the ensemble)", fontsize=11.5, fontweight="bold", color="#4B3A8F")
box(0.7, 0.45, 3.9, 1.35, "MLP on scaled features\ntrained on 'fit' rows,\nvalidated on the directional\nvalidation edge (train only)", C["nn"], fs=9.5)
box(5.0, 0.45, 3.2, 1.35, "NN quality gate\nsome candidate beats\nmax(0, NN edge R\u00b2) ?", C["gate"], fs=10)
box(8.7, 0.45, 6.2, 1.35, "yes: best candidate REPLACES the MLP (LLM weight 0)\nv3c: log-Ridge, signed Ridge (\u03b1 = 1.0)\nPCA adds: polynomial Ridge (\u03b1 = 1e-3), physics Ridge (\u03b1 chosen),\nLasso (\u03b1 \u2208 {1e-4,1e-3,1e-2}), ElasticNet (+ l1_ratio \u2208 {0.25, 0.75})", C["ridge"], fs=9.2)
box(15.4, 0.45, 3.9, 1.35, "no candidate and NN edge\nR\u00b2 < 0: ABSTAIN \u2192\ntraining-mean predictor", C["out"], fs=9.8)
arrow((4.6, 1.12), (5.0, 1.12))
arrow((8.2, 1.12), (8.7, 1.12), "yes", ly=0.05)
arrow((14.9, 1.12), (15.4, 1.12))

# output
box(17.0, 6.6, 2.7, 2.6, "OUTPUT (all routes)\ntest R\u00b2 (reporting\nonly), route,\nroute_reason,\nblend_weights,\nllm_test_r2", C["out"], fs=9.8)
arrow((14.1, 3.1), (14.1, 2.55), ls=":")
ax.text(14.2, 2.62, "", fontsize=8)

ax.text(0.5, 9.6, "Legend", fontsize=10, fontweight="bold")
for i, (k, lab) in enumerate([("gate", "decision on training data"), ("llm", "LLM step"),
                              ("route", "route"), ("nn", "neural network"), ("ridge", "linear / sparse candidates")]):
    ax.add_patch(FancyBboxPatch((0.5, 9.1 - i * 0.5), 0.5, 0.32, boxstyle="round,pad=0.01", fc=C[k], ec=EDGE))
    ax.text(1.15, 9.26 - i * 0.5, lab, fontsize=9.5, va="center")

fig.savefig("hybrid_algorithm_v3c_pca.jpg", format="jpg", pil_kwargs={"quality": 93}, bbox_inches="tight",
            facecolor="white")
