#!/bin/bash
# =============================================================================
# Interactive AgenticCRE Design
# =============================================================================
# Run this script to start an interactive design session with the rich
# terminal UI showing chain-of-thought reasoning in real-time.
#
# Usage (from login node):
#   ./scripts/interactive_design.sh "Design an eye enhancer at 24hpf"
#
# This will request a GPU node and run the design interactively.
# =============================================================================

DESIGN_GOAL="${1:-Design an eye-specific enhancer at 24hpf}"

echo "Requesting GPU node for interactive design session..."
echo "Goal: $DESIGN_GOAL"
echo ""

# Request interactive GPU session and run design
srun --gres=gpu:1 --mem=64G --time=2:00:00 --pty bash -c "
    module load anaconda
    module load data.science
    conda activate gReLu

    echo ''
    echo 'Starting AgenticCRE design with rich terminal UI...'
    echo ''

    agenticcre design --organism zebrafish --max-turns 20 '$DESIGN_GOAL'
"
