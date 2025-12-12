#!/bin/bash

# Wrapper script to run muscle promoter analysis with genomepy cache isolation

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# ==============================================================================
# GENOMEPY CACHE ISOLATION (CRITICAL!)
# ==============================================================================

# Create isolated cache directories in $TMPDIR
export GENOMEPY_CACHE_DIR="$TMPDIR/genomepy_cache_muscle_analysis_$$"
export GENOMEPY_CONFIG_DIR="$TMPDIR/genomepy_config_muscle_analysis_$$"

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

python3 scripts/analyze_muscle_promoter_profile.py

EXIT_CODE=$?

# Cleanup
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR" 2>/dev/null || true

exit $EXIT_CODE
