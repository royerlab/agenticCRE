#!/usr/bin/env python3
"""Render the unified optimizer head-to-head figure for MHB@16hpf (log_gap, seed42).

2x2 panels:
  A) final log_gap per method (bars)            -- the rigorous head-to-head
  B) convergence vs native optimization step    -- dynamics (units differ per method)
  C) convergence vs WALL-CLOCK time (log x)      -- comparable cost axis (ISM is slowest)
  D) final target vs background scatter          -- how each method got its specificity

Reads combined_trajectories.csv + final_scores.csv (from harmonize.py).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

COLORS = {
    "ISM": "#0072B2",
    "SA": "#E69F00",
    "AdaLead": "#009E73",
    "FastSeqProp-STE": "#D55E00",
    "FastSeqProp-Gumbel": "#CC79A7",
    "Ledidi": "#56B4E9",
}
_DEFAULT = "#777777"


def _color(method: str) -> str:
    return COLORS.get(method, _DEFAULT)


def render(combined: pd.DataFrame, final: pd.DataFrame, out_png: Path, out_pdf: Path,
           ism_seed_dist: "pd.DataFrame | None" = None) -> None:
    final = final.sort_values("final_log_gap", ascending=False).reset_index(drop=True)
    endpoints = final[final["has_trajectory"] == False]  # noqa: E712
    fig, axes = plt.subplots(2, 2, figsize=(14, 9))
    axA, axB = axes[0]
    axC, axD = axes[1]

    # --- A: final log_gap bars ---
    colors = [_color(m) for m in final["method"]]
    bars = axA.bar(range(len(final)), final["final_log_gap"], color=colors)
    axA.set_xticks(range(len(final)))
    axA.set_xticklabels(final["method"], rotation=30, ha="right", fontsize=9)
    axA.set_ylabel("final log_gap  (log(T+ε) − log(B+ε), ε=0.1)")
    axA.set_title("A. Final specificity per optimizer\n(hard-sequence eval — rigorous head-to-head)", fontsize=10)
    for rect, v in zip(bars, final["final_log_gap"]):
        axA.text(rect.get_x() + rect.get_width() / 2, v, f"{v:.2f}", ha="center",
                 va="bottom" if v >= 0 else "top", fontsize=8)
    axA.axhline(0, color="k", lw=0.6)
    # Overlay ISM's seed distribution (varied starts) on the ISM bar: the matched
    # seed42 bar is one start; ISM across seeds reaches higher (and is robust).
    methods = list(final["method"])
    if ism_seed_dist is not None and len(ism_seed_dist) and "ISM" in methods:
        ix = methods.index("ISM")
        ys = ism_seed_dist["final_log_gap"].tolist()
        n = len(ys)
        xs = [ix + (i - (n - 1) / 2) * 0.05 for i in range(n)]
        axA.scatter(xs, ys, s=18, color="black", alpha=0.85, zorder=6)
        axA.plot([ix, ix], [min(ys), max(ys)], color="black", lw=1.0, zorder=5)
        axA.annotate(f"ISM across n={n} seeds\n(varied starts): {min(ys):.2f}–{max(ys):.2f}",
                     (ix, max(ys)), fontsize=6.5, ha="center", va="bottom",
                     xytext=(0, 3), textcoords="offset points")

    # --- B: convergence vs native step ---
    if len(combined):
        for method, g in combined.groupby("method"):
            g = g.sort_values("step")
            axB.plot(g["step"], g["log_gap"], color=_color(method), label=method, lw=1.6)
    for _, row in endpoints.iterrows():
        axB.axhline(row["final_log_gap"], color=_color(row["method"]), ls="--", lw=1.3,
                    label=f"{row['method']} (final)")
    axB.set_xlabel("optimization step  (method-native units — NOT comparable)")
    axB.set_ylabel("log_gap")
    axB.set_title("B. Convergence vs native step\n(per-method units — see panel C for the fair axis)", fontsize=10)
    axB.legend(fontsize=7, loc="lower right")

    # --- C: convergence vs WALL-CLOCK time (the comparable cost axis) ---
    if len(combined):
        for method, g in combined.groupby("method"):
            g = g.sort_values("time_s")
            g = g[g["time_s"] > 0]
            axC.plot(g["time_s"], g["log_gap"], color=_color(method), label=method, lw=1.6)
    for _, row in endpoints.iterrows():
        axC.scatter([row["wall_s"]], [row["final_log_gap"]], color=_color(row["method"]),
                    marker="*", s=150, edgecolor="k", linewidth=0.5, zorder=5,
                    label=f"{row['method']} (final)")
    axC.set_xscale("log")
    axC.set_xlabel("wall-clock time (s, log scale)")
    axC.set_ylabel("log_gap")
    axC.set_title("C. Convergence vs wall-clock\n(comparable cost — ISM best but ~55× slower)", fontsize=10)
    axC.legend(fontsize=7, loc="lower right")

    # --- D: final target vs background ---
    for _, row in final.iterrows():
        axD.scatter(row["background_mean"], row["target_mean"], s=70, color=_color(row["method"]),
                    label=row["method"], edgecolor="k", linewidth=0.5)
        axD.annotate(row["method"], (row["background_mean"], row["target_mean"]),
                     fontsize=7, xytext=(4, 4), textcoords="offset points")
    lim = max(final["target_mean"].max(), final["background_mean"].max()) * 1.15 + 1e-6
    axD.plot([0, lim], [0, lim], ls=":", color="k", lw=0.8)
    axD.set_xlim(0, lim); axD.set_ylim(0, lim)
    axD.set_xlabel("background mean activity (B)")
    axD.set_ylabel("target mean activity (T)")
    axD.set_title("D. Target vs background (final)\n(above diagonal = target-specific)", fontsize=10)

    fig.suptitle("MHB @ 16hpf · log_gap · seed42 — unified optimizer benchmark", fontsize=13, y=1.0)
    fig.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_png, dpi=200, bbox_inches="tight")
    fig.savefig(out_pdf, bbox_inches="tight")
    plt.close(fig)


def main(argv=None) -> int:
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--combined", default=str(here / "outputs" / "combined_trajectories.csv"))
    ap.add_argument("--final", default=str(here / "outputs" / "final_scores.csv"))
    ap.add_argument("--ism-seeddist", default=str(here / "outputs" / "ism_seed_distribution.csv"))
    ap.add_argument("--out-png", default=str(here / "figures" / "unified_optimizer_mhb.png"))
    ap.add_argument("--out-pdf", default=str(here / "figures" / "unified_optimizer_mhb.pdf"))
    args = ap.parse_args(argv)
    combined = pd.read_csv(args.combined) if Path(args.combined).exists() else pd.DataFrame()
    final = pd.read_csv(args.final)
    ism_dist = pd.read_csv(args.ism_seeddist) if Path(args.ism_seeddist).exists() else None
    render(combined, final, Path(args.out_png), Path(args.out_pdf), ism_seed_dist=ism_dist)
    print(f"wrote {args.out_png} and {args.out_pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
