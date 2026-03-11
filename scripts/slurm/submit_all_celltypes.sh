#!/bin/bash
#SBATCH --job-name=design_all_celltypes
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/job_%A_%a.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/job_%A_%a.err
#SBATCH --time=04:00:00
#SBATCH --partition=preempted
#SBATCH --gpus=1 --constraint="[a100|h100|h200]"
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4
#SBATCH --array=0-49

# ==============================================================================
# SLURM Array Job: Design enhancers for 25 celltypes × 2 approaches = 50 jobs
# ==============================================================================
#
# Usage:
#   sbatch scripts/submit_all_celltypes.sh
#
# Job mapping:
#   Jobs 0-24:  Simple approach (celltypes 0-24)
#   Jobs 25-49: Weighted approach (celltypes 0-24)
#
# ==============================================================================

# Create logs directory
mkdir -p /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs

# ==============================================================================
# GENOMEPY CACHE ISOLATION (CRITICAL!)
# Must be set BEFORE loading any modules to prevent cache corruption
# ==============================================================================

# Create per-job isolated cache directories in $TMPDIR (node-local storage)
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}"

# Clear any existing corrupted caches (safety cleanup)
echo "Cleaning up any existing genomepy caches..."
rm -rf ~/.local/share/genomepy 2>/dev/null || true
rm -rf ~/.cache/genomepy 2>/dev/null || true
rm -rf /tmp/genomepy* 2>/dev/null || true
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR" 2>/dev/null || true

# Create fresh per-job cache directories
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
echo "✓ Genomepy isolated cache created: $GENOMEPY_CACHE_DIR"

# Unset XDG_CACHE_HOME to prevent conflicts
unset XDG_CACHE_HOME

# ==============================================================================
# Load required modules (AFTER setting genomepy environment)
# ==============================================================================

module purge
module load anaconda/25.3.1
module load cuda/12.1

# Activate conda environment
conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# ==============================================================================
# Define celltypes (25 celltypes at 16hpf)
# ==============================================================================

CELLTYPES=(
    "adaxial cell"
    "brain"
    "common myeloid progenitor"
    "ectodermal cell"
    "floor plate"
    "hatching gland cell"
    "head mesenchyme"
    "heart"
    "hematopoietic system"
    "lateral mesoderm"
    "lens placode"
    "midbrain hindbrain boundary"
    "myotome"
    "neural crest"
    "neural tube"
    "notochord"
    "optic vesicle"
    "otic placode"
    "paraxial mesoderm"
    "periderm"
    "pronephros"
    "somite"
    "spinal cord neural tube"
    "telencephalon"
    "trigeminal placode"
)

# ==============================================================================
# Map SLURM_ARRAY_TASK_ID to celltype and approach
# ==============================================================================

# Determine approach and celltype index
if [ ${SLURM_ARRAY_TASK_ID} -lt 25 ]; then
    APPROACH="simple"
    CELLTYPE_IDX=${SLURM_ARRAY_TASK_ID}
else
    APPROACH="weighted"
    CELLTYPE_IDX=$((${SLURM_ARRAY_TASK_ID} - 25))
fi

# Get celltype name
CELLTYPE="${CELLTYPES[$CELLTYPE_IDX]}"

# ==============================================================================
# Log job information
# ==============================================================================

echo "=========================================================================="
echo "SLURM Array Job: Design All Celltypes"
echo "=========================================================================="
echo ""
echo "Job ID:       ${SLURM_JOB_ID}"
echo "Array Task:   ${SLURM_ARRAY_TASK_ID}"
echo "Node:         ${SLURM_NODELIST}"
echo "Start Time:   $(date)"
echo ""
echo "Configuration:"
echo "  Celltype:   ${CELLTYPE}"
echo "  Approach:   ${APPROACH}"
echo "  Celltype #: ${CELLTYPE_IDX}"
echo ""
echo "=========================================================================="
echo ""

# ==============================================================================
# Run design
# ==============================================================================

python scripts/design/design_all_celltypes.py \
    --celltype "${CELLTYPE}" \
    --approach "${APPROACH}" \
    --job-id ${SLURM_ARRAY_TASK_ID}

# ==============================================================================
# Log completion
# ==============================================================================

EXIT_CODE=$?

echo ""
echo "=========================================================================="
echo "Job completed"
echo "=========================================================================="
echo ""
echo "Exit code:    ${EXIT_CODE}"
echo "End time:     $(date)"
echo ""

if [ ${EXIT_CODE} -eq 0 ]; then
    echo "✓ SUCCESS"
else
    echo "✗ FAILED"
fi

echo ""
echo "=========================================================================="

exit ${EXIT_CODE}
