#!/usr/bin/env python3
"""Render the unified optimizer head-to-head figure for MHB@16hpf (log_gap, seed42).

SUPERSEDED for the manuscript by make_si3_panel.py (SI-3), which ships the budget
ladder alongside these bars as rule R6 requires. Retained as provenance E0.
Two cautions if you read this figure:
  * panel C pairs best-over-trajectory scores with run-total wall-clock -- two
    different operating points. Use SI-3 panel (c) for any cost claim.
  * panel C's "~55x slower" title is a budget confound: wall-clock tracks oracle
    calls, and ISM here was given ~120x more calls than the runner-up.

Styled via the figure-style skill (apply_style + get_palette + save_figure → PNG+PDF
with the figure-style verification harness). 2x2 panels:
  A) final log_gap per method (bars) + ISM seed-spread overlay
  B) convergence vs native optimization step (per-method units)
  C) convergence vs wall-clock time (log x) — comparable cost axis
  D) final target vs background scatter
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# --- figure-style helpers (skill Step 1) ---
_helpers_dirs = [
    Path(__file__).resolve().parents[2] / "vendor" / "figure-style",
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
import pandas as pd  # noqa: E402

# stable colorblind-safe color per method (qualitative palette)
_METHOD_ORDER = ["ISM", "FastSeqProp-STE", "SA", "FastSeqProp-Gumbel", "AdaLead", "Ledidi"]
_PALETTE = get_palette(len(_METHOD_ORDER), "qual")
COLORS = dict(zip(_METHOD_ORDER, _PALETTE))
_DEFAULT = "#777777"


def _color(method: str) -> str:
    return COLORS.get(method, _DEFAULT)


def render(combined: pd.DataFrame, final: pd.DataFrame, out_png: Path, out_pdf=None,
           ism_seed_dist: "pd.DataFrame | None" = None, halt_on_fail: bool = True) -> None:
    final = final.sort_values("final_log_gap", ascending=False).reset_index(drop=True)
    endpoints = final[final["has_trajectory"] == False]  # noqa: E712
    methods = list(final["method"])
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), constrained_layout=True)
    axA, axB = axes[0]
    axC, axD = axes[1]

    # --- A: final log_gap bars (+ ISM seed-spread overlay) ---
    bars = axA.bar(range(len(final)), final["final_log_gap"], color=[_color(m) for m in methods])
    axA.set_xticks(range(len(final)))
    axA.set_xticklabels(methods, rotation=30, ha="right")
    axA.set_xlabel("optimizer")
    axA.set_ylabel("final log_gap = log(t+ε) − log(b+ε), ε=0.1")
    axA.set_title("a. final specificity per optimizer (matched seed42)")
    for rect, v in zip(bars, final["final_log_gap"]):
        axA.text(rect.get_x() + rect.get_width() / 2, v, f"{v:.2f}", ha="center",
                 va="bottom" if v >= 0 else "top")
    axA.axhline(0, color="k", lw=0.4)
    if ism_seed_dist is not None and len(ism_seed_dist) and "ISM" in methods:
        ix = methods.index("ISM")
        ys = ism_seed_dist["final_log_gap"].tolist()
        n = len(ys)
        xs = [ix + (i - (n - 1) / 2) * 0.05 for i in range(n)]
        axA.scatter(xs, ys, s=10, color="black", alpha=0.85, zorder=6)
        axA.plot([ix, ix], [min(ys), max(ys)], color="black", lw=0.8, zorder=5)
        axA.annotate(f"ism across n={n} seeds\n(varied starts): {min(ys):.2f}–{max(ys):.2f}",
                     (ix, max(ys)), ha="center", va="bottom", xytext=(0, 3),
                     textcoords="offset points")

    # --- B: convergence vs native step ---
    if len(combined):
        for method, g in combined.groupby("method"):
            g = g.sort_values("step")
            axB.plot(g["step"], g["log_gap"], color=_color(method), label=method)
    for _, row in endpoints.iterrows():
        axB.axhline(row["final_log_gap"], color=_color(row["method"]), ls="--",
                    label=f"{row['method']} (final)")
    axB.set_xlabel("optimization step (method-native units, not comparable)")
    axB.set_ylabel("log_gap")
    axB.set_title("b. convergence vs native step")
    axB.legend(loc="lower right", frameon=False)

    # --- C: convergence vs wall-clock (comparable cost axis) ---
    if len(combined):
        for method, g in combined.groupby("method"):
            g = g[g["time_s"] > 0].sort_values("time_s")
            axC.plot(g["time_s"], g["log_gap"], color=_color(method), label=method)
    for _, row in endpoints.iterrows():
        axC.scatter([row["wall_s"]], [row["final_log_gap"]], color=_color(row["method"]),
                    marker="*", s=90, zorder=5, label=f"{row['method']} (final)")
    axC.set_xscale("log")
    if len(combined):
        _tmax = max(combined["time_s"].max(), endpoints["wall_s"].max() if len(endpoints) else 0)
        axC.set_xlim(max(combined[combined["time_s"] > 0]["time_s"].min() * 0.6, 1), _tmax * 1.6)
        axC.set_xticks([1e2, 1e3, 1e4])  # meaningful decades; avoids a stray 10^6 tick
    axC.set_xlabel("wall-clock time (s, log scale)")
    axC.set_ylabel("log_gap")
    axC.set_title("c. convergence vs wall-clock (ism best but ~55× slower)")
    axC.legend(loc="lower right", frameon=False)

    # --- D: final target vs background ---
    for _, row in final.iterrows():
        axD.scatter(row["background_mean"], row["target_mean"], s=45, color=_color(row["method"]),
                    label=row["method"])
    lim = max(final["target_mean"].max(), final["background_mean"].max()) * 1.15 + 1e-6
    axD.plot([0, lim], [0, lim], ls=":", color="k", lw=0.6)
    axD.set_xlim(0, lim); axD.set_ylim(0, lim)
    axD.set_xlabel("background mean activity (b)")
    axD.set_ylabel("target mean activity (t)")
    axD.set_title("d. target vs background (above diagonal = specific)")
    axD.legend(loc="upper left", frameon=False)

    fig.suptitle("mhb @ 16hpf · log_gap · seed42 — unified optimizer benchmark", fontsize=8)
    save_figure(fig, str(out_png), dpi=300, halt_on_fail=halt_on_fail)
    plt.close(fig)


def main(argv=None) -> int:
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--combined", default=str(here / "outputs" / "combined_trajectories.csv"))
    ap.add_argument("--final", default=str(here / "outputs" / "final_scores.csv"))
    ap.add_argument("--ism-seeddist", default=str(here / "outputs" / "ism_seed_distribution.csv"))
    ap.add_argument("--out-png", default=str(here / "figures" / "unified_optimizer_mhb.png"))
    args = ap.parse_args(argv)
    combined = pd.read_csv(args.combined) if Path(args.combined).exists() else pd.DataFrame()
    final = pd.read_csv(args.final)
    ism_dist = pd.read_csv(args.ism_seeddist) if Path(args.ism_seeddist).exists() else None
    render(combined, final, Path(args.out_png), ism_seed_dist=ism_dist)
    print(f"wrote {args.out_png} (+ .pdf)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
