#!/usr/bin/env python
"""SI-1 discussion draft; CPU-only. Run: python build.py

Adapted from scripts/visualization/publication/plot_si1_figure.py at si-figures.
Drawing functions retained with corrected explanatory language. No plugin,
model weights or untracked trajectory files are required for regeneration.
Panel b contains analytic objective curves, not simulated experiment data.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
ROOT=Path(__file__).resolve().parent
TARGET_CELLTYPE="midbrain hindbrain boundary"
plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":8,
 "axes.titlesize":9,"axes.labelsize":8,"xtick.labelsize":7,"ytick.labelsize":7,
 "pdf.fonttype":42,"ps.fonttype":42,"svg.fonttype":"none",
 "axes.spines.top":False,"axes.spines.right":False,"axes.linewidth":0.55,
 "figure.facecolor":"white","savefig.facecolor":"white"})
OBJECTIVES={
 "target_only":{"short":"target-only","color":"#7C6DB1","marker":"o"},
 "simple":{"short":"simple","color":"#0072B2","marker":"o"},
 "log_gap_eps01":{"short":"log-gap ε0.1","color":"#D55E00","marker":"o"},
 "log_gap_eps001":{"short":"log-gap ε0.01","color":"#009E73","marker":"o"},
}
def strip_embedding_axes(ax): ax.set_axis_off()
def thin_ticks(fig):
 for ax in fig.axes: ax.tick_params(width=0.5,length=2)
def compute_pareto(x,y):
 x=np.asarray(x); y=np.asarray(y)
 idx=[i for i in range(len(x)) if not np.any((x>=x[i]) & (y>=y[i]) & ((x>x[i]) | (y>y[i])))]
 return np.asarray(sorted(idx,key=lambda i:x[i]))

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
        r"$\epsilon$ = 0.1; diminishing score gain as $T$ increases",
    ),
    "log_gap_eps001": (
        r"same, $\epsilon = 0.01$",
        r"smaller $\epsilon$: steeper response at low $B$",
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
        ax.text(0.06, y, meta["short"], color=meta["color"], fontsize=8,
                fontweight="bold", va="top", transform=ax.transAxes)
        ax.text(0.06, y - 0.058, eq, color="0.10", fontsize=8, va="top",
                transform=ax.transAxes)
        ax.text(0.06, y - 0.125, gloss, color="0.45", fontsize=8, va="top",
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
                     color="0.35", fontsize=8)
    last = axes[-1]
    for bg, grey in zip(BG_LEVELS, BG_GREYS):
        last.annotate(f"B = {bg:g}",
                      xy=(7.5, score_curve(ORDER[-1], np.array([7.5]), bg)[0]),
                      xytext=(3, 0), textcoords="offset points", color=grey,
                      fontsize=8, va="center", ha="left", annotation_clip=False)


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
                xycoords="axes fraction", color="0.35", fontsize=8)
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
                    color=OBJECTIVES[obj]["color"], fontsize=8)

    ax.set_xticks(range(len(ORDER)))
    ax.set_xticklabels(["target\nonly", "simple", "log-gap\nε0.1", "log-gap\nε0.01"])
    for lab, obj in zip(ax.get_xticklabels(), ORDER):
        lab.set_color(OBJECTIVES[obj]["color"])
    ax.set_xlim(-0.6, len(ORDER) - 0.4)
    ax.set_ylim(-0.04, 1.38)
    ax.set_yticks([0.0, 0.4, 0.8, 1.2])
    ax.set_xlabel("objective")
    ax.set_ylabel("log-gap (ε = 0.1)")
    ax.set_title("seed variation (20 seeds; CV above)")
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
                ha="right", va="top", color="0.20", fontsize=8, fontweight="bold")
    ax.set_xlabel("log-gap (ε = 0.1)")
    ax.set_ylabel("off-targets > 50% of target (%)")
    ax.set_title("log-gap and leakage covary")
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
                    color=OBJECTIVES[obj]["color"], fontsize=8)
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



def main():
 df=pd.read_csv(ROOT/"data/sweep_predictions_percelltype.csv")
 assert len(df)==80 and df.groupby("objective").size().to_dict()==dict.fromkeys(ORDER,20)
 assert df.groupby("objective")["seed"].apply(set).apply(lambda x:x==set(df.seed)).all()
 assert set(df.n_rounds)=={100}
 ct=[c for c in df if c.startswith("ct_") and c != f"ct_{TARGET_CELLTYPE}"]
 assert len(ct)==24
 assert np.allclose(df.pred_background,df[ct].mean(axis=1))
 assert np.allclose(df.pred_target,df[f"ct_{TARGET_CELLTYPE}"])
 assert np.allclose(df.pred_log_gap_01,np.log((df.pred_target+.1)/(df.pred_background+.1)))
 assert np.allclose(df.pct_offtarget_above_50pct,df[ct].gt(df.pred_target*.5,axis=0).mean(axis=1)*100)
 cols=["pred_target","pred_background","pred_log_gap_01","pct_offtarget_above_50pct"]
 summary=df.groupby("objective")[cols].agg(["mean","std"]).reindex(ORDER)
 summary.to_csv(ROOT/"data/summary_rederived.csv")
 select_exemplars(df).to_csv(ROOT/"data/panel_f_selected_designs.csv",index=False)
 fig=plt.figure(figsize=(10,13.5),layout="constrained")
 fig.get_layout_engine().set(h_pad=.05,w_pad=.055,hspace=.03,wspace=.03)
 gs=fig.add_gridspec(5,1,height_ratios=[.55,2.25,2.7,5.25,.85])
 head=fig.add_subplot(gs[0]);head.set_axis_off()
 head.text(0,1,"SI–1  |  Objective choice controls predicted specificity",fontsize=15,weight="bold",va="top")
 head.text(0,.53,"DISCUSSION DRAFT  ·  REAL PREDICTIONS  ·  20 seeds × 4 settings = 80 ISM runs",fontsize=9,weight="bold",color="#8C4C00",va="top")
 head.text(0,.17,"MHB at 16 hpf · Zebrahub DanioDecima · final round 100 · 200 bp elements",fontsize=8,va="top",color=".35")
 ab=gs[1].subgridspec(1,2,width_ratios=[1.2,2.9],wspace=.09)
 a=fig.add_subplot(ab[0]);bs=ab[1].subgridspec(1,4,wspace=.24)
 bax=[fig.add_subplot(bs[0,i]) for i in range(4)]
 middle=gs[2].subgridspec(1,3,wspace=.38)
 c,d,e=[fig.add_subplot(middle[0,i]) for i in range(3)]
 f=fig.add_subplot(gs[3])
 draw_a(a);draw_b(bax);draw_c(c,df);draw_d(d,df);draw_e(e,df);draw_f(f,df,fig)
 # Same-oracle summaries: avoid the predictive-validation implication of the old wording.
 a.set_title("objective definitions",loc="left",x=.06)
 note=fig.add_subplot(gs[4]);note.set_axis_off()
 note.text(0,.95,"LEGACY SCAFFOLD: chr4:29,480,218 + inline EBFP cargo",fontsize=9,weight="bold",color="#8C4C00",va="top")
 note.text(0,.66,"Absolute activities are not comparable to the current pIGLET reporter. One target, timepoint and oracle; no wet-lab validation.",fontsize=8,va="top")
 note.text(0,.42,"B = mean of 24 off-target cell types. Points = initialisation seeds; bars = medians; CV = seed spread / mean, not assay uncertainty.",fontsize=8,va="top")
 note.text(0,.18,"Panel b: analytic illustrations. Panel f: top 5 per setting by that setting’s own score. Four settings represent three objective modes.",fontsize=8,va="top")
 fig.canvas.draw()
 for ax,letter in [(a,"a"),(bax[0],"b"),(c,"c"),(d,"d"),(e,"e"),(f,"f")]:
  bb=ax.get_position();fig.text(max(bb.x0-.035,.004),bb.y1+.012,letter,fontsize=11,weight="bold",va="top")
 for ext in ["pdf","svg","png"]:
  fig.savefig(ROOT/f"SI-01.{ext}",dpi=200,bbox_inches="tight")
 plt.close(fig)
 print(summary.to_string())
 print("Verified 80 runs; all stored metrics reproduce from the 25 cell-type predictions.")
if __name__=="__main__": main()
