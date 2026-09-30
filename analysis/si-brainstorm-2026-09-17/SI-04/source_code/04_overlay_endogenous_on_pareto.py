"""Overlay the biologist's endogenous candidates on the Pareto MHB scatter.

Loads:
  - The existing master Pareto MHB metrics (146 ISM / AutoDesign / ISM-locus
    candidates scored on Zebrahub Decima) at analysis/pareto_master_mhb/metrics.csv.
  - The 14 biologist endogenous candidates scored on the SAME Zebrahub Decima at
    analysis/biologist_peaks_distal_mhb/zebrahub_decima_validation/decima_candidates_daniocell.csv.

Emits a 1x2 scatter (simple_gap | log_gap × target_mean) overlaying the
endogenous candidates as a new colour, with the 4 DanioCell-Pareto-optimal
endogenous picks ringed and labelled.

Outputs:
  - analysis/biologist_peaks_distal_mhb/figures/overlay_pareto_endogenous.{png,pdf}
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


EPS = 0.1
REPO_ROOT = Path(__file__).resolve().parents[2]
PARETO_METRICS = REPO_ROOT / "analysis" / "pareto_master_mhb" / "metrics.csv"
ENDO_METRICS = (
    REPO_ROOT
    / "analysis"
    / "biologist_peaks_distal_mhb"
    / "zebrahub_decima_validation"
    / "decima_candidates_daniocell.csv"
)
OUT_DIR = REPO_ROOT / "analysis" / "biologist_peaks_distal_mhb" / "figures"

# Highlight the 4 DanioCell-Pareto-optimal endogenous picks (from the
# earlier DanioCell validation: above-median target AND log_gap).
DANIOCELL_PARETO_PICKS = {
    "mhb_16hpf_enh_009",   # pax2a distal — DanioCell winner
    "mhb_16hpf_prom_010",  # wnt1 promoter
    "mhb_16hpf_enh_008",   # pax2a distal
    "mhb_16hpf_prom_014",  # her5 promoter
}

SCHEME_COLOURS = {
    "AutoDesign":          "#1f77b4",
    "ISM":                 "#ff7f0e",
    "ISM-pareto-sweep":    "#d62728",
    "ISM-locus":           "#2ca02c",
    "Biologist-endogenous": "#9467bd",  # new — purple
}

LOCUS_MARKERS = {
    "MHB_default": "o",
    "pIGLET14a":   "s",
    "pIGLET24b":   "^",
    "endogenous":  "D",  # diamond for the endogenous panel
}


def pareto_indices(xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    n = len(xs)
    keep = np.ones(n, dtype=bool)
    for i in range(n):
        if not keep[i]:
            continue
        if ((xs > xs[i]) & (ys > ys[i])).any():
            keep[i] = False
    return np.where(keep)[0]


def load_endogenous() -> pd.DataFrame:
    df = pd.read_csv(ENDO_METRICS)
    df = df.rename(
        columns={
            "candidate_id": "seq_id",
            "decima_target_mean": "target_mean",
            "decima_background_mean": "background_mean",
            "decima_log_gap": "log_gap",
        }
    )
    df["scheme"] = "Biologist-endogenous"
    df["sub_source"] = "peaks_parts_list_v3"
    df["native_locus"] = "endogenous"  # peaks are from their native genomic locus
    df["simple_gap"] = df["target_mean"] - df["background_mean"]
    # Keep a label for highlighting
    df["is_daniocell_pareto"] = df["seq_id"].isin(DANIOCELL_PARETO_PICKS)
    return df[
        [
            "seq_id", "scheme", "sub_source", "native_locus", "target_mean",
            "background_mean", "log_gap", "simple_gap", "anchor_gene",
            "is_daniocell_pareto",
        ]
    ]


def plot_panel(ax, df: pd.DataFrame, x_col: str, x_label: str) -> None:
    # Background scatter: existing Pareto schemes faded, endogenous on top
    plot_order = ["AutoDesign", "ISM-pareto-sweep", "ISM", "ISM-locus", "Biologist-endogenous"]
    for scheme in plot_order:
        sub = df[df["scheme"] == scheme]
        if sub.empty:
            continue
        alpha = 0.35 if scheme != "Biologist-endogenous" else 0.95
        size = 45 if scheme != "Biologist-endogenous" else 90
        for locus, sub2 in sub.groupby("native_locus"):
            ax.scatter(
                sub2[x_col],
                sub2["target_mean"],
                c=SCHEME_COLOURS.get(scheme, "grey"),
                marker=LOCUS_MARKERS.get(locus, "o"),
                s=size,
                alpha=alpha,
                edgecolor="white" if scheme != "Biologist-endogenous" else "black",
                linewidth=0.4 if scheme != "Biologist-endogenous" else 0.8,
                label=(f"{scheme} ({locus})" if locus not in {"MHB_default", "endogenous"}
                       else scheme),
                zorder=4 if scheme == "Biologist-endogenous" else 2,
            )

    # Pareto frontier from existing data only (the historical reference)
    historical = df[df["scheme"] != "Biologist-endogenous"]
    pf_idx = pareto_indices(historical[x_col].values, historical["target_mean"].values)
    pf = historical.iloc[pf_idx].sort_values(x_col)
    ax.plot(
        pf[x_col], pf["target_mean"],
        color="black", linestyle="--", linewidth=0.7, alpha=0.5,
        zorder=3, label="Historical Pareto front",
    )

    # Endogenous-only Pareto frontier (so we can see whether endogenous has
    # its own informative front, possibly below the ISM ceiling)
    endo = df[df["scheme"] == "Biologist-endogenous"]
    if len(endo) >= 2:
        pe_idx = pareto_indices(endo[x_col].values, endo["target_mean"].values)
        pe = endo.iloc[pe_idx].sort_values(x_col)
        ax.plot(
            pe[x_col], pe["target_mean"],
            color=SCHEME_COLOURS["Biologist-endogenous"], linestyle=":",
            linewidth=1.2, alpha=0.85, zorder=4,
            label="Endogenous Pareto front",
        )

    # Highlight + label the 4 DanioCell-Pareto endogenous picks
    picks = df[(df["scheme"] == "Biologist-endogenous") & (df["is_daniocell_pareto"])]
    for _, row in picks.iterrows():
        ax.scatter(
            row[x_col], row["target_mean"],
            s=320, facecolor="none", edgecolor="#d62728",
            linewidth=2.2, zorder=6,
        )
        ax.annotate(
            f'{row["seq_id"].replace("mhb_16hpf_", "")}\n({row["anchor_gene"]})',
            (row[x_col], row["target_mean"]),
            xytext=(7, 6), textcoords="offset points",
            fontsize=7.5, color="#d62728", fontweight="bold",
        )

    ax.set_xlabel(x_label)
    ax.set_ylabel("MHB activity (target_mean)")
    ax.grid(True, linestyle=":", linewidth=0.5, alpha=0.6)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    historical = pd.read_csv(PARETO_METRICS)
    historical["target_mean"] = historical["target_mean"].astype(float)
    historical["background_mean"] = historical["background_mean"].astype(float)
    if "simple_gap" not in historical.columns:
        historical["simple_gap"] = historical["target_mean"] - historical["background_mean"]
    if "log_gap" not in historical.columns:
        historical["log_gap"] = np.log(
            (historical["target_mean"] + EPS) / (historical["background_mean"] + EPS)
        )

    if "anchor_gene" not in historical.columns:
        historical["anchor_gene"] = ""
    historical["is_daniocell_pareto"] = False

    endo = load_endogenous()
    print(f"Loaded {len(historical)} historical Pareto candidates (Zebrahub Decima)")
    print(f"Loaded {len(endo)} biologist endogenous candidates (Zebrahub Decima)")
    print(
        f"  Endogenous T range: [{endo['target_mean'].min():.3f}, "
        f"{endo['target_mean'].max():.3f}]"
    )
    print(
        f"  Historical T range: [{historical['target_mean'].min():.3f}, "
        f"{historical['target_mean'].max():.3f}]"
    )
    print(
        f"  Endogenous log_gap range: [{endo['log_gap'].min():.3f}, "
        f"{endo['log_gap'].max():.3f}]"
    )
    print(
        f"  Historical log_gap range: [{historical['log_gap'].min():.3f}, "
        f"{historical['log_gap'].max():.3f}]"
    )

    # Combine
    cols = [
        "seq_id", "scheme", "sub_source", "native_locus", "target_mean",
        "background_mean", "log_gap", "simple_gap", "anchor_gene",
        "is_daniocell_pareto",
    ]
    if "anchor_gene" not in historical.columns:
        historical["anchor_gene"] = ""
    combined = pd.concat([historical[cols], endo[cols]], ignore_index=True)

    fig, axes = plt.subplots(1, 2, figsize=(14, 6), sharey=True)
    plot_panel(axes[0], combined, "simple_gap", "simple gap (target − background)")
    plot_panel(axes[1], combined, "log_gap", f"log gap   log((T+{EPS})/(B+{EPS}))")

    # Single combined legend
    handles, labels = [], []
    for ax in axes:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels:
                handles.append(h)
                labels.append(l)

    fig.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, 1.04),
        ncol=4,
        frameon=False,
        fontsize=9,
    )
    fig.suptitle(
        "MHB design panel — biologist endogenous candidates overlaid on the "
        "ISM/AutoDesign Pareto master scatter (Zebrahub Decima, 16hpf)",
        fontsize=11,
        y=1.10,
    )
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.99))

    png_path = OUT_DIR / "overlay_pareto_endogenous.png"
    pdf_path = OUT_DIR / "overlay_pareto_endogenous.pdf"
    fig.savefig(png_path, dpi=170, bbox_inches="tight")
    fig.savefig(pdf_path, bbox_inches="tight")
    print(f"\nWrote {png_path}")
    print(f"Wrote {pdf_path}")

    # Companion zoom plot on the endogenous cluster
    fig2, axes2 = plt.subplots(1, 2, figsize=(14, 6), sharey=True)
    near_endo = combined[
        (combined["target_mean"] <= 0.4)
        & (combined["log_gap"] >= -1.0)
        & (combined["log_gap"] <= 0.5)
    ]
    print(f"Zoom: showing {len(near_endo)} candidates "
          f"(target_mean ≤ 0.4 ∩ log_gap ∈ [-1.0, 0.5])")
    plot_panel(axes2[0], near_endo, "simple_gap", "simple gap (target − background)")
    plot_panel(axes2[1], near_endo, "log_gap", f"log gap   log((T+{EPS})/(B+{EPS}))")
    for ax in axes2:
        for _, row in near_endo[near_endo["scheme"] == "Biologist-endogenous"].iterrows():
            ax.annotate(
                row["seq_id"].replace("mhb_16hpf_", ""),
                (row["log_gap"] if ax is axes2[1] else row["simple_gap"],
                 row["target_mean"]),
                xytext=(4, -8), textcoords="offset points",
                fontsize=6.5, color="#5e3c99", alpha=0.85,
            )
    fig2.suptitle(
        "MHB design panel — zoom on the endogenous cluster (target ≤ 0.4)",
        fontsize=11, y=1.10,
    )
    handles2, labels2 = [], []
    for ax in axes2:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels2:
                handles2.append(h)
                labels2.append(l)
    fig2.legend(
        handles2, labels2, loc="upper center", bbox_to_anchor=(0.5, 1.04),
        ncol=4, frameon=False, fontsize=9,
    )
    fig2.tight_layout(rect=(0.0, 0.0, 1.0, 0.99))
    zoom_png = OUT_DIR / "overlay_pareto_endogenous_zoom.png"
    zoom_pdf = OUT_DIR / "overlay_pareto_endogenous_zoom.pdf"
    fig2.savefig(zoom_png, dpi=170, bbox_inches="tight")
    fig2.savefig(zoom_pdf, bbox_inches="tight")
    print(f"Wrote {zoom_png}")
    print(f"Wrote {zoom_pdf}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
