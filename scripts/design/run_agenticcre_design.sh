#!/bin/bash
#SBATCH --job-name=agenticcre_design
#SBATCH --output=logs/agenticcre_design_%j.out
#SBATCH --error=logs/agenticcre_design_%j.err
#SBATCH --time=2:00:00
#SBATCH --mem=64G
#SBATCH --gres=gpu:1
#SBATCH --partition=gpu

# =============================================================================
# AgenticCRE Design Job
# =============================================================================
# This script runs the AgenticCRE CLI to design a cis-regulatory element.
# The chain-of-thought reasoning will be captured in the log file.
#
# Usage:
#   sbatch scripts/run_agenticcre_design.sh "Design an eye enhancer at 24hpf"
#
# Or interactively (on a GPU node):
#   srun --gres=gpu:1 --mem=64G --time=2:00:00 --pty bash
#   source scripts/run_agenticcre_design.sh "Design an eye enhancer at 24hpf"
# =============================================================================

# Get the design goal from argument or use default
DESIGN_GOAL="${1:-Design an eye-specific enhancer at 24hpf}"

echo "=============================================="
echo "AgenticCRE Design Session"
echo "=============================================="
echo "Goal: $DESIGN_GOAL"
echo "Time: $(date)"
echo "Node: $(hostname)"
echo "=============================================="
echo ""

# Create logs directory
mkdir -p logs

# Load environment
module load anaconda
module load data.science
conda activate gReLu

# Ensure package is installed
pip install -e . --quiet

# Set output directory
OUTPUT_DIR="results/design_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$OUTPUT_DIR"

echo "Output directory: $OUTPUT_DIR"
echo ""

# Run the design with verbose output and no-ui (for log capture)
# The --no-ui flag ensures clean output in log files
# Use regular mode for interactive sessions
agenticcre design \
    --organism zebrafish \
    --model claude-sonnet-4-5-20250929 \
    --max-turns 20 \
    --output "$OUTPUT_DIR" \
    --verbose \
    --no-ui \
    "$DESIGN_GOAL"

echo ""
echo "=============================================="
echo "Design Complete"
echo "=============================================="
echo "Results saved to: $OUTPUT_DIR"
echo "Time: $(date)"
