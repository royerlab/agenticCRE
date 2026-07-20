#!/bin/bash
# ============================================================================
# AgenticCRE SLURM Tool Runner
# ============================================================================
#
# Generic script to run any AgenticCRE tool as a SLURM job.
# Used by the ExecutionRouter for transparent SLURM offloading.
#
# Usage:
#   slurm_tool_runner.sh --tool TOOL_NAME --input INPUT.json --output OUTPUT.json
#
# Arguments:
#   --tool     Name of the tool to execute (e.g., decima_optimize)
#   --input    Path to JSON file with tool input parameters
#   --output   Path to write JSON output
#
# Environment:
#   DECIMA_CHECKPOINT_DIR  Path to Decima model checkpoint (optional)
#   ANTHROPIC_API_KEY      API key for Claude (required for agent tools)
#
# ============================================================================

set -e  # Exit on error

# ----------------------------------------------------------------------------
# Default Configuration
# ----------------------------------------------------------------------------

# Default checkpoint directory
DEFAULT_CHECKPOINT_DIR="${AGENTICCRE_DECIMA_CHECKPOINT:-/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0}"

# Conda environment to activate
CONDA_ENV="${AGENTICCRE_CONDA_ENV:-gReLu}"

# ----------------------------------------------------------------------------
# Parse Arguments
# ----------------------------------------------------------------------------

TOOL_NAME=""
INPUT_FILE=""
OUTPUT_FILE=""
VERBOSE=false

while [[ $# -gt 0 ]]; do
    case $1 in
        --tool)
            TOOL_NAME="$2"
            shift 2
            ;;
        --input)
            INPUT_FILE="$2"
            shift 2
            ;;
        --output)
            OUTPUT_FILE="$2"
            shift 2
            ;;
        --verbose)
            VERBOSE=true
            shift
            ;;
        *)
            echo "Unknown option: $1" >&2
            exit 1
            ;;
    esac
done

# Validate required arguments
if [[ -z "$TOOL_NAME" ]]; then
    echo "Error: --tool is required" >&2
    exit 1
fi

if [[ -z "$INPUT_FILE" ]]; then
    echo "Error: --input is required" >&2
    exit 1
fi

if [[ -z "$OUTPUT_FILE" ]]; then
    echo "Error: --output is required" >&2
    exit 1
fi

if [[ ! -f "$INPUT_FILE" ]]; then
    echo "Error: Input file not found: $INPUT_FILE" >&2
    exit 1
fi

# ----------------------------------------------------------------------------
# Environment Setup
# ----------------------------------------------------------------------------

echo "=============================================="
echo "AgenticCRE Tool Runner"
echo "=============================================="
echo "Tool: $TOOL_NAME"
echo "Input: $INPUT_FILE"
echo "Output: $OUTPUT_FILE"
echo "Job ID: ${SLURM_JOB_ID:-local}"
echo "Node: ${SLURM_NODELIST:-$(hostname)}"
echo "Timestamp: $(date)"
echo "=============================================="

# Load CUDA module if available
module load cuda/12.1 2>/dev/null || module load cuda 2>/dev/null || true

# Load anaconda for `conda` itself.
# NOTE: `module load data.science` is intentionally NOT loaded here. It
# prepends R 4.3's libstdc++ (via /hpc/apps/r/4.3/lib64) to LD_LIBRARY_PATH,
# which masks conda's newer libstdc++.so.6 and breaks `import scipy/pandas`
# with `GLIBCXX_3.4.29 not found`. The gReLu env contains everything we
# need; the LD_LIBRARY_PATH export below pins conda's lib first.
module load anaconda 2>/dev/null || module load python/3.11 2>/dev/null || true

# Activate conda environment
if command -v conda &> /dev/null; then
    # Source conda
    if [[ -f "$(conda info --base)/etc/profile.d/conda.sh" ]]; then
        source "$(conda info --base)/etc/profile.d/conda.sh"
    fi

    # Try to activate environment
    if conda env list | grep -q "^${CONDA_ENV} "; then
        conda activate "$CONDA_ENV"
        echo "Activated conda environment: $CONDA_ENV"
    else
        echo "Warning: Conda environment '$CONDA_ENV' not found, using current environment"
    fi
fi

# Pin conda's libstdc++ ahead of any system / R library that lurking
# modules might have placed on LD_LIBRARY_PATH. See
# docs/architecture/execution-model.md for the libstdc++ story.
if [[ -n "${CONDA_PREFIX:-}" ]]; then
    export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib${LD_LIBRARY_PATH:+:${LD_LIBRARY_PATH}}"
fi

# Resolve the agenticcre worktree the coordinator wants this job to use.
# AGENTICCRE_REPO_ROOT is set by the coordinator (e.g. submit_m6.sh) and
# inherited via sbatch --export=ALL.
if [[ -n "${AGENTICCRE_REPO_ROOT:-}" ]]; then
    export PYTHONPATH="${AGENTICCRE_REPO_ROOT}/src${PYTHONPATH:+:${PYTHONPATH}}"
fi

# Set checkpoint directory
export DECIMA_CHECKPOINT_DIR="${DECIMA_CHECKPOINT_DIR:-$DEFAULT_CHECKPOINT_DIR}"

# DanioDecima source path (for LightningModel class). Prepended to PYTHONPATH
# so it precedes any pytorch-lightning that torch.load would pull in via
# unpickling. Falls back to configs/paths.yaml decima_src if unset.
DEFAULT_DECIMA_SRC="/hpc/projects/data.science/yangjoon.kim/step/daniodecima-main/src/decima"
export DECIMA_SRC_DIR="${DECIMA_SRC_DIR:-$DEFAULT_DECIMA_SRC}"
if [[ -d "$DECIMA_SRC_DIR" ]]; then
    export PYTHONPATH="${DECIMA_SRC_DIR}${PYTHONPATH:+:${PYTHONPATH}}"
fi

# Verify checkpoint exists (for Decima tools)
if [[ "$TOOL_NAME" == decima_* ]] && [[ ! -d "$DECIMA_CHECKPOINT_DIR" ]]; then
    echo "Warning: Decima checkpoint directory not found: $DECIMA_CHECKPOINT_DIR"
fi

echo ""
echo "Environment:"
echo "  DECIMA_CHECKPOINT_DIR: $DECIMA_CHECKPOINT_DIR"
echo "  Python: $(which python3 2>/dev/null || which python)"
echo "  CUDA_VISIBLE_DEVICES: ${CUDA_VISIBLE_DEVICES:-not set}"
echo ""

# ----------------------------------------------------------------------------
# Run Tool
# ----------------------------------------------------------------------------

# Create Python script to run the tool
RUNNER_SCRIPT=$(mktemp /tmp/agenticcre_runner_XXXXXX.py)

cat > "$RUNNER_SCRIPT" << 'PYTHON_EOF'
#!/usr/bin/env python3
"""
AgenticCRE Tool Runner - Executes a tool and writes JSON output.
"""

import json
import sys
import traceback
from pathlib import Path


def main():
    # Parse command line args passed from bash
    if len(sys.argv) != 4:
        print(f"Usage: {sys.argv[0]} TOOL_NAME INPUT_FILE OUTPUT_FILE", file=sys.stderr)
        sys.exit(1)

    tool_name = sys.argv[1]
    input_file = Path(sys.argv[2])
    output_file = Path(sys.argv[3])

    print(f"Running tool: {tool_name}")
    print(f"Input file: {input_file}")
    print(f"Output file: {output_file}")
    print()

    # Load input
    try:
        with open(input_file) as f:
            tool_input = json.load(f)
        print(f"Loaded input: {json.dumps(tool_input, indent=2)[:500]}...")
    except Exception as e:
        result = {"error": f"Failed to load input file: {e}"}
        with open(output_file, "w") as f:
            json.dump(result, f, indent=2)
        sys.exit(1)

    # Import tool handler
    try:
        from agenticcre.sdk.tools.registry import handle_tool_call
    except ImportError as e:
        # Try alternative import path
        try:
            sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
            from agenticcre.sdk.tools.registry import handle_tool_call
        except ImportError:
            result = {"error": f"Failed to import agenticcre: {e}"}
            with open(output_file, "w") as f:
                json.dump(result, f, indent=2)
            sys.exit(1)

    # Execute tool
    print(f"\nExecuting {tool_name}...")
    print("=" * 50)

    try:
        result = handle_tool_call(tool_name, tool_input)
        print("=" * 50)
        print(f"Tool completed successfully")

        # Check for error in result
        if "error" in result:
            print(f"Tool returned error: {result['error']}")
        else:
            # Print summary of result
            if "best_sequence" in result:
                print(f"Best sequence length: {len(result['best_sequence'])} bp")
            if "best_score" in result:
                print(f"Best score: {result['best_score']:.4f}")
            if "improvement" in result:
                print(f"Improvement: {result['improvement']:.4f}")

    except Exception as e:
        print("=" * 50)
        print(f"Tool execution failed: {e}")
        traceback.print_exc()
        result = {
            "error": str(e),
            "traceback": traceback.format_exc(),
            "tool_name": tool_name,
        }

    # Write output
    print(f"\nWriting output to {output_file}")
    with open(output_file, "w") as f:
        json.dump(result, f, indent=2, default=str)

    print("Done!")

    # Exit with error if tool failed
    if "error" in result:
        sys.exit(1)


if __name__ == "__main__":
    main()
PYTHON_EOF

# Run the Python script
echo "Starting Python execution..."
echo ""

python3 "$RUNNER_SCRIPT" "$TOOL_NAME" "$INPUT_FILE" "$OUTPUT_FILE"
EXIT_CODE=$?

# Cleanup
rm -f "$RUNNER_SCRIPT"

# ----------------------------------------------------------------------------
# Completion
# ----------------------------------------------------------------------------

echo ""
echo "=============================================="
echo "Tool Runner Completed"
echo "Exit code: $EXIT_CODE"
echo "Timestamp: $(date)"
echo "=============================================="

exit $EXIT_CODE
