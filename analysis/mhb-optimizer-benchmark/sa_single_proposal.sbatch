#!/bin/bash
#SBATCH --job-name=sa-1prop
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=05:00:00
#SBATCH --output=%x_%j.out
#SBATCH --error=%x_%j.err
#
# Does the shipped SA anneal when the Metropolis test actually governs?
#
# proposals_per_step=1, every other setting the shipped default (temp_init=1.0,
# temp_exponent=0.5, mutations_per_step=3). Budget matched to the published SA arm
# at 32,000 oracle calls, so the score is directly comparable to its 0.3771.
# Naming criteria are PRE-REGISTERED in sa_single_proposal.py's docstring, and the
# score is deliberately excluded from the naming verdict.
#
# --exclude=gpu-i-1: pro6000 / sm_120, no gReLu torch kernel (job 34270118 died there).
# Memory from measured use: jobs 35398444/35398445 both used 2.36 GB of 8 GB.
# TIME IS THE OUTLIER HERE. 32,000 UNBATCHED 524 kb forward passes at the
# ~0.28 s/forward measured in job 35398444 is ~2.5 h, against 39 min for the
# batched arm at the same oracle-call count. --time=05:00:00 leaves margin.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si3-refresh
OUTDIR="$WT/analysis/mhb-optimizer-benchmark/outputs/sa_single_proposal"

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

python analysis/mhb-optimizer-benchmark/sa_single_proposal.py "$OUTDIR"
