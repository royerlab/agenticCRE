#!/bin/bash
#SBATCH --job-name=fsp-remeasure
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:15:00
#SBATCH --output=%x_%j.out
#SBATCH --error=%x_%j.err
#
# NOT YET SUBMITTED. Awaiting the user's clearance via the PI.
#
# Two forward passes. Re-measures the absolute T and B of the two committed
# FastSeqProp sequences with the oracle in eval() mode, because
# optimize_sequence_gradient measured them in train() (zebrafish_decima_tools.py
# :2141), which inflates absolute activity by ~95%. Their log_gap is NOT touched:
# it is a difference of logs, both terms inflate together, and the measured effect
# was 0.0014, which the pre-registered criterion called negligible.
#
# --exclude=gpu-i-1: pro6000 / sm_120, no gReLu torch kernel (job 34270118 died there).
# Resources from measured use: jobs 35398444/35398445 both used 2.36 GB of 8 GB.
# This does strictly less work than either, so 15 min is ample.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si3-refresh
OUTDIR="$WT/analysis/mhb-optimizer-benchmark/outputs/fsp_remeasure"

mkdir -p "$OUTDIR"
cd "$WT"
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct
export PYTHONPATH="$WT/src:${PYTHONPATH:-}"

# Per-job cache, on node-local scratch. genomepy builds a diskcache (sqlite) at
# import time, and ~/.cache is symlinked to Lustre, where sqlite does not tolerate
# concurrent writers: two GPU jobs importing genomepy at once raced and job
# 35403325 died on "sqlite3.OperationalError: locking protocol" before running any
# science. Same isolation CLAUDE.md prescribes for genomepy caches in SLURM tasks.
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/agenticcre_cache_${SLURM_JOB_ID:-$$}"
mkdir -p "$XDG_CACHE_HOME"

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

# Preconditions on CPU, before the allocation does any work. If decima_src does
# not resolve, `from lightning import LightningModel` silently hits PyTorch
# Lightning instead of Decima's own module and the traceback blames a real
# installed package. That killed job 35398435 in 20 s; the reason those paths were
# unresolved inside the job is still open (see the audit report).
python - <<'GUARD'
import sys
from pathlib import Path
sys.path.insert(0, str(Path("src").resolve()))
from agenticcre.data import paths
missing = [k for k in ("decima_src", "decima_checkpoint") if not paths.resolve(k)]
assert not missing, (
    f"paths.resolve returned None for {missing}. Check, in resolve() order: the "
    f"key's env var; this worktree's configs/paths.yaml; and the user-level "
    f"$AGENTICCRE_PATHS_FILE / $XDG_CONFIG_HOME/agenticcre/paths.yaml "
    f"(default ~/.config/agenticcre/paths.yaml). NOTE the shared config depends on "
    f"HOME/XDG_CONFIG_HOME, which can differ inside a SLURM job."
)
sys.path.insert(0, paths.resolve("decima_src"))
from lightning import LightningModel  # noqa: F401  (Decima's, not PyTorch Lightning's)
print("[guard] decima_src, decima_checkpoint and lightning all resolve")
GUARD

python analysis/mhb-optimizer-benchmark/remeasure_fsp_activities.py "$OUTDIR"
