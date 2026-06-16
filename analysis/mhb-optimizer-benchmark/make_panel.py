#!/usr/bin/env python3
"""Render the unified optimizer head-to-head figure for MHB@16hpf (log_gap, seed42).

3 panels:
  A) final log_gap per method (bars)        -- the rigorous head-to-head
  B) convergence vs native optimization step -- dynamics (units differ per method)
  C) final target vs background scatter      -- how each method got its specificity

Reads combined_trajectories.csv + final_scores.csv (from harmonize.py).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

# stable, colorblind-friendly palette per method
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


def render(combined: pd.DataFrame, final: pd.DataFrame, out_png: Path, out_pdf: Path) -> None:
    final = final.sort_values("final_log_gap", ascending=False).reset_index(drop=True)
    fig, (axA, axB, axC) = plt.subplots(1, 3, figsize=(16, 4.8))

    # --- Panel A: final log_gap bars ---
    colors = [_color(m) for m in final["method"]]
    bars = axA.bar(range(len(final)), final["final_log_gap"], color=colors)
    axA.set_xticks(range(len(final)))
    axA.set_xticklabels(final["method"], rotation=30, ha="right", fontsize=9)
    axA.set_ylabel("final log_gap  (log(T+ε) − log(B+ε), ε=0.1)")
    axA.set_title("A. Final specificity per optimizer\n(hard-sequence eval — rigorous head-to-head)", fontsize=10)
    for rect, v in zip(bars, final["final_log_gap"]):
        axA.text(rect.get_x() + rect.get_width() / 2, v, f"{v:.2f}",
                 ha="center", va="bottom", fontsize=8)
    axA.axhline(0, color="k", lw=0.6)

    # --- Panel B: convergence vs native step ---
    if len(combined):
        for method, g in combined.groupby("method"):
            g = g.sort_values("step")
            axB.plot(g["step"], g["log_gap"], color=_color(method), label=method, lw=1.6)
    # Ledidi (and any has_trajectory=False) as a dashed endpoint line
    for _, row in final[final["has_trajectory"] == False].iterrows():  # noqa: E712
        axB.axhline(row["final_log_gap"], color=_color(row["method"]),
                    ls="--", lw=1.4, label=f"{row['method']} (final)")
    axB.set_xlabel("optimization step  (method-native units — NOT comparable across methods)")
    axB.set_ylabel("log_gap")
    axB.set_title("B. Convergence dynamics\n(per-method native step; see caption)", fontsize=10)
    axB.legend(fontsize=7, loc="lower right")

    # --- Panel C: final target vs background ---
    for _, row in final.iterrows():
        axC.scatter(row["background_mean"], row["target_mean"], s=70,
                    color=_color(row["method"]), label=row["method"], edgecolor="k", linewidth=0.5)
        axC.annotate(row["method"], (row["background_mean"], row["target_mean"]),
                     fontsize=7, xytext=(4, 4), textcoords="offset points")
    lim = max(final["target_mean"].max(), final["background_mean"].max()) * 1.15 + 1e-6
    axC.plot([0, lim], [0, lim], ls=":", color="k", lw=0.8)  # T=B diagonal
    axC.set_xlim(0, lim); axC.set_ylim(0, lim)
    axC.set_xlabel("background mean activity (B)")
    axC.set_ylabel("target mean activity (T)")
    axC.set_title("C. Target vs background (final)\n(above diagonal = target-specific)", fontsize=10)

    fig.suptitle("MHB @ 16hpf · log_gap · seed42 — unified optimizer benchmark", fontsize=12, y=1.02)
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
    ap.add_argument("--out-png", default=str(here / "figures" / "unified_optimizer_mhb.png"))
    ap.add_argument("--out-pdf", default=str(here / "figures" / "unified_optimizer_mhb.pdf"))
    args = ap.parse_args(argv)
    combined = pd.read_csv(args.combined) if Path(args.combined).exists() else pd.DataFrame()
    final = pd.read_csv(args.final)
    render(combined, final, Path(args.out_png), Path(args.out_pdf))
    print(f"wrote {args.out_png} and {args.out_pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
