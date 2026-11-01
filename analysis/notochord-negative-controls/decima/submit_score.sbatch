#!/bin/bash
#SBATCH --job-name=noto_negctrl
#SBATCH --partition=gpu
#SBATCH --gpus=1
#SBATCH --constraint=h100|h200
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=%x_%j.out
#SBATCH --error=%x_%j.out

# Resources follow the measured decima_panel_scoring profile (memory file
# slurm-resources.md, 2026-10-19): a 200 bp insert at pIGLET14a costs about
# 0.15 s per sequence after model load and peaked at 2.4 GB. Ten sequences on
# each of two checkpoints is dominated entirely by the two model loads, so 16 G
# is headroom for those, not for the scoring. The earlier noto_temporal.sbatch
# asked for 48 G, which that same measurement shows was over-provisioned.

set -euo pipefail
# noto-benchmark is the worktree that holds the notochord campaign and the
# parent's committed numbers, so the reconciliation is against code from the
# same lineage that produced them.
REPO=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-noto-benchmark
W=/hpc/scratch/group.data.science/yang-joon.kim/claude-tmp/claude-5223/-hpc-projects-data-science-yangjoon-kim-github-repos-zebrafish-gene-panel-design/ef570b0f-8502-4d50-a42b-42004661180a/scratchpad/negctrl

source "$REPO/scripts/activate_grelu.sh" "$REPO"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
export SCAN_FASTA="$W/fasta/scan_set.fa"
export OUT_JSON="$W/decima/negctrl_scores.json"
export OUT_CSV="$W/decima/negctrl_scores.csv"

echo "host=$(hostname) job=${SLURM_JOB_ID} gpu=$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | head -1)"
python "$W/decima/score_negative_controls.py"
echo "DONE rc=$?"
