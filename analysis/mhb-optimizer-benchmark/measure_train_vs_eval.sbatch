#!/bin/bash
#SBATCH --job-name=train-vs-eval
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:20:00
#SBATCH --output=%x_%j.out
#SBATCH --error=%x_%j.err
#
# Does model.train() change a DanioDecima prediction enough to invalidate
# FastSeqProp-STE 0.5352 and FastSeqProp-Gumbel 0.0600? Criteria are
# pre-registered in the docstring of measure_train_vs_eval.py.
#
# --exclude=gpu-i-1: pro6000 / sm_120, no gReLu torch kernel. Job 34270118 died
# there.
#
# Resources from measured use, not guessed. seff 34270362 (a comparable
# single-sequence DanioDecima job): 2.48 GB memory, 00:06:29 wall. This script
# does ~57 forward passes rather than 541 iterations, so 20 min is ample.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-fix
OUTDIR="$WT/analysis/mhb-optimizer-benchmark/outputs/train_vs_eval"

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

# Preconditions, on CPU, before the allocation does any work. configs/paths.yaml
# is gitignored (.gitignore:170), so a FRESH WORKTREE lacks it and decima_src
# resolves to None -- which makes `from lightning import LightningModel` hit
# PyTorch Lightning instead of Decima's own module. That killed job 35398435 in
# 20 s.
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

python analysis/mhb-optimizer-benchmark/measure_train_vs_eval.py "$OUTDIR"
