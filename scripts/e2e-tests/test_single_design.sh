#!/bin/bash
#
# Test script for single design
# Tests one celltype with simple approach before running full batch
#
# Usage: bash scripts/test_single_design.sh

echo "========================================================================"
echo "TEST SINGLE DESIGN: myotome (simple approach)"
echo "========================================================================"
echo ""
echo "This is a test run to verify scripts work correctly before submitting"
echo "the full batch of 50 jobs."
echo ""

# Load modules
echo "Loading modules..."
module purge
module load anaconda/25.3.1
module load cuda/12.1

# Activate conda environment
echo "Activating conda environment..."
conda activate /hpc/mydata/yang-joon.kim/.conda/envs/gReLu

# Navigate to repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Show environment info
echo ""
echo "Environment check:"
python --version
which python
echo ""

# Verify packages
echo "Checking required packages..."
python -c "
packages = ['numpy', 'pandas', 'scipy', 'matplotlib', 'torch']
for pkg in packages:
    try:
        __import__(pkg)
        print(f'  ✓ {pkg}')
    except ImportError:
        print(f'  ✗ {pkg} MISSING!')
"
echo ""

# Run test design
echo "========================================================================"
echo "Starting design optimization..."
echo "========================================================================"
echo ""
echo "Target: myotome"
echo "Approach: simple"
echo "Expected runtime: ~50-70 minutes"
echo ""
echo "Output will be saved to:"
echo "  results/directed_evo_celltypes_16hpf/designs/myotome_simple/"
echo ""

time python scripts/design/design_all_celltypes.py \
    --celltype myotome \
    --approach simple

EXIT_CODE=$?

echo ""
echo "========================================================================"
echo "TEST COMPLETE"
echo "========================================================================"
echo ""

if [ $EXIT_CODE -eq 0 ]; then
    echo "✓ SUCCESS! Design completed without errors."
    echo ""
    echo "Checking output files..."

    OUTPUT_DIR="results/directed_evo_celltypes_16hpf/designs/myotome_simple"

    if [ -f "$OUTPUT_DIR/optimized_sequence.txt" ]; then
        echo "  ✓ optimized_sequence.txt"
        SEQ_LEN=$(wc -c < "$OUTPUT_DIR/optimized_sequence.txt")
        echo "    Sequence length: $SEQ_LEN bp"
    else
        echo "  ✗ optimized_sequence.txt MISSING"
    fi

    if [ -f "$OUTPUT_DIR/optimization_history.csv" ]; then
        HIST_LINES=$(wc -l < "$OUTPUT_DIR/optimization_history.csv")
        echo "  ✓ optimization_history.csv ($HIST_LINES rows)"
    else
        echo "  ✗ optimization_history.csv MISSING"
    fi

    if [ -f "$OUTPUT_DIR/celltype_trajectories_per_round.csv" ]; then
        TRAJ_LINES=$(wc -l < "$OUTPUT_DIR/celltype_trajectories_per_round.csv")
        TRAJ_COLS=$(head -1 "$OUTPUT_DIR/celltype_trajectories_per_round.csv" | awk -F',' '{print NF}')
        echo "  ✓ celltype_trajectories_per_round.csv ($TRAJ_LINES rows, $TRAJ_COLS columns)"
    else
        echo "  ✗ celltype_trajectories_per_round.csv MISSING"
    fi

    echo ""
    echo "========================================================================"
    echo "NEXT STEPS"
    echo "========================================================================"
    echo ""
    echo "Test passed! Ready to submit full batch:"
    echo ""
    echo "  1. Submit all 50 jobs:"
    echo "     sbatch scripts/submit_all_celltypes.sh"
    echo ""
    echo "  2. Monitor progress:"
    echo "     python scripts/monitor_designs.py --watch"
    echo ""

else
    echo "✗ FAILED! Design encountered errors (exit code: $EXIT_CODE)"
    echo ""
    echo "Please review the error messages above and fix any issues before"
    echo "submitting the full batch."
    echo ""
fi

exit $EXIT_CODE
