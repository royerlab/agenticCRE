#!/usr/bin/env bash
#SBATCH --job-name=adalead_pareto80_simple_mhb
#SBATCH --partition=preempted
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=4:00:00
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/adalead_pareto80_simple/slurm_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/ism_adalead_mhb/adalead_pareto80_simple/slurm_%j.err

REPO_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design"

set +e; source ~/.bashrc 2>/dev/null; set -e
module load anaconda 2>/dev/null || true
module load data.science 2>/dev/null || true
conda activate gReLu

export PYTHONPATH="${REPO_DIR}/src${PYTHONPATH:+:$PYTHONPATH}"
export AGENTICCRE_EXECUTION_MODE=direct
cd "${REPO_DIR}"

CONFIG="${REPO_DIR}/auto_design/benchmark/ism_adalead_mhb/adalead_pareto80_simple/config.json"
OUTPUT="${REPO_DIR}/auto_design/benchmark/ism_adalead_mhb/adalead_pareto80_simple"

echo "=== AdaLead: 80-seed Pareto population, MHB @ 16hpf — SIMPLE objective ==="
echo "Population: 80 (20 seeds × 4 objectives: simple, log_gap×2, target_only)"
echo "Objective:  simple (T-B)  — reverses selection pressure vs log_gap experiment"
echo "top_k=20, rate=0.7, n_generations=100"
echo "GPU: any 40GB+ GPU (mini-batching: batch_size=8)"
echo ""
echo "Hypothesis: target_only seeds (high T) should dominate under simple scoring."
echo "Question: can crossover push T-B beyond the best single-objective ISM seed?"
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
