#!/usr/bin/env python
"""Figure S1 (composed): choice of objective function for CRE design.

Six panels in three narrative tiers, 7.2 x 7.5 in (Nature Methods double
column). Reading order IS argument order:

    tier 1  DEFINE       a  what each objective rewards
    tier 2  CONSEQUENCE  b  target vs background      (1:1, y=x diagonal)
                         c  log-gap vs target         (1:1, Pareto front)
                         d  reproducibility over 20 seeds
    tier 3  VERDICT      e  off-target burden per objective
                         f  where the leakage goes    (square cells)

Narrative: several objectives are available; log-gap (eps=0.1) is the default
because it is Pareto-optimal for specificity vs activity AND minimises
off-target cell types -- reproducibly so across 20 random seeds.

Source: 20 seeds x 4 objective configs = 80 ISM runs, MHB @ 16 hpf, 100
rounds, 200 bp element, Zebrahub Decima checkpoint.

    analysis/seed-exploration/data/pareto-sweep-mhb/sweep_predictions_percelltype.csv

SCAFFOLD: legacy chr4:29,480,218 + inline EBFP cargo. Predates PR #218
(realistic reporter). Absolute values are NOT comparable to post-#218 or
pIGLET runs; the objective ORDERING is the claim, and all 80 runs share one
scaffold so that ordering is internally consistent.

Run:
    module load anaconda && conda activate gReLu
    python scripts/visualization/publication/plot_si1_figure.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

# Reuse the single source of truth for palette, Pareto logic and data path.
from plot_si1_pareto_sweep import (  # noqa: E402
    DATA_PATH,
    OBJECTIVES,
    OUT_DIR,
    TARGET_CELLTYPE,
    compute_pareto,
    thin_ticks,
)
from figure_helpers import save_figure  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Narrative order, left to right: increasing specificity pressure.
# too greedy -> better -> chosen default -> too conservative.
ORDER = ["target_only", "simple", "log_gap_eps01", "log_gap_eps001"]
DEFAULT_OBJ = "log_gap_eps01"

# Score each arm by its OWN objective when picking exemplars for panel f:
# "if you optimised with X and shipped your best, this is what you would get."
OWN_SCORE = {
    "target_only": "pred_target",
    "simple": "pred_gap",
    "log_gap_eps01": "pred_log_gap_01",
    "log_gap_eps001": "pred_log_gap_001",
}

N_PER_ARM = 5  # panel f: exemplars per objective (balanced, not top-N overall)

# Fraction-of-target heatmap: white at zero, hotter = leakier. Shares the
# "leakage" semantic with panel e.
CMAP_FRAC = LinearSegmentedColormap.from_list(
    "frac_white_red", ["#FFFFFF", "#FDD49E", "#FC8D59", "#D7301F", "#7F0000"]
)

RULE = 0.5  # the 50%-of-target off-target rule

# Panel a: explicit y limits/ticks per arm. The four objectives have genuinely
# different score ranges, but a tick LOCATOR must not be used here: the figure
# is drawn more than once (thin_ticks, then panel-letter placement needs final
# axes positions), and MaxNLocator recomputing between draws leaves a stale
# tick artist that renders on top of the new one. Fixed ticks are deterministic.
PANEL_A_Y = {
    "target_only": ((-0.4, 7.9), [0, 3, 6]),
    "simple": ((-3.4, 7.7), [-3, 0, 3, 6]),
    "log_gap_eps01": ((-3.7, 3.5), [-3, 0, 3]),
    "log_gap_eps001": ((-5.4, 3.8), [-4, 0, 3]),
}


def _score_curves(obj, T, bg):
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


def draw_a(axes):
    """Score vs target expression at three fixed background levels.

    Same visual idiom as the 2026-03 plot_objective_schematics.py, redrawn for
    the four objective configurations the sweep actually tested (that script
    covered ratio and min_gap, which were never run, and omitted target_only
    and both epsilon settings).
    """
    T = np.linspace(0.01, 7.5, 300)
    bg_levels = [0.25, 1.0, 3.0]  # spans the observed backgrounds (0.22 - 5.31)
    greys = ["0.72", "0.48", "0.15"]

    for ax, obj in zip(axes, ORDER):
        meta = OBJECTIVES[obj]
        for bg, g in zip(bg_levels, greys):
            ax.plot(T, _score_curves(obj, T, bg), color=g, linewidth=0.7)
        ax.axhline(0, color="0.85", linewidth=0.4, zorder=1)

        # Short names: the full labels are wider than a 1.4in sub-panel, so long
        # titles visually detach from the axes they belong to.
        name = meta["short"]
        ax.set_title(f"{name}\n(default)" if obj == DEFAULT_OBJ else f"{name}\n ",
                     color=meta["color"])
        ax.set_xlabel("target expr.")
        ax.set_ylabel("score")
        ax.set_xlim(-0.4, 7.9)
        ax.set_xticks([0, 3, 6])
        ylim, yticks = PANEL_A_Y[obj]
        ax.set_ylim(*ylim)
        ax.set_yticks(yticks)

    # target_only is the only arm whose three curves collapse onto one line:
    # the background levels are indistinguishable because B is absent from the
    # objective. That is the panel's point, so name it. One short line, in the
    # corner the curve cannot reach; the other arms' curve shapes speak for
    # themselves and extra labels only collided with their curves.
    axes[0].annotate("no B term", xy=(0.94, 0.06), xycoords="axes fraction",
                     ha="right", va="bottom", color="0.35", fontsize=6)


# ---------------------------------------------------------------------------
# tier 2 — consequence
# ---------------------------------------------------------------------------


def draw_b(ax, df):
    """Target vs background, 1:1 with the y = x diagonal.

    1:1 is mandatory here, not cosmetic: the diagonal only reads as identity
    at equal aspect with matched limits, and target_only sitting ON it is the
    panel's whole message.
    """
    lim = 7.8
    ax.plot([0, lim], [0, lim], color="0.75", linewidth=0.5, zorder=1)
    ax.annotate("B = T\n(no specificity)", xy=(0.30, 0.90), color="0.45",
                xycoords="axes fraction", ha="left", va="top", fontsize=6)

    for obj in ORDER:
        meta = OBJECTIVES[obj]
        sub = df[df["objective"] == obj]
        ax.scatter(sub["pred_target"], sub["pred_background"],
                   color=meta["color"], marker=meta["marker"], s=9,
                   alpha=0.85, linewidths=0.0, zorder=3, label=meta["label"])

    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.set_box_aspect(1)
    ax.set_xlabel("target expression (MHB)")
    ax.set_ylabel("mean background expression")
    ax.set_title("where the designs land")


def draw_c(ax, df):
    """Log-gap vs target expression with the Pareto front."""
    idx = compute_pareto(df["pred_log_gap_01"].values, df["pred_target"].values)
    ax.plot(df["pred_log_gap_01"].values[idx], df["pred_target"].values[idx],
            color="0.45", linewidth=0.8, zorder=2)

    for obj in ORDER:
        meta = OBJECTIVES[obj]
        sub = df[df["objective"] == obj]
        ax.scatter(sub["pred_log_gap_01"], sub["pred_target"],
                   color=meta["color"], marker=meta["marker"], s=9,
                   alpha=0.85, linewidths=0.0, zorder=3)

    r = float(np.corrcoef(df["pred_log_gap_01"], df["pred_target"])[0, 1])
    ax.annotate(f"Pareto front\nr = {r:+.2f}", xy=(0.03, 0.06),
                xycoords="axes fraction", color="0.35")

    ax.set_box_aspect(1)
    ax.set_xlabel("log-gap (ε = 0.1)")
    ax.set_ylabel("target expression (MHB)")
    ax.set_title("specificity–activity trade-off")


def _strip(ax, df, col, ylabel, title, pct=False):
    """Per-objective distribution: all 20 seeds shown, plus a median bar."""
    rng = np.random.default_rng(0)  # jitter only; deterministic
    for i, obj in enumerate(ORDER):
        meta = OBJECTIVES[obj]
        v = df.loc[df["objective"] == obj, col].values
        ax.scatter(i + rng.uniform(-0.16, 0.16, len(v)), v,
                   color=meta["color"], marker=meta["marker"], s=6,
                   alpha=0.7, linewidths=0.0, zorder=3)
        ax.plot([i - 0.30, i + 0.30], [np.median(v)] * 2,
                color=meta["color"], linewidth=1.1, zorder=4)
    # Two-line, unrotated: 4 rotated labels of this length collide at 6pt.
    ax.set_xticks(range(len(ORDER)))
    ax.set_xticklabels([OBJECTIVES[o]["short"].replace(" ", "\n") for o in ORDER])
    for lab, obj in zip(ax.get_xticklabels(), ORDER):
        lab.set_color(OBJECTIVES[obj]["color"])
    ax.set_xlim(-0.6, len(ORDER) - 0.4)
    ax.set_xlabel("objective")
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    if pct:
        ax.set_ylim(-4, 108)


def draw_d(ax, df):
    """Reproducibility: log-gap achieved by each objective across 20 seeds."""
    _strip(ax, df, "pred_log_gap_01", "log-gap (ε = 0.1)",
           "reproducibility (n = 20 seeds, CV above)")
    # CV is the reproducibility claim; it only exists because of the seed axis.
    # Named in the title rather than with a row label, which collided with the
    # leftmost value.
    g = df.groupby("objective")["pred_log_gap_01"]
    cv = (g.std() / g.mean() * 100)
    for i, obj in enumerate(ORDER):
        ax.annotate(f"{cv[obj]:.0f}%", xy=(i, 1.33), ha="center",
                    color=OBJECTIVES[obj]["color"], fontsize=6)
    ax.set_ylim(-0.06, 1.44)


# ---------------------------------------------------------------------------
# tier 3 — verdict
# ---------------------------------------------------------------------------


def draw_e(ax, df):
    """Off-target burden: % of the 24 off-target cell types above 50% of target."""
    _strip(ax, df, "pct_offtarget_above_50pct",
           "off-targets > 50% of target (%)", "off-target burden", pct=True)
    # Without a box aspect this panel stretches to match panel f's height,
    # which is set by f's square cells, spraying the 80 points over ~4in.
    ax.set_box_aspect(1.15)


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
    """Per-celltype expression as a FRACTION of the target cell type.

    Row-normalising is what makes the claim visible: on absolute expression the
    log-gap rows are uniformly pale (dim AND specific) and the contrast is
    lost. As a fraction of target, every row is comparable and the 50% rule
    becomes a marked level on the colorbar, tying this panel to panel e.
    """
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

    # Block separators between objectives (5 rows each).
    for k in range(1, len(ORDER)):
        ax.axhline(k * N_PER_ARM - 0.5, color="white", linewidth=1.4)
    # Bracket the target column instead of boxing it.
    t = ct_names.index(TARGET_CELLTYPE)
    for off in (-0.5, 0.5):
        ax.axvline(t + off, color="0.25", linewidth=0.5)

    ax.set_xlabel("cell type")
    ax.set_ylabel("design (seed), grouped by objective")
    ax.set_title(f"where the leakage goes (top {N_PER_ARM} per objective)")

    # Mark the 50% rule on the colorbar and name it in the label rather than
    # annotating beside the bar, where it collides with the tick labels.
    cb = fig.colorbar(im, ax=ax, fraction=0.020, pad=0.015, extend="max",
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

    # apply_style() (via the import above) sets figure.autolayout=True, which
    # re-runs tight_layout on every draw and fights both GridSpec and
    # set_box_aspect. Constrained layout honours box aspect correctly.
    plt.rcParams["figure.autolayout"] = False

    # Height: panel f is the binding constraint. Square cells at 25 columns
    # over ~3.7in of width give 20 rows ~= 3.0in, plus ~1.3in of rotated
    # celltype labels. Under-allocating tier 3 makes constrained_layout shrink
    # f and leave slack in tiers 1-2, which is what the first draft did.
    fig = plt.figure(figsize=(7.2, 8.4), layout="constrained")
    fig.get_layout_engine().set(h_pad=0.03, w_pad=0.025, hspace=0.02, wspace=0.02)

    gs = fig.add_gridspec(3, 1, height_ratios=[1.10, 2.40, 3.60])
    gs_a = gs[0].subgridspec(1, 4, wspace=0.62)
    gs_bcd = gs[1].subgridspec(1, 3, width_ratios=[1.0, 1.0, 1.05], wspace=0.45)
    gs_ef = gs[2].subgridspec(1, 2, width_ratios=[1.0, 1.95], wspace=0.30)

    axes_a = [fig.add_subplot(gs_a[0, i]) for i in range(4)]
    ax_b = fig.add_subplot(gs_bcd[0, 0])
    ax_c = fig.add_subplot(gs_bcd[0, 1])
    ax_d = fig.add_subplot(gs_bcd[0, 2])
    ax_e = fig.add_subplot(gs_ef[0, 0])
    ax_f = fig.add_subplot(gs_ef[0, 1])

    draw_a(axes_a)
    draw_b(ax_b, df)
    draw_c(ax_c, df)
    draw_d(ax_d, df)
    draw_e(ax_e, df)
    draw_f(ax_f, df, fig)

    # No legend: panel a's colour-coded titles ARE the key, and every other
    # panel labels its arms on the x-axis in the same colours. A legend inside
    # panel b would duplicate that and eat >40% of a 2in axes.

    # Panel letters are figure-level annotation, not axes body text, so they
    # belong on the figure at title weight/size. Draw first: under constrained
    # layout ax.get_position() is not final until the layout engine has run.
    fig.canvas.draw()
    for ax, letter in [(axes_a[0], "a"), (ax_b, "b"), (ax_c, "c"),
                       (ax_d, "d"), (ax_e, "e"), (ax_f, "f")]:
        bb = ax.get_position()
        fig.text(max(bb.x0 - 0.055, 0.002), min(bb.y1 + 0.018, 0.998), letter,
                 fontweight="bold", fontsize=8, va="top", ha="left")

    save_figure(fig, str(OUT_DIR / "figS1_objective_choice.png"))
    fig.savefig(OUT_DIR / "figS1_objective_choice.svg", format="svg",
                bbox_inches="tight")
    print("  + figS1_objective_choice.svg")
    plt.close(fig)


if __name__ == "__main__":
    main()
