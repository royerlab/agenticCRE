#!/bin/bash
#SBATCH --job-name=test_myotome_norm_sim
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/test_myotome_normalized_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/test_myotome_normalized_%j.err
#SBATCH --time=04:00:00
#SBATCH --partition=preempted
#SBATCH --gpus=1 --constraint="[a100|h100|h200]"
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4

# ==============================================================================
# Test Job: Myotome with Normalized Similarity Weights
# ==============================================================================
#
# Purpose: Test the normalized similarity fix ([-1,1] → [0,1])
# Expected: Improved performance vs old weighted approach
#
# ==============================================================================

echo "=========================================================================="
echo "TEST: Myotome with Normalized Similarity"
echo "=========================================================================="
echo ""
echo "Job ID:       ${SLURM_JOB_ID}"
echo "Node:         ${SLURM_NODELIST}"
echo "Start Time:   $(date)"
echo ""
echo "Testing normalization fix:"
echo "  similarity_normalized = (similarity + 1) / 2  # [-1,1] → [0,1]"
echo "  power = 2.0 (quadratic weighting)"
echo ""
echo "=========================================================================="
echo ""

# ==============================================================================
# GENOMEPY CACHE ISOLATION
# ==============================================================================

export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}"

# Clean up any existing caches
rm -rf ~/.local/share/genomepy 2>/dev/null || true
rm -rf ~/.cache/genomepy 2>/dev/null || true
rm -rf /tmp/genomepy* 2>/dev/null || true
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR" 2>/dev/null || true

# Create fresh cache directories
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
echo "✓ Genomepy isolated cache created: $GENOMEPY_CACHE_DIR"

unset XDG_CACHE_HOME

# ==============================================================================
# Load modules
# ==============================================================================

module purge
module load anaconda/25.3.1
module load cuda/12.1

# Activate conda environment
conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# ==============================================================================
# Backup old weighted design
# ==============================================================================

OLD_DIR="results/directed_evo_celltypes_16hpf/designs/myotome_weighted"
BACKUP_DIR="results/directed_evo_celltypes_16hpf/designs/myotome_weighted_OLD_unnormalized"

if [ -d "$OLD_DIR" ]; then
    echo "Backing up old myotome_weighted design..."
    mv "$OLD_DIR" "$BACKUP_DIR"
    echo "✓ Backed up to: $BACKUP_DIR"
else
    echo "No existing myotome_weighted to backup"
fi

echo ""

# ==============================================================================
# Run design with NORMALIZED similarity
# ==============================================================================

python scripts/design/design_all_celltypes.py \
    --celltype "myotome" \
    --approach "weighted"

# ==============================================================================
# Log completion
# ==============================================================================

EXIT_CODE=$?

echo ""
echo "=========================================================================="
echo "Test job completed"
echo "=========================================================================="
echo ""
echo "Exit code:    ${EXIT_CODE}"
echo "End time:     $(date)"
echo ""

if [ ${EXIT_CODE} -eq 0 ]; then
    echo "✓ SUCCESS"
    echo ""
    echo "Next steps:"
    echo "  1. Compare results:"
    echo "     - Simple: results/directed_evo_celltypes_16hpf/designs/myotome_simple/"
    echo "     - Weighted (OLD): results/directed_evo_celltypes_16hpf/designs/myotome_weighted_OLD_unnormalized/"
    echo "     - Weighted (NEW): results/directed_evo_celltypes_16hpf/designs/myotome_weighted/"
    echo "  2. If improved, re-run all 25 celltypes with normalized similarities"
else
    echo "✗ FAILED"
fi

echo ""
echo "=========================================================================="

exit ${EXIT_CODE}
