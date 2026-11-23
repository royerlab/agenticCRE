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

# Default checkpoint directory.
#
# There is deliberately NO built-in path here. The value that used to sit in this
# slot contained a colleague's username, and commit aed640a replaced that
# username with the literal placeholder REDACTED-USER for the public release.
# The placeholder then stayed in place AS A DEFAULT, so an unconfigured child job
# exported a path that cannot exist on any machine and proceeded to load a model
# from it. On 2026-11-09 that cost run 37980345 fifteen GPU allocations, every
# one of which died on "No epoch checkpoint files found"; no ISM ran.
#
# A default that cannot resolve is worse than no default: it turns "unconfigured"
# into "configured wrong", which fails later and reads as a model problem.
DEFAULT_CHECKPOINT_DIR="${AGENTICCRE_DECIMA_CHECKPOINT:-}"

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

# Verify the checkpoint exists, and REFUSE rather than warn.
#
# This was a warning until 2026-11-09. A decima_* tool with no checkpoint cannot
# succeed, so continuing spends a GPU allocation to produce an error, and the
# error it produces ("No epoch checkpoint files found") reads as a model or data
# problem rather than as an unset path. Run 37980345 lost 15 child jobs this way
# while this check printed the correct diagnosis 15 times and carried on.
#
# The block between the two markers below is executed verbatim by
# tests/unit/test_decima_checkpoint_guard.py, which extracts it from this file
# rather than re-implementing it. Keep the markers, and keep the block free of
# anything defined elsewhere in this script apart from the two variables it
# reads: TOOL_NAME and DECIMA_CHECKPOINT_DIR.
# --- BEGIN decima checkpoint guard ---
if [[ "$TOOL_NAME" == decima_* ]]; then
    if [[ -z "$DECIMA_CHECKPOINT_DIR" ]]; then
        echo "ERROR: $TOOL_NAME needs a Decima checkpoint and none is configured." >&2
        echo "  Set DECIMA_CHECKPOINT_DIR, or AGENTICCRE_DECIMA_CHECKPOINT, or add" >&2
        echo "  decima_checkpoint to ~/.config/agenticcre/paths.yaml or configs/paths.yaml." >&2
        echo "  The submitting job should export the path its own resolver found, so the" >&2
        echo "  child resolves the same checkpoint as the coordinator." >&2
        exit 78   # EX_CONFIG
    fi
    if [[ ! -d "$DECIMA_CHECKPOINT_DIR" ]]; then
        echo "ERROR: Decima checkpoint directory does not exist: $DECIMA_CHECKPOINT_DIR" >&2
        echo "  A path that does not resolve is not a usable default. Fix the" >&2
        echo "  configuration rather than letting this job load a model from nowhere." >&2
        exit 78
    fi
    # Search recursively, to match ZebrafishDecimaTools._find_checkpoint_file(),
    # which globs "**/*epoch*.ckpt". A check that only looked under
    # $DIR/checkpoints/ would refuse a directory the loader accepts, because an
    # operator may point DECIMA_CHECKPOINT_DIR at the inner checkpoints/ folder.
    if [[ -z "$(find "$DECIMA_CHECKPOINT_DIR" -name '*epoch*.ckpt' -print -quit 2>/dev/null)" ]]; then
        echo "ERROR: no *epoch*.ckpt under $DECIMA_CHECKPOINT_DIR" >&2
        echo "  Found instead: $(find "$DECIMA_CHECKPOINT_DIR" -name '*.ckpt' -printf '%f ' 2>/dev/null)" >&2
        echo "  There are TWO zebrafish Decima checkpoints. This project globs *epoch*" >&2
        echo "  and loads the best-validation checkpoint. last.ckpt is where training" >&2
        echo "  stopped, it is the same size, and it predicts different activity, so a" >&2
        echo "  directory holding only last.ckpt is the WRONG checkpoint, not an empty" >&2
        echo "  one. Refusing here rather than reporting a number no figure matches." >&2
        echo "  Fetch the right file: agenticcre fetch-data --artifact daniodecima_checkpoint" >&2
        exit 78
    fi
fi
# --- END decima checkpoint guard ---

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
