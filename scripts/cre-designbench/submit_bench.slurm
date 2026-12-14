#!/bin/bash
#SBATCH --job-name=credb
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4  # best pilot CPU efficiency 19.1% of 8 cores (~1.5 cores average)
#SBATCH --mem=16G          # pilot peak RSS 7.73 GB = 8.1% of 96G; 16G is 2x the worst observed
#SBATCH --time=08:00:00    # One cell timed out at 6h; another used 5h35m. The one request too SMALL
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

# HARD GATE. activate_grelu.sh shadows PYTHONPATH with the worktree passed
# above, but a job that silently resolves `agenticcre` to a DIFFERENT tree
# produces results that look entirely normal and describe code nobody asked
# about. On 2026-08-31 that mistake generated about 450 phantom test failures
# across six branches, twice each with identical counts, and the
# reproducibility is what made them believable. An array is the worst place for
# it: 37 cells would fail the same way and agree with each other. Die here,
# before a GPU is booked.
#
# Run with `bash`, not `./`, so a lost executable bit is not mistaken for an
# absent check; an absent script is fatal, because an unverified tree is the
# condition this gate exists to refuse.
if [ ! -f "$REPO_ROOT/scripts/assert_agenticcre_tree.sh" ]; then
  echo "FATAL: scripts/assert_agenticcre_tree.sh absent — module resolution is UNVERIFIED." >&2
  exit 1
fi
( cd "$REPO_ROOT" && bash scripts/assert_agenticcre_tree.sh ) || {
  echo "FATAL: agenticcre does not resolve inside $REPO_ROOT — refusing to run." >&2
  exit 1
}

# MCP tools execute in-process on THIS GPU node — never submit inner SLURM jobs
# (inner jobs fail: /tmp job dirs are node-local).
export AGENTICCRE_EXECUTION_MODE=direct

# ISM cost ceilings. Per-round ISM on DanioDecima/524kb is ~8-13 min, so
# iters=100 would be 13-22 HOURS per seed. 20 iters x <=2 seeds fits the wall
# and still gives most of the specificity gain (baseline seed went 0.058->0.467
# over 17 rounds). Both caps are enforced at the optimizer entry points AND on
# decima_optimize_seeds (optimization_server.py:344) — the tool the agent picks.
#
# The optimizer choice is the term that dominates a cell. Measured per
# optimizer call in the pilot: decima_optimize about 33 min (39% of its cell's
# span), decima_optimize_seeds_wait about 93 min (84%), mammalian_optimize
# about 216 min (92%). One cell needed 7.2 h of optimizer against a 6 h wall, so it
# could never have finished. Pin the lever here rather than inheriting it:
# prompts.resolve_default_optimizer RAISES on an unrecognised value, so a typo
# stops the job instead of silently running the 216-minute optimizer.
export AGENTICCRE_DEFAULT_OPTIMIZER="${AGENTICCRE_DEFAULT_OPTIMIZER:-ism}"
echo "default optimizer: $AGENTICCRE_DEFAULT_OPTIMIZER"
export AGENTICCRE_MAX_OPT_ITERS="${AGENTICCRE_MAX_OPT_ITERS:-20}"
export AGENTICCRE_MAX_OPT_INITS="${AGENTICCRE_MAX_OPT_INITS:-2}"

# ---------------------------------------------------------------------------
# ROOT CAUSE of the "locking protocol" failures: ~/.cache is a SYMLINK to
# Lustre (/hpc/scratch/...), and Lustre has no POSIX file locking. The Claude
# CLI keeps live MCP state under $XDG_CACHE_HOME/claude-cli-nodejs/<project>/
# (mcp-logs-prediction, mcp-logs-optimization, ...) — a path keyed by PROJECT,
# not by job, so all concurrent array cells contend on the SAME files. Locking
# there fails and every MCP tool call returns the bare string
# "locking protocol".
#
# This is invisible at concurrency 1 (every single-cell smoke run was clean)
# and fatal at concurrency 6 (2 of 3 cells produced confident data_absent
# verdicts off a dead oracle).
#
# Fix: give each cell a PRIVATE, NODE-LOCAL cache. /tmp is node-local here.
# Python buffers stdout to a file, so without this the cell log stalls at the
# bash banner and every progress line arrives in one burst at process exit. A
# working cell then looks stuck. This is what covers the prints that do not
# pass flush=True themselves.
export PYTHONUNBUFFERED=1
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/xdgcache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID:-0}"
mkdir -p "$XDG_CACHE_HOME"
# ...but keep the heavy model caches on shared storage so weights are not
# re-downloaded per cell. HF_HOME must be set explicitly because newer
# huggingface_hub derives its default from XDG_CACHE_HOME.
export HF_HOME="${HF_HOME:-/hpc/scratch/group.data.science/yang-joon.kim/.cache/huggingface}"
echo "XDG_CACHE_HOME=$XDG_CACHE_HOME (node-local)  HF_HOME=$HF_HOME (shared)"

# --- Mammalian reference genomes (Tier X). --------------------------------
# Borzoi must materialise a 524 kb context around the safe-harbour site, which
# needs an indexed FASTA. Unset, Tier X fails before any GPU work: two cells
# returned data_absent purely for this reason.
#
# ASSEMBLY SAFETY — set ONLY the assembly-specific vars. The species-level
# AGENTICCRE_MOUSE_FASTA is consulted for BOTH mm10 and GRCm39
# (borzoi_context.py:34-38), so setting it would silently serve GRCm39 flanks
# for the mm10 Rosa26_mouse coordinate (113,076,028 vs 113,053,325 — a 23 kb
# error that raises no exception). With only GRCM39 set, mm10 sites correctly
# raise FileNotFoundError instead of producing wrong sequence. Verified:
# AAVS1_human and Rosa26_mouse_GRCm39 each build a 524,288 bp context that is
# 100% ACGT / 0% N; Rosa26_mouse (mm10) is refused.
_REF=/hpc/reference/sequencing_alignment/alignment_references
export AGENTICCRE_HG38_FASTA="${AGENTICCRE_HG38_FASTA:-$_REF/GRCH38.gencode.v47.primary_assembly_Cellranger_20250321/fasta/genome.fa}"
export AGENTICCRE_HG38_GTF="${AGENTICCRE_HG38_GTF:-$_REF/GRCH38.gencode.v47.primary_assembly_Cellranger_20250321/genes/genes.gtf.gz}"
export AGENTICCRE_GRCM39_FASTA="${AGENTICCRE_GRCM39_FASTA:-$_REF/mouse_gencode_M31_GRCm39_cellranger/fasta/genome.fa}"
export AGENTICCRE_GRCM39_GTF="${AGENTICCRE_GRCM39_GTF:-$_REF/mouse_gencode_M31_GRCm39_cellranger/genes/genes.gtf.gz}"
echo "mammalian refs: hg38=$(basename $(dirname $(dirname $AGENTICCRE_HG38_FASTA))) grcm39=$(basename $(dirname $(dirname $AGENTICCRE_GRCM39_FASTA)))"

# HDF5 file locking MUST be off. Concurrent array elements all open the same
# DanioDecima checkpoint / .h5ad files read-only on Lustre, where POSIX locking
# is unavailable; without this every prediction call fails with
# "locking protocol" and the agent reports a confident but bogus data_absent.
# Single-job runs never hit this, which is why it survived every prior smoke
# test — it only appears at concurrency.
export HDF5_USE_FILE_LOCKING=FALSE

# MCP client timeouts: SET, at 4h.
#
# The default idle timeout is 1800s, which is shorter than a real ISM run over
# a 524 kb context. Two observed consequences:
#   * decima_optimize_seeds_wait aborted mid-optimization, after which the
#     agent hand-polled with dozens of Bash calls (64 calls in one cell);
#   * mammalian_optimize / mammalian_predict (Borzoi mouse ISM) aborted the
#     same way, which is the ONLY reason one cell emitted an unscored sequence.
#
# HISTORY — these were previously set to 21600000, then reverted because they
# were blamed for tool calls failing with the garbage string "locking
# protocol". That diagnosis was WRONG: the real cause was ~/.cache symlinked to
# Lustre (no POSIX locking) with concurrent cells contending on shared CLI
# state, fixed by the per-cell XDG_CACHE_HOME above. These vars were innocent.
#
# UNITS: ALL THREE ARE MILLISECONDS. Established by arithmetic, not inference:
# setting 14400 produced errors reading "timed out after 14s" — i.e. the value
# is divided by 1000 for display, so the CLI's "1800s" default is 1800000 ms.
#
# An earlier revision set 14400 here believing the unsuffixed vars were
# SECONDS (reasoning only from the "1800s" default message). That did not
# raise the timeout to 4h — it CUT it to 14.4s, a ~125x reduction below the
# default, and produced 207 "timed out after 14s" errors across a 4-cell pilot
# plus 36 in a single-cell test. One cell gave up after 7 probes and
# emitted a spurious data_absent for a target it had previously designed.
#
# The failures land on the FIRST call to each MCP server: server cold start
# takes ~20 min on this cluster, far beyond any short per-call timeout.
#
# 4h in ms. Comfortably exceeds both cold start and the longest ISM stage,
# while staying inside the job wall.
export CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT="${CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT:-14400000}"
export MCP_TOOL_TIMEOUT="${MCP_TOOL_TIMEOUT:-14400000}"
export MCP_TIMEOUT_MS="${MCP_TIMEOUT_MS:-14400000}"
echo "mcp timeouts (ms): idle=${CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT} tool=${MCP_TOOL_TIMEOUT} ms=${MCP_TIMEOUT_MS}"

# Must be a shared NFS path (login node polls what GPU nodes write).
export AGENTICCRE_SLURM_OUTPUT_DIR="${AGENTICCRE_SLURM_OUTPUT_DIR:-$REPO_ROOT/results/cre-designbench}"

TASKS="${TASKS:-scripts/cre-designbench/tasks/tasks.jsonl}"
OUT="${OUT:-results/cre-designbench/run_${SLURM_ARRAY_JOB_ID:-local}}"
REPS="${REPS:-5}"
MODEL="${MODEL:-claude-opus-4-8}"
MAXTURNS="${MAXTURNS:-60}"
ARM="${ARM:-A}"
# Reasoning depth. Pinned rather than inherited: the CLI resolves its own
# per-model default_effort, and it is both model- and version-specific (in CLI
# 2.1.223, Opus 4.7 declares "xhigh" while Opus 4.8 declares none and inherits
# the API default "high"). Override with EFFORT=max at submit time.
EFFORT="${EFFORT:-xhigh}"

# A stored claude.ai/Console login or ANTHROPIC_API_KEY will do (#689); the
# printed line names which credential this job bills.
if ! python -m agenticcre.cli auth status; then
  echo "ERROR: no Claude credential resolved — run 'agenticcre auth login' or export ANTHROPIC_API_KEY." >&2
  exit 78   # EX_CONFIG: permanent, do not requeue
fi

echo "caps: iters<=$AGENTICCRE_MAX_OPT_ITERS seeds<=$AGENTICCRE_MAX_OPT_INITS | reps=$REPS | out=$OUT"
echo "model=$MODEL effort=$EFFORT (sub-agents pinned to the same model) cli=$(claude --version 2>/dev/null | head -1)"
python -c "import torch; print('  cuda:', torch.cuda.is_available(), '|', (torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NONE'))"

python scripts/cre-designbench/run_bench_task.py \
  --tasks "$TASKS" \
  --out "$OUT" \
  --reps "$REPS" \
  --index "${SLURM_ARRAY_TASK_ID}" \
  --model "$MODEL" \
  --arm "$ARM" \
  --effort "$EFFORT" \
  --max-turns "$MAXTURNS"
rc=$?

echo "exit=$rc  $(date)"
exit $rc
