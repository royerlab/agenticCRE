#!/usr/bin/env bash
# submit_experiment.sh — SLURM wrapper for a single AutoDesign V4 experiment.
#
# Usage:
#   ./scripts/auto-design/submit_experiment.sh \
#       --strategy auto_design/strategy.json \
#       [--run-id exp_001] \
#       [--dry-run]
#
# Submits a single GPU job that runs run_experiment.py.
# Output goes to logs/auto-design/experiments/<run_id>/
#
# Requirements:
#   - H200 GPU (for DanioDecima ISM)
#   - conda env: gReLu
#   - Repo is checked out on shared NFS (auto_design/ accessible from GPU node)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# ── Parse arguments ───────────────────────────────────────────────────────────
STRATEGY=""
RUN_ID=""
DRY_RUN_FLAG=""
WORK_DIR=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --strategy) STRATEGY="$2"; shift 2 ;;
        --run-id)   RUN_ID="$2";   shift 2 ;;
        --dry-run)  DRY_RUN_FLAG="--dry-run"; shift ;;
        --work-dir) WORK_DIR="$2"; shift 2 ;;
        *) echo "Unknown arg: $1" >&2; exit 1 ;;
    esac
done

if [[ -z "$STRATEGY" ]]; then
    echo "Usage: $0 --strategy <strategy.json> [--run-id <id>] [--dry-run]" >&2
    exit 1
fi

# Auto-generate run_id if not provided
if [[ -z "$RUN_ID" ]]; then
    RUN_ID="exp_$(date +%Y%m%d_%H%M%S)"
fi

# Resolve absolute path for strategy (SLURM changes cwd)
STRATEGY="$(realpath "$STRATEGY")"

LOG_DIR="${REPO_ROOT}/logs/auto-design/experiments/${RUN_ID}"
mkdir -p "$LOG_DIR"

echo "[submit] Run ID:   $RUN_ID"
echo "[submit] Strategy: $STRATEGY"
echo "[submit] Log dir:  $LOG_DIR"

# ── Write SLURM job script ────────────────────────────────────────────────────
JOB_SCRIPT="${LOG_DIR}/job.sh"

cat > "$JOB_SCRIPT" << SLURM
#!/usr/bin/env bash
#SBATCH --job-name=autodesign_${RUN_ID}
#SBATCH --partition=gpu
#SBATCH --gres=gpu:h200:1
#SBATCH --mem=64G
#SBATCH --cpus-per-task=4
#SBATCH --time=2:30:00
#SBATCH --output=${LOG_DIR}/stdout.log
#SBATCH --error=${LOG_DIR}/stderr.log

set -euo pipefail

echo "[job] Started: \$(date)"
echo "[job] Node: \$(hostname)"
echo "[job] Run ID: ${RUN_ID}"

module load anaconda
module load data.science
module load samtools
conda activate gReLu

# Run directly on GPU node (bypass inner SLURM routing)
export AGENTICCRE_EXECUTION_MODE=direct

cd "${REPO_ROOT}"

python scripts/auto-design/run_experiment.py \\
    --strategy "${STRATEGY}" \\
    --run-id "${RUN_ID}" \\
    --celltype "midbrain hindbrain boundary" \\
    --timepoint 16hpf \\
    ${DRY_RUN_FLAG} \\
    ${WORK_DIR:+--work-dir "${WORK_DIR}"}

echo "[job] Finished: \$(date)"
SLURM

chmod +x "$JOB_SCRIPT"

# ── Submit ────────────────────────────────────────────────────────────────────
JOB_ID=$(sbatch --parsable "$JOB_SCRIPT")
echo "[submit] Submitted SLURM job $JOB_ID"
echo "[submit] Monitor: tail -f ${LOG_DIR}/stdout.log"
echo "[submit] Results: cat ${REPO_ROOT}/auto_design/results.tsv"
