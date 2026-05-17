#!/usr/bin/env python3
"""Apply MHB-grammar scoring to 16 Zebrahub-designed MHB sequences.

Reuses the same scoring scheme as `mhb_grammar_score.py` (which adapted
from pareto-master-mhb). Compares Zebrahub designs (16hpf-only target)
to DanioCell designs (timepoint-aware) on the same biological metric.
"""

import os, csv, re, warnings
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
OUT_DIR = f"{RESULTS}/figures/mhb_grammar_score_zebrahub"
os.makedirs(OUT_DIR, exist_ok=True)

# Same MHB grammar dictionary as mhb_grammar_score.py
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
    if len(hits) == 0:
        return {"mhb_score": 0.0, "n_positive": 0, "n_anti": 0, "n_total": 0}
    classified = hits["tf_name"].apply(classify_hit)
    weights = pd.Series([c[1] for c in classified])
    return {
        "n_total": len(hits),
        "mhb_score": float(weights.sum()),
        "n_positive": int((weights > 0).sum()),
        "n_anti": int((weights < 0).sum()),
    }


def load_zebrahub_sequences():
    dirs = [
        ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-mhb", "mhb"),
        ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds", "ext"),
    ]
    sequences = []
    for base, label in dirs:
        for entry in sorted(os.listdir(base)):
            entry_dir = os.path.join(base, entry)
            if not os.path.isdir(entry_dir):
                continue
            csvs = [f for f in os.listdir(entry_dir) if f.endswith('.csv')]
            if not csvs:
                continue
            with open(os.path.join(entry_dir, csvs[0])) as f:
                rows = list(csv.DictReader(f))
            if not rows:
                continue
            seq = rows[-1].get("Current_Element", "")
            score = float(rows[-1].get("Specificity", 0))
            t = float(rows[-1].get("Target_Mean", 0))
            b = float(rows[-1].get("Background_Mean", 0))
            if seq and len(seq) == 200:
                short = entry.replace("random_", "r").replace("endogenous_", "e_")
                sequences.append({
                    "id": short,
                    "seq": seq,
                    "log_gap": score,
                    "target_mean": t,
                    "background_mean": b,
                })
    return sequences


def main():
    print("Loading 16 Zebrahub-designed MHB sequences...", flush=True)
    sequences = load_zebrahub_sequences()
    print(f"  {len(sequences)} sequences loaded\n")

    rows = []
    for s in sequences:
        hits = scan_sequences(seqs=[s["seq"]], motifs=MEME, seq_ids=[s["id"]], pthresh=0.001)
        if len(hits) > 0:
            hits["tf_name"] = hits["motif"].apply(parse_tf)
        summary = score_hits(hits)
        rows.append({**s, **summary})

    df = pd.DataFrame(rows).drop(columns=["seq"]).sort_values("mhb_score", ascending=False)
    df.to_csv(f"{OUT_DIR}/zebrahub_grammar_scores.csv", index=False)

    # Summary table
    print("=" * 100)
    print("ZEBRAHUB-DESIGNED MHB SEQUENCES — MHB-Grammar Scores")
    print("=" * 100)
    print(f"{'ID':<25s} {'log_gap':>8s} {'T':>7s} {'B':>7s} {'mhb_score':>10s} {'n_pos':>6s} {'n_anti':>6s}")
    print("-" * 100)
    for _, r in df.iterrows():
        print(f"{r['id']:<25s} {r['log_gap']:>8.3f} {r['target_mean']:>7.3f} {r['background_mean']:>7.3f} "
              f"{r['mhb_score']:>10.2f} {r['n_positive']:>6d} {r['n_anti']:>6d}")

    # Print correlation
    corr = df[["log_gap", "mhb_score"]].corr().iloc[0, 1]
    print(f"\nlog_gap vs mhb_score correlation (Pearson): {corr:.3f}")

    # ── Bar chart ranking ──
    fig, ax = plt.subplots(figsize=(11, 7))
    df_plot = df.iloc[::-1]
    y = np.arange(len(df_plot))
    colors = ["#1f77b4" if r["mhb_score"] >= 0 else "#d62728" for _, r in df_plot.iterrows()]
    ax.barh(y, df_plot["mhb_score"], color=colors, edgecolor="white", height=0.75)
    ax.set_yticks(y)
    ax.set_yticklabels(df_plot["id"], fontsize=9)
    ax.set_xlabel("MHB-grammar score (positive − anti, weighted)", fontsize=10)
    ax.axvline(0, color="black", linewidth=0.7)
    ax.set_title("Zebrahub-Designed MHB Sequences — MHB-Grammar Score\n"
                 "(scored on JASPAR2024; same rubric as DanioCell candidates)",
                 fontsize=11, fontweight="bold", loc="left")
    for yi, (_, r) in zip(y, df_plot.iterrows()):
        x_text = r["mhb_score"] + 0.2
        ax.text(x_text, yi,
                f"  lg={r['log_gap']:.2f}  T={r['target_mean']:.2f}  +{r['n_positive']}/-{r['n_anti']}",
                fontsize=8, va="center")
    ax.grid(axis="x", alpha=0.2)
    plt.tight_layout()
    fig.savefig(f"{OUT_DIR}/zebrahub_grammar_ranking.png", dpi=300, bbox_inches="tight")
    fig.savefig(f"{OUT_DIR}/zebrahub_grammar_ranking.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved: {OUT_DIR}/zebrahub_grammar_ranking.{{png,pdf}}")

    # ── Scatter: log_gap vs mhb_score ──
    fig, ax = plt.subplots(figsize=(9, 7))
    ax.scatter(df["log_gap"], df["mhb_score"], s=120, color="#1f77b4",
               edgecolors="black", linewidths=0.6, zorder=3)
    for _, r in df.iterrows():
        ax.annotate(r["id"], (r["log_gap"], r["mhb_score"]),
                    xytext=(5, 3), textcoords="offset points", fontsize=7)
    ax.axhline(0, color="black", linewidth=0.5, linestyle="--", alpha=0.5)
    ax.set_xlabel("Zebrahub log-gap (cell-type specificity)", fontsize=10)
    ax.set_ylabel("MHB-grammar score", fontsize=10)
    ax.set_title(f"16 Zebrahub Designs: log-gap vs MHB-Grammar Score\n"
                 f"(Pearson r = {corr:.3f})",
                 fontsize=11, fontweight="bold")
    ax.grid(True, alpha=0.2)
    plt.tight_layout()
    fig.savefig(f"{OUT_DIR}/zebrahub_scatter_loggap_vs_grammar.png", dpi=300, bbox_inches="tight")
    fig.savefig(f"{OUT_DIR}/zebrahub_scatter_loggap_vs_grammar.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {OUT_DIR}/zebrahub_scatter_loggap_vs_grammar.{{png,pdf}}")
    print(f"\nAll outputs at: {OUT_DIR}/")


if __name__ == "__main__":
    main()
