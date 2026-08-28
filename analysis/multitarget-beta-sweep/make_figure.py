#!/usr/bin/env python3
"""Figure: min(T_k) and balance against soft-min beta, one line per difficulty.

Reads outputs/results.csv (written by collect.py). Four panels:

  a  min(T_k) vs beta. The primary readout: does raising beta rescue the weak
     target? One line per difficulty level, and the shared start sequence's
     min_T drawn as a dashed floor so a sweep that never moved can be seen as
     such rather than read as a beta effect.
  b  balance = min(T_k)/max(T_k) vs beta. Separates a rebalancing between
     targets from a global lift.
  c  max(B) over the off-target heads vs beta. The cost side.
  d  the soft-min score vs beta, GREYED and labelled as not comparable across
     arms. It is drawn only to show that its ordering is an artifact of beta.

Panels a-c share the beta axis; the hard-min arm is plotted at the right end and
tick-labelled "hard" because it has no finite beta.

    make_figure.py [--results CSV] [--out PNG]
"""
from __future__ import annotations

import argparse
import json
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
matplotlib.rcParams["svg.fonttype"] = "none"
matplotlib.rcParams["figure.autolayout"] = False

import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
LADDER = ["1", "2", "4", "6", "10", "20", "hard"]
LEVEL_LABEL = {
    "easy": "EASY  neural tube + spinal cord neural tube",
    "moderate": "MODERATE  notochord + myotome",
    "hard": "HARD  notochord + heart",
    "k3": "K=3  notochord + myotome + heart",
}
LEVELS = ["easy", "moderate", "hard", "k3"]
DEFAULT_BETA = "6"


def _xy(g: pd.DataFrame, col: str):
    """Ladder positions and values, in ladder order, skipping absent arms."""
    xs, ys = [], []
    for i, b in enumerate(LADDER):
        row = g[g.beta_label == b]
        if row.empty or pd.isna(row.iloc[0][col]):
            continue
        xs.append(i)
        ys.append(float(row.iloc[0][col]))
    return np.array(xs), np.array(ys)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", default=str(HERE / "outputs" / "results.csv"))
    ap.add_argument("--verdict", default=str(HERE / "outputs" / "verdict.json"))
    ap.add_argument("--out", default=str(HERE / "figures" / "beta_sweep.png"))
    args = ap.parse_args(argv)

    df = pd.read_csv(args.results)
    grid = df[df.start_index == 0]
    verdict = {}
    if Path(args.verdict).exists():
        verdict = json.loads(Path(args.verdict).read_text())
    beta_star = (verdict.get("plateau") or {}).get("beta_star")

    colors = get_palette(4)
    color = dict(zip(LEVELS, colors))
    markers = {"easy": "o", "moderate": "s", "hard": "^", "k3": "D"}

    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.6))
    (ax_a, ax_b), (ax_c, ax_d) = axes

    panels = [
        (ax_a, "min_T", "min$_k$ $T_k$  (predicted activity)", "a"),
        (ax_b, "balance", "balance  min$_k T_k$ / max$_k T_k$", "b"),
        (ax_c, "max_B", "max$(B)$ over off-target heads", "c"),
        (ax_d, "softmin_best_score", "soft-min score  (NOT comparable)", "d"),
    ]

    for ax, col, ylabel, tag in panels:
        for level in LEVELS:
            g = grid[grid.level == level]
            if g.empty:
                continue
            xs, ys = _xy(g, col)
            if len(xs) == 0:
                continue
            ax.plot(xs, ys, marker=markers[level], ms=4, lw=1.4,
                    color="0.62" if tag == "d" else color[level],
                    label=LEVEL_LABEL[level] if tag == "a" else None,
                    zorder=3)
        # Start-sequence floor: the value every arm began from.
        if col in ("min_T", "balance", "max_B"):
            start_col = {"min_T": "start_min_T", "balance": "start_balance",
                         "max_B": "start_max_B"}[col]
            for level in LEVELS:
                g = grid[grid.level == level]
                if g.empty:
                    continue
                v = float(g.iloc[0][start_col])
                ax.axhline(v, color=color[level], lw=0.7, ls=(0, (3, 3)),
                           alpha=0.55, zorder=1)
        # Replication points on the primary panel. Without them the reader sees
        # a jagged single-start ladder and reads its argmax as a result; the
        # across-start spread at the three replicated betas is what says how much
        # of that jaggedness is start-to-start noise.
        if tag == "a":
            rep = df[df.level == "hard"]
            first = True
            for i, b in enumerate(LADDER):
                vals = rep[rep.beta_label == b]["min_T"].tolist()
                if len(vals) < 2:
                    continue
                lo, hi = min(vals), max(vals)
                ax.plot([i, i], [lo, hi], lw=1.1, color=color["hard"],
                        alpha=0.9, zorder=2, solid_capstyle="butt",
                        label="HARD, range over starts s0/s1/s2" if first else None)
                ax.plot([i] * len(vals), vals, marker="_", ms=7, lw=0, mew=1.1,
                        color=color["hard"], alpha=0.9, zorder=4)
                first = False
        ax.set_xticks(range(len(LADDER)))
        ax.set_xticklabels(LADDER)
        ax.set_xlabel(r"soft-min sharpness $\beta$")
        ax.set_ylabel(ylabel)
        ax.text(-0.16, 1.04, tag, transform=ax.transAxes,
                fontweight="bold", va="bottom", ha="left")
        if DEFAULT_BETA in LADDER:
            ax.axvline(LADDER.index(DEFAULT_BETA), color="0.75", lw=0.8,
                       ls=":", zorder=0)
        if beta_star in LADDER and tag in ("a", "b"):
            ax.axvline(LADDER.index(beta_star), color="#333333", lw=0.9,
                       ls="-", alpha=0.5, zorder=0)

    ax_d.set_title("ranking arms on this axis would rank $\\beta$, not the design",
                   fontsize=6, color="0.35", pad=3)

    handles, labels = ax_a.get_legend_handles_labels()
    extra_note = (
        f"dotted: shipped default $\\beta$={DEFAULT_BETA}"
        + (f"    solid: measured $\\beta^*$={beta_star}" if beta_star else "")
        + "    dashed horizontals: shared start sequence"
    )
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False,
               fontsize=6, bbox_to_anchor=(0.5, 0.005))
    fig.text(0.5, 0.085, extra_note, ha="center", fontsize=5.5, color="0.35")
    fig.suptitle(
        "Multi-target soft-min $\\beta$ against outcomes it does not optimize\n"
        "Zebrahub Decima, 16 hpf, log_gap, real reporter scaffold "
        "(pIGLET14a + beta-globin minP + mNeonGreen), shared 200 bp start",
        fontsize=7.5, y=0.995,
    )
    fig.subplots_adjust(left=0.095, right=0.985, top=0.86, bottom=0.205,
                        hspace=0.42, wspace=0.30)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    save_figure(fig, str(out))
    print(f"wrote {out} (+ .pdf)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
