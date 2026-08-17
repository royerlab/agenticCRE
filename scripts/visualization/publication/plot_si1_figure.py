#!/usr/bin/env python
"""Figure S1 (composed): choice of objective function for CRE design.

V2 layout, six panels in three narrative tiers, sized for Nature Methods
double column. Reading order IS argument order:

    tier 1  DEFINE       a  the objective functions, as equations
                         b  score vs target expression at fixed background
    tier 2  CONSEQUENCE  c  specificity-activity trade-off + Pareto front
                         d  reproducibility across 20 seeds
                         e  log-gap predicts off-target leakage
    tier 3  VERDICT      f  where the leakage goes, per cell type

Narrative: several objectives are available (a, b); they land in different
places and trade activity against specificity (c); log-gap eps=0.1 is the most
reproducible (d); and log-gap is a near-perfect predictor of off-target
leakage, which is what justifies using it as the objective (e); the leakage
that remains is confined to adjacent neural tissue (f).

Source: 20 seeds x 4 objective configs = 80 ISM runs, MHB @ 16 hpf, 100
rounds, 200 bp element, Zebrahub Decima checkpoint.

    analysis/seed-exploration/data/pareto-sweep-mhb/sweep_predictions_percelltype.csv

CHANGES FROM V1, all author-directed:
  - Panel a is new: the equations, because the curve panels alone did not
    convey what the objectives ARE. Writing log-gap as ln((T+eps)/(B+eps))
    makes eps's role legible -- it is a pseudocount on a RATIO, so a smaller
    eps rewards crushing B far harder, which is why eps=0.01 collapses target
    expression to 0.75.
  - Panel b's three background curves are now LABELLED. In V1 they were
    anonymous grey lines, so the one thing the panel encodes -- the separation
    between background levels -- was undecodable.
  - Panel e replaces V1's off-target-burden strip plot. That strip was a near
    monotone restatement of panel d: log-gap and % leakage correlate at
    r = -0.963 across the 80 runs. Plotting the correlation itself removes the
    redundancy and supplies the actual justification for the objective.
  - The V1 target-vs-background panel stays OUT, by decision. Consequence: no
    panel shows un-transformed oracle output, so the caption must carry the
    raw values. target_only lands at T = 5.81 +/- 0.53 with B = 5.31 +/- 0.44
    -- background tracking target almost 1:1, i.e. no specificity at all --
    against log-gap eps=0.1 at T = 1.57 +/- 0.34, B = 0.44 +/- 0.08.

SCAFFOLD: legacy chr4:29,480,218 + inline EBFP cargo. Predates PR #218
(realistic reporter). Absolute values are NOT comparable to post-#218 or
pIGLET runs; the objective ORDERING is the claim, and all 80 runs share one
scaffold so that ordering is internally consistent.

Run:
    module load anaconda && conda activate gReLu
    export LD_LIBRARY_PATH="$CONDA_PREFIX/lib:${LD_LIBRARY_PATH:-}"
    python scripts/visualization/publication/plot_si1_figure.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Reuse the single source of truth for palette, Pareto logic, data path, and
# the svg.fonttype="none" setting that keeps SVG text editable.
from plot_si1_pareto_sweep import (  # noqa: E402
    DATA_PATH,
    OBJECTIVES,
    OUT_DIR,
    TARGET_CELLTYPE,
    compute_pareto,
    thin_ticks,
)
from figure_helpers import save_figure, strip_embedding_axes  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Narrative order, left to right: increasing specificity pressure.
# too greedy -> better -> chosen default -> too conservative.
ORDER = ["target_only", "simple", "log_gap_eps01", "log_gap_eps001"]
DEFAULT_OBJ = "log_gap_eps01"

#: Panel a. Equation + one-line gloss per objective. Mathtext, so it typesets.
EQUATIONS = {
    "target_only": (r"$S = T$", "background absent; slope in $T$ is 1 everywhere"),
    "simple": (r"$S = T - B$", r"1 unit of $T$ always worth 1 unit of $B$"),
    "log_gap_eps01": (
        r"$S = \ln\!\left(\frac{T+\epsilon}{B+\epsilon}\right)$",
        r"$\epsilon$ = 0.1; slope in $T$ falls 12$\times$ over the range",
    ),
    "log_gap_eps001": (
        r"same, $\epsilon = 0.01$",
        r"smaller $\epsilon$ penalises small $B$ harder",
    ),
}

# Score each arm by its OWN objective when picking exemplars for panel f:
# "if you optimised with X and shipped your best, this is what you would get."
OWN_SCORE = {
    "target_only": "pred_target",
    "simple": "pred_gap",
    "log_gap_eps01": "pred_log_gap_01",
    "log_gap_eps001": "pred_log_gap_001",
}

N_PER_ARM = 5  # panel f: exemplars per objective (balanced, not top-N overall)

#: Panel b. Fixed background levels, spanning the observed range (0.22-5.31).
BG_LEVELS = [0.25, 1.0, 3.0]
BG_GREYS = ["0.70", "0.45", "0.12"]

#: Panel b y-ranges, PER ARM. Deliberately not shared: S = T is in expression
#: units and S = ln(ratio) is in log units, so a common axis would imply a
#: comparison that does not exist. What IS comparable is the SHAPE. A tick
#: locator must not be used -- the figure is drawn more than once and
#: MaxNLocator leaves a stale tick artist rendering on top of the new one.
PANEL_B_Y = {
    "target_only": ((-0.5, 8.0), [0, 4, 8]),
    "simple": ((-3.4, 7.7), [-3, 0, 3, 6]),
    "log_gap_eps01": ((-3.7, 3.5), [-3, 0, 3]),
    "log_gap_eps001": ((-5.4, 3.8), [-4, 0, 3]),
}

# Fraction-of-target heatmap: white at zero, hotter = leakier.
CMAP_FRAC = LinearSegmentedColormap.from_list(
    "frac_white_red", ["#FFFFFF", "#FDD49E", "#FC8D59", "#D7301F", "#7F0000"]
)

RULE = 0.5  # the 50%-of-target off-target rule


def score_curve(obj, T, bg):
    """Objective score as a function of target expression T at fixed background."""
    if obj == "target_only":
        return T.copy()  # background absent from the objective by construction
    if obj == "simple":
        return T - bg
    if obj == "log_gap_eps01":
        return np.log(T + 0.1) - np.log(bg + 0.1)
    if obj == "log_gap_eps001":
        return np.log(T + 0.01) - np.log(bg + 0.01)
    raise KeyError(obj)


# ---------------------------------------------------------------------------
# tier 1 — define
# ---------------------------------------------------------------------------


def draw_a(ax):
    """The four objectives as equations, colour-keyed to every other panel."""
    strip_embedding_axes(ax)
    # Hierarchy by weight and colour, not size: everything is 6pt so the
    # figure-style font check holds, and the mathtext fraction in the log-gap
    # row is tall, so rows need generous vertical spacing or the equation
    # collides with its own gloss.
    y = 0.97
    for obj in ORDER:
        meta = OBJECTIVES[obj]
        eq, gloss = EQUATIONS[obj]
        ax.text(0.06, y, meta["short"], color=meta["color"], fontsize=6,
                fontweight="bold", va="top", transform=ax.transAxes)
        ax.text(0.06, y - 0.058, eq, color="0.10", fontsize=6, va="top",
                transform=ax.transAxes)
        ax.text(0.06, y - 0.125, gloss, color="0.45", fontsize=6, va="top",
                transform=ax.transAxes)
        y -= 0.235
    # x offset keeps the title clear of the figure-level panel letter, which
    # has no room to its left on the figure's leftmost panel.
    ax.set_title("objective functions", loc="left", x=0.06)


def draw_b(axes):
    """Score vs target expression at three LABELLED fixed background levels.

    The panel's content is the SEPARATION between the three curves -- how much
    the objective's score changes when background changes, and whether that
    depends on where you are. In V1 the curves were unlabelled, which made
    exactly that undecodable.
    """
    T = np.linspace(0.01, 7.5, 300)

    for i, (ax, obj) in enumerate(zip(axes, ORDER)):
        meta = OBJECTIVES[obj]
        for bg, grey in zip(BG_LEVELS, BG_GREYS):
            ax.plot(T, score_curve(obj, T, bg), color=grey, linewidth=0.8,
                    label=f"B = {bg:g}")
        ax.axhline(0, color="0.88", linewidth=0.4, zorder=1)

        name = meta["short"]
        ax.set_title(f"{name}\n(default)" if obj == DEFAULT_OBJ else f"{name}\n ",
                     color=meta["color"])
        ax.set_xlabel("target expression")
        ax.set_xlim(-0.4, 7.9)
        ax.set_xticks([0, 3, 6])
        ylim, yticks = PANEL_B_Y[obj]
        ax.set_ylim(*ylim)
        ax.set_yticks(yticks)
        ax.set_ylabel("objective score")

    axes[0].annotate("all three coincide:\nno B term", xy=(0.94, 0.04),
                     xycoords="axes fraction", ha="right", va="bottom",
                     color="0.35", fontsize=6)
    last = axes[-1]
    for bg, grey in zip(BG_LEVELS, BG_GREYS):
        last.annotate(f"B = {bg:g}",
                      xy=(7.5, score_curve(ORDER[-1], np.array([7.5]), bg)[0]),
                      xytext=(3, 0), textcoords="offset points", color=grey,
                      fontsize=6, va="center", ha="left", annotation_clip=False)


# ---------------------------------------------------------------------------
# tier 2 — consequence
# ---------------------------------------------------------------------------


def _scatter_arms(ax, df, xcol, ycol, size=9):
    for obj in ORDER:
        meta = OBJECTIVES[obj]
        sub = df[df["objective"] == obj]
        ax.scatter(sub[xcol], sub[ycol], color=meta["color"], marker=meta["marker"],
                   s=size, alpha=0.85, linewidths=0.0, zorder=3)


def draw_c(ax, df):
    """Log-gap vs target expression with the Pareto front."""
    idx = compute_pareto(df["pred_log_gap_01"].values, df["pred_target"].values)
    ax.plot(df["pred_log_gap_01"].values[idx], df["pred_target"].values[idx],
            color="0.45", linewidth=0.8, zorder=2)
    _scatter_arms(ax, df, "pred_log_gap_01", "pred_target")

    r = float(np.corrcoef(df["pred_log_gap_01"], df["pred_target"])[0, 1])
    ax.annotate(f"Pareto front\nr = {r:+.2f}", xy=(0.03, 0.06),
                xycoords="axes fraction", color="0.35", fontsize=6)
    ax.set_box_aspect(1)
    ax.set_xlabel("log-gap (ε = 0.1)")
    ax.set_ylabel("target expression (MHB)")
    ax.set_title("specificity–activity trade-off")
    ax.tick_params(which="both", width=0.4, length=1.5)


def draw_d(ax, df):
    """Reproducibility: log-gap achieved by each objective across 20 seeds.

    y-range is deliberately tight. The four medians sit at 0.09 / 0.69 / 1.11 /
    0.96, so a 0-1.4 axis (V1) was mostly empty; the separation is what matters.
    """
    rng = np.random.default_rng(0)  # jitter only; deterministic
    for i, obj in enumerate(ORDER):
        meta = OBJECTIVES[obj]
        v = df.loc[df["objective"] == obj, "pred_log_gap_01"].values
        ax.scatter(i + rng.uniform(-0.16, 0.16, len(v)), v, color=meta["color"],
                   marker=meta["marker"], s=6, alpha=0.7, linewidths=0.0, zorder=3)
        ax.plot([i - 0.30, i + 0.30], [np.median(v)] * 2,
                color=meta["color"], linewidth=1.1, zorder=4)

    g = df.groupby("objective")["pred_log_gap_01"]
    cv = g.std() / g.mean() * 100
    for i, obj in enumerate(ORDER):
        ax.annotate(f"{cv[obj]:.0f}%", xy=(i, 1.28), ha="center",
                    color=OBJECTIVES[obj]["color"], fontsize=6)

    ax.set_xticks(range(len(ORDER)))
    ax.set_xticklabels(["target\nonly", "simple", "log-gap\nε0.1", "log-gap\nε0.01"])
    for lab, obj in zip(ax.get_xticklabels(), ORDER):
        lab.set_color(OBJECTIVES[obj]["color"])
    ax.set_xlim(-0.6, len(ORDER) - 0.4)
    ax.set_ylim(-0.04, 1.38)
    ax.set_yticks([0.0, 0.4, 0.8, 1.2])
    ax.set_xlabel("objective")
    ax.set_ylabel("log-gap (ε = 0.1)")
    ax.set_title("reproducibility (20 seeds; CV above)")
    ax.set_box_aspect(1)
    ax.tick_params(which="both", width=0.4, length=1.5)


def draw_e(ax, df):
    """Log-gap predicts off-target leakage — the justification for the objective.

    Replaces V1's off-target-burden strip plot, which was a near monotone
    restatement of panel d (r = -0.963 between these two axes).
    """
    _scatter_arms(ax, df, "pred_log_gap_01", "pct_offtarget_above_50pct")
    r = float(np.corrcoef(df["pred_log_gap_01"], df["pct_offtarget_above_50pct"])[0, 1])

    # Least-squares guide line: this panel's claim is the tight monotone
    # relationship, so show the trend, not just the cloud.
    x = df["pred_log_gap_01"].values
    m, b = np.polyfit(x, df["pct_offtarget_above_50pct"].values, 1)
    xs = np.array([x.min(), x.max()])
    ax.plot(xs, m * xs + b, color="0.45", linewidth=0.8, zorder=2)

    ax.axhline(50, color="0.80", linewidth=0.4, linestyle=(0, (3, 2)), zorder=1)
    ax.annotate(f"r = {r:+.3f}", xy=(0.97, 0.95), xycoords="axes fraction",
                ha="right", va="top", color="0.20", fontsize=6, fontweight="bold")
    ax.set_xlabel("log-gap (ε = 0.1)")
    ax.set_ylabel("off-targets > 50% of target (%)")
    ax.set_title("log-gap predicts leakage")
    ax.set_ylim(-4, 108)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_box_aspect(1)
    ax.tick_params(which="both", width=0.4, length=1.5)


# ---------------------------------------------------------------------------
# tier 3 — verdict
# ---------------------------------------------------------------------------


def select_exemplars(df):
    """Top N_PER_ARM runs per objective, each ranked by its OWN objective score.

    Deliberately NOT "top 20 overall by gap": that criterion returns 18 simple
    + 2 log-gap and zero of the other two arms, so it cannot show the contrast
    this figure claims.
    """
    return pd.concat(
        [df[df["objective"] == o].nlargest(N_PER_ARM, OWN_SCORE[o]) for o in ORDER]
    )


def draw_f(ax, df, fig):
    """Per-celltype expression as a FRACTION of the target cell type."""
    tgt = f"ct_{TARGET_CELLTYPE}"
    ct_cols = [c for c in df.columns if c.startswith("ct_")]
    ct_names = [c[len("ct_"):] for c in ct_cols]

    sel = select_exemplars(df)
    frac = sel[ct_cols].div(sel[tgt], axis=0).values
    im = ax.imshow(frac, cmap=CMAP_FRAC, vmin=0, vmax=1.0, aspect="equal")

    ax.set_yticks(range(len(sel)))
    ax.set_yticklabels([f"s{int(s)}" for s in sel["seed"]])
    for lab, obj in zip(ax.get_yticklabels(), sel["objective"]):
        lab.set_color(OBJECTIVES[obj]["color"])
    ax.set_xticks(range(len(ct_names)))
    ax.set_xticklabels(ct_names, rotation=90, ha="center")
    for lab, name in zip(ax.get_xticklabels(), ct_names):
        if name == TARGET_CELLTYPE:
            lab.set_color(OBJECTIVES[DEFAULT_OBJ]["color"])

    # Name each block on the left so the reader need not carry the colour key
    # down from panel a.
    for k, obj in enumerate(ORDER):
        ax.annotate(OBJECTIVES[obj]["short"],
                    xy=(-0.115, 1 - (k + 0.5) / len(ORDER)),
                    xycoords="axes fraction", ha="right", va="center",
                    color=OBJECTIVES[obj]["color"], fontsize=6)
        if k:
            ax.axhline(k * N_PER_ARM - 0.5, color="white", linewidth=1.4)

    t = ct_names.index(TARGET_CELLTYPE)
    for off in (-0.5, 0.5):
        ax.axvline(t + off, color="0.25", linewidth=0.5)

    ax.set_xlabel("cell type")
    ax.set_ylabel("design (seed), grouped by objective")
    ax.set_title(f"where the leakage goes (top {N_PER_ARM} per objective)")
    cb = fig.colorbar(im, ax=ax, fraction=0.022, pad=0.015, extend="max",
                      label="expression / target   (line = 50% rule)")
    cb.ax.axhline(RULE, color="0.15", linewidth=0.8)
    thin_ticks(fig)


# ---------------------------------------------------------------------------
# compose
# ---------------------------------------------------------------------------


def main():
    if not DATA_PATH.exists():
        raise SystemExit(f"missing source data: {DATA_PATH}")
    df = pd.read_csv(DATA_PATH)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # apply_style() (via the import) sets figure.autolayout=True, which re-runs
    # tight_layout on every draw and fights both GridSpec and set_box_aspect.
    # Constrained layout honours box aspect correctly.
    plt.rcParams["figure.autolayout"] = False

    fig = plt.figure(figsize=(7.2, 9.2), layout="constrained")
    fig.get_layout_engine().set(h_pad=0.03, w_pad=0.025, hspace=0.02, wspace=0.02)

    # Tier 1 is text-heavy: panel a carries 4 objectives x 3 lines plus a
    # 4-row key = 16 rows, so it needs real height or the mathtext
    # fractions collide with their own glosses.
    gs = fig.add_gridspec(3, 1, height_ratios=[1.95, 2.30, 4.05])
    gs_ab = gs[0].subgridspec(1, 2, width_ratios=[1.18, 2.60], wspace=0.12)
    gs_b = gs_ab[0, 1].subgridspec(1, 4, wspace=0.16)
    gs_cde = gs[1].subgridspec(1, 3, wspace=0.52)

    ax_a = fig.add_subplot(gs_ab[0, 0])
    axes_b = [fig.add_subplot(gs_b[0, i]) for i in range(4)]
    ax_c = fig.add_subplot(gs_cde[0, 0])
    ax_d = fig.add_subplot(gs_cde[0, 1])
    ax_e = fig.add_subplot(gs_cde[0, 2])
    ax_f = fig.add_subplot(gs[2])

    draw_a(ax_a)
    draw_b(axes_b)
    draw_c(ax_c, df)
    draw_d(ax_d, df)
    draw_e(ax_e, df)
    draw_f(ax_f, df, fig)

    # Panel letters are figure-level annotation, not axes body text. Draw first:
    # under constrained layout ax.get_position() is not final until the layout
    # engine has run.
    fig.canvas.draw()
    for ax, letter in [(ax_a, "a"), (axes_b[0], "b"), (ax_c, "c"),
                       (ax_d, "d"), (ax_e, "e"), (ax_f, "f")]:
        bb = ax.get_position()
        fig.text(max(bb.x0 - 0.052, 0.002), min(bb.y1 + 0.016, 0.998), letter,
                 fontweight="bold", fontsize=8, va="top", ha="left")

    save_figure(fig, str(OUT_DIR / "figS1_objective_choice.png"))
    fig.savefig(OUT_DIR / "figS1_objective_choice.svg", format="svg",
                bbox_inches="tight")
    print("  + figS1_objective_choice.svg")
    plt.close(fig)


if __name__ == "__main__":
    main()
