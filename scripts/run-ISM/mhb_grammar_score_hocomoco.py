#!/usr/bin/env python3
"""MHB-grammar scoring v2 — HOCOMOCO v12 + presence-focused scoring.

Improvements over the JASPAR2024 version:

1. **HOCOMOCO v12** has the canonical MHB drivers that JASPAR2024 lacks:
   - OTX1, OTX2 — midbrain master regulator
   - EN1, EN2 (as HEN1, HEN2) — Engrailed, MHB master
   - GBX1, GBX2 — MHB position initiator
   - LMX1A, LMX1B — MHB maintenance
   - DMBX1 — dorsal midbrain
   - PAX2, PAX5, PAX6, PAX8 — direct MHB drivers
   Plus richer coverage for HES (7), MEIS (7), LHX (14), SOX (34).

2. **Two-component score** instead of positive-minus-anti:
   - `mhb_positive_score`: weighted sum of canonical MHB drivers (presence reward)
   - `mhb_warning_count`: count of motifs that suggest non-MHB lineages
   These are reported separately rather than subtracted, because absence of
   a motif in JASPAR2024 doesn't mean the TF doesn't bind — the database is
   incomplete. A high warning count is informative but not necessarily
   disqualifying.

3. **Tiered weights** based on biological evidence strength:
   - Tier 1 (canonical MHB drivers, w=4.0): EN, OTX, GBX, LMX, PAX2/5/8, DMBX
   - Tier 2 (MHB cofactors, w=2.0): HES, MEIS/PKNOX, BHLHE, BARHL, NEUROD
   - Tier 3 (neural-friendly, w=1.0): SOX, POU, LEF/TCF, IRX, LHX, ISL
   - Warnings (no penalty, just count): HOX (posterior), GATA (blood/mesoderm)

Inputs: same 10 DanioCell sequences + 16 Zebrahub sequences.
"""

import os, csv, json, re, sys, warnings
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
HOCOMOCO = "/home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/grelu/resources/meme/H12CORE_meme_format.meme"
OUT_DIR = f"{RESULTS}/figures/mhb_grammar_hocomoco"
os.makedirs(OUT_DIR, exist_ok=True)

# ── Tiered MHB grammar (HOCOMOCO TF names) ──
# HOCOMOCO motif name format: <TFNAME>.H12CORE.X.X.X — we parse to TFNAME

# Tier 1: Canonical MHB drivers — direct regulators with strong literature
TIER1_DRIVERS = [
    ("OTX",       re.compile(r"^OTX[12]?$",                 re.I), 4.0),  # midbrain master
    ("EN_HEN",    re.compile(r"^H?EN[12]$",                 re.I), 4.0),  # Engrailed (HOCOMOCO uses HEN1/HEN2)
    ("GBX",       re.compile(r"^GBX[12]?$",                 re.I), 4.0),  # MHB position
    ("LMX",       re.compile(r"^LMX1[AB]?$",                re.I), 4.0),  # maintenance
    ("DMBX",      re.compile(r"^DMBX1?$",                   re.I), 4.0),  # dorsal midbrain
    ("PAX2_5_8",  re.compile(r"^PAX[258]$",                 re.I), 4.0),  # canonical MHB PAX
]

# Tier 2: MHB cofactors and signaling — supporting role
TIER2_COFACTORS = [
    ("HES",       re.compile(r"^HES[YR]?[0-9]*$|^HEY[0-9L]*$", re.I), 2.0),  # Notch targets
    ("MEIS_PKNOX", re.compile(r"^MEIS[0-9]*$|^PKNOX[0-9]*$",   re.I), 2.0),
    ("BHLHE_NEUROD", re.compile(r"^BHLH[A-Z0-9]*$|^NEUROD[0-9]*$|^ASCL[0-9]*$", re.I), 2.0),
    ("BARHL",     re.compile(r"^BARH?L?[0-9]*$",            re.I), 2.0),
    ("PAX_OTHER", re.compile(r"^PAX[136]$",                 re.I), 1.5),  # PAX6 etc. — neural but not MHB-specific
]

# Tier 3: Neural-friendly TFs
TIER3_NEURAL = [
    ("SOX",       re.compile(r"^SOX[0-9]+$|^DMRT[0-9]*$",   re.I), 1.0),
    ("POU",       re.compile(r"^POU[0-9][A-Z]?[0-9]*$",     re.I), 1.0),
    ("LEF_TCF",   re.compile(r"^LEF[12]?$|^TCF[0-9]+[LE]?[0-9]*$", re.I), 1.0),  # Wnt
    ("IRX",       re.compile(r"^IRX[0-9]*$",                re.I), 1.0),
    ("LHX_ISL",   re.compile(r"^LHX[0-9]+$|^ISL[12]?$",     re.I), 1.0),
    ("FOXA_FOXB", re.compile(r"^FOX[AB][0-9]*$",            re.I), 0.5),
]

# Warnings: presence is informative but NOT subtracted from score
WARNING_PATTERNS = [
    ("HOX_posterior", re.compile(r"^HOX[A-D]?[0-9]+$|^CDX[0-9]*$", re.I)),  # rhombomere boundary
    ("GATA_blood",    re.compile(r"^GATA[0-9]+$",                  re.I)),
    ("MYOD_muscle",   re.compile(r"^MYOD[0-9]*$|^MYOG[0-9]*$|^MYF[0-9]*$", re.I)),
    ("HNF_endoderm",  re.compile(r"^HNF[0-9][A-Z]*$|^FOXA[0-9]*$",  re.I)),
]


def parse_tf_hocomoco(motif_id):
    """HOCOMOCO format: TFNAME.H12CORE.X.X.X → TFNAME"""
    return motif_id.split(".")[0]


def classify_hit(tf_name):
    """Returns (tier_label, weight, is_warning)."""
    if not isinstance(tf_name, str):
        return ("other", 0.0, False)
    for label, pat, w in TIER1_DRIVERS:
        if pat.search(tf_name):
            return (f"T1:{label}", w, False)
    for label, pat, w in TIER2_COFACTORS:
        if pat.search(tf_name):
            return (f"T2:{label}", w, False)
    for label, pat, w in TIER3_NEURAL:
        if pat.search(tf_name):
            return (f"T3:{label}", w, False)
    for label, pat in WARNING_PATTERNS:
        if pat.search(tf_name):
            return (f"W:{label}", 0.0, True)
    return ("other", 0.0, False)


def score_hits(hits):
    if len(hits) == 0:
        return {
            "mhb_score": 0.0, "tier1": 0, "tier2": 0, "tier3": 0,
            "warnings": 0, "n_total": 0,
        }, {}, []
    classified = hits["tf_name"].apply(classify_hit)
    df = hits.copy()
    df["bucket"] = [c[0] for c in classified]
    df["weight"] = [c[1] for c in classified]
    df["is_warning"] = [c[2] for c in classified]

    summary = {
        "n_total": len(df),
        "mhb_score": float(df["weight"].sum()),
        "tier1": int(df["bucket"].str.startswith("T1:").sum()),
        "tier2": int(df["bucket"].str.startswith("T2:").sum()),
        "tier3": int(df["bucket"].str.startswith("T3:").sum()),
        "warnings": int(df["is_warning"].sum()),
    }
    bucket_counts = df.groupby("bucket")["weight"].count().to_dict()
    # Per-TF presence (deduped) for column reporting
    tier1_tfs = sorted(df.loc[df["bucket"].str.startswith("T1:"), "tf_name"].unique())
    return summary, bucket_counts, tier1_tfs


def load_daniocell_sequences():
    sources = [
        ("Cell-type only (λ=0)", "mhb_temporal/tp_{tp}", ["14-21", "24-34", "48-58", "72-82"]),
        ("Joint temporal (λ=0.1)", "temporal_objective/tp_{tp}_lambda_0.1", ["14-21", "48-58", "72-82"]),
        ("Baseline-norm (λ=0.3)", "baseline_normalized/tp_{tp}_lambda_0.3", ["14-21", "48-58", "72-82"]),
    ]
    seqs = []
    for scheme, tmpl, tps in sources:
        for tp in tps:
            f = f"{RESULTS}/{tmpl.format(tp=tp)}/summary.json"
            if os.path.exists(f):
                d = json.load(open(f))
                if "Joint" in scheme:
                    sid = f"DC_joint_{tp}"
                elif "Baseline" in scheme:
                    sid = f"DC_baseline_{tp}"
                else:
                    sid = f"DC_celltype_{tp}"
                seqs.append({
                    "id": sid, "source": "DanioCell", "scheme": scheme,
                    "timepoint": tp, "seq": d["best_sequence"],
                    "log_gap": d["best_score"], "target_mean": d["target_mean"],
                    "background_mean": d["background_mean"],
                })
    return seqs


def load_zebrahub_sequences():
    dirs = [
        ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-mhb", "mhb"),
        ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds", "ext"),
    ]
    seqs = []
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
            if seq and len(seq) == 200:
                short = entry.replace("random_", "r").replace("endogenous_", "e_")
                seqs.append({
                    "id": f"ZB_{short}", "source": "Zebrahub",
                    "scheme": "Zebrahub ISM (16hpf)", "timepoint": "16hpf",
                    "seq": seq,
                    "log_gap": float(rows[-1].get("Specificity", 0)),
                    "target_mean": float(rows[-1].get("Target_Mean", 0)),
                    "background_mean": float(rows[-1].get("Background_Mean", 0)),
                })
    return seqs


def main():
    print("Loading sequences...", flush=True)
    sequences = load_daniocell_sequences() + load_zebrahub_sequences()
    print(f"  {len(sequences)} total ({len(load_daniocell_sequences())} DanioCell + {len(load_zebrahub_sequences())} Zebrahub)\n")

    print("Running FIMO with HOCOMOCO v12...", flush=True)
    rows = []
    bucket_records = []
    for s in sequences:
        hits = scan_sequences(seqs=[s["seq"]], motifs=HOCOMOCO, seq_ids=[s["id"]], pthresh=0.001)
        if len(hits) > 0:
            hits["tf_name"] = hits["motif"].apply(parse_tf_hocomoco)
        summary, buckets, tier1_tfs = score_hits(hits)
        row = {**s, **summary, "tier1_tfs": ", ".join(tier1_tfs)}
        row.pop("seq")
        rows.append(row)
        for b, c in buckets.items():
            bucket_records.append({"id": s["id"], "source": s["source"],
                                   "bucket": b, "count": int(c)})

    df = pd.DataFrame(rows).sort_values("mhb_score", ascending=False)
    df.to_csv(f"{OUT_DIR}/mhb_grammar_hocomoco_scores.csv", index=False)
    pd.DataFrame(bucket_records).to_csv(f"{OUT_DIR}/bucket_counts.csv", index=False)

    # Summary table
    print("=" * 120)
    print("MHB-GRAMMAR SCORE — HOCOMOCO v12 (presence-focused, tiered)")
    print("=" * 120)
    print(f"{'ID':<22s} {'Source':<11s} {'TP':>6s} {'log_gap':>7s} {'T':>6s} {'score':>7s} {'T1':>3s} {'T2':>3s} {'T3':>3s} {'warn':>5s}  Tier-1 TFs present")
    print("-" * 120)
    for _, r in df.iterrows():
        t1 = r['tier1_tfs'][:40] + "..." if len(r['tier1_tfs']) > 40 else r['tier1_tfs']
        print(f"{r['id']:<22s} {r['source']:<11s} {r['timepoint']:>6s} "
              f"{r['log_gap']:>7.2f} {r['target_mean']:>6.2f} {r['mhb_score']:>7.1f} "
              f"{r['tier1']:>3d} {r['tier2']:>3d} {r['tier3']:>3d} {r['warnings']:>5d}  {t1}")

    # Correlation
    corr = df[["log_gap", "mhb_score"]].corr().iloc[0, 1]
    print(f"\nlog_gap vs HOCOMOCO mhb_score Pearson r: {corr:.3f}")

    # Top sequences with tier-1 hits
    has_tier1 = df[df["tier1"] > 0]
    print(f"\n{len(has_tier1)}/{len(df)} sequences contain at least one canonical MHB driver (Tier-1)")
    if len(has_tier1) > 0:
        print("Tier-1 hits per sequence:")
        for _, r in has_tier1.iterrows():
            print(f"  {r['id']:<22s} ({r['source']}, log_gap={r['log_gap']:.2f}): {r['tier1_tfs']}")

    # ── Bar chart ──
    fig, ax = plt.subplots(figsize=(13, max(6, 0.35 * len(df))))
    df_plot = df.iloc[::-1]
    y = np.arange(len(df_plot))

    # Stacked bar by tier
    t1_w, t2_w, t3_w = 4.0, 2.0, 1.0
    t1 = df_plot["tier1"] * t1_w
    t2 = df_plot["tier2"] * t2_w
    t3 = df_plot["tier3"] * t3_w
    ax.barh(y, t1, color="#1b9e77", label=f"Tier 1: canonical MHB drivers (w={t1_w})", height=0.75)
    ax.barh(y, t2, left=t1, color="#7570b3", label=f"Tier 2: cofactors (w={t2_w})", height=0.75)
    ax.barh(y, t3, left=t1 + t2, color="#a6cee3", label=f"Tier 3: neural-friendly (w={t3_w})", height=0.75)

    ax.set_yticks(y)
    ax.set_yticklabels(df_plot["id"], fontsize=8)
    ax.set_xlabel("MHB-grammar score (HOCOMOCO v12, presence-only, tiered)", fontsize=10)
    ax.set_title("MHB-Grammar Score (HOCOMOCO v12) — DanioCell + Zebrahub\n"
                 "Anti-motifs reported as warnings (count), not subtracted",
                 fontsize=11, fontweight="bold", loc="left")

    for yi, (_, r) in zip(y, df_plot.iterrows()):
        warn_label = f" ⚠{r['warnings']}" if r['warnings'] > 0 else ""
        ax.text(r["mhb_score"] + 0.3, yi,
                f"  lg={r['log_gap']:.2f}  T={r['target_mean']:.1f}{warn_label}",
                fontsize=7, va="center")

    ax.legend(fontsize=8, loc="lower right", frameon=True)
    ax.grid(axis="x", alpha=0.2)
    plt.tight_layout()
    fig.savefig(f"{OUT_DIR}/mhb_grammar_hocomoco_ranking.png", dpi=300, bbox_inches="tight")
    fig.savefig(f"{OUT_DIR}/mhb_grammar_hocomoco_ranking.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"\nSaved: {OUT_DIR}/mhb_grammar_hocomoco_ranking.{{png,pdf}}")

    # ── Scatter: log_gap vs MHB-grammar (HOCOMOCO) ──
    fig, ax = plt.subplots(figsize=(10, 7))
    src_colors = {"DanioCell": "#1f77b4", "Zebrahub": "#d62728"}
    for src, sub in df.groupby("source"):
        ax.scatter(sub["log_gap"], sub["mhb_score"],
                   c=[src_colors[src]] * len(sub),
                   s=140, edgecolors="black", linewidths=0.6,
                   label=src, zorder=3, alpha=0.8)
    # Annotate sequences with tier1 > 0
    for _, r in df.iterrows():
        if r["tier1"] > 0:
            ax.annotate(f"{r['id']}\n[{r['tier1_tfs']}]",
                        (r["log_gap"], r["mhb_score"]),
                        xytext=(7, 4), textcoords="offset points", fontsize=6.5)
    ax.set_xlabel("log-gap (cell-type specificity)", fontsize=10)
    ax.set_ylabel("HOCOMOCO MHB-grammar score (tiered, presence-only)", fontsize=10)
    ax.set_title(f"log-gap vs HOCOMOCO MHB-Grammar Score (Pearson r = {corr:.3f})\n"
                 "Annotated sequences contain canonical MHB drivers (OTX/EN/GBX/LMX/DMBX/PAX2-5-8)",
                 fontsize=11, fontweight="bold")
    ax.legend(fontsize=10, loc="upper left")
    ax.grid(True, alpha=0.2)
    plt.tight_layout()
    fig.savefig(f"{OUT_DIR}/scatter_loggap_vs_hocomoco_grammar.png", dpi=300, bbox_inches="tight")
    fig.savefig(f"{OUT_DIR}/scatter_loggap_vs_hocomoco_grammar.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {OUT_DIR}/scatter_loggap_vs_hocomoco_grammar.{{png,pdf}}")


if __name__ == "__main__":
    main()
