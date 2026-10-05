#!/usr/bin/env python
"""SI-1 discussion draft; CPU-only. Run: python build.py

Adapted from scripts/visualization/publication/plot_si1_figure.py at si-figures.
Drawing functions retained with corrected explanatory language. The shared
style/ folder freezes the requested figure-style plugin helpers and mplstyle,
so no plugin installation, model weights or raw trajectories are needed.
Panel b contains analytic objective curves, not simulated experiment data.
"""
from pathlib import Path
import json
import sys
import hashlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
ROOT=Path(__file__).resolve().parent
TARGET_CELLTYPE="midbrain hindbrain boundary"
# Pinned, unmodified figure-style plugin snapshot: portable across worktrees.
sys.path.insert(0, str(ROOT.parent / 'style'))
from figure_helpers import apply_style_paper, save_figure, strip_embedding_axes
apply_style_paper()
plt.rcParams.update({'svg.fonttype':'none', 'figure.autolayout':False})
OBJECTIVES={
 "target_only":{"short":"target-only","color":"#7C6DB1","marker":"o"},
 "simple":{"short":"simple","color":"#0072B2","marker":"o"},
 "log_gap_eps01":{"short":"log-gap ε0.1","color":"#D55E00","marker":"o"},
 "log_gap_eps001":{"short":"log-gap ε0.01","color":"#009E73","marker":"o"},
}
def thin_ticks(fig):
 for ax in fig.axes: ax.tick_params(width=0.4,length=3)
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
    "target_only": (r"$S = T$", "no penalty for off-target activity"),
    "simple": (r"$S = T - B$", "equal weight on target and background"),
    "log_gap_eps01": (
        r"$S = \ln\!\left(\frac{T+\epsilon}{B+\epsilon}\right)$",
        "diminishing gain as target activity rises",
    ),
    "log_gap_eps001": (
        r"same, $\epsilon = 0.01$",
        "steeper response near zero background",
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
    """Four definitions with explicit point offsets between name, math and gloss."""
    strip_embedding_axes(ax)
    ax._definition_texts = []
    for i, obj in enumerate(ORDER):
        meta = OBJECTIVES[obj]
        eq, gloss = EQUATIONS[obj]
        anchor = (0.03, 0.97 - i * 0.25)
        texts = []
        for text, offset, color in [(meta['short'], 0, meta['color']),
                                    (eq, -12, '0.10'), (gloss, -30, '0.40')]:
            texts.append(ax.annotate(text, xy=anchor, xycoords='axes fraction',
                                     xytext=(0, offset), textcoords='offset points',
                                     fontsize=6, color=color, va='top', ha='left'))
        ax._definition_texts.append(texts)
    ax.set_title('objective definitions', x=0.03, ha='left', pad=10)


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

    axes[0].annotate("all three coincide:\nno background term", xy=(0.04, 0.97),
                     xycoords="axes fraction", ha="left", va="top",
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
                ha="right", va="top", color="0.20", fontsize=6, fontweight="normal")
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


def draw_f(ax, df, fig, cax):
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
    cb = fig.colorbar(im, cax=cax, extend="neither",
                      ticks=[0, .2, .4, .6, .8, 1.0],
                      label="expression / target   (line = 50% rule)")
    cb.set_ticklabels(['0.0','0.2','0.4','0.6','0.8','≥1.0'])
    cb.outline.set_linewidth(0.4)
    cb.ax.axhline(RULE, color="0.15", linewidth=0.8)
    thin_ticks(fig)
    return cb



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
 fig=plt.figure(figsize=(9.6,13.1))
 def axes(x,y,w,h):
  return fig.add_axes([x/9.6,y/13.1,w/9.6,h/13.1])
 fig.suptitle("Figure S1 | Objective choice controls predicted specificity", fontsize=8, ha='left', x=.045, y=.991)
 fig.text(.045,12.68/13.1,"discussion draft · real predictions · 20 seeds × 4 settings = 80 ISM runs",fontsize=6,color=".30")
 fig.text(.045,12.49/13.1,"MHB at 16 hpf · Zebrahub DanioDecima · final round 100 · 200 bp elements",fontsize=6,color=".35")
 a=axes(.55,9.70,2.55,2.40)
 # Independent top-row placement: bring b closer to a, with square plots.
 bax=[axes(x,10.63,1.30,1.30) for x in [2.85,4.42,5.99,7.56]]
 c,d,e=[axes(x,7.20,2.10,2.10) for x in [.65,3.75,6.85]]
 f=axes(1.60,1.84,6.0,4.8)
 cax=axes(7.92,2.35,.14,3.78)
 draw_a(a);draw_b(bax);draw_c(c,df);draw_d(d,df);draw_e(e,df)
 cb=draw_f(f,df,fig,cax)
 notes=[
  "legacy scaffold: chr4:29,480,218 + inline EBFP cargo; not comparable to the current pIGLET reporter",
  "B = mean of 24 off-target predictions. Points = starting seeds; bars = medians; CV = seed spread / mean.",
  "Panel b: analytic illustrations. Panel f: top 5 per setting by its own score; ratios ≥1 saturate at the darkest color.",
  "One target, timepoint and oracle; no wet-lab validation. Four settings represent three objective modes."]
 for y,text in zip([.46,.33,.20,.07],notes):
  fig.text(.045,y/13.1,text,fontsize=6,va='bottom',color='.25')
 fig.canvas.draw()
 for ax,letter in [(a,"a"),(bax[0],"b"),(c,"c"),(d,"d"),(e,"e"),(f,"f")]:
  ax.annotate(letter, xy=(0,1), xycoords='axes fraction', xytext=(-14,14),
              textcoords='offset points', fontsize=6, va='bottom', ha='left', annotation_clip=False)
 fig.canvas.draw()
 renderer=fig.canvas.get_renderer()
 groups=[[t.get_window_extent(renderer) for t in group] for group in a._definition_texts]
 gaps=[(upper.y0-lower.y1)*72/fig.dpi for group in groups for upper,lower in zip(group,group[1:])]
 between=[(upper[-1].y0-lower[0].y1)*72/fig.dpi for upper,lower in zip(groups,groups[1:])]
 assert min(gaps)>2, ('crowded objective text',gaps)
 assert min(between)>4, ('crowded objective blocks',between)
 assert cb.extend=='neither'
 results=save_figure(fig,ROOT/'SI-01.png',dpi=300)
 if any(not r.passed and r.severity=='fail' for r in results):
  raise RuntimeError('Figure-style validation failed')
 fig.savefig(ROOT/'SI-01.svg',dpi=300,bbox_inches='tight')
 report={'style_revision':'v03-candidate','plugin_version':'1.0.0',
         'source_sha256':hashlib.sha256((ROOT/'data/sweep_predictions_percelltype.csv').read_bytes()).hexdigest(),
         'font_family':matplotlib.font_manager.FontProperties(family=plt.rcParams['font.family']).get_name(),
         'title_pt':8,'body_pt':6,'png_dpi':300,'colorbar_extend':cb.extend,
         'colorbar_top_label':'≥1.0','objective_min_line_gap_pt':min(gaps),
         'objective_min_block_gap_pt':min(between),
         'checks':[{'name':r.name,'passed':r.passed,'severity':r.severity,'details':r.details} for r in results]}
 (ROOT/'style_verification.json').write_text(json.dumps(report,indent=2)+'\n')
 plt.close(fig)
 print(summary.to_string())
 print("Verified 80 runs; all stored metrics reproduce from the 25 cell-type predictions.")
if __name__=="__main__": main()
