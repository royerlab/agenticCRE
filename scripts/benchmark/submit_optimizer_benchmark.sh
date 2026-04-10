#!/usr/bin/env bash
# submit_optimizer_benchmark.sh — 3-way ISM vs SA vs AdaLead benchmark
#
# Runs all 3 optimizers from the same starting sequence (random seed=42)
# for MHB @ 16hpf. Produces trajectory CSVs in benchmark/seed42/{ism,sa,adalead}/
#
# Usage:
#   bash scripts/benchmark/submit_optimizer_benchmark.sh [--celltype mhb|adaxial] [--gpu h100|h200|a40]
#
# GPU guidance:
#   h100 (80GB): fits n_population=20 for AdaLead (recommended)
#   h200 (141GB): largest, fastest (H200 ~160s/round vs H100 ~180s/round)
#   a40 (44GB): use only with n_population<=8 (default fallback)
#
# After jobs finish, run: seff <jobid> to check memory/CPU efficiency.

CELLTYPE="mhb"
GPU_TYPE="h100"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --celltype) CELLTYPE="$2"; shift 2 ;;
    --gpu) GPU_TYPE="$2"; shift 2 ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SCRIPT_DIR="${REPO_DIR}/scripts/auto-design"
OUT_DIR="${REPO_DIR}/auto_design/benchmark"

# ── Cell type configuration ───────────────────────────────────────────────
if [ "$CELLTYPE" = "mhb" ] || [ "$CELLTYPE" = "MHB" ]; then
  CELLTYPE_FULL="midbrain hindbrain boundary"
  CELLTYPE_TAG="mhb"
elif [ "$CELLTYPE" = "adaxial" ]; then
  CELLTYPE_FULL="adaxial cell"
  CELLTYPE_TAG="adaxial"
else
  echo "Unknown celltype: $CELLTYPE (use mhb or adaxial)"
  exit 1
fi

# ── GPU configuration ─────────────────────────────────────────────────────
case "$GPU_TYPE" in
  h200)
    GRES="gpu:h200:1"
    MEM="120G"
    ;;
  h100)
    GRES="gpu:h100:1"
    MEM="80G"
    ;;
  a40|*)
    GRES="gpu:1"
    MEM="64G"
    GPU_TYPE="a40"
    echo "WARNING: A40 has ~44GB VRAM. AdaLead n_population=20 may OOM."
    echo "  Reducing to n_population=8, top_k=4 for A40 safety."
    A40_COMPAT=1
    ;;
esac

echo "GPU: ${GPU_TYPE} | GRES: ${GRES} | MEM: ${MEM}"

# ── Seed=42 random starting sequence (200bp) ─────────────────────────────
START_SEQ="GCAGGCAAGTGGGGCACCCGTATCCTTTCCAACTTACAAGGGTCCCCGTTGTGCGCCAGAGGAAGTCACTTTATATCCGCGCACGGTACTCCTTTTTCTAGTTCTTTCTGCGCTGCATCACATGACTACCCAAAGAAAGACACCCGGGACGGAGATGTACGACCTACGGTCAGCCTGGAGAGTGAATGGTGGAGGTTCAG"

mkdir -p "${OUT_DIR}/seed42_${CELLTYPE_TAG}"
mkdir -p "${OUT_DIR}/seed42_${CELLTYPE_TAG}/ism"
mkdir -p "${OUT_DIR}/seed42_${CELLTYPE_TAG}/sa"
mkdir -p "${OUT_DIR}/seed42_${CELLTYPE_TAG}/adalead"

# Write strategy configs
cat > "${OUT_DIR}/seed42_${CELLTYPE_TAG}/config_ism.json" <<EOF
{
  "start_sequence": "${START_SEQ}",
  "optimizer": "ism",
  "objective": "log_gap",
  "ratio_epsilon": 0.1,
  "n_steps": 100
}
EOF

cat > "${OUT_DIR}/seed42_${CELLTYPE_TAG}/config_sa.json" <<EOF
{
  "start_sequence": "${START_SEQ}",
  "optimizer": "sa",
  "objective": "log_gap",
  "ratio_epsilon": 0.1,
  "max_iterations": 1000,
  "mutations_per_step": 3,
  "proposals_per_step": 32,
  "temp_init": 1.0,
  "temp_exponent": 0.5,
  "seed": 42
}
EOF

# AdaLead config — n_population=20 for H100/H200; reduced for A40
if [ "${A40_COMPAT:-0}" = "1" ]; then
  cat > "${OUT_DIR}/seed42_${CELLTYPE_TAG}/config_adalead.json" <<EOF
{
  "start_sequence": "${START_SEQ}",
  "optimizer": "adalead",
  "objective": "log_gap",
  "ratio_epsilon": 0.1,
  "n_population": 8,
  "n_generations": 30,
  "mutations_per_offspring": 3,
  "recombination_rate": 0.1,
  "top_k": 4,
  "seed": 42
}
EOF
else
  cat > "${OUT_DIR}/seed42_${CELLTYPE_TAG}/config_adalead.json" <<EOF
{
  "start_sequence": "${START_SEQ}",
  "optimizer": "adalead",
  "objective": "log_gap",
  "ratio_epsilon": 0.1,
  "n_population": 20,
  "n_generations": 30,
  "mutations_per_offspring": 3,
  "recombination_rate": 0.1,
  "top_k": 10,
  "seed": 42
}
EOF
fi

# ── Submit 3 jobs ─────────────────────────────────────────────────────────
SUBMITTED_IDS=()

for METHOD in ism sa adalead; do
  CONFIG="${OUT_DIR}/seed42_${CELLTYPE_TAG}/config_${METHOD}.json"
  METHOD_OUT="${OUT_DIR}/seed42_${CELLTYPE_TAG}/${METHOD}"
  JOBSCRIPT="${OUT_DIR}/seed42_${CELLTYPE_TAG}/job_${METHOD}.sh"

  cat > "${JOBSCRIPT}" <<SBATCH_EOF
#!/usr/bin/env bash
#SBATCH --job-name=bench_${METHOD}_${CELLTYPE_TAG}
#SBATCH --partition=preempted
#SBATCH --gres=${GRES}
#SBATCH --cpus-per-task=8
#SBATCH --mem=${MEM}
#SBATCH --time=8:00:00
#SBATCH --output=${OUT_DIR}/seed42_${CELLTYPE_TAG}/slurm_${METHOD}_%j.out
#SBATCH --error=${OUT_DIR}/seed42_${CELLTYPE_TAG}/slurm_${METHOD}_%j.err

set +e
source ~/.bashrc 2>/dev/null
set -e

module load anaconda 2>/dev/null || true
module load data.science 2>/dev/null || true
conda activate gReLu

# Use auto-design worktree src to get SA/AdaLead optimizers
export PYTHONPATH='${REPO_DIR}/src'"\${PYTHONPATH:+:\$PYTHONPATH}"
export AGENTICCRE_EXECUTION_MODE=direct

cd '${REPO_DIR}'

python scripts/auto-design/run_strategy.py \
  --config '${CONFIG}' \
  --output '${METHOD_OUT}' \
  --celltype '${CELLTYPE_FULL}' \
  --timepoint '16hpf' \
  --seq-len 200

echo ""
echo "=== SLURM Resource Usage ==="
seff \$SLURM_JOB_ID 2>/dev/null || echo "(seff not available)"
SBATCH_EOF

  echo "Submitting ${METHOD} for ${CELLTYPE_TAG} (seed=42, GPU=${GPU_TYPE})..."
  JOB_ID=$(sbatch "${JOBSCRIPT}" 2>&1 | grep -oP 'Submitted batch job \K\d+')
  echo "  Job ID: ${JOB_ID}"
  SUBMITTED_IDS+=("${METHOD}:${JOB_ID}")
done

echo ""
echo "Submitted 3 benchmark jobs → ${OUT_DIR}/seed42_${CELLTYPE_TAG}/"
echo "Results will be in:"
echo "  ISM:     ${OUT_DIR}/seed42_${CELLTYPE_TAG}/ism/trajectory.csv"
echo "  SA:      ${OUT_DIR}/seed42_${CELLTYPE_TAG}/sa/trajectory.csv"
echo "  AdaLead: ${OUT_DIR}/seed42_${CELLTYPE_TAG}/adalead/trajectory.csv"
echo ""
echo "Submitted job IDs:"
for entry in "${SUBMITTED_IDS[@]}"; do
  echo "  ${entry}"
done
echo ""
echo "After completion, check efficiency with:"
for entry in "${SUBMITTED_IDS[@]}"; do
  JID="${entry#*:}"
  echo "  seff ${JID}"
done
