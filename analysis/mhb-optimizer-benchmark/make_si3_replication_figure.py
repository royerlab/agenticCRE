#!/usr/bin/env python
"""Figure S3 -- optimizer choice, replicated over 5 start sequences.

Reads sequences/si3_replication_results.csv (written by collect_si3_replication.py).

What each panel is for, and what it deliberately does not claim:

  a  final specificity per method, every seed shown. The 95% CI on the mean is
     drawn so the reader can see that the top two arms OVERLAP. The figure must
     not name a winner among the discrete methods.
  b  specificity against network evaluations -- the only portable cost axis
     here. Wall-clock is not (see d).
  c  how the gain was made: target activity against background activity, with
     iso-specificity curves. Two methods can reach the same log_gap by raising T
     or by lowering B.
  d  wall-clock stratified by GPU model. Identical code and identical budget
     differ ~2.6x between an A6000 and an H100, so wall-clock cannot be read as
     a property of the method. This panel exists to justify excluding it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for d in _helpers_dirs:
    if (d / "figure_helpers.py").exists():
        sys.path.insert(0, str(d))
        break

from figure_helpers import apply_style, get_palette, save_figure  # noqa: E402

apply_style()

import matplotlib  # noqa: E402
# apply_style() sets pdf.fonttype/ps.fonttype=42 but not svg.fonttype, which
# leaves SVG text as outlined glyph paths and therefore not editable.
matplotlib.rcParams["svg.fonttype"] = "none"
# apply_style() sets figure.autolayout=True, which overrides constrained layout
# and silently ignores subplots_adjust.
matplotlib.rcParams["figure.autolayout"] = False

import matplotlib.pyplot as plt  # noqa: E402

BENCH = Path(__file__).resolve().parent
CSV = BENCH / "sequences" / "si3_replication_results.csv"
OUT = BENCH / "figures" / "si3_replication.png"

EPS = 0.1  # ratio_epsilon used by every cell; asserted below
T_CRIT_N5 = 2.776  # two-sided 95%, 4 degrees of freedom

# Display order is by mean specificity, computed not hardcoded, so the panel
# cannot silently disagree with the data after a rerun.
LABELS = {
    "adalead": "AdaLead",
    "ism": "ISM",
    "sa": "SA",
    "fastseqprop_ste": "FastSeqProp\n(STE)",
    "ledidi": "Ledidi",
}
FAMILY = {"adalead": "discrete", "ism": "discrete", "sa": "discrete",
          "fastseqprop_ste": "gradient", "ledidi": "gradient"}


def load():
    df = pd.read_csv(CSV)
    assert len(df) == 25, f"expected 25 cells, found {len(df)}"
    assert df["ratio_epsilon"].nunique() == 1 and df["ratio_epsilon"].iloc[0] == EPS
    assert df["objective_mode"].nunique() == 1
    assert df["scaffold"].nunique() == 1, "one scaffold per figure; never mix"
    return df


def stats(df):
    g = df.groupby("method")["log_gap"]
    out = pd.DataFrame({"mean": g.mean(), "sd": g.std(ddof=1), "n": g.size()})
    out["se"] = out["sd"] / np.sqrt(out["n"])
    out["ci95"] = T_CRIT_N5 * out["se"]
    return out.sort_values("mean", ascending=False)


def main():
    df = load()
    st = stats(df)
    order = list(st.index)
    colors = dict(zip(order, get_palette(len(order))))

    fig = plt.figure(figsize=(7.0, 5.3), layout="constrained")
    gs = fig.add_gridspec(2, 2, hspace=0.12, wspace=0.12)
    ax_a = fig.add_subplot(gs[0, 0])
    ax_b = fig.add_subplot(gs[0, 1])
    ax_c = fig.add_subplot(gs[1, 0])
    ax_d = fig.add_subplot(gs[1, 1])

    rng = np.random.default_rng(0)  # jitter only; no effect on any statistic

    # ---- a. final specificity, all seeds, with the CI that shows the overlap --
    for i, m in enumerate(order):
        sub = df[df.method == m]
        x = i + rng.uniform(-0.13, 0.13, len(sub))
        ax_a.scatter(x, sub.log_gap, s=9, color=colors[m], alpha=0.75,
                     linewidths=0, zorder=3)
        mu, ci = st.loc[m, "mean"], st.loc[m, "ci95"]
        ax_a.errorbar(i, mu, yerr=ci, fmt="_", color=colors[m], markersize=13,
                      elinewidth=0.9, capsize=2.5, capthick=0.9, zorder=4)
    ax_a.set_xticks(range(len(order)))
    ax_a.set_xticklabels([LABELS[m] for m in order])
    ax_a.set_ylabel("specificity, log gap")
    ax_a.set_xlabel("optimizer")
    ax_a.set_title("a   final specificity (n = 5 starts each)", loc="left")

    # The claim the panel is built to prevent: that the top two are separated.
    top, second = order[0], order[1]
    d = st.loc[top, "mean"] - st.loc[second, "mean"]
    se_d = np.sqrt(st.loc[top, "se"] ** 2 + st.loc[second, "se"] ** 2)
    ax_a.annotate(f"top two differ by {d:.3f}, SE {se_d:.3f}\nnot separated at n = 5",
                  xy=(0.97, 0.97), xycoords="axes fraction",
                  ha="right", va="top", fontsize=6, color="0.35")

    # ---- b. specificity against network evaluations --------------------------
    for m in order:
        sub = df[df.method == m]
        ax_b.scatter(sub.forward_passes, sub.log_gap, s=9, color=colors[m],
                     alpha=0.75, linewidths=0, label=LABELS[m].replace("\n", " "))
    ax_b.set_xscale("log")
    ax_b.set_xlim(df.forward_passes.min() * 0.55, df.forward_passes.max() * 1.9)
    # Explicit ticks. LogLocator also creates label artists for decades OUTSIDE
    # the view (10^1, 10^2). They are never drawn, but they still report a window
    # extent, and the overlap check reads one of them as colliding with the
    # legend. Pinning the ticks removes the artists instead of explaining them.
    ax_b.set_xticks([1e3, 1e4, 1e5])
    ax_b.set_xticks([], minor=True)
    ax_b.set_xlabel("network evaluations (forward passes)")
    ax_b.set_ylabel("specificity, log gap")
    ax_b.set_title("b   specificity against compute spent", loc="left")
    # The corrected Ledidi arm lifted the gradient points into the lower-right
    # corner, so the legend moves to the empty band between the two compute
    # clusters (~10^3 to 10^4.8 forward passes, where nothing is plotted).
    ax_b.legend(frameon=False, loc="center", handletextpad=0.3,
                borderpad=0.2, labelspacing=0.25)

    # ---- c. mechanism: target against background, with iso-specificity -------
    # Zoom to the occupied region. Starting both axes at 0 spent most of the
    # panel on empty space and pushed the iso-curves away from every point.
    tlo, thi = df.target_mean.min() * 0.90, df.target_mean.max() * 1.06
    blo, bhi = df.background_mean.min() * 0.88, df.background_mean.max() * 1.08
    b_grid = np.linspace(blo, bhi, 200)
    for level in (0.95, 1.05, 1.15):
        # log_gap = ln((T+eps)/(B+eps))  ->  T = (B+eps)*exp(level) - eps
        t_line = (b_grid + EPS) * np.exp(level) - EPS
        keep = (t_line >= tlo) & (t_line <= thi)
        ax_c.plot(b_grid[keep], t_line[keep], color="0.82", lw=0.5, zorder=1)
        if keep.any():
            ax_c.annotate(f"log gap {level:g}" if level == 1.15 else f"{level:g}",
                          xy=(b_grid[keep][-1], t_line[keep][-1]),
                          fontsize=6, color="0.55", ha="right", va="bottom")
    for m in order:
        sub = df[df.method == m]
        ax_c.scatter(sub.background_mean, sub.target_mean, s=9, color=colors[m],
                     alpha=0.8, linewidths=0, zorder=3)
    ax_c.set_xlim(blo, bhi)
    ax_c.set_ylim(tlo, thi)
    # Explicit ticks. Letting MaxNLocator choose put the first x tick label hard
    # against the y tick label in the corner, and its choice can change between
    # draws, so a stale artist survives into the saved file.
    ax_c.set_xticks([0.25, 0.30, 0.35, 0.40, 0.45, 0.50])
    ax_c.set_yticks([0.8, 1.0, 1.2, 1.4, 1.6])
    ax_c.set_xlabel("background activity, mean of 24 tasks")
    ax_c.set_ylabel("target activity (MHB, 16 hpf)")
    ax_c.set_title("c   how the gain was made", loc="left")

    # ---- d. why wall-clock is not a cost axis --------------------------------
    # ONLY the discrete arms. All three spent 60,000 forward passes, so they are
    # exactly iso-compute and any wall-clock difference is hardware. Including
    # the gradient arms would confound card speed with a 60-109x smaller
    # workload -- and would make whichever card happened to host them look fast.
    disc_df = df[df.method.map(FAMILY) == "discrete"].copy()
    assert disc_df.forward_passes.between(59900, 60100).all(), \
        "panel d assumes the discrete arms are iso-compute"
    cards = list(disc_df.groupby("card")["elapsed_s"].mean()
                 .sort_values(ascending=False).index)
    for m in [x for x in order if FAMILY[x] == "discrete"]:
        sub = disc_df[disc_df.method == m]
        xs = [cards.index(c) + rng.uniform(-0.12, 0.12) for c in sub.card]
        ax_d.scatter(xs, sub.elapsed_s / 60, s=11, color=colors[m], alpha=0.8,
                     linewidths=0, label=LABELS[m])
    ax_d.set_xticks(range(len(cards)))
    ax_d.set_xticklabels(cards)
    ax_d.set_xlim(-0.45, len(cards) - 0.55)
    ax_d.set_ylim(0, disc_df.elapsed_s.max() / 60 * 1.18)
    ax_d.set_xlabel("GPU model assigned by the scheduler")
    ax_d.set_ylabel("wall-clock (min)")
    ax_d.set_title("d   equal compute, unequal wall-clock", loc="left")
    ax_d.legend(frameon=False, loc="lower left", handletextpad=0.3,
                borderpad=0.2, labelspacing=0.25)

    # Quantify the confound from the arm that spans two cards most cleanly.
    ism = df[df.method == "ism"]
    slow = ism[ism.card == "a6000"].elapsed_s.mean()
    fast = ism[ism.card == "h100"].elapsed_s.mean()
    ax_d.annotate(f"every point is 60,000 forward passes\n"
                  f"ISM: {slow/60:.0f} min on a6000, {fast/60:.0f} min on h100 "
                  f"({slow/fast:.1f}x)",
                  xy=(0.97, 0.97), xycoords="axes fraction",
                  fontsize=6, color="0.35", ha="right", va="top")

    for ax in (ax_a, ax_b, ax_c, ax_d):
        ax.tick_params(width=0.4)

    save_figure(fig, str(OUT))

    print("\nper-method summary (mean, SD, 95% CI half-width):")
    print(st.round(4).to_string())
    print(f"\ntop two: {LABELS[top]} vs {LABELS[second]} -> "
          f"difference {d:.4f}, SE {se_d:.4f}, t = {d/se_d:.2f}")
    disc = df[df.method.map(FAMILY) == "discrete"].log_gap
    grad = df[df.method.map(FAMILY) == "gradient"].log_gap
    se_fam = np.sqrt(disc.var(ddof=1)/len(disc) + grad.var(ddof=1)/len(grad))
    print(f"discrete (n={len(disc)}) mean {disc.mean():.4f} vs "
          f"gradient (n={len(grad)}) mean {grad.mean():.4f} -> "
          f"difference {disc.mean()-grad.mean():.4f}, SE {se_fam:.4f}, "
          f"t = {(disc.mean()-grad.mean())/se_fam:.2f}")
    print("\ncompute ratio, discrete / gradient forward passes: "
          f"{df[df.method=='ism'].forward_passes.iloc[0] / df[df.method=='fastseqprop_ste'].forward_passes.iloc[0]:.0f}x "
          f"(FastSeqProp), "
          f"{df[df.method=='ism'].forward_passes.iloc[0] / df[df.method=='ledidi'].forward_passes.max():.0f}x (Ledidi)")


if __name__ == "__main__":
    main()
