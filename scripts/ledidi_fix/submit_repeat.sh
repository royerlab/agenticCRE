#!/bin/bash
#SBATCH --job-name=ledidi_repeat
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=03:00:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-zero-edits/results/ledidi_fix/repeat_%j.out

set -uo pipefail
WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ledidi-zero-edits
cd "$WT"
source ./scripts/activate_grelu.sh
./scripts/assert_agenticcre_tree.sh || exit 1

export DECIMA_CHECKPOINT_DIR=/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0
export DECIMA_SRC_DIR=/hpc/projects/data.science/yangjoon.kim/github_repos/DanioDecima/daniodecima-main/src/decima
export AGENTICCRE_EXECUTION_MODE=direct
export PROBE_OUT="$WT/results/ledidi_fix/repeat_${SLURM_JOB_ID}.json"
export PROBE_ITERS=200

echo "git HEAD:   $(git rev-parse HEAD)"
nvidia-smi --query-gpu=name,memory.total --format=csv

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
