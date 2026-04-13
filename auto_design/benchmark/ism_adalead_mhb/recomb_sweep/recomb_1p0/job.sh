#!/usr/bin/env bash
#SBATCH --job-name=adalead_r1p0_mhb
#SBATCH --partition=preempted
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=2:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/recomb_sweep/recomb_1p0/slurm_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/recomb_sweep/recomb_1p0/slurm_%j.err

set +e; source ~/.bashrc 2>/dev/null; set -e
module load anaconda 2>/dev/null || true
module load data.science 2>/dev/null || true
conda activate gReLu

export PYTHONPATH="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/src${PYTHONPATH:+:$PYTHONPATH}"
export AGENTICCRE_EXECUTION_MODE=direct
cd "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design"

python scripts/auto-design/run_strategy.py   --config "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/recomb_sweep/recomb_1p0/config.json"   --output "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/recomb_sweep/recomb_1p0"   --celltype "midbrain hindbrain boundary"   --timepoint "16hpf"   --seq-len 200

echo ""; echo "=== Resource Usage ==="; seff $SLURM_JOB_ID 2>/dev/null || true
