#!/bin/bash
#SBATCH --job-name=credb
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4  # best pilot CPU efficiency 19.1% of 8 cores (~1.5 cores average)
#SBATCH --mem=16G          # pilot peak RSS 7.73 GB = 8.1% of 96G; 16G is 2x the worst observed
#SBATCH --time=08:00:00    # X3 timed out at 6h; P1 used 5h35m. The one request too SMALL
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

# HARD GATE. activate_grelu.sh shadows PYTHONPATH with the worktree passed above, but a
# job that silently resolves `agenticcre` to a DIFFERENT tree produces results that look
# entirely normal and describe code nobody asked about. On 2026-08-31 that mistake
# generated ~450 phantom test failures across six branches, twice each with identical
# counts, and the reproducibility is what made them believable. An array is the worst
# place for it: 37 cells would fail the same way and agree with each other.
# Die here instead, before a GPU is booked.
if [ -x "$REPO_ROOT/scripts/assert_agenticcre_tree.sh" ]; then
    ( cd "$REPO_ROOT" && ./scripts/assert_agenticcre_tree.sh ) || {
        echo "FATAL: agenticcre does not resolve inside $REPO_ROOT — refusing to run." >&2
        exit 1
    }
else
    echo "WARNING: scripts/assert_agenticcre_tree.sh absent; module resolution is UNVERIFIED" >&2
fi


# MCP tools execute in-process on THIS GPU node — never submit inner SLURM jobs
# (inner jobs fail: /tmp job dirs are node-local).
export AGENTICCRE_EXECUTION_MODE=direct

# ISM cost ceilings. Per-round ISM on DanioDecima/524kb is ~8-13 min, so
# iters=100 would be 13-22 HOURS per seed. 20 iters x <=2 seeds fits a 6h wall
# and still gives most of the specificity gain (baseline seed went 0.058->0.467
# over 17 rounds). Both caps are enforced at the optimizer entry points AND on
# decima_optimize_seeds (optimization_server.py:344) — the tool the agent picks.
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
export PYTHONUNBUFFERED=1   # else the cell log stalls at the bash banner while Python buffers
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/xdgcache_${SLURM_JOB_ID}_${SLURM_ARRAY_TASK_ID:-0}"
mkdir -p "$XDG_CACHE_HOME"
# ...but keep the heavy model caches on shared storage so weights are not
# re-downloaded per cell. HF_HOME must be set explicitly because newer
# huggingface_hub derives its default from XDG_CACHE_HOME.
export HF_HOME="${HF_HOME:-/hpc/scratch/group.data.science/yang-joon.kim/.cache/huggingface}"
echo "XDG_CACHE_HOME=$XDG_CACHE_HOME (node-local)  HF_HOME=$HF_HOME (shared)"

# --- Mammalian reference genomes (Tier X). --------------------------------
# Borzoi must materialise a 524 kb context around the safe-harbour site, which
# needs an indexed FASTA. Unset, Tier X fails before any GPU work: X3 and X5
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

# MCP client timeouts: idle and total SET at 3.6h; server startup left at
# the CLI default.
#
# The default idle timeout is 1800s, which is shorter than a real ISM run over
# a 524 kb context. Two observed consequences:
#   * decima_optimize_seeds_wait aborted mid-optimization, after which the
#     agent hand-polled with dozens of Bash calls (64 calls, $23.08 one cell);
#   * mammalian_optimize / mammalian_predict (Borzoi mouse ISM) aborted the
#     same way, which is the ONLY reason X5 emitted an unscored sequence.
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
# plus 36 in a single-cell test. One cell (X3) gave up after 7 probes and
# emitted a spurious data_absent for a target it had previously designed.
#
# NAMES — the CLI reads exactly four MCP variables. Read out of the 2.1.251
# binary, whose env allowlist is
# new Set([MAX_MCP_OUTPUT_TOKENS, MCP_TOOL_TIMEOUT, MCP_TIMEOUT,
#          CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT]):
#   CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT  idle timeout; stdio default 1800000
#   MCP_TOOL_TIMEOUT                   total per-call timeout
#   MCP_TIMEOUT                        server startup timeout; default 30000
# "MCP_TOOL_IDLE_TIMEOUT" (unprefixed) and "MCP_TIMEOUT_MS" are NOT read. They
# occur in the binary only as substrings of CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT
# and of the unrelated CLAUDE_CODE_SYNC_PLUGINS_MCP_TIMEOUT_MS. The rename
# below reaches the CLI because claude_agent_sdk subprocess_cli.py:347 builds
# process_env = {**os.environ, ...}.
#
# WHAT RUN3 ACTUALLY RAN, so this is not re-derived backwards. Run3 set NONE of
# these. Its harness commits are 8f7c804 (29 runs), fb91b1e (5), 97edc73 (2)
# and 470d93f (1); for all four,
#   git show <c>:scripts/cre-designbench/submit_bench.slurm | grep -c '^export MCP'
# returns 0, and each carries the comment "MCP client timeouts: DELIBERATELY
# UNSET." So the 1800000 ms stdio default governed Run3, and that default is
# what produced its 39 aborts reading "sent no response or progress for 1800s"
# across 19 cells. The dead names above are a PROSPECTIVE Run4 defect: the
# exports only returned to this file on 2026-08-11 (601301b, 5568767), after
# Run3 finished, so they have never produced an observed abort.
#
# KEEP MCP_TOOL_TIMEOUT SET: the CLI takes the idle deadline as
# min(idle, total). Drop it and the value on the line above is re-clamped to
# the CLI default, which silently undoes the rename.
#
# MCP_TIMEOUT (server startup) STAYS UNSET at its 30s default. Zero startup or
# connection failures exist in the 37 Run3 traces — 0 hits for "not connected",
# "failed to start", "failed to connect", "Connection closed" — against 39
# tool-level idle aborts that prove the servers were up. The "~20 min cold
# start" that earlier revisions of this block invoked is superseded: no
# measured startup failure supports it. Raising startup to hours would convert
# a 30s fast-fail on a genuinely dead server into a multi-hour hang inside the
# 6h wall, and run_bench_task.py has no per-cell soft budget to catch that.
#
# VALUE 17280000 ms = 4.8 h, derived from the wall rather than chosen: the
# #SBATCH --time=08:00:00 at the top of this file is 28800000 ms, and 4.8 h is
# 60% of it. Recomputed when the wall moved 6h -> 8h; leaving 12960000 would
# have silently changed the ratio the comment claims.
#
# WHAT THE RAISE COSTS DETECTION, stated because it is a real trade and not a
# free win: bench_schema.py:262 lists "no response or progress for" in
# DEAD_BACKEND_SIGNS, and run_bench_task.py:207-210 classifies a cell
# dead_backend at infra_failure_ratio >= 0.5. Moving idle from 0.5 h to 3.6 h
# delays that string 7.2x, so a backend that wedges more than 2.4 h into a cell
# emits no abort at all: infra_failure_ratio stays 0.0, the cell dies as a
# generic timeout (run_bench_task.py:41), and monitor_bench.py requeues a
# generic timeout up to three times — three more GPU cells for an invisible
# cause. The 60%-of-wall bound is what keeps at least one abort inside every
# cell whose wedge starts in the first 2.4 h.
# tests/unit/test_seeds_wait_contract.py re-derives that bound from this file's
# own #SBATCH --time line, so changing the wall without the idle value fails.
#
# STANDING PRECONDITION, carried forward from the reverted-exports history
# above and NOT yet satisfied. Before these exports are trusted in a full run,
# do one controlled single-cell run and check its trace for all four of:
#   grep -c 'locking protocol'                     -> 0
#   grep -c 'no response or progress for 1800s'    -> 0  (the rename took)
#   grep -c 'timed out after'                      -> 0
#   at least one decima_optimize_seeds_wait return carrying a seeds array with
#   a non-null best_seed                                (a cell that never
#   reaches the optimizer also has zero aborts, so this clause is what stops
#   the check passing vacuously)
export CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT="${CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT:-${MCP_TOOL_IDLE_TIMEOUT:-17280000}}"
export MCP_TOOL_TIMEOUT="${MCP_TOOL_TIMEOUT:-17280000}"
# VERIFIED INERT: the CLI never reads MCP_TIMEOUT_MS (see NAMES above). Kept,
# not deleted, so an operator grepping the old name lands on this note. It has
# no effect, and the echo line below does not report it.
export MCP_TIMEOUT_MS="${MCP_TIMEOUT_MS:-12960000}"
echo "mcp timeouts (ms): idle=${CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT} tool=${MCP_TOOL_TIMEOUT} (startup MCP_TIMEOUT left at the CLI default)"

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

if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
  echo "ERROR: ANTHROPIC_API_KEY unset — the agent cannot authenticate." >&2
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
