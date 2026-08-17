#!/bin/bash
#SBATCH --job-name=adalead-60k
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=06:00:00
#SBATCH --output=%x_%j.out
#SBATCH --error=%x_%j.err
#
# NOT YET SUBMITTED. Awaiting the user's clearance via the PI.
#
# AdaLead rerun after implementing the greedy rollout and the adaptive
# (1-kappa)*best parent threshold. You cannot implement a method's defining
# mechanisms and keep a number produced without them, so the arm must be remeasured.
#
# BUDGET IS MATCHED AT 60,000 ORACLE CALLS, not the 240 the published 0.0414 was
# produced at. That 0.0414 exists because the benchmark starved the arm; rerunning
# at 240 would reproduce a budget artifact under a now-accurate name. 60k makes the
# number directly comparable to ISM 0.9894 and Ledidi 0.9809.
#
# max_oracle_calls enforces the ceiling exactly. The rollout makes the spend data
# dependent, so it can no longer be predicted from n_population * n_generations.
#
# PREDICTION, on record before the run. The shipped GA reaches 0.888 at 60k on the
# real ladder (budget_scores.csv). On the mock landscape the faithful version beats
# the legacy one by ~3 points of the optimum range at >=2k calls and LOSES below
# ~600, because the rollout deepens promising lineages instead of exploring. So the
# expectation is >= 0.888, modestly. Weak evidence: the mock is additive, smooth and
# separable while MHB is rugged. A result materially above 0.888 is the finding; a
# result below it means the rollout hurts on a rugged landscape, which is also a
# finding and must be reported as one rather than retuned away.
#
# --exclude=gpu-i-1: pro6000 / sm_120, no gReLu torch kernel (job 34270118 died there).
# Memory from measured use: jobs 35398444/35398445 both used 2.36 GB of 8 GB.
# Time: 60,000 forward passes, batched 8 at a time by the rollout, so ~7,500 batched
# passes. The published ISM arm spent 60k unbatched calls in ~5.1 h; batching should
# put this well under that, but --time=06:00:00 leaves margin for a deep rollout.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si3-refresh
OUTDIR="$WT/analysis/mhb-optimizer-benchmark/outputs/adalead_60k"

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

python analysis/mhb-optimizer-benchmark/adalead_60k.py "$OUTDIR"
