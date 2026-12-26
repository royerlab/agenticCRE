#!/bin/bash
# Single hardware-row SLURM job for the AgenticCRE environment benchmark (#877).
#
# Invoked by scripts/env_benchmark/submit_hpc_matrix.sh (or directly via sbatch
# FROM the repo checkout root — SLURM_SUBMIT_DIR must be the checkout root).
#
#   sbatch --partition=cpu --cpus-per-task=8 --mem=32G --time=06:00:00 \
#       scripts/env_benchmark/hpc_row.sbatch <row_out_dir>
#
# Configured via exported env vars (all have safe defaults):
#   BENCH_ENV_CLASS      (e.g. hpc_cpu_8c, hpc_cpu_16c, hpc_mid_gpu, hpc_high_gpu)
#   BENCH_LABEL          (human-readable row label)
#   BENCH_TIERS          (default: 1,2,3)
#   BENCH_TORCH_BACKEND  (default: auto)
#   BENCH_DATA_MODE      (default: bound)
#   BENCH_OPTIMIZER      (default: auto)
#   BENCH_MODEL          (default: claude-opus-4-7)
#   BENCH_MAX_TURNS      (default: 40)
#   BENCH_MAX_OPT_ITERS  (default: 20)
#   BENCH_MAX_OPT_INITS  (default: 1)
#   BENCH_SHA            (optional git SHA)
#   BENCH_REPO           (default: $SLURM_SUBMIT_DIR)
#   BENCH_PYTHON         (default: 3.11.3)
#   BENCH_GOAL_FILE      (default: $HERE/scripts/hpc_loop/goal_notochord_24hpf.txt)
#   BENCH_SAMPLE_INTERVAL (default: 2.0)
#
#SBATCH --job-name=envbench
#SBATCH --output=%x_%j.out
# Warn the batch shell 300 s before the wall limit so --collect-only can write
# a valid partial env_benchmark_receipt.json from flushed artifacts/samples.
#SBATCH --signal=B:USR1@300

set -uo pipefail

ROW_OUT_DIR=${1:-${BENCH_OUT_DIR:-}}
if [ -z "$ROW_OUT_DIR" ]; then
    echo "FATAL: usage: hpc_row.sbatch <row_out_dir> (or export BENCH_OUT_DIR)" >&2
    exit 2
fi

# SLURM copies this script to /var/spool, so never use BASH_SOURCE[0].
HERE=${SLURM_SUBMIT_DIR:-$PWD}
RUNNER="$HERE/scripts/env_benchmark/run_env_benchmark.py"
RESLOG="$HERE/scripts/run_with_resource_log.py"
for required in "$RUNNER" "$RESLOG"; do
    if [ ! -f "$required" ]; then
        echo "FATAL: required script not found under SLURM_SUBMIT_DIR ($HERE): $required" >&2
        echo "       submit sbatch FROM the repo checkout root." >&2
        exit 3
    fi
done

BENCH_REPO=${BENCH_REPO:-$HERE}
BENCH_TIERS=${BENCH_TIERS:-1,2,3}
BENCH_TORCH_BACKEND=${BENCH_TORCH_BACKEND:-auto}
BENCH_DATA_MODE=${BENCH_DATA_MODE:-bound}
BENCH_OPTIMIZER=${BENCH_OPTIMIZER:-auto}
BENCH_MODEL=${BENCH_MODEL:-claude-opus-4-7}
BENCH_MAX_TURNS=${BENCH_MAX_TURNS:-40}
BENCH_MAX_OPT_ITERS=${BENCH_MAX_OPT_ITERS:-20}
BENCH_MAX_OPT_INITS=${BENCH_MAX_OPT_INITS:-1}
BENCH_PYTHON=${BENCH_PYTHON:-3.11.3}
BENCH_SAMPLE_INTERVAL=${BENCH_SAMPLE_INTERVAL:-2.0}
BENCH_GOAL_FILE=${BENCH_GOAL_FILE:-$HERE/scripts/hpc_loop/goal_notochord_24hpf.txt}

mkdir -p "$ROW_OUT_DIR/logs"
LOG="$ROW_OUT_DIR/logs/hpc_row.log"

echo "=== env benchmark row starting" | tee -a "$LOG"
date -Is | tee -a "$LOG"
echo "job_id     ${SLURM_JOB_ID:-local}" | tee -a "$LOG"
echo "node       $(hostname)" | tee -a "$LOG"
echo "partition  ${SLURM_JOB_PARTITION:-unknown}" | tee -a "$LOG"
echo "cpus       ${SLURM_CPUS_PER_TASK:-unset}" | tee -a "$LOG"
echo "mem_node   ${SLURM_MEM_PER_NODE:-unset}" | tee -a "$LOG"
echo "out_dir    $ROW_OUT_DIR" | tee -a "$LOG"
echo "env_class  ${BENCH_ENV_CLASS:-auto}" | tee -a "$LOG"
echo "tiers      $BENCH_TIERS" | tee -a "$LOG"
echo "data_mode  $BENCH_DATA_MODE" | tee -a "$LOG"
echo "optimizer  $BENCH_OPTIMIZER" | tee -a "$LOG"

# --- Node-local caches (Lustre has no POSIX file locking) -------------------
LOCAL_CACHE_ROOT="/tmp/envbench-${USER}-${SLURM_JOB_ID:-$$}"
export XDG_CACHE_HOME="$LOCAL_CACHE_ROOT/xdg"
export HF_HOME="$LOCAL_CACHE_ROOT/hf"
export UV_CACHE_DIR="$LOCAL_CACHE_ROOT/uv"
export TMPDIR="$LOCAL_CACHE_ROOT/tmp"
mkdir -p "$XDG_CACHE_HOME" "$HF_HOME" "$UV_CACHE_DIR" "$TMPDIR"

cleanup_tmp() {
    rm -rf "$LOCAL_CACHE_ROOT" 2>/dev/null || true
}
trap cleanup_tmp EXIT

# --- Pin BLAS/OpenMP/PyTorch threads to SLURM allocation --------------------
# Drop any inherited PYTHONPATH/PYTHONHOME from the submitting shell so the
# fresh installed-wheel venv is never shadowed by a checkout's src/ tree.
unset PYTHONPATH PYTHONHOME

# On unattended HPC batch runs with an explicit API key, bill the key instead
# of contending on a shared claude.ai browser login across parallel rows.
if [ -n "${ANTHROPIC_API_KEY:-}" ] && [ -z "${AGENTICCRE_AUTH:-}" ]; then
    export AGENTICCRE_AUTH=api-key
fi

THREADS="${SLURM_CPUS_PER_TASK:-8}"
export OMP_NUM_THREADS="$THREADS"
export MKL_NUM_THREADS="$THREADS"
export OPENBLAS_NUM_THREADS="$THREADS"
export TORCH_NUM_THREADS="$THREADS"
echo "threads    $THREADS (OMP/MKL/OPENBLAS/TORCH_NUM_THREADS)" | tee -a "$LOG"

# --- Bound vs public data configuration -------------------------------------
if [ "$BENCH_DATA_MODE" = "bound" ]; then
    export DECIMA_CHECKPOINT_DIR="${DECIMA_CHECKPOINT_DIR:-/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0}"
    export DECIMA_SRC_DIR="${DECIMA_SRC_DIR:-/hpc/projects/data.science/yangjoon.kim/github_repos/DanioDecima/daniodecima-main/src/decima}"
    export AGENTICCRE_GRCZ11_FASTA="${AGENTICCRE_GRCZ11_FASTA:-/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/fasta/genome.fa}"
    export AGENTICCRE_GRCZ11_GTF="${AGENTICCRE_GRCZ11_GTF:-/hpc/reference/sequencing_alignment/alignment_references/zebrafish_genome_GRCz11/genes/genes.gtf.gz}"

    case ",$BENCH_TIERS," in
        *,2,*|*,3,*)
            if [ ! -d "$DECIMA_CHECKPOINT_DIR" ] || ! ls "$DECIMA_CHECKPOINT_DIR"/checkpoints/*.ckpt >/dev/null 2>&1; then
                echo "FATAL: no .ckpt under $DECIMA_CHECKPOINT_DIR/checkpoints" | tee -a "$LOG" >&2
                exit 5
            fi
            if [ ! -d "$DECIMA_SRC_DIR" ]; then
                echo "FATAL: DECIMA_SRC_DIR missing: $DECIMA_SRC_DIR" | tee -a "$LOG" >&2
                exit 5
            fi
            if [ ! -f "$AGENTICCRE_GRCZ11_FASTA" ]; then
                echo "FATAL: AGENTICCRE_GRCZ11_FASTA missing: $AGENTICCRE_GRCZ11_FASTA" | tee -a "$LOG" >&2
                exit 5
            fi
            if [ ! -f "$AGENTICCRE_GRCZ11_GTF" ]; then
                echo "FATAL: AGENTICCRE_GRCZ11_GTF missing: $AGENTICCRE_GRCZ11_GTF" | tee -a "$LOG" >&2
                exit 5
            fi
            echo "checkpoint $DECIMA_CHECKPOINT_DIR (bound read-only)" | tee -a "$LOG"
            echo "decima_src $DECIMA_SRC_DIR" | tee -a "$LOG"
            echo "grcz11_fa  $AGENTICCRE_GRCZ11_FASTA" | tee -a "$LOG"
            echo "grcz11_gtf $AGENTICCRE_GRCZ11_GTF" | tee -a "$LOG"
            ;;
    esac
fi

# --- Locate a Python >= 3.8 driver (RHEL8 system python3 is 3.6.8) ----------
module load anaconda 2>/dev/null || true

DRIVER_PYTHON=""
check_py38() {
    local cand="$1"
    [ -n "$cand" ] && [ -x "$cand" ] || return 1
    "$cand" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' 2>/dev/null
}

if check_py38 "$(command -v python3 || true)"; then
    DRIVER_PYTHON="$(command -v python3)"
elif command -v uv >/dev/null 2>&1; then
    UV_PY="$(uv python find "$BENCH_PYTHON" 2>/dev/null || true)"
    if check_py38 "$UV_PY"; then
        DRIVER_PYTHON="$UV_PY"
    fi
fi
if [ -z "$DRIVER_PYTHON" ]; then
    for cand in \
        "/hpc/user_apps/data.science/anaconda/envs/gReLu/bin/python" \
        "$HOME/.conda/envs/gReLu/bin/python" \
        "$(command -v python || true)"; do
        if check_py38 "$cand"; then
            DRIVER_PYTHON="$cand"
            break
        fi
    done
fi
if [ -z "$DRIVER_PYTHON" ]; then
    echo "FATAL: could not find a Python >= 3.8 interpreter to drive run_env_benchmark.py" | tee -a "$LOG" >&2
    exit 6
fi
echo "driver_py  $DRIVER_PYTHON ($("$DRIVER_PYTHON" --version 2>&1))" | tee -a "$LOG"

if command -v uv >/dev/null 2>&1; then
    echo "uv         $(uv --version)" | tee -a "$LOG"
fi

# Record GPU presence if nvidia-smi is available (do not fail on CPU nodes).
if command -v nvidia-smi >/dev/null 2>&1; then
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader \
        > "$ROW_OUT_DIR/logs/gpu.txt" 2>&1 || true
fi

# --- Wall-limit USR1 collector (re-entrant, matches hpc_loop/round.sbatch) --
COLLECTING=0
collect_row() {
    local why=$1
    if [ "$COLLECTING" -eq 1 ]; then return 0; fi
    COLLECTING=1
    echo "=== collect ($why)" | tee -a "$LOG"
    date -Is | tee -a "$LOG"
    if [ -n "${SLURM_JOB_ID:-}" ]; then
        sacct -j "$SLURM_JOB_ID" --format=JobID,State,Elapsed,MaxRSS,MaxVMSize,TotalCPU \
            > "$ROW_OUT_DIR/logs/sacct.txt" 2>&1 || true
        seff "$SLURM_JOB_ID" > "$ROW_OUT_DIR/logs/seff.txt" 2>&1 || true
        sstat -j "${SLURM_JOB_ID}.batch" --format=JobID,MaxRSS,AveCPU,AveRSS,MaxVMSize \
            > "$ROW_OUT_DIR/logs/sstat.txt" 2>&1 || true
    fi
    echo "$why" > "$ROW_OUT_DIR/logs/collect_trigger.txt"
    "$DRIVER_PYTHON" "$RUNNER" --out "$ROW_OUT_DIR" --collect-only \
        >> "$ROW_OUT_DIR/logs/collect.log" 2>&1 \
        || echo "WARNING: --collect-only failed; see logs/collect.log" | tee -a "$LOG"
    COLLECTING=0
}

on_time_warning() {
    echo "=== SLURM USR1 wall-limit warning (~300 s left); collecting partial receipt" | tee -a "$LOG"
    collect_row "wall-limit-warning"
}
trap on_time_warning USR1

# --- Build runner invocation ------------------------------------------------
ARGS=(
    "$RUNNER"
    --out "$ROW_OUT_DIR"
    --tiers "$BENCH_TIERS"
    --repo "$BENCH_REPO"
    --python-version "$BENCH_PYTHON"
    --torch-backend "$BENCH_TORCH_BACKEND"
    --data-mode "$BENCH_DATA_MODE"
    --goal-file "$BENCH_GOAL_FILE"
    --model "$BENCH_MODEL"
    --optimizer "$BENCH_OPTIMIZER"
    --max-turns "$BENCH_MAX_TURNS"
    --max-opt-iters "$BENCH_MAX_OPT_ITERS"
    --max-opt-inits "$BENCH_MAX_OPT_INITS"
    --sample-interval "$BENCH_SAMPLE_INTERVAL"
    --no-caffeinate
)
if [ -n "${BENCH_ENV_CLASS:-}" ]; then
    ARGS+=(--environment-class "$BENCH_ENV_CLASS")
fi
if [ -n "${BENCH_LABEL:-}" ]; then
    ARGS+=(--label "$BENCH_LABEL")
fi
if [ -n "${BENCH_SHA:-}" ]; then
    ARGS+=(--sha "$BENCH_SHA")
fi
if [ -n "${BENCH_DATA_DIR:-}" ]; then
    ARGS+=(--data-dir "$BENCH_DATA_DIR")
fi
if [ -n "${BENCH_LEDIDI_ITERS:-}" ]; then
    ARGS+=(--ledidi-iters "$BENCH_LEDIDI_ITERS")
fi
if [ -n "${BENCH_ISM_ITERS:-}" ]; then
    ARGS+=(--ism-iters "$BENCH_ISM_ITERS")
fi

# Backgrounded so USR1 trap fires immediately while the benchmark is running.
RUN_RC=0
"$DRIVER_PYTHON" "${ARGS[@]}" > "$ROW_OUT_DIR/logs/runner.log" 2>&1 &
BENCH_PID=$!
while kill -0 "$BENCH_PID" 2>/dev/null; do
    wait "$BENCH_PID"
    RUN_RC=$?
done

echo "runner rc  $RUN_RC" | tee -a "$LOG"
collect_row "normal"
echo "=== env benchmark row done rc=$RUN_RC" | tee -a "$LOG"
date -Is | tee -a "$LOG"
exit "$RUN_RC"
