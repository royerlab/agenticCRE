#!/bin/bash
#SBATCH --job-name=evaluate_sequences
#SBATCH --output=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/evaluation_logs/job_%A_%a.out
#SBATCH --error=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/evaluation_logs/job_%A_%a.err
#SBATCH --time=01:00:00
#SBATCH --partition=cpu
#SBATCH --mem=8G
#SBATCH --cpus-per-task=2
#SBATCH --array=0-49

# ==============================================================================
# SLURM Array Job: Evaluate 25 celltypes × 2 approaches = 50 sequences
# ==============================================================================
#
# Usage:
#   sbatch scripts/evaluation/slurm/submit_batch_evaluate.sh
#
# Job mapping:
#   Jobs 0-24:  Simple approach (celltypes 0-24)
#   Jobs 25-49: Weighted approach (celltypes 0-24)
#
# Each job evaluates one evolved sequence using TF motif scanning pipeline:
#   - Scan for TF binding motifs (grelu.interpret.motifs.scan_sequences)
#   - Compute quality scores (motif diversity, ISM weights, significance)
#   - Generate visualizations (motif logos, ISM heatmaps)
#   - Export results (CSV, JSON, PNG)
#
# ==============================================================================

# Create logs directory
mkdir -p /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/evaluation_logs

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
echo "SLURM Array Job: Evaluate Evolved Sequences"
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
echo "Evaluation Pipeline:"
echo "  1. Load evolved sequence from design outputs"
echo "  2. Scan for TF binding motifs (FIMO algorithm, J. Vierstra PWMs)"
echo "  3. Compute ISM-weighted importance scores"
echo "  4. Calculate quality score (motif diversity + ISM weights)"
echo "  5. Generate visualizations (motif logos, ISM heatmaps)"
echo "  6. Export results (CSV, JSON, PNG)"
echo ""
echo "=========================================================================="
echo ""

# ==============================================================================
# Run evaluation
# ==============================================================================

python scripts/evaluation/batch_evaluate_designs.py \
    --celltypes "${CELLTYPE}" \
    --approaches "${APPROACH}" \
    --motif_pval_threshold 0.0001 \
    --motif_top_n 50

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

    # Show evaluation outputs
    CELLTYPE_SAFE=$(echo "${CELLTYPE}" | sed 's/ /_/g' | sed 's/\//_/g')
    OUTPUT_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/evaluations/${CELLTYPE_SAFE}_${APPROACH}"

    if [ -d "$OUTPUT_DIR" ]; then
        echo ""
        echo "Evaluation outputs:"
        echo "  Directory: $OUTPUT_DIR"
        echo "  Files:"
        ls -lh "$OUTPUT_DIR" 2>/dev/null | tail -n +2 | awk '{print "    - " $9 " (" $5 ")"}'

        # Show evaluation score if available
        if [ -f "$OUTPUT_DIR/evaluation_score.json" ]; then
            echo ""
            echo "Evaluation Score:"
            python3 -c "
import json
with open('$OUTPUT_DIR/evaluation_score.json', 'r') as f:
    score = json.load(f)
print(f\"  Total Score: {score['total_score']:.1f}/100\")
print(f\"  Motif Diversity: {score['motif_diversity']}\")
print(f\"  Mean ISM Weight: {score['mean_ism_weight']:.3f}\")
print(f\"  Interpretation: {score['interpretation']}\")
" 2>/dev/null || echo "  (Score details not available)"
        fi
    fi
else
    echo "✗ FAILED"
    echo ""
    echo "Check error log for details:"
    echo "  ${SLURM_SUBMIT_DIR}/results/directed_evo_celltypes_16hpf/logs/evaluation_logs/job_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID}.err"
fi

echo ""
echo "=========================================================================="

# Clean up temporary genomepy cache
echo ""
echo "Cleaning up temporary cache..."
rm -rf "$GENOMEPY_CACHE_DIR" "$GENOMEPY_CONFIG_DIR" 2>/dev/null || true
echo "✓ Cache cleanup complete"

exit ${EXIT_CODE}
