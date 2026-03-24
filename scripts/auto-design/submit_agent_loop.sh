#!/usr/bin/env bash
# submit_agent_loop.sh — Run the AutoDesign agent loop as an overnight SLURM job.
#
# The loop itself is CPU-only (just Claude API calls + squeue polling).
# Each experiment is submitted as a child GPU job and waited on.
#
# Usage:
#   ./scripts/auto-design/submit_agent_loop.sh [--max-experiments 20] [--target-score 0.76]
#
# To stop gracefully mid-run:
#   touch auto_design/.stop

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

MAX_EXPERIMENTS=20
TARGET_SCORE=0.76

while [[ $# -gt 0 ]]; do
    case "$1" in
        --max-experiments) MAX_EXPERIMENTS="$2"; shift 2 ;;
        --target-score)    TARGET_SCORE="$2";    shift 2 ;;
        *) echo "Unknown arg: $1" >&2; exit 1 ;;
    esac
done

TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
LOG_DIR="${REPO_ROOT}/logs/auto-design/loop_${TIMESTAMP}"
mkdir -p "$LOG_DIR"

JOB_SCRIPT="${LOG_DIR}/loop_job.sh"

cat > "$JOB_SCRIPT" << SLURM
#!/usr/bin/env bash
#SBATCH --job-name=autodesign_loop
#SBATCH --partition=cpu
#SBATCH --mem=4G
#SBATCH --cpus-per-task=1
#SBATCH --time=23:00:00
#SBATCH --output=${LOG_DIR}/stdout.log
#SBATCH --error=${LOG_DIR}/stderr.log

set -euo pipefail
echo "[loop-job] Started: \$(date)"
echo "[loop-job] Node: \$(hostname)"

module load anaconda
module load data.science
conda activate gReLu

export ANTHROPIC_API_KEY="\${ANTHROPIC_API_KEY:?Need ANTHROPIC_API_KEY set}"

cd "${REPO_ROOT}"

python scripts/auto-design/agent_loop.py \\
    --max-experiments ${MAX_EXPERIMENTS} \\
    --target-score    ${TARGET_SCORE}

echo "[loop-job] Finished: \$(date)"
SLURM

chmod +x "$JOB_SCRIPT"

JOB_ID=$(sbatch --parsable "$JOB_SCRIPT")
echo "[submit] Agent loop submitted: SLURM job $JOB_ID"
echo "[submit] Max experiments: $MAX_EXPERIMENTS,  target score: $TARGET_SCORE"
echo "[submit] Log:  tail -f ${LOG_DIR}/stdout.log"
echo "[submit] Stop: touch ${REPO_ROOT}/auto_design/.stop"
echo "[submit] Plot: ${REPO_ROOT}/auto_design/progress.png"
