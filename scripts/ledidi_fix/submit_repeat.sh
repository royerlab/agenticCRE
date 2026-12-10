#!/bin/bash
#SBATCH --job-name=ledidi_repeat
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
# 16G is right for a GPU run (job 38252299 used 1.29 G). It is NOT enough when
# torch silently falls back to CPU: job 38361195 landed on gpu-b-2, whose GPU
# handle was unreachable, ran the 524 kb model on CPU, reached 3.0 G and was
# OOM-killed at 02:27. The CUDA gate below makes that fallback fail loudly
# instead, and the headroom keeps an unrelated spike from looking like one.
#SBATCH --mem=48G
#SBATCH --time=03:00:00
# gpu-i-1: pro6000 sm_120 fails this torch build.
# gpu-b-2: "Failed to get device handle for GPU 0" on 2026-11-22.
#SBATCH --exclude=gpu-i-1,gpu-b-2
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-zero-edits/results/ledidi_fix/repeat_%j.out

set -uo pipefail
WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-zero-edits
cd "$WT"
source ./scripts/activate_grelu.sh
./scripts/assert_agenticcre_tree.sh || exit 1

export DECIMA_CHECKPOINT_DIR=/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
export DECIMA_SRC_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/DanioDecima/daniodecima-main/src/decima
export AGENTICCRE_EXECUTION_MODE=direct
export PROBE_OUT="$WT/results/ledidi_fix/repeat_${SLURM_JOB_ID}.json"
export PROBE_ITERS=200

echo "git HEAD:   $(git rev-parse HEAD)"
nvidia-smi --query-gpu=name,memory.total --format=csv

# Refuse to produce numbers on CPU. A GPU job whose device handle is unreachable
# falls back to CPU and keeps going: job 38361195 did exactly that and would have
# reported timings and edit counts from a different machine than the one the
# measurement claims. Fail here instead, where the reason is legible.
python - <<'GATE' || exit 1
import sys, torch
ok = torch.cuda.is_available()
print(f"[gate] torch.cuda.is_available() = {ok}")
if ok:
    print(f"[gate] device = {torch.cuda.get_device_name(0)}")
else:
    print("[gate] REFUSING: no CUDA device. This probe reports GPU measurements.")
sys.exit(0 if ok else 1)
GATE

# The test suite FIRST, so a pipefail in the probe cannot hide its result the
# way it did in job 38252299.
echo
echo "############ 1. real-weight suite ON A GPU NODE ############"
TEST_MODE=full python -m pytest tests/unit/test_ledidi_zero_edits.py -q
echo "pytest exit: $?"

echo
echo "############ 2. repeat measurement + corrected re-score ############"
python -u scripts/ledidi_fix/repeat_default.py
echo "probe exit: $?"
