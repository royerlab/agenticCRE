#!/bin/bash
#SBATCH --job-name=muscle_profile
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/reports/muscle_promoters_decima_zf/analysis_%j.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/reports/muscle_promoters_decima_zf/analysis_%j.err
#SBATCH --time=00:30:00
#SBATCH --partition=preempted
#SBATCH --gpus=1 --constraint="[a100|h100|h200]"
#SBATCH --mem=32G
#SBATCH --cpus-per-task=4

# ==============================================================================
# SLURM Job: Analyze Optimized Muscle Promoter Expression Profile
# ==============================================================================

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# ==============================================================================
# GENOMEPY CACHE ISOLATION (CRITICAL!)
# ==============================================================================

# Create isolated cache directories in $TMPDIR
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_${SLURM_JOB_ID}"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_${SLURM_JOB_ID}"

# Clear any existing corrupted caches
echo "Cleaning up any existing genomepy caches..."
rm -rf ~/.local/share/genomepy 2>/dev/null || true
rm -rf ~/.cache/genomepy 2>/dev/null || true
rm -rf /tmp/genomepy* 2>/dev/null || true
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR" 2>/dev/null || true

# Create fresh cache directories
mkdir -p "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR"
echo "✓ Genomepy isolated cache created: $GENOMEPY_CACHE_DIR"
echo ""

# Unset XDG_CACHE_HOME to prevent conflicts
unset XDG_CACHE_HOME

# ==============================================================================
# Load modules and run analysis
# ==============================================================================

module purge
module load anaconda/25.3.1
module load cuda/12.1

conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

echo "=========================================================================="
echo "Job ID:    ${SLURM_JOB_ID}"
echo "Node:      ${SLURM_NODELIST}"
echo "Start:     $(date)"
echo "=========================================================================="
echo ""

python3 scripts/analyze_muscle_promoter_profile.py

EXIT_CODE=$?

echo ""
echo "=========================================================================="
echo "End:       $(date)"
echo "Exit code: ${EXIT_CODE}"
echo "=========================================================================="

# Cleanup
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR" 2>/dev/null || true

exit $EXIT_CODE
