#!/usr/bin/env bash
#SBATCH --job-name=adalead_seed_expl_mhb
#SBATCH --partition=preempted
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=4:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/adalead_seed_expl/slurm_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/adalead_seed_expl/slurm_%j.err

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

CONFIG="${REPO_DIR}/auto_design/benchmark/ism_adalead_mhb/adalead_seed_expl/config.json"
OUTPUT="${REPO_DIR}/auto_design/benchmark/ism_adalead_mhb/adalead_seed_expl"

echo "=== Two-step ISM→AdaLead (seed-exploration finals): MHB @ 16hpf ==="
echo "Initial population: 8 ISM finals (5 random + 3 endogenous), n_population=8, top_k=8"
echo "ISM score range: 1.06–1.18 (vs V9 Phase1: 0.87–1.04)"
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
