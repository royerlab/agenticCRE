#!/bin/bash
#SBATCH --job-name=fsp_runs
#SBATCH --output=reports/fastseqprop_runs/slurm_%A_%a.out
#SBATCH --error=reports/fastseqprop_runs/slurm_%A_%a.err
#SBATCH --time=08:00:00
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --array=1-3

# ============================================================
# FastSeqProp + ISM runs for MHB and adaxial cell
# ============================================================
# Task 1: FastSeqProp MHB (500 steps, log_gap)
# Task 2: FastSeqProp adaxial (500 steps, log_gap)
# Task 3: ISM adaxial (100 rounds, log_gap) — missing baseline
# ============================================================

echo "=============================================="
echo "FastSeqProp / ISM Runs"
echo "=============================================="
echo "Job ID: $SLURM_JOB_ID"
echo "Array Task ID: $SLURM_ARRAY_TASK_ID"
echo "Node: $SLURM_NODELIST"
echo "Start Time: $(date)"
echo "=============================================="
echo ""

PROJECT_DIR="${SLURM_SUBMIT_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)}"
: "${DECIMA_CHECKPOINT_DIR:?set DECIMA_CHECKPOINT_DIR (see docs/reference/DATA.md)}"

# Create directories
mkdir -p $PROJECT_DIR/reports/fastseqprop_runs
mkdir -p $PROJECT_DIR/results/fastseqprop_mhb
mkdir -p $PROJECT_DIR/results/fastseqprop_adaxial
mkdir -p $PROJECT_DIR/results/adaxial_log_gap

# Environment setup
source /etc/profile.d/modules.sh
module load anaconda
module load data.science
eval "$(conda shell.bash hook)"
conda activate gReLu

echo "Environment check:"
python --version
nvidia-smi --query-gpu=name,memory.total --format=csv
echo ""

cd $PROJECT_DIR

case $SLURM_ARRAY_TASK_ID in
    1)
        echo ">>> Task 1: FastSeqProp MHB (500 steps, log_gap)"
        python scripts/run-ISM/run_fastseqprop_mhb.py
        ;;
    2)
        echo ">>> Task 2: FastSeqProp adaxial cell (500 steps, log_gap)"
        python scripts/run-ISM/run_fastseqprop_adaxial.py
        ;;
    3)
        echo ">>> Task 3: ISM adaxial cell (100 rounds, log_gap)"
        python scripts/run-ISM/run_adaxial_log_gap.py
        ;;
    *)
        echo "ERROR: Unknown task ID $SLURM_ARRAY_TASK_ID"
        exit 1
        ;;
esac

exit_code=$?

echo ""
echo "=============================================="
echo "Task $SLURM_ARRAY_TASK_ID completed with exit code: $exit_code"
echo "End Time: $(date)"
echo "=============================================="

exit $exit_code
