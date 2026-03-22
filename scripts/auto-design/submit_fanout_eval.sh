#!/usr/bin/env bash
# submit_fanout_eval.sh — Submit a fanout AutoDesign eval run as a SLURM job.
#
# Usage:
#   ./scripts/auto-design/submit_fanout_eval.sh [--rounds N] [--agents N] [--steps N]
#
# The entire fanout loop runs ON the GPU node:
#   - fanout calls Anthropic API for strategy proposals
#   - eval_strategy.sh detects GPU (nvidia-smi) → runs ISM directly (no nested SLURM)
#   - All stdout/stderr captured in logs/auto-design/

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# ── Defaults ──────────────────────────────────────────────────────────────────
# 1 round × 8 agents × 100 steps × ~50s/step ≈ 11h → 14h SLURM limit
ROUNDS=1
N_AGENTS=8
DRY_RUN=0
PARTITION="gpu"
GRES="gpu:h200:1"
MEM="64G"
TIME="14:00:00"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --rounds)   ROUNDS="$2";    shift 2 ;;
        --agents)   N_AGENTS="$2";  shift 2 ;;
        --dry-run)  DRY_RUN=1;      shift ;;
        --partition) PARTITION="$2"; shift 2 ;;
        *) echo "Unknown arg: $1"; exit 1 ;;
    esac
done

# ── Log directory ──────────────────────────────────────────────────────────────
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
LOG_DIR="${REPO_ROOT}/logs/auto-design/run_${TIMESTAMP}"
mkdir -p "$LOG_DIR"

echo "[submit] rounds=$ROUNDS agents=$N_AGENTS dry_run=$DRY_RUN"
echo "[submit] logs → $LOG_DIR"

# ── Write SLURM job script ─────────────────────────────────────────────────────
JOB_SCRIPT="${LOG_DIR}/job.sh"
cat > "$JOB_SCRIPT" << SLURM
#!/usr/bin/env bash
#SBATCH --job-name=autodesign_fanout
#SBATCH --partition=${PARTITION}
#SBATCH --gres=${GRES}
#SBATCH --mem=${MEM}
#SBATCH --cpus-per-task=8
#SBATCH --time=${TIME}
#SBATCH --output=${LOG_DIR}/stdout.log
#SBATCH --error=${LOG_DIR}/stderr.log

# NOTE: do NOT use set -euo pipefail here — it propagates into `source .bashrc`
# and causes immediate exit when conda/other init commands return non-zero.
set -e

echo "=== AutoDesign fanout run ===" | tee -a ${LOG_DIR}/stdout.log
echo "Job ID:    \$SLURM_JOB_ID"    | tee -a ${LOG_DIR}/stdout.log
echo "Node:      \$SLURMD_NODENAME" | tee -a ${LOG_DIR}/stdout.log
echo "Started:   \$(date)"          | tee -a ${LOG_DIR}/stdout.log
echo "Rounds:    ${ROUNDS}"         | tee -a ${LOG_DIR}/stdout.log
echo "Agents:    ${N_AGENTS}"       | tee -a ${LOG_DIR}/stdout.log
echo "Log dir:   ${LOG_DIR}"        | tee -a ${LOG_DIR}/stdout.log

# ── Environment ───────────────────────────────────────────────────────────────
# conda activate doesn't work in non-interactive SLURM shells.
# Prepend gReLu bin directly so fanout, python etc. are on PATH.
export PATH="/home/yang-joon.kim/.conda/envs/gReLu/bin:\$PATH"

# Load API keys from .bashrc — temporarily disable set -e so conda init
# commands (which return non-zero) don't kill the job.
set +e
source /home/yang-joon.kim/.bashrc 2>/dev/null
set -e

# Run ISM in-process (we're ON the GPU node)
export AGENTICCRE_EXECUTION_MODE=direct
# Use Anthropic API directly (no OpenRouter needed)
export FANOUT_API_BACKEND=anthropic
# Output CSVs to a shared path visible from both login and compute nodes
export AGENTICCRE_SLURM_OUTPUT_DIR="${LOG_DIR}/ism_runs"
mkdir -p "\${AGENTICCRE_SLURM_OUTPUT_DIR}"

# Seed diversity: each eval_strategy.sh call atomically claims the next seed
# from the ASSIGNED_SEEDS list in eval_strategy.sh, overriding the LLM's choice.
export AUTODESIGN_SEED_COUNTER_DIR="${LOG_DIR}"

export AUTODESIGN_DRY_RUN=${DRY_RUN}
export PYTHONUNBUFFERED=1

cd ${REPO_ROOT}

echo "=== nvidia-smi ===" | tee -a ${LOG_DIR}/stdout.log
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader 2>&1 | tee -a ${LOG_DIR}/stdout.log
echo ""

echo "=== fanout run ===" | tee -a ${LOG_DIR}/stdout.log
${SCRIPT_DIR}/fanout_run.sh \
    --celltype mhb \
    --rounds ${ROUNDS} \
    --agents ${N_AGENTS} \
    2>&1 | tee -a ${LOG_DIR}/stdout.log

echo "" | tee -a ${LOG_DIR}/stdout.log
echo "=== post-run report ===" | tee -a ${LOG_DIR}/stdout.log
python ${SCRIPT_DIR}/report_run.py \
    --log-dir ${LOG_DIR} \
    --output ${LOG_DIR}/report.md \
    2>&1 | tee -a ${LOG_DIR}/stdout.log
echo "Report: ${LOG_DIR}/report.md" | tee -a ${LOG_DIR}/stdout.log

echo "" | tee -a ${LOG_DIR}/stdout.log
echo "=== Done: \$(date) ===" | tee -a ${LOG_DIR}/stdout.log
SLURM

chmod +x "$JOB_SCRIPT"

# ── Submit ────────────────────────────────────────────────────────────────────
echo "[submit] Submitting: sbatch $JOB_SCRIPT"
JOB_ID=$(sbatch --parsable "$JOB_SCRIPT")
echo "[submit] Job ID: $JOB_ID"
echo "[submit] Monitor with:"
echo "  squeue -j $JOB_ID"
echo "  tail -f $LOG_DIR/stdout.log"
echo "  tail -f $LOG_DIR/stderr.log"
echo ""
echo "[submit] Results will appear in:"
echo "  $LOG_DIR/ism_runs/   (trajectory CSVs per strategy)"
echo "  $LOG_DIR/stdout.log  (fanout output + ISM progress)"

# Save job info for later inspection
echo "$JOB_ID" > "${LOG_DIR}/job_id.txt"
echo "sbatch $JOB_SCRIPT" > "${LOG_DIR}/submit_cmd.txt"
