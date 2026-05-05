#!/usr/bin/env python3
"""MHB-grammar motif scoring for DanioCell-designed sequences.

Adapts the scoring function from pareto-master-mhb worktree
(`scripts/pareto_master_mhb/05_mhb_grammar_scan.py`).

Score formula:
    mhb_score = sum(w_i * count_i for MHB-positive TFs)
              - sum(w_j * count_j for MHB-anti TFs)

Positive: PAX (3.0), MEIS/PKNOX (2.0), HES/BHLH (2.0), LEF/TCF (1.5),
          BARH (1.5), LHX/ISL (1.0), POU (1.0), SOX (1.0), IRX (1.0)
Anti: HOX/CDX (2.0), GATA (1.5), RHOX/GFI (1.0), IRF/NFK/REL (1.0)

Applies to all 10 key DanioCell sequences (4 cell-type-only +
3 joint temporal + 3 baseline-normalized).
"""

import json, os, re, sys, warnings
warnings.filterwarnings("ignore", category=FutureWarning)
from grelu.interpret.motifs import scan_sequences
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

matplotlib.rcParams.update(matplotlib.rcParamsDefault)
matplotlib.rcParams['font.family'] = 'Arial'
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42

RESULTS = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell"
MEME = "/home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/grelu/resources/meme/jaspar_2024_consensus.meme"
OUT_DIR = f"{RESULTS}/figures/mhb_grammar_score"
os.makedirs(OUT_DIR, exist_ok=True)

# ─── MHB-grammar pattern dictionary (verbatim from pareto-master-mhb) ───
MHB_POSITIVE = [
    ("PAX",       re.compile(r"^PAX|^NPAS_PAX|^PAX_PHOX2", re.I), 3.0),
    ("MEIS_PKNOX", re.compile(r"^MEIS|^PKNOX",             re.I), 2.0),
    ("HES_BHLH",  re.compile(r"^HES|^BHLHE|^HEY|^NEUROD",  re.I), 2.0),
    ("LEF_TCF",   re.compile(r"^LEF|^TCF",                 re.I), 1.5),
    ("BARHL",     re.compile(r"^BARH",                     re.I), 1.5),
    ("LHX_ISL",   re.compile(r"^LHX|^ISL",                 re.I), 1.0),
    ("POU",       re.compile(r"^POU",                      re.I), 1.0),
    ("SOX",       re.compile(r"^SOX|^DMRT_SOX",            re.I), 1.0),
    ("IRX",       re.compile(r"^IRX",                      re.I), 1.0),
]

MHB_ANTI = [
    ("HOX",       re.compile(r"^HOX|^CDX|HOX[A-D]",        re.I), 2.0),
    ("GATA",      re.compile(r"^GATA",                     re.I), 1.5),
    ("RHOX_GFI",  re.compile(r"^RHOX|^GFI",                re.I), 1.0),
    ("IRF_NFKB",  re.compile(r"^IRF|^NFK|^REL",            re.I), 1.0),
]

SCHEME_COLORS = {
    "Cell-type only (λ=0)":    "#888888",
    "Joint temporal (λ=0.1)":  "#1f77b4",
    "Baseline-norm (λ=0.3)":   "#d62728",
}


def parse_tf(motif_id):
    parts = motif_id.split(":")
    return parts[1] if len(parts) >= 2 else motif_id


def classify_hit(tf_name):
    if not isinstance(tf_name, str):
        return ("other", 0.0)
    for label, pat, w in MHB_POSITIVE:
        if pat.search(tf_name):
            return (label, +w)
    for label, pat, w in MHB_ANTI:
        if pat.search(tf_name):
            return (label, -w)
    return ("other", 0.0)


def score_hits(hits):
    """Per-sequence MHB grammar score + per-bucket counts."""
    if len(hits) == 0:
        return {"mhb_score": 0.0, "n_positive": 0, "n_anti": 0, "n_total": 0}, {}

    classified = hits["tf_name"].apply(classify_hit)
    hits = hits.copy()
    hits["bucket"] = [c[0] for c in classified]
    hits["weight"] = [c[1] for c in classified]

    summary = {
        "n_total": len(hits),
        "mhb_score": float(hits["weight"].sum()),
        "n_positive": int((hits["weight"] > 0).sum()),
        "n_anti": int((hits["weight"] < 0).sum()),
    }
    bucket_counts = hits.groupby("bucket")["weight"].count().to_dict()
    return summary, bucket_counts


def load_key_sequences():
    """Load all 10 key DanioCell sequences."""
    sequences = []
    sources = [
        ("Cell-type only (λ=0)", "mhb_temporal/tp_{tp}", ["14-21", "24-34", "48-58", "72-82"]),
        ("Joint temporal (λ=0.1)", "temporal_objective/tp_{tp}_lambda_0.1", ["14-21", "48-58", "72-82"]),
        ("Baseline-norm (λ=0.3)", "baseline_normalized/tp_{tp}_lambda_0.3", ["14-21", "48-58", "72-82"]),
    ]
    for scheme, tmpl, tps in sources:
        for tp in tps:
            f = f"{RESULTS}/{tmpl.format(tp=tp)}/summary.json"
            if os.path.exists(f):
                d = json.load(open(f))
                seq_id = f"{scheme.split()[0].lower()}_{tp}"
                if "Joint" in scheme:
                    seq_id = f"joint_{tp}"
                elif "Baseline" in scheme:
                    seq_id = f"baseline_{tp}"
                else:
                    seq_id = f"celltype_{tp}"
                sequences.append({
                    "id": seq_id,
                    "scheme": scheme,
                    "timepoint": tp,
                    "seq": d["best_sequence"],
                    "log_gap": d["best_score"],
                    "target_mean": d["target_mean"],
                    "background_mean": d["background_mean"],
                })
    return sequences


def main():
    print("Loading key sequences...", flush=True)
    sequences = load_key_sequences()
    print(f"  {len(sequences)} sequences loaded\n")

    # Run FIMO and score
    rows = []
    bucket_records = []
    for s in sequences:
        hits = scan_sequences(
            seqs=[s["seq"]], motifs=MEME, seq_ids=[s["id"]], pthresh=0.001
        )
        if len(hits) > 0:
            hits["tf_name"] = hits["motif"].apply(parse_tf)
        summary, buckets = score_hits(hits)

        row = {**s, **summary}
        row.pop("seq")  # keep CSV clean; full seq is in summary.json
        rows.append(row)

        for bucket, count in buckets.items():
            bucket_records.append({
                "id": s["id"],
                "scheme": s["scheme"],
                "timepoint": s["timepoint"],
                "bucket": bucket,
                "count": int(count),
            })

    df = pd.DataFrame(rows).sort_values("mhb_score", ascending=False)
    df.to_csv(f"{OUT_DIR}/mhb_grammar_scores.csv", index=False)

    bucket_df = pd.DataFrame(bucket_records)
    bucket_df.to_csv(f"{OUT_DIR}/bucket_counts.csv", index=False)

    # Print summary table
    print("=" * 100)
    print("MHB-GRAMMAR SCORES (DanioCell-designed sequences)")
    print("=" * 100)
    print(f"{'ID':<18s} {'Scheme':<25s} {'TP':>6s} {'log_gap':>8s} {'mhb_score':>10s} {'n_pos':>6s} {'n_anti':>6s} {'n_total':>7s}")
    print("-" * 100)
    for _, r in df.iterrows():
        print(f"{r['id']:<18s} {r['scheme']:<25s} {r['timepoint']:>6s} "
              f"{r['log_gap']:>8.3f} {r['mhb_score']:>10.2f} "
              f"{r['n_positive']:>6d} {r['n_anti']:>6d} {r['n_total']:>7d}")

    # ── Bucket breakdown ──
    print("\nPer-bucket motif counts (MHB-positive families in green; anti in red):")
    pivot = bucket_df.pivot_table(index="id", columns="bucket",
                                   values="count", aggfunc="sum", fill_value=0)
    pos_buckets = [b[0] for b in MHB_POSITIVE]
    anti_buckets = [b[0] for b in MHB_ANTI]
    cols_present = [c for c in pos_buckets + anti_buckets + ["other"] if c in pivot.columns]
    pivot = pivot[cols_present]
    # reorder rows by score
    pivot = pivot.reindex(df["id"].values)
    print(pivot.to_string())
    pivot.to_csv(f"{OUT_DIR}/bucket_count_matrix.csv")

    # ── Ranking plot ──
    fig, ax = plt.subplots(figsize=(11, 6))
    df_plot = df.iloc[::-1]  # invert so highest at top
    y = np.arange(len(df_plot))
    colors = [SCHEME_COLORS[s] for s in df_plot["scheme"]]
    bars = ax.barh(y, df_plot["mhb_score"], color=colors, edgecolor="white", height=0.75)
    ax.set_yticks(y)
    ax.set_yticklabels([f"{r['id']} ({r['timepoint']})" for _, r in df_plot.iterrows()], fontsize=9)
    ax.set_xlabel("MHB-grammar score (positive − anti, weighted)", fontsize=10)
    ax.axvline(0, color="black", linewidth=0.7)
    ax.set_title("MHB-Grammar Score for DanioCell-Designed Enhancers\n"
                 "(adapted from pareto-master-mhb scoring)",
                 fontsize=11, fontweight="bold", loc="left")

    # Annotate with log_gap and n_positive/n_anti
    for yi, (_, r) in zip(y, df_plot.iterrows()):
        x_text = r["mhb_score"] + (0.2 if r["mhb_score"] >= 0 else -0.2)
        ha = "left" if r["mhb_score"] >= 0 else "right"
        ax.text(x_text, yi,
                f"  lg={r['log_gap']:.2f}  +{r['n_positive']}/-{r['n_anti']}",
                fontsize=8, va="center", ha=ha)

    handles = [Patch(color=c, label=s) for s, c in SCHEME_COLORS.items()]
    ax.legend(handles=handles, loc="lower right", fontsize=8, frameon=False)
    ax.grid(axis="x", alpha=0.2)
    plt.tight_layout()
    fig.savefig(f"{OUT_DIR}/mhb_grammar_ranking.png", dpi=300, bbox_inches="tight")
    fig.savefig(f"{OUT_DIR}/mhb_grammar_ranking.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved: {OUT_DIR}/mhb_grammar_ranking.{{png,pdf}}")

    # ── Scatter: log_gap vs mhb_score ──
    fig, ax = plt.subplots(figsize=(8, 6))
    for scheme, color in SCHEME_COLORS.items():
        sub = df[df["scheme"] == scheme]
        ax.scatter(sub["log_gap"], sub["mhb_score"], s=120, color=color,
                   edgecolors="black", linewidths=0.6, label=scheme, zorder=3)
        for _, r in sub.iterrows():
            ax.annotate(r["timepoint"], (r["log_gap"], r["mhb_score"]),
                        xytext=(5, 3), textcoords="offset points", fontsize=8)
    ax.axhline(0, color="black", linewidth=0.5, linestyle="--", alpha=0.5)
    ax.set_xlabel("log-gap (cell-type specificity)", fontsize=11)
    ax.set_ylabel("MHB-grammar score", fontsize=11)
    ax.set_title("Cell-type Specificity vs MHB-Grammar Score", fontsize=12, fontweight="bold")
    ax.legend(fontsize=9, loc="best")
    ax.grid(True, alpha=0.2)
    plt.tight_layout()
    fig.savefig(f"{OUT_DIR}/scatter_loggap_vs_mhb_score.png", dpi=300, bbox_inches="tight")
    fig.savefig(f"{OUT_DIR}/scatter_loggap_vs_mhb_score.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {OUT_DIR}/scatter_loggap_vs_mhb_score.{{png,pdf}}")
    print(f"\nAll outputs at: {OUT_DIR}/")


if __name__ == "__main__":
    main()
