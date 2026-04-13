#!/usr/bin/env bash
#SBATCH --job-name=adalead_ism_warm_mhb
#SBATCH --partition=preempted
#SBATCH --gres=gpu:h100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=80G
#SBATCH --time=4:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/adalead/slurm_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/adalead/slurm_%j.err

REPO_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design"

set +e
source ~/.bashrc 2>/dev/null
set -e
module load anaconda 2>/dev/null || true
module load data.science 2>/dev/null || true
conda activate gReLu

export PYTHONPATH="${REPO_DIR}/src${PYTHONPATH:+:$PYTHONPATH}"
export AGENTICCRE_EXECUTION_MODE=direct
cd "${REPO_DIR}"

CONFIG="${REPO_DIR}/auto_design/benchmark/ism_adalead_mhb/adalead/config.json"
OUTPUT="${REPO_DIR}/auto_design/benchmark/ism_adalead_mhb/adalead"

echo "=== Two-step ISM→AdaLead: MHB @ 16hpf ==="
echo "Config: ${CONFIG}"
echo "Population: 20 (warm-started from top-8 ISM Phase1 sequences)"
echo ""

python scripts/auto-design/run_strategy.py \
  --config "${CONFIG}" \
  --output "${OUTPUT}" \
  --celltype "midbrain hindbrain boundary" \
  --timepoint "16hpf" \
  --seq-len 200

echo ""
echo "=== SLURM Resource Usage ==="
seff $SLURM_JOB_ID 2>/dev/null || echo "(seff not available)"
