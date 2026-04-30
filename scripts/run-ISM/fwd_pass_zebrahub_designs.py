import json, sys, os, csv, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ISM-design-daniocell/src")

RESULTS = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/ISM-design-daniocell"
FIGS = f"{RESULTS}/figures"
CKPT = ("/hpc/scratch/group.data.science/yang-joon.kim/daniodecima-daniocell/experiments/"
        "daniocell_experiments_20260406_114453/"
        "pretrained_decima-human_rep0_lr3e-05_seed42/version_0")
EBFP = ("ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGCGACGTAAAC"
        "GGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAGCTGACCCTGAAGTTCATCT"
        "GCACCACCGGCAAGCTGCCCGTGCCCTGGCCCACACTAGTGACCACCCTGTCCCACGGCGTGCAGTGCTTCAG"
        "CCGCTACCCCGACCACATGAAGCAGCACGACTTCTTCAAGTCCGCCATGCCCGAAGGCTACGTCCAGGAGCGC"
        "ACCATCTTCTTCAAGGACGACGGCAACTACAAGACCCGCGCCGAGGTGAAGTTCGAGGGCGACACCCTGGTGA"
        "ACCGCATCGAGCTGAAGGGCATCGACTTCAAGGAGGACGGCAACATCCTGGGGCACAAGCTCGAGTACAACTT"
        "CAACAGCCACAACGTCTATATCATGGCCGACAAGCAGAAGAACGGCATCAAGGCCAACTTCAAGATCCGCCACA"
        "ATATTGAGGACGGCAGCGTGCAGCTCGCCGACCACTACCAGCAGAACACCCCCATCGGCGACGGCCCCGTGCTG"
        "CTGCCCGACAACCACTACCTGAGCACCCAGTCCGCCCTGAGCAAAGACCCCAACGAGAAGCGCGATCACATGGT"
        "CCTGCTGGAGTTCGTGACCGCCGCCGGCATCACTCACGGCATGGACGAGCTGTACAAG")

ALL_TPS = ["3-4","5-6","7-9","10-12","14-21","24-34","36-46",
           "48-58","60-70","72-82","84-94","96-106","108-118","120"]

# Load sequences from both directories
dirs = [
    ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-mhb", "mhb"),
    ("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/seed-exploration-midbrain_hindbrain_boundary-extended-seeds", "ext"),
]

sequences = {}
for base, label in dirs:
    for entry in sorted(os.listdir(base)):
        entry_dir = os.path.join(base, entry)
        if not os.path.isdir(entry_dir): continue
        csvs = [f for f in os.listdir(entry_dir) if f.endswith('.csv')]
        if not csvs: continue
        with open(os.path.join(entry_dir, csvs[0])) as f:
            rows = list(csv.DictReader(f))
        if not rows: continue
        seq = rows[-1].get("Current_Element", "")
        score = float(rows[-1].get("Specificity", 0))
        if seq and len(seq) == 200:
            sequences[f"{label}_{entry}"] = {"seq": seq, "score": score, "n_rounds": len(rows)}

print(f"Loaded {len(sequences)} Zebrahub-designed MHB sequences")

# Load DanioCell model
print("Loading DanioCell model...", flush=True)
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
tools = ZebrafishDecimaTools(checkpoint_dir=CKPT, genome="GRCz11",
    tss_location=("4", 29480218), window_size=524288, tss_offset=163840, device="cuda")
tools._load_model()
task_df = tools.task_df
ct_col = "identity.super"
tp_col = "stage.group"

# Load baseline
baseline = json.load(open(f"{RESULTS}/baseline_mhb_temporal.json"))
baseline_by_tp = baseline["baseline_by_timepoint"]

# Forward pass for all 16 sequences
print(f"Running {len(sequences)} forward passes...", flush=True)
records = []
for name, info in sequences.items():
    preds = tools.predict_activity(info["seq"], cargo_seq=EBFP)
    for tp in ALL_TPS:
        mhb_mask = (task_df[ct_col] == "midbrain-hindbrain boundary") & (task_df[tp_col] == tp)
        bg_mask = (task_df[ct_col] != "midbrain-hindbrain boundary") & (task_df[tp_col] == tp)
        if mhb_mask.sum() == 0: continue
        mhb_expr = float(preds[task_df[mhb_mask].index.values].mean())
        bg_expr = float(preds[task_df[bg_mask].index.values].mean()) if bg_mask.sum() > 0 else 0
        bl = baseline_by_tp.get(tp, {}).get("mhb_mean", 0.1)
        fold = mhb_expr / bl if bl > 0.001 else 0
        records.append({"name": name, "zebrahub_score": info["score"],
                       "timepoint": tp, "mhb_expr": mhb_expr, "bg_mean": bg_expr,
                       "fold_over_baseline": fold})

df = pd.DataFrame(records)
df.to_csv(f"{FIGS}/zebrahub_designs_daniocell_predictions.csv", index=False)
print(f"Saved CSV: {len(df)} rows")

# Print summary table
tp_idx = {tp: i for i, tp in enumerate(ALL_TPS)}
print("\n" + "=" * 120)
print("ZEBRAHUB-DESIGNED MHB SEQUENCES → DANIOCELL TEMPORAL PROFILES")
print("=" * 120)
show_tps = ["14-21", "24-34", "36-46", "48-58", "60-70", "72-82", "96-106", "120"]
print(f"  {'Name':<45s} {'ZB score':>8s}", "".join(f" {t:>7s}" for t in show_tps))

for name in sorted(sequences.keys(), key=lambda n: -sequences[n]["score"]):
    sub = df[df["name"] == name]
    vals = {r["timepoint"]: r["mhb_expr"] for _, r in sub.iterrows()}
    line = f"  {name:<45s} {sequences[name]['score']:>8.3f}"
    for t in show_tps:
        line += f" {vals.get(t, 0):>7.2f}"
    print(line)

# Find peak timepoint for each sequence
print("\nPEAK TIMEPOINT PER SEQUENCE:")
for name in sorted(sequences.keys(), key=lambda n: -sequences[n]["score"]):
    sub = df[df["name"] == name]
    peak_row = sub.loc[sub["mhb_expr"].idxmax()]
    print(f"  {name:<45s} peak={peak_row['timepoint']} ({peak_row['mhb_expr']:.2f})")

# FIGURE: All 16 temporal profiles
print("\nGenerating figure...", flush=True)
fig, ax = plt.subplots(figsize=(14, 7))

# Color by score quartile
scores = sorted([v["score"] for v in sequences.values()])
q25, q50, q75 = np.percentile(scores, [25, 50, 75])

for name in sorted(sequences.keys(), key=lambda n: -sequences[n]["score"]):
    sub = df[df["name"] == name].copy()
    sub["tp_idx"] = sub["timepoint"].map(tp_idx)
    sub = sub.sort_values("tp_idx")
    s = sequences[name]["score"]
    if s >= q75:
        color, alpha, lw = "#d62728", 0.9, 2.0
    elif s >= q50:
        color, alpha, lw = "#ff7f0e", 0.7, 1.5
    elif s >= q25:
        color, alpha, lw = "#2ca02c", 0.5, 1.2
    else:
        color, alpha, lw = "#1f77b4", 0.4, 1.0
    short = name.replace("mhb_", "").replace("ext_", "").replace("random_", "r").replace("endogenous_", "e_")
    ax.plot(sub["tp_idx"], sub["mhb_expr"], "-o", color=color, alpha=alpha,
            linewidth=lw, markersize=3, label=f"{short} ({s:.2f})")

ax.set_xticks(range(len(ALL_TPS)))
ax.set_xticklabels(ALL_TPS, rotation=45, ha="right")
ax.set_xlabel("Developmental Stage (hpf)", fontsize=11)
ax.set_ylabel("Predicted MHB Expression (DanioCell)", fontsize=11)
ax.set_title("16 Zebrahub-Designed MHB Enhancers → DanioCell Temporal Profiles\n"
             "(red=top quartile score, orange=2nd, green=3rd, blue=bottom)", fontsize=12, fontweight="bold")
ax.legend(fontsize=6, ncol=2, loc="upper right")
ax.grid(True, alpha=0.2)
plt.tight_layout()
for ext in ["png", "pdf"]:
    fig.savefig(f"{FIGS}/zebrahub_designs_daniocell_temporal.{ext}", dpi=300, bbox_inches="tight")
plt.close()
print("Saved zebrahub_designs_daniocell_temporal.png/pdf")
print("\nDone!")
