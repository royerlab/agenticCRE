#!/bin/bash
#SBATCH --job-name=credb
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=96G
#SBATCH --time=06:00:00
#SBATCH --requeue
#SBATCH --exclude=gpu-i-1
#SBATCH --output=logs/credb_%A_%a.out
#SBATCH --error=logs/credb_%A_%a.err
#
# CRE-DesignBench — one array element per (task, replicate) cell.
#
# gpu-i-1 is excluded: its pro6000 (sm_120) crashes the gReLu torch build.
# --requeue lets SLURM re-run an element automatically on node failure; the
# DONE sentinel makes that safe (a completed cell is skipped, never redone).
#
# SUBMIT FROM THE WORKTREE ROOT so SLURM_SUBMIT_DIR resolves to this branch:
#   cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench
#   NTASKS=$(grep -cve '^\s*$' -e '^\s*#' scripts/cre-designbench/tasks/tasks.jsonl)
#   REPS=5; N=$((NTASKS*REPS))
#   sbatch --array=0-$((N-1))%4 \
#     --export=ALL,TASKS=scripts/cre-designbench/tasks/tasks.jsonl,OUT=results/cre-designbench/run1,REPS=$REPS \
#     scripts/cre-designbench/submit_bench.slurm
set -euo pipefail

REPO_ROOT="${SLURM_SUBMIT_DIR:-$PWD}"
if [ ! -f "$REPO_ROOT/scripts/cre-designbench/run_bench_task.py" ]; then
  echo "ERROR: submit from the worktree root; REPO_ROOT=$REPO_ROOT has no run_bench_task.py" >&2
  exit 1
fi
cd "$REPO_ROOT"
mkdir -p logs

echo "=============== CRE-DesignBench cell ==============="
echo "Job ${SLURM_JOB_ID} array ${SLURM_ARRAY_TASK_ID}  node ${SLURMD_NODENAME}  $(date)"

source "$REPO_ROOT/scripts/activate_grelu.sh" "$REPO_ROOT"

# MCP tools execute in-process on THIS GPU node — never submit inner SLURM jobs
# (inner jobs fail: /tmp job dirs are node-local).
export AGENTICCRE_EXECUTION_MODE=direct

# ISM cost ceilings. Per-round ISM on DanioDecima/524kb is ~8-13 min, so
# iters=100 would be 13-22 HOURS per seed. 20 iters x <=2 seeds fits a 6h wall
# and still gives most of the specificity gain (baseline seed went 0.058->0.467
# over 17 rounds). Both caps are enforced at the optimizer entry points AND on
# decima_optimize_seeds (optimization_server.py:344) — the tool the agent picks.
export AGENTICCRE_MAX_OPT_ITERS="${AGENTICCRE_MAX_OPT_ITERS:-20}"
export AGENTICCRE_MAX_OPT_INITS="${AGENTICCRE_MAX_OPT_INITS:-2}"

# HDF5 file locking MUST be off. Concurrent array elements all open the same
# DanioDecima checkpoint / .h5ad files read-only on Lustre, where POSIX locking
# is unavailable; without this every prediction call fails with
# "locking protocol" and the agent reports a confident but bogus data_absent.
# Single-job runs never hit this, which is why it survived every prior smoke
# test — it only appears at concurrency.
export HDF5_USE_FILE_LOCKING=FALSE

# MCP client timeouts: DELIBERATELY UNSET.
#
# An earlier attempt exported MCP_TOOL_IDLE_TIMEOUT/MCP_TOOL_TIMEOUT/
# MCP_TIMEOUT_MS = 21600000 to stop decima_optimize_seeds_wait being killed by
# the 1800s idle default. That value is unambiguous in ms but is ~250 DAYS if
# the var is read as seconds, and it broke the CLI's MCP client: every tool
# call started failing with the garbage error "locking protocol" (a string
# that exists only in the CLI's interned string table, next to alpnProtocol).
#
# Evidence: smoke5, before these vars, had 0 such errors; run1, immediately
# after, had 187, and 2 of its first 3 cells produced confident data_absent
# verdicts off a dead oracle.
#
# The 1800s idle timeout is therefore accepted. It makes long ISM waits
# expensive (the agent hand-polls after the wait dies) but NOT corrupt.
# Cost > correctness. Do not re-add these without a controlled single-cell
# test that greps the trace for "locking protocol" first.

# Must be a shared NFS path (login node polls what GPU nodes write).
export AGENTICCRE_SLURM_OUTPUT_DIR="${AGENTICCRE_SLURM_OUTPUT_DIR:-$REPO_ROOT/results/cre-designbench}"

TASKS="${TASKS:-scripts/cre-designbench/tasks/tasks.jsonl}"
OUT="${OUT:-results/cre-designbench/run_${SLURM_ARRAY_JOB_ID:-local}}"
REPS="${REPS:-5}"
MODEL="${MODEL:-claude-opus-4-8}"
MAXTURNS="${MAXTURNS:-60}"
ARM="${ARM:-A}"

if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  echo "ERROR: ANTHROPIC_API_KEY unset — the agent cannot authenticate." >&2
  exit 78   # EX_CONFIG: permanent, do not requeue
fi

echo "caps: iters<=$AGENTICCRE_MAX_OPT_ITERS seeds<=$AGENTICCRE_MAX_OPT_INITS | reps=$REPS | out=$OUT"
python -c "import torch; print('  cuda:', torch.cuda.is_available(), '|', (torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NONE'))"

python scripts/cre-designbench/run_bench_task.py \
  --tasks "$TASKS" \
  --out "$OUT" \
  --reps "$REPS" \
  --index "${SLURM_ARRAY_TASK_ID}" \
  --model "$MODEL" \
  --arm "$ARM" \
  --max-turns "$MAXTURNS"
rc=$?

echo "exit=$rc  $(date)"
exit $rc
