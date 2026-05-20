#!/bin/bash
# ---------------------------------------------------------------------------
# Convenience wrapper for seed exploration experiments
#
# Prepares endogenous sequences (if markers are known), then submits SLURM jobs.
#
# Usage:
#   ./05_run_exploration.sh <celltype> [extra_seeds] [output_suffix]
#
# Examples:
#   # Adaxial cell: 5 base seeds + 3 endogenous (default)
#   ./05_run_exploration.sh "adaxial cell"
#
#   # MHB round 2: 8 extra random seeds only (no endogenous)
#   ./05_run_exploration.sh "midbrain hindbrain boundary" 8 "extended-seeds"
#
#   # Custom cell type: 5 base seeds, no endogenous (DE will be attempted)
#   ./05_run_exploration.sh "notochord"
#
# Arguments:
#   celltype       Target cell type (required)
#   extra_seeds    Number of additional random seeds beyond the base 5 (default: 0)
#                  If >0, only extra seeds are used (no base seeds, no endogenous)
#   output_suffix  Optional suffix for output directory name
# ---------------------------------------------------------------------------

set -euo pipefail

CELLTYPE="${1:?Usage: $0 <celltype> [extra_seeds] [output_suffix]}"
EXTRA_SEEDS="${2:-0}"
OUTPUT_SUFFIX="${3:-}"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

# Clean celltype for filenames
CELLTYPE_CLEAN=$(echo "$CELLTYPE" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9]/_/g' | sed 's/__*/_/g' | sed 's/^_//;s/_$//')

echo "========================================"
echo "Seed Exploration Launcher"
echo "========================================"
echo "  Cell type: $CELLTYPE"
echo "  Extra seeds: $EXTRA_SEEDS"
echo "  Output suffix: ${OUTPUT_SUFFIX:-'(none)'}"
echo ""

# --- Determine seed list ---

BASE_SEEDS="42,0,1,123,999"

if [ "$EXTRA_SEEDS" -gt 0 ]; then
    # Generate extra random seeds (deterministic from a pool)
    EXTRA_SEED_POOL=(7 13 37 77 256 512 777 2024 314 617 1337 8888 4242 9999 1024 2048)
    EXTRA_SEED_LIST=""
    for ((i=0; i<EXTRA_SEEDS && i<${#EXTRA_SEED_POOL[@]}; i++)); do
        if [ -n "$EXTRA_SEED_LIST" ]; then
            EXTRA_SEED_LIST="${EXTRA_SEED_LIST},${EXTRA_SEED_POOL[$i]}"
        else
            EXTRA_SEED_LIST="${EXTRA_SEED_POOL[$i]}"
        fi
    done
    SEEDS="$EXTRA_SEED_LIST"
    echo "  Mode: Extra seeds only (no base seeds, no endogenous)"
    echo "  Seeds: $SEEDS"
else
    SEEDS="$BASE_SEEDS"
    echo "  Mode: Base experiment (5 seeds + endogenous)"
    echo "  Seeds: $SEEDS"
fi

# --- Prepare endogenous sequences (only for base experiments) ---

ENDO_JSON=""
if [ "$EXTRA_SEEDS" -eq 0 ]; then
    ENDO_JSON="${SCRIPT_DIR}/endogenous_sequences_${CELLTYPE_CLEAN}.json"

    if [ -f "$ENDO_JSON" ]; then
        echo ""
        echo "  Found existing endogenous sequences: $ENDO_JSON"
        N_ENDO=$(python3 -c "import json; print(json.load(open('${ENDO_JSON}'))['n_sequences'])")
        echo "  Contains $N_ENDO sequences"
    else
        echo ""
        echo "--- Step 1: Preparing endogenous sequences ---"
        echo "  Running: 01_prepare_endogenous_sequences.py --celltype '$CELLTYPE'"

        # Load modules needed for DE analysis
        module load anaconda 2>/dev/null || true
        module load data.science 2>/dev/null || true
        conda activate gReLu 2>/dev/null || true

        python "${SCRIPT_DIR}/01_prepare_endogenous_sequences.py" \
            --celltype "$CELLTYPE" \
            --output "$ENDO_JSON"

        if [ ! -f "$ENDO_JSON" ]; then
            echo ""
            echo "WARNING: Endogenous sequence preparation failed."
            echo "  Proceeding with random seeds only."
            ENDO_JSON=""
        fi
    fi
fi

# --- Submit SLURM job ---

echo ""
echo "--- Submitting SLURM job ---"
echo ""

SUBMIT_CMD="${SCRIPT_DIR}/03_submit_seed_exploration.sh"
SUBMIT_ARGS=("$CELLTYPE" "$SEEDS" "$ENDO_JSON" "$OUTPUT_SUFFIX")

echo "  Command: bash $SUBMIT_CMD ${SUBMIT_ARGS[*]}"
echo ""

bash "$SUBMIT_CMD" "${SUBMIT_ARGS[@]}"

echo ""
echo "========================================"
echo "Job submitted!"
echo "========================================"
echo ""
echo "Monitor with:"
echo "  squeue -u \$USER -n seed_exp_${CELLTYPE_CLEAN}"
echo ""
echo "Check logs:"

if [ -n "$OUTPUT_SUFFIX" ]; then
    DIR_NAME="seed-exploration-${CELLTYPE_CLEAN}-${OUTPUT_SUFFIX}"
else
    DIR_NAME="seed-exploration-${CELLTYPE_CLEAN}"
fi

echo "  ls ${REPO_ROOT}/results/${DIR_NAME}/logs/"
echo ""
echo "Analyze results when complete:"
echo "  python ${SCRIPT_DIR}/04_analyze_seed_exploration.py \\"
echo "      --results-dir ${REPO_ROOT}/results/${DIR_NAME} \\"
echo "      --celltype '$CELLTYPE'"
