#!/usr/bin/env bash
# submit_experiment_v6.sh — submit a single V6 ISM+injection experiment to SLURM GPU queue
#
# Usage:
#   ./submit_experiment_v6.sh --strategy path/to/strategy.json --run-id exp_YYYYMMDD_HHMMSS \
#                             [--work-dir auto_design/v6]
#
# Outputs SLURM job ID to stdout; all other output goes to stderr.

set -euo pipefail

STRATEGY=""
RUN_ID=""
WORK_DIR=""

while [[ $# -gt 0 ]]; do
    case $1 in
        --strategy) STRATEGY="$2"; shift 2 ;;
        --run-id)   RUN_ID="$2";   shift 2 ;;
        --work-dir) WORK_DIR="$2"; shift 2 ;;
        *) echo "[submit_v6] Unknown arg: $1" >&2; exit 1 ;;
    esac
done

[[ -z "$STRATEGY" ]] && { echo "[submit_v6] --strategy required" >&2; exit 1; }
[[ -z "$RUN_ID"   ]] && { echo "[submit_v6] --run-id required"   >&2; exit 1; }

REPO_ROOT="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
LOG_DIR="${REPO_ROOT}/logs/auto-design/experiments/${RUN_ID}"
mkdir -p "${LOG_DIR}"

WORK_DIR_FLAG=""
[[ -n "$WORK_DIR" ]] && WORK_DIR_FLAG="--work-dir \"${REPO_ROOT}/${WORK_DIR}\""

JOB_SCRIPT="${LOG_DIR}/job_v6.sh"
STRATEGY_ABS="${REPO_ROOT}/${STRATEGY}"

cat > "${JOB_SCRIPT}" <<SLURM
#!/usr/bin/env bash
#SBATCH --job-name=autodesign_${RUN_ID}
#SBATCH --partition=gpu
#SBATCH --gres=gpu:h200:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=3:00:00
#SBATCH --output=${LOG_DIR}/stdout.log
#SBATCH --error=${LOG_DIR}/stderr.log

set -euo pipefail

echo "[v6-job] Started: \$(date)"
echo "[v6-job] Node: \$(hostname)"
echo "[v6-job] Run ID: ${RUN_ID}"

module load anaconda
module load data.science
module load samtools
conda activate gReLu

# Run DanioDecima directly on GPU node (no nested SLURM submissions)
export AGENTICCRE_EXECUTION_MODE=direct

cd "${REPO_ROOT}"

python scripts/auto-design/run_experiment_v6.py \\
    --strategy "${STRATEGY_ABS}" \\
    --run-id   "${RUN_ID}" \\
    ${WORK_DIR_FLAG}

echo "[v6-job] Finished: \$(date)"
SLURM

chmod +x "${JOB_SCRIPT}"

JOB_OUTPUT=$(sbatch "${JOB_SCRIPT}" 2>&1)
JOB_ID=$(echo "${JOB_OUTPUT}" | grep -oP '(?<=Submitted batch job )\d+')

if [[ -z "$JOB_ID" ]]; then
    echo "[submit_v6] ERROR: could not parse job ID from: ${JOB_OUTPUT}" >&2
    exit 1
fi

echo "[submit_v6] Run ID:   ${RUN_ID}" >&2
echo "[submit_v6] Strategy: ${STRATEGY}" >&2
echo "[submit_v6] Log dir:  ${LOG_DIR}" >&2
echo "[submit_v6] Submitted SLURM job ${JOB_ID}" >&2
echo "[submit_v6] Monitor: tail -f ${LOG_DIR}/stderr.log" >&2

echo "${JOB_ID}"
