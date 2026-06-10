#!/bin/bash
#SBATCH --job-name=nh-smoke
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=4:00:00
#SBATCH --output=logs/nh_smoke_%j.out
#SBATCH --error=logs/nh_smoke_%j.err
#
# No-harness baseline — GPU/proxy smoke (plan Task 9).
#
# Runs the {harness on/off} x {model} matrix on a GPU node so the MCP tools
# (decima / borzoi / discovery) execute in-process. Verifies the baseline path
# end-to-end; the per-provider variants also verify proxy tool-call fidelity.
#
# SUBMIT FROM THE WORKTREE ROOT (so SLURM_SUBMIT_DIR + the PYTHONPATH shadow
# resolve to THIS branch's code):
#   cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-no-harness-baseline
#   sbatch scripts/no-harness-benchmark/run_smoke.slurm
#
# Overridable via environment at submit time, e.g.:
#   # Claude harness off+on (default):
#   sbatch scripts/no-harness-benchmark/run_smoke.slurm
#   # Per-provider tool-fidelity gate (proxy + deterministic task):
#   MODELS=gpt-5 HARNESS=off TASK="@scripts/no-harness-benchmark/smoke_task.txt" \
#     PROXY_URL=http://sam.clusternet:8000 PROXY_TOKEN=sk-anything \
#     sbatch scripts/no-harness-benchmark/run_smoke.slurm
set -euo pipefail

# --- repo root: prefer SLURM_SUBMIT_DIR (script is copied to /var/spool, so
#     BASH_SOURCE is unreliable under SLURM — see CLAUDE.md). ---
REPO_ROOT="${SLURM_SUBMIT_DIR:-$PWD}"
if [ ! -f "$REPO_ROOT/scripts/no-harness-benchmark/run_matrix.py" ]; then
  echo "ERROR: submit from the worktree root; REPO_ROOT=$REPO_ROOT has no run_matrix.py" >&2
  exit 1
fi
cd "$REPO_ROOT"
mkdir -p logs

echo "================ no-harness smoke ================"
echo "Job: ${SLURM_JOB_ID:-local}  Node: ${SLURMD_NODENAME:-$(hostname)}  Date: $(date)"
echo "Repo root: $REPO_ROOT"

# --- env: module + conda + LD_LIBRARY_PATH + PYTHONPATH shadow (THIS worktree). ---
source "$REPO_ROOT/scripts/activate_grelu.sh" "$REPO_ROOT"

# MCP tools run on THIS GPU node — bypass inner SLURM submission. Keep any
# SLURM-routed tool output on a shared NFS path (login node polls it).
export AGENTICCRE_EXECUTION_MODE=direct
# Benchmark ISM cap (default 100 iters/optimize call; clamps decima_optimize etc.)
export AGENTICCRE_MAX_OPT_ITERS="${AGENTICCRE_MAX_OPT_ITERS:-100}"
# Benchmark seed cap: number of multi-init seeds. Total ISM cost = #seeds x
# iters, so the iters cap alone leaves #seeds unbounded (job 33901511 hung on
# ~15 seeds x 100 iters -> ~5.75h -> 6h wall). Empty = no cap (production default).
export AGENTICCRE_MAX_OPT_INITS="${AGENTICCRE_MAX_OPT_INITS:-}"
export AGENTICCRE_SLURM_OUTPUT_DIR="${AGENTICCRE_SLURM_OUTPUT_DIR:-$REPO_ROOT/results/no-harness}"

# --- parameters (env-overridable) ---
MODELS="${MODELS:-claude-opus-4-8}"
HARNESS="${HARNESS:-off,on}"
ORGANISM="${ORGANISM:-zebrafish}"
TASK="${TASK:-Design an enhancer specific to myotome at 16hpf in zebrafish.}"
OUT="${OUT:-results/no-harness/smoke_${SLURM_JOB_ID:-local}}"
MAXTURNS="${MAXTURNS:-50}"

PROXY_ARGS=()
if [ -n "${PROXY_URL:-}" ]; then
  PROXY_ARGS=(--proxy-url "$PROXY_URL" --proxy-token "${PROXY_TOKEN:-sk-anything}")
fi

# Claude conditions need a real Anthropic key; proxy (non-Claude) conditions do not.
if echo "$MODELS" | grep -q "claude" && [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  echo "WARNING: ANTHROPIC_API_KEY is not set — Claude conditions will fail to authenticate." >&2
fi
# For proxy/non-Claude runs, a stray real key can shadow the proxy auth; unset it.
if [ -n "${PROXY_URL:-}" ] && ! echo "$MODELS" | grep -q "claude"; then
  unset ANTHROPIC_API_KEY || true
fi

echo "GPU check:"
python -c "import torch; print('  cuda:', torch.cuda.is_available(), '|', (torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'none'))"

echo "ISM caps: iters<=${AGENTICCRE_MAX_OPT_ITERS} seeds<=${AGENTICCRE_MAX_OPT_INITS:-<uncapped>}"
echo "Running: models=$MODELS harness=$HARNESS organism=$ORGANISM out=$OUT"
python scripts/no-harness-benchmark/run_matrix.py \
  --task "$TASK" \
  --organism "$ORGANISM" \
  --models "$MODELS" \
  --harness "$HARNESS" \
  --out "$OUT" \
  --max-turns "$MAXTURNS" \
  "${PROXY_ARGS[@]}"

echo "================ manifest ================"
cat "$OUT/manifest.json" 2>/dev/null || echo "(no manifest written)"
echo
echo "Done. Per CLAUDE.md SLURM workflow, check efficiency:  seff ${SLURM_JOB_ID:-<jobid>}"
echo "PASS criteria (inspect each <out>/<cond>/design_result.json):"
echo "  - status: ok; final_text.txt non-empty"
echo "  - harness-off: n_tool_calls >= 1"
echo "  - provider gate: tool_calls include a discovery (mcp__discovery__*) AND a"
echo "    prediction (mcp__prediction__*) call, both with non-error outputs."
