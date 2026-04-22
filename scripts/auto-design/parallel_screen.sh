#!/usr/bin/env bash
#
# parallel_screen.sh — AutoDesign V9 Phase 1: Parallel seed screening
#
# Generates diverse random seeds + endogenous TSS seeds, then submits
# a SLURM array job that runs ISM on each seed in parallel.
#
# Usage:
#   ./scripts/auto-design/parallel_screen.sh [--n-random 20] [--n-steps 100]
#
# Steps:
#   1. Generate diverse seeds → auto_design/v9/phase1_seeds.json
#   2. Submit GPU array job (1 task per seed, ~1.5h each)
#   3. After all tasks complete, run collector to merge → phase1_results.tsv
#
# Monitor:
#   squeue -u $USER | grep phase1
#   cat auto_design/v9/phase1/seed_*/summary.json | jq '.log_specificity'
#
set -euo pipefail

# ── Configuration ─────────────────────────────────────────────────────────────
N_RANDOM=${1:-20}          # Number of diverse random seeds
N_STEPS=${2:-100}          # ISM rounds per seed
OBJECTIVE="log_gap"
EPSILON=0.1
MIN_HAMMING=60             # Minimum pairwise Hamming distance
RANDOM_SEED=42             # Reproducibility seed for random generation
OPTIMIZER="ism"            # Phase 1 uses ISM only

# Endogenous genes to screen (known MHB markers)
ENDOGENOUS_GENES="en2a,pax2a,gbx2,wnt1,her5,otx2b,fgf8a,pax5"

REPO_ROOT="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
V9_DIR="${REPO_ROOT}/auto_design/v9"
PHASE1_DIR="${V9_DIR}/phase1"
SEEDS_JSON="${V9_DIR}/phase1_seeds.json"
SCRIPT_DIR="${REPO_ROOT}/scripts/auto-design"

echo "═══════════════════════════════════════════════════════════"
echo "  AutoDesign V9 — Phase 1 Parallel Screening"
echo "═══════════════════════════════════════════════════════════"
echo "  Random seeds:    ${N_RANDOM} (min_hamming=${MIN_HAMMING})"
echo "  Endogenous:      ${ENDOGENOUS_GENES}"
echo "  Optimizer:       ${OPTIMIZER}"
echo "  Objective:       ${OBJECTIVE} (ε=${EPSILON})"
echo "  Steps/seed:      ${N_STEPS}"
echo "  Output:          ${PHASE1_DIR}"
echo "═══════════════════════════════════════════════════════════"

# ── Step 0: Setup ─────────────────────────────────────────────────────────────
mkdir -p "${V9_DIR}" "${PHASE1_DIR}"

module load anaconda
module load data.science
conda activate gReLu

# ── Step 1: Generate diverse seeds ────────────────────────────────────────────
echo ""
echo "[phase1] Generating ${N_RANDOM} diverse random seeds..."

# Create endogenous seed entries as JSON
ENDO_JSON=$(python3 -c "
import json
genes = '${ENDOGENOUS_GENES}'.split(',')
entries = [{'id': g, 'sequence': None, 'source': 'endogenous', 'gene': g} for g in genes]
print(json.dumps(entries))
")

# Generate random seeds with diversity check
python3 "${SCRIPT_DIR}/generate_diverse_seeds.py" \
    --n-seeds "${N_RANDOM}" \
    --min-hamming "${MIN_HAMMING}" \
    --seed "${RANDOM_SEED}" \
    --output "${SEEDS_JSON}"

# Merge endogenous entries into the seeds file
python3 -c "
import json, sys
with open('${SEEDS_JSON}') as f:
    seeds = json.load(f)
endo = json.loads('${ENDO_JSON}')
seeds.extend(endo)
with open('${SEEDS_JSON}', 'w') as f:
    json.dump(seeds, f, indent=2)
print(f'Total seeds: {len(seeds)} ({len(seeds) - len(endo)} random + {len(endo)} endogenous)')
"

# Count total seeds
N_TOTAL=$(python3 -c "import json; print(len(json.load(open('${SEEDS_JSON}'))))")
ARRAY_MAX=$((N_TOTAL - 1))

echo ""
echo "[phase1] Seeds file: ${SEEDS_JSON}"
echo "[phase1] Total seeds: ${N_TOTAL} (array 0-${ARRAY_MAX})"

# ── Step 2: Submit SLURM array job ───────────────────────────────────────────
echo ""
echo "[phase1] Submitting SLURM array job..."

JOBID=$(sbatch --parsable <<SBATCH_EOF
#!/usr/bin/env bash
#SBATCH --job-name=phase1_screen
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4
#SBATCH --time=6:00:00
#SBATCH --array=0-${ARRAY_MAX}
#SBATCH --output=${PHASE1_DIR}/slurm_%A_%a.out
#SBATCH --error=${PHASE1_DIR}/slurm_%A_%a.err

set -e

# Source environment (set +e to handle bashrc failures)
set +e
source ~/.bashrc 2>/dev/null
set -e

# Ensure tools are on PATH
export PATH="${REPO_ROOT}/scripts/auto-design:\${PATH}"
module load anaconda 2>/dev/null || true
module load data.science 2>/dev/null || true
module load samtools 2>/dev/null || true
source activate gReLu 2>/dev/null || conda activate gReLu 2>/dev/null || true

# Set execution mode to direct (already on GPU node)
export AGENTICCRE_EXECUTION_MODE=direct

# Per-task genomepy cache to avoid race conditions
export GENOMEPY_CACHE_DIR="\${TMPDIR:-/tmp}/genomepy_\${SLURM_ARRAY_TASK_ID}"

echo "[phase1-worker] Task \${SLURM_ARRAY_TASK_ID} / ${ARRAY_MAX} on \$(hostname)"
echo "[phase1-worker] GPU: \$(nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null || echo 'unknown')"

cd "${REPO_ROOT}"

python3 scripts/auto-design/phase1_worker.py \
    --seeds "${SEEDS_JSON}" \
    --index \${SLURM_ARRAY_TASK_ID} \
    --output-dir "${PHASE1_DIR}" \
    --n-steps ${N_STEPS} \
    --objective "${OBJECTIVE}" \
    --epsilon ${EPSILON} \
    --optimizer "${OPTIMIZER}"

echo "[phase1-worker] Task \${SLURM_ARRAY_TASK_ID} complete"
SBATCH_EOF
)

echo "[phase1] Submitted SLURM array job: ${JOBID}"
echo "[phase1] Array tasks: 0-${ARRAY_MAX} (${N_TOTAL} seeds)"
echo ""
echo "Monitor:"
echo "  squeue -u \$USER -j ${JOBID}"
echo "  ls ${PHASE1_DIR}/*/summary.json | wc -l   # count completed"
echo ""
echo "After all tasks complete, collect results:"
echo "  python3 scripts/auto-design/collect_phase1.py --phase1-dir ${PHASE1_DIR} --output ${V9_DIR}/phase1_results.tsv"

# ── Step 3: Submit collector as dependency ────────────────────────────────────
COLLECT_JOBID=$(sbatch --parsable --dependency=afterok:${JOBID} <<COLLECT_EOF
#!/usr/bin/env bash
#SBATCH --job-name=phase1_collect
#SBATCH --partition=cpu
#SBATCH --mem=2G
#SBATCH --cpus-per-task=1
#SBATCH --time=00:10:00
#SBATCH --output=${PHASE1_DIR}/collect_%j.out
#SBATCH --error=${PHASE1_DIR}/collect_%j.err

set +e; source ~/.bashrc 2>/dev/null; set -e
module load anaconda 2>/dev/null || true
source activate gReLu 2>/dev/null || conda activate gReLu 2>/dev/null || true

cd "${REPO_ROOT}"
python3 scripts/auto-design/collect_phase1.py \
    --phase1-dir "${PHASE1_DIR}" \
    --output "${V9_DIR}/phase1_results.tsv"

echo "[phase1-collect] Results at ${V9_DIR}/phase1_results.tsv"
COLLECT_EOF
)

echo "[phase1] Collector job: ${COLLECT_JOBID} (depends on ${JOBID})"
echo ""
echo "After Phase 1 completes, start Phase 2:"
echo "  python3 scripts/auto-design/agent_loop.py \\"
echo "      --work-dir auto_design/v9 \\"
echo "      --program auto_design/v9/program_mhb.md \\"
echo "      --phase1-results ${V9_DIR}/phase1_results.tsv \\"
echo "      --max-experiments 20"
