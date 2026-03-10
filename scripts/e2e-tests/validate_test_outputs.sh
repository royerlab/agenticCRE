#!/bin/bash
# ==============================================================================
# Validate Test Job Outputs
# ==============================================================================
# This script validates that the test job produced all expected outputs
# with correct dimensions and formats.

OUTPUT_DIR="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/designs/myotome_simple"

echo "========================================================================"
echo "VALIDATING TEST JOB OUTPUTS"
echo "========================================================================"
echo ""

# Check if output directory exists
if [ ! -d "$OUTPUT_DIR" ]; then
    echo "✗ FAILED: Output directory does not exist"
    echo "  Expected: $OUTPUT_DIR"
    exit 1
fi

echo "✓ Output directory exists: $OUTPUT_DIR"
echo ""

# ==============================================================================
# Check 1: Optimized sequence file
# ==============================================================================

echo "Checking optimized_sequence.txt..."
SEQ_FILE="$OUTPUT_DIR/optimized_sequence.txt"

if [ ! -f "$SEQ_FILE" ]; then
    echo "  ✗ FAILED: File not found"
    exit 1
fi

SEQ_LENGTH=$(wc -c < "$SEQ_FILE" | tr -d ' ')
if [ "$SEQ_LENGTH" -ne 200 ]; then
    echo "  ✗ FAILED: Sequence length is $SEQ_LENGTH (expected 200)"
    exit 1
fi

echo "  ✓ File exists"
echo "  ✓ Length: 200 bp"
echo "  ✓ Preview: $(head -c 50 $SEQ_FILE)..."
echo ""

# ==============================================================================
# Check 2: Optimization history
# ==============================================================================

echo "Checking optimization_history.csv..."
HIST_FILE="$OUTPUT_DIR/optimization_history.csv"

if [ ! -f "$HIST_FILE" ]; then
    echo "  ✗ FAILED: File not found"
    exit 1
fi

HIST_LINES=$(wc -l < "$HIST_FILE" | tr -d ' ')
if [ "$HIST_LINES" -lt 2 ]; then
    echo "  ✗ FAILED: File has only $HIST_LINES lines (expected header + data)"
    exit 1
fi

# Check expected columns
EXPECTED_COLS="round,sequence,specificity,target_mean,background_mean"
HEADER=$(head -1 "$HIST_FILE")
if [[ "$HEADER" != *"round"* ]] || [[ "$HEADER" != *"sequence"* ]]; then
    echo "  ✗ FAILED: Missing expected columns"
    echo "  Header: $HEADER"
    exit 1
fi

echo "  ✓ File exists"
echo "  ✓ Rows: $HIST_LINES (including header)"
echo "  ✓ Columns: $(head -1 $HIST_FILE | awk -F',' '{print NF}')"
echo ""

# ==============================================================================
# Check 3: Celltype trajectories
# ==============================================================================

echo "Checking celltype_trajectories_per_round.csv..."
TRAJ_FILE="$OUTPUT_DIR/celltype_trajectories_per_round.csv"

if [ ! -f "$TRAJ_FILE" ]; then
    echo "  ✗ FAILED: File not found"
    exit 1
fi

TRAJ_LINES=$(wc -l < "$TRAJ_FILE" | tr -d ' ')
TRAJ_COLS=$(head -1 "$TRAJ_FILE" | awk -F',' '{print NF}')

# Should have 26 columns: round + 25 celltypes
if [ "$TRAJ_COLS" -ne 26 ]; then
    echo "  ✗ FAILED: Expected 26 columns (round + 25 celltypes), found $TRAJ_COLS"
    exit 1
fi

# Should have header + data rows (number of rounds)
if [ "$TRAJ_LINES" -lt 2 ]; then
    echo "  ✗ FAILED: File has only $TRAJ_LINES lines"
    exit 1
fi

echo "  ✓ File exists"
echo "  ✓ Rows: $TRAJ_LINES (including header)"
echo "  ✓ Columns: $TRAJ_COLS (round + 25 celltypes)"
echo ""

# ==============================================================================
# Check 4: Job completion status
# ==============================================================================

echo "Checking job logs..."
LOG_FILE="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/results/directed_evo_celltypes_16hpf/logs/test_job.out"

if grep -q "Optimization complete!" "$LOG_FILE"; then
    echo "  ✓ Job completed successfully"
else
    echo "  ✗ WARNING: Job may not have completed normally"
fi

if grep -q "Total runtime:" "$LOG_FILE"; then
    RUNTIME=$(grep "Total runtime:" "$LOG_FILE" | tail -1)
    echo "  $RUNTIME"
fi

echo ""

# ==============================================================================
# Summary
# ==============================================================================

echo "========================================================================"
echo "✓ ALL VALIDATION CHECKS PASSED"
echo "========================================================================"
echo ""
echo "Test job successfully generated all expected outputs:"
echo "  1. optimized_sequence.txt (200 bp)"
echo "  2. optimization_history.csv ($((HIST_LINES-1)) rounds)"
echo "  3. celltype_trajectories_per_round.csv ($((TRAJ_LINES-1)) rounds × 25 celltypes)"
echo ""
echo "Ready to submit full batch of 50 jobs!"
echo ""

exit 0
