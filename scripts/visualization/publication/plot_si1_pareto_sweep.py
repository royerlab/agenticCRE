#!/usr/bin/env python
"""SI-1: MHB objective-function x seed Pareto sweep — publication panels.

Regenerates three panels from the 20-seed x 4-objective ISM sweep at
midbrain-hindbrain boundary @ 16 hpf (80 runs, 100 ISM rounds, 200 bp element).

Replaces the 2026-03 diagnostic PNGs (diag_02, diag_01, diag_03) with
figure-style-compliant output in BOTH vector (PDF, SVG) and raster (PNG),
with editable text for Illustrator.

    panel a  <- diag_02  objective x seed Pareto plane, two x-metrics
    panel b  <- diag_01  log-gap vs target, coloured by off-target leakage
    panel c  <- diag_03  top-20 sequences x 25 celltypes expression heatmap

Note on panel b's x-axis. The original diag_01 used raw gap (T - B), on which
target activity looks UNCOUPLED from specificity (Pearson r = +0.189, p = 0.13,
n.s.). Raw gap is scale-confounded: it grows with T. On log-gap the same 80
runs show a strong TRADE-OFF (r = -0.827, Spearman -0.700, p = 4.9e-13), and
log-gap tracks off-target leakage almost perfectly (r = -0.963 against
% off-targets > 50% of target). Panel b therefore plots log-gap, which is both
the objective the figure recommends and the metric that actually predicts
leakage.

Source data (committed):
    analysis/seed-exploration/data/pareto-sweep-mhb/sweep_predictions_percelltype.csv
    80 rows x 41 cols, final ISM round (round 100) per run.

SCAFFOLD: legacy chr4:29,480,218 + inline EBFP cargo, Zebrahub Decima
checkpoint. Predates PR #218 (realistic reporter: beta-globin minP +
mNeonGreen @ pIGLET14a). Absolute values are NOT comparable to post-#218 or
pIGLET runs; the objective ORDERING is the claim, and it is internally
consistent because all 80 runs share one scaffold.

Run:
    module load anaconda && conda activate gReLu
    python scripts/visualization/publication/plot_si1_pareto_sweep.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# --- figure-style helpers ---------------------------------------------------
_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for _d in _helpers_dirs:
    if (_d / "figure_helpers.py").exists():
        sys.path.insert(0, str(_d))
        break
else:  # pragma: no cover
    raise SystemExit("figure_helpers.py not found; install the figure-style plugin")

from figure_helpers import apply_style, get_palette, save_figure  # noqa: E402

apply_style()

import matplotlib  # noqa: E402

# apply_style() sets pdf.fonttype/ps.fonttype=42 but NOT svg.fonttype, so
# matplotlib converts SVG text to outlined glyph paths -- an SVG saved without
# this line has zero <text> elements and cannot be edited in Illustrator, even
# though the sibling PDF can. Must be set for every SVG this project emits.
matplotlib.rcParams["svg.fonttype"] = "none"

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap, ListedColormap, Normalize  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_PATH = (
    REPO_ROOT
    / "analysis/seed-exploration/data/pareto-sweep-mhb/sweep_predictions_percelltype.csv"
)
OUT_DIR = REPO_ROOT / "analysis/seed-exploration/figures/si1-pareto-sweep"

TARGET_CELLTYPE = "midbrain hindbrain boundary"

# Four sweep arms, in the order they should appear in legends.
#
# COLOUR ONLY -- every arm uses the same round marker. Shape coding would be
# redundant ink here: the arms occupy spatially disjoint regions in the scatter
# panels and sit at separate categorical x-positions in the distribution
# panels, so position already separates them, and get_palette's qualitative
# palette is colourblind-safe on its own. Uniform dots also keep apparent
# point size constant across arms, which mixed shapes do not.
_QUAL = get_palette(4)
_MARKER = "o"
OBJECTIVES = {
    "simple": {
        "label": "gap (T − B)", "short": "simple",
        "color": _QUAL[0], "marker": _MARKER,
    },
    "log_gap_eps01": {
        "label": "log-gap (ε = 0.1)", "short": "log-gap ε0.1",
        "color": _QUAL[1], "marker": _MARKER,
    },
    "log_gap_eps001": {
        "label": "log-gap (ε = 0.01)", "short": "log-gap ε0.01",
        "color": _QUAL[2], "marker": _MARKER,
    },
    "target_only": {
        "label": "target only", "short": "target-only",
        "color": _QUAL[3], "marker": _MARKER,
    },
}

# White at zero (skill rule: white = zero in heatmaps, never grey).
CMAP_EXPR = LinearSegmentedColormap.from_list(
    "seq_white_navy", ["#F7FBFF", "#6BAED6", "#2171B5", "#08306B"]
)

# Leakage: sequential, perceptually uniform, colourblind-safe. magma_r is
# truncated away from pure black so the 100%-leaky arm stays a readable dark
# red-violet instead of collapsing to a featureless black blob.
CMAP_LEAK = ListedColormap(plt.cm.magma_r(np.linspace(0.05, 0.86, 256)))


def compute_pareto(x, y):
    """Indices on the Pareto front maximising both x and y, sorted by x.

    Identical semantics to _compute_pareto in
    _archive/scripts-2026-05/seed_exploration/14_pareto_diagnosis.py.
    """
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(x)
    is_pareto = np.ones(n, dtype=bool)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if x[j] >= x[i] and y[j] >= y[i] and (x[j] > x[i] or y[j] > y[i]):
                is_pareto[i] = False
                break
    idx = np.where(is_pareto)[0]
    return idx[np.argsort(x[idx])]


def thin_ticks(fig, lw=0.4):
    """Set tick-line *linewidth* (not just markeredgewidth) on every axes.

    ``tick_params(width=...)`` sets the tick Line2D's markeredgewidth, which is
    what actually renders. The figure-style non_data_ink check instead reads
    ``tick1line.get_linewidth()``, so that must be set explicitly or the check
    reports the 1.0pt default on any figure whose largest dimension is < 6in.
    Ticks are rebuilt on draw, so draw first.
    """
    fig.canvas.draw()
    for ax in fig.get_axes():
        for axis_obj in (ax.xaxis, ax.yaxis):
            for tick in axis_obj.get_major_ticks() + axis_obj.get_minor_ticks():
                tick.tick1line.set_linewidth(lw)
                tick.tick2line.set_linewidth(lw)


def save_all(fig, stem):
    """PNG + PDF via the verified helper, plus SVG for Illustrator."""
    thin_ticks(fig)
    path = OUT_DIR / f"{stem}.png"
    save_figure(fig, str(path))
    svg = OUT_DIR / f"{stem}.svg"
    fig.savefig(svg, format="svg", bbox_inches="tight")
    print(f"  + {svg.name}")


# ---------------------------------------------------------------------------
# Panel a — objective x seed Pareto plane (replaces diag_02)
# ---------------------------------------------------------------------------


def panel_a(df):
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.0), sharey=True)

    for ax, (xcol, xlabel) in zip(
        axes,
        [("pred_gap", "specificity (gap = T − B)"), ("pred_log_gap_01", "log-gap (ε = 0.1)")],
    ):
        pareto_idx = compute_pareto(df[xcol].values, df["pred_target"].values)
        ax.plot(
            df[xcol].values[pareto_idx],
            df["pred_target"].values[pareto_idx],
            color="0.45",
            linewidth=0.8,
            zorder=2,
            label="Pareto front",
        )
        for obj, meta in OBJECTIVES.items():
            sub = df[df["objective"] == obj]
            ax.scatter(
                sub[xcol],
                sub["pred_target"],
                color=meta["color"],
                marker=meta["marker"],
                s=14,
                alpha=0.85,
                linewidths=0.0,
                zorder=3,
                label=meta["label"],
            )
        ax.set_xlabel(xlabel)
        ax.tick_params(which="both", width=0.4, length=1.5)
        # Clamp to the data so no tick label is pushed into the shared gutter.
        ax.set_xlim(0.0, float(df[xcol].max()) * 1.06)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5))

    axes[0].set_ylabel("target expression (MHB)")
    axes[0].set_title("specificity vs activity")
    axes[1].set_title("log-gap vs activity")
    axes[1].legend(
        bbox_to_anchor=(1.02, 1.0), loc="upper left", frameon=False, handletextpad=0.4
    )
    fig.subplots_adjust(left=0.09, right=0.80, bottom=0.18, top=0.88, wspace=0.30)
    save_all(fig, "si1a_pareto_by_objective")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Panel b — gap vs target coloured by off-target leakage (replaces diag_01)
# ---------------------------------------------------------------------------


def panel_b(df, xcol="pred_log_gap_01", xlabel="log-gap (ε = 0.1)"):
    fig, ax = plt.subplots(figsize=(4.4, 3.2))

    pareto_idx = compute_pareto(df[xcol].values, df["pred_target"].values)
    ax.plot(
        df[xcol].values[pareto_idx],
        df["pred_target"].values[pareto_idx],
        color="0.45",
        linewidth=0.8,
        zorder=2,
        label=f"Pareto front ({len(pareto_idx)} pts)",
    )
    sc = ax.scatter(
        df[xcol],
        df["pred_target"],
        c=df["pct_offtarget_above_50pct"],
        cmap=CMAP_LEAK,
        norm=Normalize(vmin=0, vmax=100),
        s=18,
        alpha=0.9,
        linewidths=0.0,
        zorder=3,
    )

    # Descriptive title only: the sign of r depends on which specificity metric
    # is on x (see module docstring), so the interpretation belongs in the
    # caption, not baked into the panel.
    r = float(np.corrcoef(df[xcol], df["pred_target"])[0, 1])
    ax.set_xlabel(xlabel)
    ax.set_ylabel("target expression (MHB)")
    ax.set_title(f"specificity vs activity, coloured by leakage (r = {r:+.2f}, n = {len(df)})")
    # Upper right is the unattainable corner (high log-gap AND high activity),
    # so it is reliably empty — the only truly data-free region of this panel.
    ax.legend(loc="upper right", frameon=False)
    ax.tick_params(which="both", width=0.4, length=1.5)

    # NOTE: apply_style() sets figure.autolayout=True, so tight_layout re-runs on
    # every draw and OVERRIDES subplots_adjust. A colorbar placed via
    # fig.add_axes([...]) therefore stays put while the main axes expands to fill
    # the figure, landing the colorbar on top of the data (measured: main.x1
    # reached 0.980 against a requested right=0.72). Steal space from the parent
    # axes instead — that is autolayout-safe and cannot overlap.
    fig.colorbar(sc, ax=ax, fraction=0.046, pad=0.03,
                 label="off-targets > 50% of target (%)")

    save_all(fig, "si1b_pareto_leakage")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Panel c — top-20 x celltype expression heatmap (replaces diag_03)
# ---------------------------------------------------------------------------


def panel_c(df):
    ct_cols = [c for c in df.columns if c.startswith("ct_")]
    ct_names = [c[len("ct_") :] for c in ct_cols]

    top = df.nlargest(20, "pred_gap")
    data = top[ct_cols].values
    labels = [
        f"s{int(r.seed)} · {OBJECTIVES[r.objective]['short']} · gap {r.pred_gap:.2f}"
        for r in top.itertuples()
    ]

    fig, ax = plt.subplots(figsize=(7.2, 4.8))
    im = ax.imshow(data, aspect="auto", cmap=CMAP_EXPR, vmin=0)

    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels)
    ax.set_xticks(range(len(ct_names)))
    # 90 deg keeps 25 long labels from colliding; 60 deg does not.
    ax.set_xticklabels(ct_names, rotation=90, ha="center")
    ax.set_xlabel("cell type")
    ax.set_ylabel("design (seed · objective · gap)")
    ax.set_title("top-20 designs by gap: per-celltype expression")

    # Bracket the target column rather than boxing it (less non-data ink).
    if TARGET_CELLTYPE in ct_names:
        t = ct_names.index(TARGET_CELLTYPE)
        for off in (-0.5, 0.5):
            ax.axvline(t + off, color=_QUAL[3], linewidth=0.7, alpha=0.9)
        ax.get_xticklabels()[t].set_color(_QUAL[3])

    ax.tick_params(which="both", width=0.4, length=1.5)
    # See panel_b: add_axes colorbars overlap under figure.autolayout=True.
    fig.colorbar(im, ax=ax, fraction=0.030, pad=0.02, label="predicted expression")

    save_all(fig, "si1c_celltype_heatmap_top20")
    plt.close(fig)


def main():
    if not DATA_PATH.exists():
        raise SystemExit(f"missing source data: {DATA_PATH}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(DATA_PATH)
    print(f"loaded {len(df)} runs from {DATA_PATH.relative_to(REPO_ROOT)}")
    n_obj = df["objective"].nunique()
    n_seed = df["seed"].nunique()
    print(f"  {n_obj} objectives x {n_seed} seeds; rounds: {sorted(df.n_rounds.unique())}")

    panel_a(df)
    panel_b(df)
    panel_c(df)
    print(f"\nwrote panels to {OUT_DIR.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
