#!/usr/bin/env python3
"""Budget-vs-score figure for the MHB matched compute-budget ladder (ISM / SA / AdaLead).

The whole point: in the merged benchmark the three discrete optimizers sat at wildly
different oracle-call budgets (ISM 60k, SA 8k, AdaLead 240). This figure plots best
log_gap vs budget on a log-x axis, so the crossover is visible: AdaLead/SA are more
budget-efficient at low compute, ISM wins only at high budget. The three original
"as-benchmarked" operating points are overlaid as stars.

Styled via the figure-style skill (apply_style + get_palette + save_figure -> PNG + PDF
with the verification harness).
"""
from __future__ import annotations

import sys
from pathlib import Path

# --- figure-style helpers ---
_helpers_dirs = [
    *Path.home().glob(".claude/plugins/marketplaces/*/plugins/figure-style/scripts"),
    *Path.home().glob(".claude/plugins/cache/*/figure-style/*/scripts"),
]
for _d in _helpers_dirs:
    if (_d / "figure_helpers.py").exists():
        sys.path.insert(0, str(_d))
        break
from figure_helpers import apply_style, get_palette, save_figure  # noqa: E402

apply_style()

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
import pandas as pd  # noqa: E402

HERE = Path(__file__).resolve().parent
THEME = HERE.parent

_METHODS = ["ISM", "SA", "AdaLead"]
_PALETTE = get_palette(3, "qual")
COLORS = dict(zip(_METHODS, _PALETTE))
# the three operating points the merged benchmark actually used (per method)
_AS_BENCHMARKED = {"ISM": 60000, "SA": 8000, "AdaLead": 240}


def render(scores: pd.DataFrame, out_png: Path, halt_on_fail: bool = True) -> None:
    # thin ticks for a small figure (harness reads rcParams, not the artist)
    plt.rcParams.update({
        "xtick.major.width": 0.4, "ytick.major.width": 0.4,
        "xtick.minor.width": 0.4, "ytick.minor.width": 0.4,
    })
    fig, ax = plt.subplots(figsize=(6.2, 3.9))
    for m in _METHODS:
        sub = scores[scores["method"] == m].sort_values("budget_calls")
        ax.plot(sub["budget_calls"], sub["log_gap"], color=COLORS[m], lw=1.1, zorder=3)
        ax.scatter(sub["budget_calls"], sub["log_gap"], color=COLORS[m], s=24,
                   edgecolor="white", linewidth=0.4, zorder=4)
        bud = _AS_BENCHMARKED[m]
        star = sub[sub["budget_calls"] == bud]
        if len(star):
            ax.scatter(star["budget_calls"], star["log_gap"], color=COLORS[m], marker="*",
                       s=150, edgecolor="black", linewidth=0.5, zorder=5)

    ax.set_xscale("log")
    ax.tick_params(which="both", width=0.4, length=2.5)
    ax.axhline(0, color="k", lw=0.3, zorder=1)
    ax.set_xlabel("oracle calls (compute budget, log scale)")
    ax.set_ylabel("best log_gap = log(t+ε) − log(b+ε), ε=0.1")
    ax.set_title("specificity vs compute budget — mhb @ 16hpf, seed42")

    method_handles = [Line2D([0], [0], color=COLORS[m], lw=1.4, marker="o",
                             markeredgecolor="white", label=m.lower()) for m in _METHODS]
    marker_handles = [
        Line2D([0], [0], color="0.4", lw=0, marker="*", markersize=10,
               markeredgecolor="black", label="as benchmarked (e0)"),
    ]
    ax.legend(handles=method_handles + marker_handles, frameon=False, loc="lower right")
    save_figure(fig, str(out_png), dpi=300, halt_on_fail=halt_on_fail)
    plt.close(fig)


def main(argv=None) -> int:
    scores = pd.read_csv(THEME / "sequences" / "budget_scores.csv")
    out = THEME / "figures" / "budget_vs_score_mhb.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    render(scores, out)
    print(f"wrote {out} (+ .pdf)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
