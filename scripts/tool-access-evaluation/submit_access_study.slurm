#!/usr/bin/env bash
#SBATCH --job-name=cre-access-24
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=06:00:00
#SBATCH --no-requeue
#SBATCH --exclude=gpu-i-1
set -euo pipefail
: "${ACCESS_STUDY_ROOT:?Specify frozen study root}"
export PYTHONDONTWRITEBYTECODE=1
export LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib
export OMP_NUM_THREADS=8
export MKL_NUM_THREADS=8
export MAX_MCP_OUTPUT_TOKENS=100000
export CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT=1800000
export MCP_TIMEOUT=1800000
set +e
/home/yang-joon.kim/.conda/envs/gReLu/bin/python -B \
    "$ACCESS_STUDY_ROOT/code/run_access_study.py" \
    --manifest "$ACCESS_STUDY_ROOT/study.json" \
    --output-root "$ACCESS_STUDY_ROOT/runs" \
    --launch-approval "$ACCESS_STUDY_ROOT/launch_ready.json"

STUDY_EXIT_CODE=$?
/home/yang-joon.kim/.conda/envs/gReLu/bin/python -B \
    "$ACCESS_STUDY_ROOT/code/summarize_access_study.py" \
    --manifest "$ACCESS_STUDY_ROOT/study.json" \
    --runs-root "$ACCESS_STUDY_ROOT/runs" \
    --output-dir "$ACCESS_STUDY_ROOT/analysis"
exit "$STUDY_EXIT_CODE"
