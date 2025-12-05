#!/bin/bash
# Run all demonstration scripts in sequence
#
# This script runs the complete Meta-Agent reasoning demonstration:
# 1. Goal parsing
# 2. Task decomposition
# 3. Complete reasoning pipeline
#
# Usage: bash run_all.sh

set -e  # Exit on error

echo "================================================================================"
echo "HEMATOPOIETIC VASCULATURE PROMOTER - COMPLETE REASONING DEMONSTRATION"
echo "================================================================================"
echo ""
echo "This will run all demonstration scripts to show the Meta-Agent's"
echo "reasoning process for a complex temporal control design task."
echo ""

# Check for API key
if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "⚠ WARNING: ANTHROPIC_API_KEY not set"
    echo "The demos will run in mock mode (showing expected reasoning)."
    echo "For full LLM-based reasoning, set: export ANTHROPIC_API_KEY=your_key"
    echo ""
    read -p "Continue anyway? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Create outputs directory
mkdir -p outputs/visualization

echo ""
echo "================================================================================"
echo "STEP 1: GOAL PARSING"
echo "================================================================================"
echo "Demonstrates how natural language is parsed into structured parameters"
echo ""
python 01_goal_parsing_demo.py

echo ""
echo "Press Enter to continue..."
read

echo ""
echo "================================================================================"
echo "STEP 2: TASK DECOMPOSITION"
echo "================================================================================"
echo "Demonstrates Chain-of-Thought reasoning to break goal into subtasks"
echo ""
python 02_task_decomposition_demo.py

echo ""
echo "Press Enter to continue..."
read

echo ""
echo "================================================================================"
echo "STEP 3: COMPLETE REASONING PIPELINE"
echo "================================================================================"
echo "Demonstrates the full Meta-Agent workflow with complete reasoning trace"
echo ""
python 03_full_reasoning_demo.py

echo ""
echo "================================================================================"
echo "DEMONSTRATION COMPLETE"
echo "================================================================================"
echo ""
echo "Generated outputs:"
echo "  - outputs/parsed_goal.json           : Structured goal from natural language"
echo "  - outputs/execution_plan.json        : Decomposed subtasks with rationale"
echo "  - outputs/reasoning_trace_full.txt   : Complete step-by-step reasoning"
echo ""
echo "Documentation:"
echo "  - README.md                          : Overview and usage guide"
echo "  - comparison_manual_vs_meta.md       : Manual vs Meta-Agent comparison"
echo "  - 00_design_prompt.txt               : Original query and analysis"
echo ""
echo "Next steps:"
echo "  1. Review outputs/ directory for reasoning artifacts"
echo "  2. Read comparison_manual_vs_meta.md for detailed analysis"
echo "  3. Try modifying the query and re-running"
echo "  4. Integrate Meta-Agent into your own workflows"
echo ""
echo "Questions? See:"
echo "  - This example's README.md"
echo "  - Main guide: ../../REASONING_SYSTEM_GUIDE.md"
echo "  - Quick start: ../../QUICK_START_REASONING.md"
echo ""
