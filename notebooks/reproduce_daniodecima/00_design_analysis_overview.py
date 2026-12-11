# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.1
#   kernelspec:
#     display_name: Python 3 (gReLu)
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Directed Evolution Sequence Design: Analysis & Replication Guide
#
# This notebook analyzes the baseline's directed evolution experiments for designing
# cell-type-specific promoter sequences (200bp) in zebrafish at 16hpf.
#
# **Pipeline summary**: 16 fine-tuned models (4 types x 4 replicates) x 25 cell types
# = 400 jobs. Each job runs greedy single-mutation directed evolution for up to 100 rounds,
# optimizing `target_mean - background_mean` specificity.
#
# **Sections**:
# 1. Log Timeline & Checkpoint Mapping
# 2. Trust Hierarchy & Quality Assessment
# 3. Replication Guide

# %% [markdown]
# This notebook reads logs, checkpoints and design scripts that live on the lab cluster and are not distributed with the repository. It documents an internal baseline run and cannot be reproduced from a clean clone. The paths in the cells below are the ones the run used.

# %% [markdown]
# ---
# ## Section 1: Log Timeline & Checkpoint Mapping

# %%
import os
import re
import glob
import warnings
from pathlib import Path
from datetime import datetime
from collections import defaultdict, Counter

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
from IPython.display import display, Markdown

warnings.filterwarnings("ignore")
sns.set_theme(style="whitegrid", font_scale=1.1)

# Base paths
DESIGN_DIR = Path(
    "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/design"
)
LOGS_DIR = DESIGN_DIR / "logs"
EXPERIMENTS_DIR = Path(
    "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments"
)
RESULTS_DIR = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/reproduce_daniodecima"
)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Reference scripts
SCRIPTS_DIR = Path(
    "/hpc/projects/data.science/yangjoon.kim/step/"
    "decima-applications-main/notebooks/9_design"
)

print(f"Design dir: {DESIGN_DIR}")
print(f"Logs dir: {LOGS_DIR}")
print(f"Results dir: {RESULTS_DIR}")

# %% [markdown]
# ### 1.1 Canonical Model & Cell Type Definitions
#
# These are the exact 16 model directories and 25 cell types from
# `00_submit_evolve_combined.sh`.

# %%
# 16 model directories (from submit script lines 44-65)
MODEL_DIRS = [
    # Human Decima (4)
    f"{EXPERIMENTS_DIR}/decima_experiments_20250618_111138/pretrained_decima-human_rep{i}_lr3e-05_seed42/version_0"
    for i in range(4)
] + [
    # Human Borzoi (4)
    f"{EXPERIMENTS_DIR}/decima_experiments_20250617_225114/pretrained_wandb-human_rep{i}_lr3e-05_seed42/version_0"
    for i in range(4)
] + [
    # Mouse Borzoi (4)
    f"{EXPERIMENTS_DIR}/decima_experiments_20250617_225114/pretrained_wandb-mouse_rep{i}_lr3e-05_seed42/version_0"
    for i in range(4)
] + [
    # Random (4)
    f"{EXPERIMENTS_DIR}/decima_experiments_20250617_225114/random_lr3e-06_seed{s}/version_0"
    for s in [42, 43, 44, 45]
]

MODEL_NAMES = (
    [f"Human_Decima_{i}" for i in range(4)]
    + [f"Human_Borzoi_{i}" for i in range(4)]
    + [f"Mouse_Borzoi_{i}" for i in range(4)]
    + [f"Random_{i}" for i in range(4)]
)

MODEL_TYPE_MAP = {}
for name in MODEL_NAMES:
    prefix = "_".join(name.split("_")[:-1])  # e.g. "Human_Decima"
    MODEL_TYPE_MAP[name] = prefix

CELL_TYPES = [
    "adaxial cell", "brain", "common myeloid progenitor", "ectodermal cell",
    "floor plate", "hatching gland cell", "head mesenchyme", "heart",
    "hematopoietic system", "lateral mesoderm", "lens placode",
    "midbrain hindbrain boundary", "myotome", "neural crest", "neural tube",
    "notochord", "optic vesicle", "otic placode", "paraxial mesoderm",
    "periderm", "pronephros", "somite", "spinal cord neural tube",
    "telencephalon", "trigeminal placode",
]

print(f"Models: {len(MODEL_DIRS)} ({len(set(MODEL_TYPE_MAP.values()))} types)")
print(f"Cell types: {len(CELL_TYPES)}")
print(f"Total jobs: {len(MODEL_DIRS) * len(CELL_TYPES)}")

# %% [markdown]
# ### 1.2 Checkpoint Metadata
#
# Each of the 16 models is a Borzoi architecture fine-tuned on zebrafish
# single-cell data. They differ only in initialization source.

# %%
ckpt_records = []
for mdir, mname in zip(MODEL_DIRS, MODEL_NAMES):
    mtype = MODEL_TYPE_MAP[mname]
    ckpt_glob = glob.glob(os.path.join(mdir, "checkpoints", "*.ckpt"))
    ckpt_file = os.path.basename(ckpt_glob[0]) if ckpt_glob else "not found"

    if mtype == "Human_Decima":
        finetune_date = "2025-06-18"
        pretrain_src = "decima_checkpoints_lal/"
        lr = "3e-05"
    elif mtype == "Human_Borzoi":
        finetune_date = "2025-06-17"
        pretrain_src = "WandB human ENCODE"
        lr = "3e-05"
    elif mtype == "Mouse_Borzoi":
        finetune_date = "2025-06-17"
        pretrain_src = "WandB mouse ENCODE"
        lr = "3e-05"
    else:  # Random
        finetune_date = "2025-06-17"
        pretrain_src = "Random init"
        lr = "3e-06"

    ckpt_records.append({
        "model_name": mname,
        "model_type": mtype,
        "finetune_date": finetune_date,
        "pretrain_source": pretrain_src,
        "learning_rate": lr,
        "checkpoint_file": ckpt_file,
        "model_dir": mdir,
    })

ckpt_df = pd.DataFrame(ckpt_records)
display(ckpt_df[["model_name", "model_type", "finetune_date", "pretrain_source",
                  "learning_rate", "checkpoint_file"]])

# %% [markdown]
# ### 1.3 Parse All SLURM Log Files
#
# Parse every `evolve_design_*.out` log to extract job metadata, model info,
# cell type, exit codes, and final specificity.

# %%
def parse_log_file(out_path):
    """Parse a single SLURM .out log file and return a dict of extracted fields."""
    record = {
        "log_file": os.path.basename(out_path),
        "master_job_id": None,  # Array master ID from filename (%A)
        "task_job_id": None,    # Per-task SLURM_JOB_ID from content
        "array_task_id": None,
        "model_dir": None,
        "model_info": None,
        "target_celltype": None,
        "start_time": None,
        "evolution_exit_code": None,
        "analysis_exit_code": None,
        "final_specificity": None,
        "total_rounds": None,
        "evolved_output": None,
        "analysis_output": None,
        "pipeline_success": False,
        "error_type": None,
    }

    # Extract master job ID and array task ID from filename
    # Pattern: evolve_design_{MASTER_JOB_ID}_{ARRAY_TASK_ID}.out
    fname_match = re.search(r"evolve_design_(\d+)_(\d+)\.out", os.path.basename(out_path))
    if fname_match:
        record["master_job_id"] = fname_match.group(1)
        record["array_task_id"] = int(fname_match.group(2))

    try:
        text = Path(out_path).read_text(errors="replace")
    except Exception:
        return record

    # Parse per-task SLURM_JOB_ID from content (different from master ID)
    m = re.search(r"Job ID: (\d+)", text)
    if m:
        record["task_job_id"] = m.group(1)

    m = re.search(r"Array Task ID: (\d+)", text)
    if m:
        record["array_task_id"] = int(m.group(1))

    m = re.search(r"Model: (/hpc/[^\n]+)", text)
    if m:
        record["model_dir"] = m.group(1).strip()

    m = re.search(r"Target: ([^\n]+)", text)
    if m:
        record["target_celltype"] = m.group(1).strip()

    m = re.search(r"Started at: ([^\n]+)", text)
    if m:
        record["start_time"] = m.group(1).strip()

    m = re.search(r"Evolution exit code: (\d+)", text)
    if m:
        record["evolution_exit_code"] = int(m.group(1))

    m = re.search(r"Analysis exit code: (\d+)", text)
    if m:
        record["analysis_exit_code"] = int(m.group(1))

    m = re.search(r"Final specificity: ([\d.]+)", text)
    if m:
        record["final_specificity"] = float(m.group(1))

    m = re.search(r"Total rounds: (\d+)", text)
    if m:
        record["total_rounds"] = int(m.group(1))

    # Model info from PIPELINE SUMMARY section
    m = re.search(r"PIPELINE SUMMARY\nModel: ([^\n]+)", text)
    if m:
        record["model_info"] = m.group(1).strip()

    # Output paths
    m = re.search(r"Output: (/hpc/[^\n]*evolved_[^\n]*\.csv)", text)
    if m:
        record["evolved_output"] = m.group(1).strip()

    m = re.search(r"Output directory: (/hpc/[^\n]*analysis[^\n]*)", text)
    if m:
        record["analysis_output"] = m.group(1).strip()

    record["pipeline_success"] = "PIPELINE COMPLETED SUCCESSFULLY" in text

    # Check for errors in .err file
    err_path = out_path.replace(".out", ".err")
    if os.path.exists(err_path):
        try:
            err_text = Path(err_path).read_text(errors="replace")
            if "division by 0" in err_text:
                record["error_type"] = "SLURM variable error"
            elif "database disk image is malformed" in err_text:
                record["error_type"] = "SQLite corruption"
            elif "FileNotFoundError" in err_text and "genomepy" in err_text:
                record["error_type"] = "Genomepy cache race"
            elif "weights_only" in err_text or "TensorBoardLogger" in err_text:
                record["error_type"] = "Torch load error"
            elif "Traceback" in err_text:
                record["error_type"] = "Python error"
        except Exception:
            pass

    return record


# Parse all evolve_design logs
log_files = sorted(glob.glob(str(LOGS_DIR / "evolve_design_*.out")))
print(f"Found {len(log_files)} evolve_design log files")

log_records = []
for lf in log_files:
    log_records.append(parse_log_file(lf))

logs_df = pd.DataFrame(log_records)

print(f"Parsed {len(logs_df)} log entries")
print(f"Unique master job IDs: {logs_df['master_job_id'].nunique()}")
print(f"Master job IDs: {sorted(logs_df['master_job_id'].dropna().unique())}")

# %% [markdown]
# ### 1.4 Job-Level Summary

# %%
def job_summary(df):
    """Summarize logs by SLURM master job ID (array master from filename)."""
    records = []
    for job_id, group in df.groupby("master_job_id"):
        n_tasks = len(group)
        n_success = group["pipeline_success"].sum()
        n_evol_ok = (group["evolution_exit_code"] == 0).sum()

        # Get date from first task start_time
        first_start = group["start_time"].dropna().iloc[0] if group["start_time"].notna().any() else "Unknown"

        # Model types used
        models = group["model_info"].dropna().unique()
        model_types = set()
        for m in models:
            if m:
                prefix = "_".join(m.split("_")[:-1]) if "_" in m else m
                model_types.add(prefix)

        # Error types
        errors = group["error_type"].dropna().value_counts()
        error_str = ", ".join(f"{e} ({c})" for e, c in errors.items()) if len(errors) > 0 else "-"

        # Result directories
        evolved_dirs = set()
        for p in group["evolved_output"].dropna():
            parts = Path(p).parts
            for part in parts:
                if part.startswith("evolved_") and "2025" in part:
                    evolved_dirs.add(part)
                    break

        records.append({
            "master_job_id": job_id,
            "start_time": first_start,
            "n_tasks": n_tasks,
            "n_evol_success": int(n_evol_ok),
            "n_pipeline_success": int(n_success),
            "success_rate": f"{n_success/n_tasks*100:.0f}%",
            "model_types": ", ".join(sorted(model_types)) if model_types else "Unknown",
            "result_dirs": ", ".join(sorted(evolved_dirs)) if evolved_dirs else "-",
            "errors": error_str,
        })

    return pd.DataFrame(records).sort_values("start_time")


job_df = job_summary(logs_df)
display(job_df)

# %% [markdown]
# ### 1.5 Pre-Production Directory Mapping
#
# These earlier experiments have no SLURM logs in the current `logs/` directory.
# We reconstruct metadata by scanning filenames.

# %%
pre_prod_dirs = [
    "evolved_promoters_20250609",
    "evolved_promoters_20250610",
    "evolved_promoters_bg_max_16hpf_20250610",
    "evolved_promoters_bg_max_16hpf_20250610_combined",
    "evolved_promoters_bg_mean20250610",
    "evolved_promoters_bg_mean_16hpf_20250611",
    "evolved_promoters_bg_max_16hpf_20250611",
]

pre_prod_records = []
for dirname in pre_prod_dirs:
    dirpath = DESIGN_DIR / dirname
    if not dirpath.exists():
        continue
    csvs = list(dirpath.glob("*.csv"))
    # Parse model types from filenames
    model_types = set()
    reps = set()
    cell_types_found = set()
    seeds = set()
    for csv in csvs:
        name = csv.stem
        m = re.search(r"(HumanBorzoi|Human_Borzoi|Human_Decima|Mouse_Borzoi|Random)", name)
        if m:
            model_types.add(m.group(1))
        m = re.search(r"rep(\d+)", name)
        if m:
            reps.add(int(m.group(1)))
        m = re.search(r"seed(\d+)", name)
        if m:
            seeds.add(int(m.group(1)))
        # Extract cell type (between seed and timepoint)
        m = re.search(r"seed\d+_(.+?)_16hpf", name)
        if m:
            cell_types_found.add(m.group(1).replace("_", " "))

    # Determine specificity metric from dirname
    if "bg_max" in dirname:
        metric = "target_mean - background_max"
    elif "bg_mean" in dirname:
        metric = "target_mean - background_mean"
    else:
        metric = "unknown (likely bg_max)"

    pre_prod_records.append({
        "directory": dirname,
        "n_files": len(csvs),
        "model_types": ", ".join(sorted(model_types)),
        "reps": sorted(reps),
        "n_cell_types": len(cell_types_found),
        "seeds": sorted(seeds),
        "specificity_metric": metric,
    })

pre_prod_df = pd.DataFrame(pre_prod_records)
display(pre_prod_df)

# %% [markdown]
# ### 1.6 Timeline Visualization

# %%
fig, ax = plt.subplots(figsize=(16, 7))

# Define job data for timeline
timeline_data = job_df.copy()
timeline_data["success_frac"] = timeline_data["n_pipeline_success"] / timeline_data["n_tasks"]
timeline_data = timeline_data.reset_index(drop=True)

colors = []
for _, row in timeline_data.iterrows():
    frac = row["success_frac"]
    if frac >= 0.95:
        colors.append("#2ecc71")  # green
    elif frac > 0:
        colors.append("#f39c12")  # yellow
    else:
        colors.append("#e74c3c")  # red

bars = ax.barh(
    range(len(timeline_data)),
    timeline_data["n_tasks"],
    color=colors,
    edgecolor="black",
    linewidth=0.5,
    height=0.6,
)

# Labels
for i, (_, row) in enumerate(timeline_data.iterrows()):
    label = f"Job {row['master_job_id']}  |  {row['n_pipeline_success']}/{row['n_tasks']} ok"
    if row["n_tasks"] >= 100:
        label += "  ** PRODUCTION **"
    ax.text(
        row["n_tasks"] + 2,
        i,
        label,
        va="center",
        fontsize=9,
        fontweight="bold" if row["n_tasks"] >= 400 else "normal",
    )

ax.set_yticks(range(len(timeline_data)))
ax.set_yticklabels(
    [f"{row['start_time'][:20]}" if pd.notna(row['start_time']) and row['start_time'] != 'Unknown'
     else row['master_job_id']
     for _, row in timeline_data.iterrows()],
    fontsize=8,
)
ax.set_xlabel("Number of SLURM Tasks")
ax.set_title("SLURM Job Timeline: Directed Evolution Experiments (June 19, 2025)")
ax.invert_yaxis()

# Legend
legend_patches = [
    mpatches.Patch(color="#2ecc71", label=">95% success"),
    mpatches.Patch(color="#f39c12", label="Partial success"),
    mpatches.Patch(color="#e74c3c", label="All failed"),
]
ax.legend(handles=legend_patches, loc="lower right")

plt.tight_layout()
plt.savefig(RESULTS_DIR / "01_job_timeline.png", dpi=150, bbox_inches="tight")
plt.show()

# %% [markdown]
# ### 1.7 Checkpoint-to-Directory Mapping
#
# For each of the 16 model checkpoints, which result directories contain output
# from that checkpoint?

# %%
# Use the largest master job (production run)
largest_job_id = logs_df.groupby("master_job_id").size().idxmax()
prod_logs = logs_df[logs_df["master_job_id"] == largest_job_id]

print(f"Production job: {largest_job_id} ({len(prod_logs)} tasks)")

# Map model_info -> task IDs
model_to_tasks = prod_logs.groupby("model_info")["array_task_id"].apply(list).to_dict()

# Map model_info -> model_type
ckpt_mapping = []
for mname in MODEL_NAMES:
    tasks = model_to_tasks.get(mname, [])
    n_success = prod_logs[
        (prod_logs["model_info"] == mname) & (prod_logs["pipeline_success"])
    ].shape[0]

    ckpt_mapping.append({
        "model_name": mname,
        "model_type": MODEL_TYPE_MAP[mname],
        "n_tasks_production": len(tasks),
        "n_success_production": n_success,
        "task_ids": str(sorted(tasks)[:5]) + ("..." if len(tasks) > 5 else ""),
        "in_pre_prod": "Yes" if "Borzoi" in mname and "Human" in mname else "No",
    })

ckpt_map_df = pd.DataFrame(ckpt_mapping)
display(ckpt_map_df)

# %% [markdown]
# ---
# ## Section 2: Trust Hierarchy & Quality Assessment

# %% [markdown]
# ### 2.1 Load All Production Evolved CSVs

# %%
def parse_evolved_filename(fname):
    """Parse model/rep/celltype from evolved CSV filename."""
    # Pattern: evolved_promoter_{ModelType}_{RepNum}_seed{Seed}_{CellType}_{Timepoint}_single.csv
    m = re.match(
        r"evolved_promoter_"
        r"(Human_Decima|Human_Borzoi|Mouse_Borzoi|Random)_(\d+)_"
        r"seed(\d+)_(.+?)_(\d+hpf)_single\.csv",
        fname,
    )
    if m:
        return {
            "model_type": m.group(1),
            "rep": int(m.group(2)),
            "seed": int(m.group(3)),
            "cell_type": m.group(4).replace("_", " "),
            "timepoint": m.group(5),
            "model_name": f"{m.group(1)}_{m.group(2)}",
        }
    return None


# Scan production evolved CSVs
evolved_base = DESIGN_DIR / "evolved_25ct_20250619"
evolved_csvs = sorted(evolved_base.glob("**/evolved_promoter_*_single.csv"))
print(f"Found {len(evolved_csvs)} evolved CSVs in production run")

evolved_records = []
for csv_path in evolved_csvs:
    parsed = parse_evolved_filename(csv_path.name)
    if parsed is None:
        continue

    try:
        df = pd.read_csv(csv_path)
        last_row = df.iloc[-1]
        parsed["final_specificity"] = last_row["Specificity"]
        parsed["total_rounds"] = int(last_row["Round"])
        parsed["convergence_status"] = last_row.get("Convergence_Status", "unknown")
        parsed["final_target_mean"] = last_row["Target_Mean"]
        parsed["final_bg_mean"] = last_row["Background_Mean"]
        parsed["final_sequence"] = last_row["Current_Element"]
        parsed["csv_path"] = str(csv_path)
    except Exception as e:
        parsed["final_specificity"] = np.nan
        parsed["total_rounds"] = np.nan
        parsed["convergence_status"] = f"error: {e}"

    evolved_records.append(parsed)

evolved_df = pd.DataFrame(evolved_records)
print(f"Successfully parsed {len(evolved_df)} evolved results")
print(f"Model types: {evolved_df['model_type'].value_counts().to_dict()}")

# %% [markdown]
# ### 2.2 Load Trajectory CSVs (Analysis Stage)

# %%
analysis_base = DESIGN_DIR / "analysis_25ct_20250619"
trajectory_csvs = sorted(analysis_base.glob("**/*_trajectory.csv"))
print(f"Found {len(trajectory_csvs)} trajectory CSVs")

traj_records = []
for csv_path in trajectory_csvs:
    # Same filename pattern but with _trajectory suffix
    fname = csv_path.name.replace("_trajectory.csv", ".csv")
    parsed = parse_evolved_filename(fname)
    if parsed is None:
        continue

    try:
        df = pd.read_csv(csv_path)
        last_row = df.iloc[-1]
        parsed["traj_specificity"] = last_row["specificity"]
        parsed["traj_target_mean"] = last_row["target_mean"]
        parsed["traj_bg_mean"] = last_row["background_mean"]
    except Exception:
        parsed["traj_specificity"] = np.nan

    traj_records.append(parsed)

traj_df = pd.DataFrame(traj_records)
print(f"Successfully parsed {len(traj_df)} trajectory results")

# %% [markdown]
# ### 2.3 Build Quality Metrics DataFrame

# %%
# Merge evolution and trajectory data
quality_df = evolved_df.copy()

# Add trajectory data
if len(traj_df) > 0:
    traj_merge = traj_df[["model_name", "cell_type", "traj_specificity"]].copy()
    quality_df = quality_df.merge(
        traj_merge, on=["model_name", "cell_type"], how="left"
    )
else:
    quality_df["traj_specificity"] = np.nan

# Check for analysis files
quality_df["has_analysis"] = quality_df.apply(
    lambda row: any(
        analysis_base.glob(
            f"**/*{row['model_name']}*{row['cell_type'].replace(' ', '_')}*_trajectory.csv"
        )
    ),
    axis=1,
)

print(f"Total production results: {len(quality_df)}")
print(f"With full analysis: {quality_df['has_analysis'].sum()}")
print(f"Evolution only: {(~quality_df['has_analysis']).sum()}")
print()
print("Specificity summary by model type:")
display(
    quality_df.groupby("model_type")["final_specificity"]
    .describe()
    .round(3)
)

# %% [markdown]
# ### 2.4 Trust Tier Classification

# %%
# Assign trust tiers
def assign_trust_tier(row):
    if row.get("has_analysis", False):
        return "Tier 1: Production + Full Analysis"
    else:
        return "Tier 2: Production, Evolution Only"


quality_df["trust_tier"] = quality_df.apply(assign_trust_tier, axis=1)

# Count by tier
tier_counts = quality_df["trust_tier"].value_counts()
print("=== Trust Tier Distribution (Production Run) ===")
for tier, count in tier_counts.items():
    print(f"  {tier}: {count} results")

# Pre-production tiers (documented but not loaded in detail)
print()
print("=== Pre-Production Tiers (for reference) ===")
print("  Tier 3: bg_mean pre-prod (evolved_promoters_bg_mean_16hpf_20250611)")
print("    - HumanBorzoi only, 4 reps, all 25 cell types, same metric")
print("  Tier 4: bg_max pre-prod (evolved_promoters_bg_max_*)")
print("    - Different optimization objective")
print("  Tier 5: Earliest experiments (evolved_promoters_20250609)")
print("    - Exploratory, single model, multiple seeds")
print("  Tier 6: Failed tasks (13: Human_Decima_0 x neural_crest,")
print("    310: Random_0 x lens_placode) - genomepy cache race condition")

# %% [markdown]
# ### 2.5 Specificity Heatmap (25 cell types x 16 models)

# %%
# Pivot for heatmap
heatmap_data = quality_df.pivot_table(
    index="cell_type",
    columns="model_name",
    values="final_specificity",
    aggfunc="first",
)

# Reorder columns by model type
col_order = (
    [f"Human_Decima_{i}" for i in range(4)]
    + [f"Human_Borzoi_{i}" for i in range(4)]
    + [f"Mouse_Borzoi_{i}" for i in range(4)]
    + [f"Random_{i}" for i in range(4)]
)
col_order = [c for c in col_order if c in heatmap_data.columns]
heatmap_data = heatmap_data[col_order]

fig, ax = plt.subplots(figsize=(20, 12))
sns.heatmap(
    heatmap_data,
    cmap="YlOrRd",
    annot=True,
    fmt=".1f",
    linewidths=0.5,
    ax=ax,
    mask=heatmap_data.isna(),
    cbar_kws={"label": "Final Specificity (target_mean - bg_mean)"},
    annot_kws={"size": 7},
)

# Add model type separators
for x in [4, 8, 12]:
    ax.axvline(x, color="black", linewidth=2)

# Add model type labels at top
for i, label in enumerate(["Human Decima", "Human Borzoi", "Mouse Borzoi", "Random"]):
    ax.text(i * 4 + 2, -0.8, label, ha="center", va="bottom", fontsize=11, fontweight="bold")

ax.set_title(
    "Directed Evolution: Final Specificity\n"
    "25 cell types x 16 models (Production Run, June 19 2025)",
    fontsize=14,
)
ax.set_xlabel("Model (rep)")
ax.set_ylabel("Cell Type")
plt.tight_layout()
plt.savefig(RESULTS_DIR / "02_specificity_heatmap.png", dpi=150, bbox_inches="tight")
plt.show()

# %% [markdown]
# ### 2.6 Model Type Comparison

# %%
fig, axes = plt.subplots(1, 2, figsize=(18, 7))

# Boxplot
order = ["Human_Decima", "Human_Borzoi", "Mouse_Borzoi", "Random"]
palette = {"Human_Decima": "#3498db", "Human_Borzoi": "#2ecc71",
           "Mouse_Borzoi": "#e67e22", "Random": "#95a5a6"}

ax = axes[0]
sns.boxplot(
    data=quality_df,
    x="model_type",
    y="final_specificity",
    order=order,
    palette=palette,
    ax=ax,
    showfliers=False,
)
sns.stripplot(
    data=quality_df,
    x="model_type",
    y="final_specificity",
    order=order,
    palette=palette,
    ax=ax,
    alpha=0.4,
    size=4,
    jitter=True,
)
ax.set_xlabel("Model Type")
ax.set_ylabel("Final Specificity")
ax.set_title("Specificity Distribution by Model Type")
ax.tick_params(axis="x", rotation=15)

# Summary stats table
ax2 = axes[1]
summary = (
    quality_df.groupby("model_type")["final_specificity"]
    .agg(["count", "mean", "median", "std", "min", "max"])
    .reindex(order)
    .round(2)
)
ax2.axis("off")
table = ax2.table(
    cellText=summary.values,
    rowLabels=summary.index,
    colLabels=summary.columns,
    cellLoc="center",
    loc="center",
)
table.auto_set_font_size(False)
table.set_fontsize(10)
table.scale(1.2, 1.5)
ax2.set_title("Summary Statistics", fontsize=12, pad=20)

plt.tight_layout()
plt.savefig(RESULTS_DIR / "03_model_comparison.png", dpi=150, bbox_inches="tight")
plt.show()

# %% [markdown]
# ### 2.7 Convergence Analysis

# %%
fig, axes = plt.subplots(1, 2, figsize=(16, 6))

# Distribution of total rounds
ax = axes[0]
for mtype, color in palette.items():
    subset = quality_df[quality_df["model_type"] == mtype]
    ax.hist(
        subset["total_rounds"].dropna(),
        bins=20,
        alpha=0.5,
        label=mtype,
        color=color,
    )
ax.set_xlabel("Total Rounds")
ax.set_ylabel("Count")
ax.set_title("Distribution of Evolution Rounds")
ax.legend()

# Specificity vs rounds
ax = axes[1]
for mtype, color in palette.items():
    subset = quality_df[quality_df["model_type"] == mtype]
    ax.scatter(
        subset["total_rounds"],
        subset["final_specificity"],
        alpha=0.5,
        color=color,
        label=mtype,
        s=30,
    )
ax.set_xlabel("Total Rounds")
ax.set_ylabel("Final Specificity")
ax.set_title("Specificity vs. Convergence Speed")
ax.legend()

plt.tight_layout()
plt.savefig(RESULTS_DIR / "04_convergence_analysis.png", dpi=150, bbox_inches="tight")
plt.show()

# %% [markdown]
# ### 2.8 Per-Cell-Type Specificity Across Models

# %%
# Faceted bar chart: 5x5 grid
n_cols = 5
n_rows = 5
fig, axes = plt.subplots(n_rows, n_cols, figsize=(24, 20), sharey=False)

for idx, ct in enumerate(sorted(quality_df["cell_type"].unique())):
    row_i = idx // n_cols
    col_i = idx % n_cols
    ax = axes[row_i, col_i]

    ct_data = quality_df[quality_df["cell_type"] == ct].copy()
    ct_data = ct_data.sort_values("model_name")

    colors = [palette[MODEL_TYPE_MAP[mn]] for mn in ct_data["model_name"]]
    ax.bar(range(len(ct_data)), ct_data["final_specificity"], color=colors, width=0.8)
    ax.set_title(ct, fontsize=9, fontweight="bold")
    ax.set_xticks([])
    ax.tick_params(axis="y", labelsize=7)

# Remove empty subplots
for idx in range(len(quality_df["cell_type"].unique()), n_rows * n_cols):
    row_i = idx // n_cols
    col_i = idx % n_cols
    axes[row_i, col_i].set_visible(False)

# Add shared legend
legend_patches = [
    mpatches.Patch(color=palette[mt], label=mt) for mt in order
]
fig.legend(
    handles=legend_patches,
    loc="lower center",
    ncol=4,
    fontsize=11,
    bbox_to_anchor=(0.5, -0.02),
)

fig.suptitle(
    "Final Specificity per Cell Type (16 models each)",
    fontsize=14,
    fontweight="bold",
    y=1.01,
)
plt.tight_layout()
plt.savefig(RESULTS_DIR / "05_per_celltype_specificity.png", dpi=150, bbox_inches="tight")
plt.show()

# %% [markdown]
# ### 2.9 Evolution vs. Analysis Specificity (Cross-Validation)

# %%
if "traj_specificity" in quality_df.columns and quality_df["traj_specificity"].notna().any():
    fig, ax = plt.subplots(figsize=(8, 8))
    valid = quality_df.dropna(subset=["final_specificity", "traj_specificity"])

    for mtype, color in palette.items():
        subset = valid[valid["model_type"] == mtype]
        ax.scatter(
            subset["final_specificity"],
            subset["traj_specificity"],
            alpha=0.6,
            color=color,
            label=mtype,
            s=30,
        )

    lims = [
        min(valid["final_specificity"].min(), valid["traj_specificity"].min()),
        max(valid["final_specificity"].max(), valid["traj_specificity"].max()),
    ]
    ax.plot(lims, lims, "k--", alpha=0.3, label="y=x")
    ax.set_xlabel("Evolution-Time Specificity")
    ax.set_ylabel("Analysis-Time Specificity (Re-evaluated)")
    ax.set_title("Cross-Validation: Evolution vs. Analysis Specificity")
    ax.legend()
    plt.tight_layout()
    plt.savefig(RESULTS_DIR / "06_cross_validation.png", dpi=150, bbox_inches="tight")
    plt.show()
else:
    print("No trajectory specificity data available for cross-validation plot.")

# %% [markdown]
# ### 2.10 Summary & Recommendation
#
# **Primary dataset to use**: `evolved_25ct_20250619/` + `analysis_25ct_20250619/`
#
# | Metric | Value |
# |--------|-------|
# | Total experiments | 400 (16 models x 25 cell types) |
# | Successful evolution | 398 (99.5%) |
# | Full analysis (evolution + ISM + motifs) | ~392 |
# | Specificity metric | `target_mean - background_mean` |
# | Evolution rounds | Up to 100, patience=50, min_improvement=0.001 |
#
# **Two missing results** (can be re-run with `sbatch --array=13,310`):
# - Task 13: `Human_Decima_0` x `neural crest` (genomepy cache race condition)
# - Task 310: `Random_0` x `lens placode` (genomepy cache race condition)
#
# **Key finding**: Human_Decima models generally achieve the highest specificity,
# followed by Human_Borzoi, Mouse_Borzoi, and Random (baseline).

# %%
# Save the quality DataFrame for downstream use
quality_df.to_csv(RESULTS_DIR / "production_quality_summary.csv", index=False)
ckpt_df.to_csv(RESULTS_DIR / "checkpoint_metadata.csv", index=False)
print(f"Saved quality summary: {RESULTS_DIR / 'production_quality_summary.csv'}")
print(f"Saved checkpoint metadata: {RESULTS_DIR / 'checkpoint_metadata.csv'}")

# %% [markdown]
# ---
# ## Section 3: Replication Guide

# %% [markdown]
# ### 3.1 Evolution Parameters
#
# All values from the production run (`00_submit_evolve_combined.sh` + `00_evolve_combined.py`):
#
# | Parameter | Value | Source |
# |-----------|-------|--------|
# | `--rounds` | 100 | Submit script L146 |
# | `--sequence_length` | 200 (bp) | Submit script L147 |
# | `--early_stopping_patience` | 50 | Submit script L148 |
# | `--min_improvement` | 0.001 | Submit script L149 |
# | `--seed` | 42 | Submit script L145 |
# | `--timepoint` | 16hpf | Submit script L144 |
# | `--chrom` | 4 | Evolve script default |
# | `--tss_start` | 29480218 | Evolve script default |
# | `--window_size` | 524288 | Evolve script default |
# | `--tss_offset` | 163840 | Evolve script default |
# | Specificity metric | `target_mean - background_mean` | Evolve script L240-241 |
# | Cargo | EBFP (~730bp) | Evolve script L360 |
# | Starting sequence | Random 200bp (seed=42) | Evolve script L356-357 |
# | Genomic locus | chr4 around TSS | Computed from tss_start - tss_offset |

# %% [markdown]
# ### 3.2 SLURM Job Template
#
# To reproduce the production run:
#
# ```bash
# #!/bin/bash
# #SBATCH --job-name=evolve_design_pipeline_%a
# #SBATCH --array=0-399  # 16 models x 25 cell types
# #SBATCH --partition=gpu
# #SBATCH --gres=gpu:1
# #SBATCH --constraint="h100|h200"
# #SBATCH --cpus-per-task=4
# #SBATCH --mem=100G
# #SBATCH --time=8:00:00
# #SBATCH --output=logs/evolve_design_%A_%a.out
# #SBATCH --error=logs/evolve_design_%A_%a.err
#
# # CRITICAL: Isolate genomepy caches per task to avoid SQLite corruption
# export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
# export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
# mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
#
# module load anaconda/latest
# source activate pytorch  # the baseline's env; use gReLu for yours
# ```
#
# **To re-run only the 2 failed tasks:**
# ```bash
# sbatch --array=13,310 00_submit_evolve_combined.sh
# ```

# %% [markdown]
# ### 3.3 Checkpoint Paths

# %%
display(Markdown("**All 16 model checkpoint directories:**"))
display(
    ckpt_df[["model_name", "model_type", "finetune_date", "pretrain_source",
             "learning_rate", "model_dir"]]
    .style.set_properties(**{"text-align": "left"})
)

# %% [markdown]
# ### 3.4 Data Paths Reference
#
# | Resource | Path |
# |----------|------|
# | Evolution script | `9_design/00_evolve_combined.py` |
# | Submit script | `9_design/00_submit_evolve_combined.sh` |
# | Analysis script | `9_design/1_read_celltypes.py` |
# | Summarize script | `9_design/02_summarize_results_designs.py` |
# | Training data | `/hpc/scratch/.../data/celltypes_chrom_split_v1/` |
# | Human-Decima ckpts | `.../experiments/decima_experiments_20250618_111138/` |
# | Borzoi+Random ckpts | `.../experiments/decima_experiments_20250617_225114/` |
# | Production evolved | `.../design/evolved_25ct_20250619/` |
# | Production analysis | `.../design/analysis_25ct_20250619/` |

# %% [markdown]
# ### 3.5 Code Snippets for Downstream Analysis

# %%
def load_all_evolved_sequences(base_dir, pattern="**/evolved_promoter_*_single.csv"):
    """Load all final evolved sequences from a production run directory."""
    records = []
    for csv_path in Path(base_dir).glob(pattern):
        parsed = parse_evolved_filename(csv_path.name)
        if parsed is None:
            continue
        try:
            df = pd.read_csv(csv_path)
            last = df.iloc[-1]
            parsed["final_specificity"] = last["Specificity"]
            parsed["total_rounds"] = int(last["Round"])
            parsed["final_sequence"] = last["Current_Element"]
            parsed["csv_path"] = str(csv_path)
            records.append(parsed)
        except Exception:
            continue
    return pd.DataFrame(records)


def load_all_trajectories(base_dir, pattern="**/*_trajectory.csv"):
    """Load all trajectory CSVs for convergence analysis."""
    all_trajs = []
    for csv_path in Path(base_dir).glob(pattern):
        fname = csv_path.name.replace("_trajectory.csv", ".csv")
        parsed = parse_evolved_filename(fname)
        if parsed is None:
            continue
        try:
            df = pd.read_csv(csv_path)
            df["model_name"] = parsed["model_name"]
            df["model_type"] = parsed["model_type"]
            df["cell_type"] = parsed["cell_type"]
            all_trajs.append(df)
        except Exception:
            continue
    return pd.concat(all_trajs, ignore_index=True) if all_trajs else pd.DataFrame()


def load_all_motifs(base_dir, pattern="**/*_final_motifs.csv"):
    """Load all motif results for cross-cell-type analysis."""
    all_motifs = []
    for csv_path in Path(base_dir).glob(pattern):
        fname = csv_path.name.replace("_final_motifs.csv", ".csv")
        parsed = parse_evolved_filename(fname)
        if parsed is None:
            continue
        try:
            df = pd.read_csv(csv_path)
            df["model_name"] = parsed["model_name"]
            df["model_type"] = parsed["model_type"]
            df["cell_type"] = parsed["cell_type"]
            all_motifs.append(df)
        except Exception:
            continue
    return pd.concat(all_motifs, ignore_index=True) if all_motifs else pd.DataFrame()


# Example usage:
print("Helper functions defined:")
print("  load_all_evolved_sequences(base_dir) -> DataFrame of final sequences")
print("  load_all_trajectories(base_dir) -> DataFrame of all round-by-round data")
print("  load_all_motifs(base_dir) -> DataFrame of all TF motif hits")
print()
print("Example:")
print(f'  seqs = load_all_evolved_sequences("{evolved_base}")')
print(f'  trajs = load_all_trajectories("{analysis_base}")')
print(f'  motifs = load_all_motifs("{analysis_base}")')

# %% [markdown]
# ### 3.6 Existing Downstream Analysis References
#
# The baseline run includes several downstream analysis scripts:
#
# - **`02_summarize_results_designs.py`** -- Motif occurrence tables across all 16
#   models. Recommended for current pipeline output.
# - **`02_summarize_results_designs_test.py`** -- Same but for nested directory
#   structure (used for `analysis_25ct_20250619/`).
# - **`designs_clustering_analysis.ipynb`** -- Clustering of evolved sequences.
# - **`designs_volcano_plot.ipynb`** -- Volcano plots of specificity.
# - **`cross_celltype_analysis_20250611/`** -- Cross-celltype motif analysis
#   (pre-production data, needs re-running on production data).
#
# All at: `/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/`
