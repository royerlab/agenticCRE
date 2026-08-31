#!/bin/bash
#SBATCH --job-name=ledidi-refix
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:25:00
#SBATCH --output=%x_%j.out
#SBATCH --error=%x_%j.err
#
# Rerun the Ledidi arm of the MHB optimizer benchmark after fix/ledidi-encoding.
#
# WHY --exclude=gpu-i-1: it is a pro6000 / sm_120 card and gReLu's torch has no
# kernel for it. The ORIGINAL Ledidi attempt died there: job 34270118 failed with
# "CUDA error: no kernel image is available for execution on the device", and
# 34270362 was the successful retry that produced the now-retracted -0.0174.
#
# RESOURCES are measured, not guessed. seff 34270362 on the retracted run:
#   Memory Utilized 2.48 GB (7.73% of the 32 GB it asked for)
#   Job Wall-clock  00:06:29
#   CPU Utilized    00:06:07 across 4 cores (23.59% efficiency)
# So 8 GB and 2 CPUs are already generous, and 25 min is ~4x the observed wall.
# This is a single-sequence run: the 31-40 GB DanioDecima figure applies to
# multi-seed ISM, not here.
#
# CONFIG is byte-identical to the retracted run except for the code under test
# and the explicit insertion_site. Everything the other five arms share is
# matched: seed42 start sequence, MHB @ 16hpf, log_gap with epsilon=0.1, EBFP
# cargo, legacy chr4 locus.
#
# NOT ISO-COMPUTE WITH ISM, and must not be presented as such. Ledidi is a
# gradient method; SI-3's own caption excludes gradient methods from the
# oracle-call axis because a gradient step is not a forward-pass equivalent. The
# comparison this run supports is Ledidi-fixed against Ledidi-broken at an
# identical configuration, which isolates the effect of the fix. Its forward-pass
# count is recorded so it can be placed on the budget axis honestly later.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-fix
OUTDIR="$WT/analysis/mhb-optimizer-benchmark/outputs/ledidi_fixed"

mkdir -p "$OUTDIR"
cd "$WT"
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct   # already on a GPU node; no inner SLURM
export PYTHONPATH="$WT/src:${PYTHONPATH:-}"

# Per-job cache, on node-local scratch. genomepy builds a diskcache (sqlite) at
# import time, and ~/.cache is symlinked to Lustre, where sqlite does not tolerate
# concurrent writers: two GPU jobs importing genomepy at once raced and job
# 35403325 died on "sqlite3.OperationalError: locking protocol" before running any
# science. Same isolation CLAUDE.md prescribes for genomepy caches in SLURM tasks.
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/agenticcre_cache_${SLURM_JOB_ID:-$$}"
mkdir -p "$XDG_CACHE_HOME"

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

# GUARD: refuse to spend GPU time measuring the bug again. PR #239 is open but
# unmerged, so main still decodes A,T,C,G. Assert the FIXED tree resolves before
# doing any work -- run_optimizer.py:24 inserts its own REPO/src at sys.path[0],
# which can win over PYTHONPATH, so verify rather than assume.
python - <<'GUARD'
import sys
from pathlib import Path
REPO = Path("analysis/mhb-optimizer-benchmark/run_optimizer.py").resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))
import inspect
from agenticcre.sdk.tools import ledidi_tools as lt
print(f"[guard] ledidi_tools: {lt.__file__}")
print(f"[guard] _BASES: {lt._BASES}")
assert lt._BASES == ["A", "C", "G", "T"], f"BROKEN DECODE: {lt._BASES}"
p = inspect.signature(lt.ledidi_edit).parameters
for name in ("cargo_seq", "insertion_site"):
    assert name in p, f"missing {name}: this is not the fixed tree"
src = Path(lt.__file__).read_text()
assert "_model.train()" not in src, "oracle still switched to train mode"
assert "_build_position_lock" in src and "_build_model_mask" in src
print("[guard] fixed tree confirmed")

# Preconditions, on CPU, before the allocation does any work. Unresolved external
# paths cost a GPU allocation once: jobs 35398435/35398436 died in 9-20 s on
# "cannot import name 'LightningModel'" (decima_src unset, so the import hit
# PyTorch Lightning) and "expected str ... not NoneType" (checkpoint_dir None).
# Why they were unresolved inside the job is still open -- see the audit report.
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
assert lt._check_ledidi_available(), "the ledidi package did not import"
print("[guard] decima_src, decima_checkpoint, lightning and ledidi all resolve")
GUARD

python analysis/mhb-optimizer-benchmark/run_optimizer.py \
    --method ledidi \
    --outdir "$OUTDIR" \
    --tag ledidi-post-encoding-fix
