#!/bin/bash
# ---------------------------------------------------------------------------
# Cross-Locus ISM Comparison — Full Experiment Launcher
#
# Submits 32 jobs: 8 seeds x 2 NEW loci x 2 cell types
#
# chr4 (MHB_default) data already exists in the seed-exploration worktree:
#   /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/
#   results/seed-exploration-log-gap-{midbrain_hindbrain_boundary,adaxial_cell}/
# Those runs used the same objective (log_gap, eps=0.1), 100 rounds, same seeds.
#
# Usage:
#   bash launch_full_experiment.sh [--dry-run]
#
# Seeds (matched to existing chr4 log-gap runs):
#   MHB:     42,0,1,123,999 (random) + mbd3b,si:ch211-212k18.5,sox19a (endogenous)
#   Adaxial: 42,0,1,123,999 (random) + acta1a,apobec2a,txlnba (endogenous)
#
# New loci: pIGLET14a (chr14), pIGLET24b (chr24)
# ---------------------------------------------------------------------------

set -euo pipefail

DRY_RUN=false
if [ "${1:-}" = "--dry-run" ]; then
    DRY_RUN=true
    echo "[DRY RUN] Commands will be printed but not executed"
    echo ""
fi

# Repository root
REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-ism-construct"
if [ ! -d "$REPO_ROOT" ]; then
    REPO_ROOT="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE"
fi

SUBMIT_SCRIPT="${REPO_ROOT}/scripts/cross_locus/submit_cross_locus.sh"
ENDO_DIR="${REPO_ROOT}/scripts/seed_exploration"

# --- Experiment parameters ---

# Only pIGLET loci — chr4 (MHB_default) already done
LOCI=("pIGLET14a" "pIGLET24b")
ROUNDS=100
OBJECTIVE="log_gap"

# MHB seeds: matched to existing chr4 log-gap data
MHB_CELLTYPE="midbrain hindbrain boundary"
MHB_SEEDS="42,0,1,123,999"
MHB_ENDO="${ENDO_DIR}/endogenous_sequences.json"

# Adaxial seeds: matched to existing chr4 log-gap data
ADAXIAL_CELLTYPE="adaxial cell"
ADAXIAL_SEEDS="42,0,1,123,999"
ADAXIAL_ENDO="${ENDO_DIR}/endogenous_sequences_adaxial_cell.json"

# --- Pre-flight checks ---

echo "========================================"
echo "CROSS-LOCUS ISM COMPARISON"
echo "Full Experiment Launcher"
echo "========================================"
echo ""
echo "NOTE: chr4 (MHB_default) data reused from existing seed-exploration log-gap runs."
echo "  Source: agenticCRE-seed-exploration/results/seed-exploration-log-gap-*/"
echo ""
echo "Parameters:"
echo "  New loci:   ${LOCI[*]}"
echo "  Rounds:     ${ROUNDS}"
echo "  Objective:  ${OBJECTIVE}"
echo ""
echo "MHB:"
echo "  Seeds:      ${MHB_SEEDS}"
echo "  Endogenous: ${MHB_ENDO}"
echo ""
echo "Adaxial:"
echo "  Seeds:      ${ADAXIAL_SEEDS}"
echo "  Endogenous: ${ADAXIAL_ENDO}"
echo ""

# Validate endogenous files exist
for f in "$MHB_ENDO" "$ADAXIAL_ENDO"; do
    if [ ! -f "$f" ]; then
        echo "ERROR: Endogenous file not found: $f"
        exit 1
    fi
done

# Validate chr4 data exists
CHR4_DATA="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/results"
for ct_dir in "seed-exploration-log-gap-midbrain_hindbrain_boundary" "seed-exploration-log-gap-adaxial_cell"; do
    if [ ! -d "${CHR4_DATA}/${ct_dir}" ]; then
        echo "ERROR: Existing chr4 data not found: ${CHR4_DATA}/${ct_dir}"
        echo "  You may need to re-run chr4 jobs, or adjust LOCI to include MHB_default."
        exit 1
    fi
done
echo "Existing chr4 data found at: ${CHR4_DATA}/"
echo ""

TOTAL_NEW=$((8 * ${#LOCI[@]} * 2))
echo "Total new jobs: ${TOTAL_NEW} (8 seeds x ${#LOCI[@]} loci x 2 cell types)"
echo "Existing chr4:  16 (8 seeds x 2 cell types, already complete)"
echo "Grand total:    $((TOTAL_NEW + 16)) conditions for analysis"
echo "Estimated GPU-hours: ~$((TOTAL_NEW * 14 / 10))h (${TOTAL_NEW} x ~1.4h each)"
echo ""

# --- Submit jobs ---

JOB_COUNT=0
JOB_IDS=()

submit_wave() {
    local celltype="$1"
    local seeds="$2"
    local endo_json="$3"
    local locus="$4"

    local cmd="bash ${SUBMIT_SCRIPT} \"${celltype}\" ${locus} \"${seeds}\" ${endo_json} ${ROUNDS} ${OBJECTIVE}"

    if [ "$DRY_RUN" = true ]; then
        echo "[DRY RUN] $cmd"
    else
        echo "Submitting: ${celltype} @ ${locus}..."
        JOB_ID=$(bash "${SUBMIT_SCRIPT}" "${celltype}" "${locus}" "${seeds}" "${endo_json}" "${ROUNDS}" "${OBJECTIVE}" 2>&1 | grep -oP 'Submitted batch job \K\d+' || echo "FAILED")
        if [ "$JOB_ID" != "FAILED" ]; then
            JOB_IDS+=("$JOB_ID")
            echo "  -> Job ID: $JOB_ID"
        else
            echo "  -> SUBMISSION FAILED"
        fi
    fi

    JOB_COUNT=$((JOB_COUNT + 1))
}

# Submit 4 waves (2 cell types x 2 new loci)
for LOCUS in "${LOCI[@]}"; do
    submit_wave "$MHB_CELLTYPE" "$MHB_SEEDS" "$MHB_ENDO" "$LOCUS"
    submit_wave "$ADAXIAL_CELLTYPE" "$ADAXIAL_SEEDS" "$ADAXIAL_ENDO" "$LOCUS"
done

echo ""
echo "========================================"
echo "Submitted ${JOB_COUNT} array jobs (${TOTAL_NEW} total tasks)"
if [ ${#JOB_IDS[@]} -gt 0 ]; then
    echo "Job IDs: ${JOB_IDS[*]}"
    echo ""
    echo "Monitor progress:"
    echo "  squeue -u \$USER -n xlocus*"
    echo "  sacct -j $(IFS=,; echo "${JOB_IDS[*]}") --format=JobID,State,Elapsed,MaxRSS"
fi
echo ""
echo "After completion, run:"
echo "  python scripts/cross_locus/analyze_cross_locus.py"
echo "  python scripts/cross_locus/predict_final_sequences.py"
echo "========================================"
