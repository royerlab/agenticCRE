#!/usr/bin/env bash
#SBATCH --job-name=bench_adalead_mhb
#SBATCH --partition=preempted
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=8:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/slurm_adalead_retry3_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/slurm_adalead_retry3_%j.err

set +e; source ~/.bashrc 2>/dev/null; set -e
module load anaconda 2>/dev/null || true
module load data.science 2>/dev/null || true
conda activate gReLu

export PYTHONPATH='/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/src'"${PYTHONPATH:+:$PYTHONPATH}"
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

cd '/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design'
export AGENTICCRE_EXECUTION_MODE=direct

python3 scripts/auto-design/run_strategy.py   --config '/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/config_adalead.json'   --output '/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/seed42_mhb/adalead'   --celltype 'midbrain hindbrain boundary'   --timepoint '16hpf'   --seq-len 200
