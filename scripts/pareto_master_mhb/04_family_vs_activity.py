#!/usr/bin/env python3
"""Cross-reference TF-family motif content of the top-5 candidates against
their predicted MHB activity / specificity.

Question: do candidates with high target activity (T) carry more motifs from
families known to drive MHB identity (HD/Pax/Otx/En/bHLH)? Do they avoid
posterior identity families (HOX, NK)?

Inputs:  analysis/pareto_master_mhb/motif_scan/motif_hits_per_sequence.csv
         analysis/pareto_master_mhb/motif_scan/motif_enrichment.csv
         analysis/pareto_master_mhb/metrics.csv

Outputs: analysis/pareto_master_mhb/motif_family/
           family_count_heatmap.{png,pdf}     family x candidate matrix,
                                              with T / log_gap below x-axis
           family_count_matrix.csv            tidy table of the matrix
           family_enrichment_pooled.csv       per-family enrichment vs
                                              shuffled background (pooled
                                              across all 5 designed seqs)
"""

from __future__ import annotations

import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HITS_CSV    = Path("analysis/pareto_master_mhb/motif_scan/motif_hits_per_sequence.csv")
ENRICH_CSV  = Path("analysis/pareto_master_mhb/motif_scan/motif_enrichment.csv")
METRICS_CSV = Path("analysis/pareto_master_mhb/metrics.csv")
OUT_DIR     = Path("analysis/pareto_master_mhb/motif_family")


# Same family classifier used in the motif map plots (lifted from
# rank_synthetic_enhancers.py + extras for JASPAR2024 names).
TF_FAMILY_PATTERNS = [
    ("PAX",   re.compile(r"^PAX",   re.I)),
    ("SOX",   re.compile(r"^SOX",   re.I)),
    ("FOX",   re.compile(r"^FOX",   re.I)),
    ("HOX",   re.compile(r"^HOX|^HX[A-D]", re.I)),
    ("GATA",  re.compile(r"^GATA",  re.I)),
    ("TBX",   re.compile(r"^TBX|^T(BR|BX)|^TBR", re.I)),
    ("OTX",   re.compile(r"^OTX",   re.I)),
    ("EN",    re.compile(r"^EN[12]", re.I)),
    ("ETV",   re.compile(r"^ETV|^ETS|^FLI|^ELK", re.I)),
    ("KLF",   re.compile(r"^KLF|^SP[1-9]",  re.I)),
    ("NK",    re.compile(r"^NKX|^NK\d",     re.I)),
    ("MYC",   re.compile(r"^MYC|^MAX",      re.I)),
    ("ZF",    re.compile(r"^Z[NF]\d|^ZNF|^ZN\d|^ZBT", re.I)),
    ("HD",    re.compile(r"^DLX|^MSX|^EMX|^IRX|^LMX|^DBX|^GBX|^LHX|^POU|^DMBX|^OTX|^BARH|^MEIS|^PKNOX|^ISL|^RHOX|^MSANTD", re.I)),
    ("bHLH",  re.compile(r"^MYO[DG]?|^ASCL|^NEUROD|^TWIST|^HAND|^TAL|^MYF|^HER|^HEY|^E2F|^ARNT|^HIF", re.I)),
    ("HMG",   re.compile(r"^TCF|^LEF",      re.I)),
    ("RFX",   re.compile(r"^RFX",           re.I)),
    ("NR",    re.compile(r"^NR\d|^RAR|^RXR|^THR|^ESR|^GR|^PPAR|^HNF",   re.I)),
    ("IRF",   re.compile(r"^IRF",           re.I)),
    ("NFKB",  re.compile(r"^NFK|^REL",      re.I)),
    ("CREB",  re.compile(r"^CREB|^ATF|^JUN|^FOS|^MAF|^NRL", re.I)),
]
# MHB-relevant families (highlighted in plot)
MHB_RELEVANT = {"PAX", "OTX", "EN", "HD", "bHLH", "SOX", "FOX", "HMG"}
# Posterior identity / non-neural families that should ideally be ABSENT in
# a clean MHB driver (HOX, GATA, NK = cardiac, IRF = immune).
ANTI_MHB = {"HOX", "GATA", "NK", "IRF", "NFKB"}


def tf_family(tf_name: str) -> str:
    if not isinstance(tf_name, str):
        return "other"
    for fam, pat in TF_FAMILY_PATTERNS:
        if pat.match(tf_name):
            return fam
    return "other"


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    hits = pd.read_csv(HITS_CSV)
    enrich = pd.read_csv(ENRICH_CSV)
    metrics = pd.read_csv(METRICS_CSV)

    hits["family"] = hits["tf_name"].apply(tf_family)

    # 1. Per-sequence family count matrix (rows=family, cols=seq_id).
    counts = (
        hits.groupby(["family", "sequence"])
        .size()
        .unstack(fill_value=0)
    )
    # Keep MHB-relevant + ANTI_MHB families always; drop other rare ones.
    keep = (
        list(MHB_RELEVANT) + list(ANTI_MHB)
        + [f for f in counts.index if f not in MHB_RELEVANT
           and f not in ANTI_MHB and counts.loc[f].sum() >= 5]
    )
    keep = [f for f in keep if f in counts.index]
    counts = counts.loc[keep]
    # Order columns by descending target_mean.
    metrics_idx = metrics.set_index("seq_id")
    seq_order = metrics_idx.loc[counts.columns, "target_mean"] \
        .sort_values(ascending=False).index.tolist()
    counts = counts[seq_order]

    counts.to_csv(OUT_DIR / "family_count_matrix.csv")

    # 2. Pooled-across-designed-sequences family enrichment (Fisher pooled).
    # motif_enrichment.csv is per-motif; aggregate to family by averaging
    # fold_enrichment weighted by n_designed_with, and reporting the best
    # FDR per family.
    fam_enrich = (
        enrich.assign(family=enrich["tf_name"].apply(tf_family))
        .groupby("family")
        .agg(
            n_motifs_in_family=("motif", "count"),
            n_significant=("significant", "sum"),
            best_fold_enrichment=("fold_enrichment", "max"),
            best_fdr=("fdr", "min"),
            mean_designed_rate=("designed_rate", "mean"),
            mean_background_rate=("background_rate", "mean"),
        )
        .sort_values("best_fold_enrichment", ascending=False)
    )
    fam_enrich.to_csv(OUT_DIR / "family_enrichment_pooled.csv")

    # 3. Heatmap with annotation row.
    fig, (ax_heat, ax_meta) = plt.subplots(
        2, 1, figsize=(1.6 * len(counts.columns) + 4, 0.4 * len(counts) + 3.5),
        gridspec_kw={"height_ratios": [len(counts), 1.5], "hspace": 0.05},
        sharex=True,
    )

    im = ax_heat.imshow(counts.values, aspect="auto", cmap="YlGnBu",
                        interpolation="nearest")
    ax_heat.set_yticks(range(len(counts)))
    # Bold MHB-relevant families, italic+grey for ANTI_MHB.
    yticklabels = []
    for fam in counts.index:
        if fam in MHB_RELEVANT:
            yticklabels.append(f"$\\bf{{{fam}}}$")
        elif fam in ANTI_MHB:
            yticklabels.append(f"$\\it{{{fam}}}$")
        else:
            yticklabels.append(fam)
    ax_heat.set_yticklabels(yticklabels, fontsize=9)
    ax_heat.set_xticks(range(len(counts.columns)))
    ax_heat.set_xticklabels([])

    # Annotate cells with counts.
    for i in range(counts.shape[0]):
        for j in range(counts.shape[1]):
            v = int(counts.iat[i, j])
            if v > 0:
                ax_heat.text(j, i, str(v), ha="center", va="center",
                             fontsize=7, color="black" if v < counts.values.max() * 0.55
                             else "white")
    cb = fig.colorbar(im, ax=ax_heat, fraction=0.025, pad=0.01,
                      label="motif hits")
    ax_heat.set_title(
        "TF family motif counts per top-5 Pareto candidate\n"
        "(bold = MHB-relevant families, italic = posterior/non-neural)",
        fontsize=11, loc="left",
    )

    # Bottom panel: target / bg / log_gap as a small bar chart.
    target = metrics_idx.loc[counts.columns, "target_mean"].values
    log_gap = metrics_idx.loc[counts.columns, "log_gap"].values
    x = np.arange(len(counts.columns))
    width = 0.4

    ax_meta.bar(x - width/2, target, width, color="#1f77b4",
                edgecolor="white", label="target (MHB activity)")
    ax_meta.bar(x + width/2, log_gap, width, color="#d62728",
                edgecolor="white", label="log_gap (specificity)")
    ax_meta.set_xticks(x)
    ax_meta.set_xticklabels(counts.columns, rotation=30, ha="right",
                            fontsize=9)
    ax_meta.set_ylabel("metric value", fontsize=9)
    ax_meta.legend(loc="upper right", fontsize=8, frameon=False)
    ax_meta.spines["top"].set_visible(False)
    ax_meta.spines["right"].set_visible(False)

    plt.tight_layout()
    fig.savefig(OUT_DIR / "family_count_heatmap.png",
                dpi=300, bbox_inches="tight")
    fig.savefig(OUT_DIR / "family_count_heatmap.pdf",
                bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {OUT_DIR}/family_count_heatmap.{{png,pdf}}")

    # 4. Quick stdout summary.
    print("\n=== Per-candidate family hit counts (sorted by target_mean) ===")
    print(counts.to_string())
    print("\n=== Top-10 enriched families (pooled FDR) ===")
    print(fam_enrich.head(10).to_string())

    # 5. Spearman correlation of family count vs target / log_gap.
    print("\n=== Family-count correlations vs target_mean / log_gap ===")
    rho_rows = []
    for fam in counts.index:
        cnts = counts.loc[fam].values
        rho_t = pd.Series(cnts).corr(pd.Series(target), method="spearman")
        rho_lg = pd.Series(cnts).corr(pd.Series(log_gap), method="spearman")
        rho_rows.append({"family": fam, "rho_target": rho_t,
                         "rho_log_gap": rho_lg, "total_hits": int(cnts.sum())})
    rho_df = pd.DataFrame(rho_rows).sort_values("rho_target",
                                                ascending=False)
    rho_df.to_csv(OUT_DIR / "family_metric_correlations.csv", index=False)
    print(rho_df.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
