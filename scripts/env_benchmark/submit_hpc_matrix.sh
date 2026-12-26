#!/usr/bin/env bash
# Submit the 4-row HPC hardware benchmark matrix (#877).
#
# Rows:
#   cpu8    -> hpc-cpu-8c   (partition=cpu, 8 cores, 32G, torch=cpu, Ledidi)
#   cpu16   -> hpc-cpu-16c  (partition=cpu, 16 cores, 64G, torch=cpu, Ledidi)
#   midgpu  -> hpc-mid-gpu  (partition=gpu, MID_GPU_GRES, 8 cores, 64G, torch=cu124)
#   highgpu -> hpc-high-gpu (partition=gpu, HIGH_GPU_GRES, 8 cores, 64G, torch=cu124)
#
# Usage:
#   ./scripts/env_benchmark/submit_hpc_matrix.sh [options]
#
# Options:
#   --dry-run                Print sbatch commands without submitting
#   --tiers <list>           Comma-separated tiers (default: 1,2,3)
#   --rows <list>            Comma-separated subset of cpu8,cpu16,midgpu,highgpu
#   --out-root <dir>         Output root directory
#   --data-mode <mode>       bound | public (default: bound)
#   --sha <sha>              Git SHA to benchmark (default: HEAD of checkout)
#   --model <model>          Claude model for Tier 3 (default: claude-opus-4-7)
#   --max-turns <n>          Tier 3 max turns (default: 40)
#   --max-opt-iters <n>      Tier 3 AGENTICCRE_MAX_OPT_ITERS (default: 20)
#   --max-opt-inits <n>      Tier 3 AGENTICCRE_MAX_OPT_INITS (default: 1)
#   --time <hh:mm:ss>        SLURM wall time (default: 06:00:00)
#   -h, --help               Show this help text
#
# Environment overrides:
#   MID_GPU_GRES             Default: gpu:a6000:1 (e.g. gpu:a40:1, gpu:l40s:1)
#   HIGH_GPU_GRES            Default: gpu:h200:1  (e.g. gpu:h100:1)
#   GPU_EXCLUDE              Default: gpu-i-1
#   CPU_PARTITION            Default: cpu
#   GPU_PARTITION            Default: gpu

set -uo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
SBATCH_SCRIPT="$HERE/scripts/env_benchmark/hpc_row.sbatch"

DRY_RUN=0
TIERS="1,2,3"
ROWS="cpu8,cpu16,midgpu,highgpu"
OUT_ROOT=""
DATA_MODE="bound"
SHA=""
MODEL="claude-opus-4-7"
MAX_TURNS="40"
MAX_OPT_ITERS="20"
MAX_OPT_INITS="1"
WALL_TIME="06:00:00"

MID_GPU_GRES="${MID_GPU_GRES:-gpu:a6000:1}"
HIGH_GPU_GRES="${HIGH_GPU_GRES:-gpu:h200:1}"
GPU_EXCLUDE="${GPU_EXCLUDE:-gpu-i-1}"
CPU_PARTITION="${CPU_PARTITION:-cpu}"
GPU_PARTITION="${GPU_PARTITION:-gpu}"

usage() {
    sed -n '2,35p' "$0" | sed 's/^# \{0,1\}//'
}

while [ "$#" -gt 0 ]; do
    case "$1" in
        --dry-run)
            DRY_RUN=1
            shift
            ;;
        --tiers)
            TIERS="${2:?--tiers requires a value}"
            shift 2
            ;;
        --rows)
            ROWS="${2:?--rows requires a value}"
            shift 2
            ;;
        --out-root)
            OUT_ROOT="${2:?--out-root requires a value}"
            shift 2
            ;;
        --data-mode)
            DATA_MODE="${2:?--data-mode requires bound or public}"
            shift 2
            ;;
        --sha)
            SHA="${2:?--sha requires a value}"
            shift 2
            ;;
        --model)
            MODEL="${2:?--model requires a value}"
            shift 2
            ;;
        --max-turns)
            MAX_TURNS="${2:?--max-turns requires a value}"
            shift 2
            ;;
        --max-opt-iters)
            MAX_OPT_ITERS="${2:?--max-opt-iters requires a value}"
            shift 2
            ;;
        --max-opt-inits)
            MAX_OPT_INITS="${2:?--max-opt-inits requires a value}"
            shift 2
            ;;
        --time)
            WALL_TIME="${2:?--time requires a value}"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "FATAL: unknown option: $1" >&2
            usage >&2
            exit 2
            ;;
    esac
done

case "$DATA_MODE" in
    bound|public) ;;
    *)
        echo "FATAL: --data-mode must be 'bound' or 'public', got '$DATA_MODE'" >&2
        exit 2
        ;;
esac

if [ -z "$OUT_ROOT" ]; then
    STAMP=$(date +%Y%m%d_%H%M%S)
    OUT_ROOT="/hpc/scratch/group.data.science/${USER:-unknown}/agenticcre-env-benchmark/${STAMP}"
fi

if [ -z "$SHA" ]; then
    SHA=$(git -C "$HERE" rev-parse HEAD 2>/dev/null || echo "unknown")
fi

# Check whether Tier 3 is included.
HAS_TIER3=0
case ",$TIERS," in
    *,3,*) HAS_TIER3=1 ;;
esac

# --- Pre-flight checks ------------------------------------------------------
preflight_fail() {
    if [ "$DRY_RUN" -eq 1 ]; then
        echo "[dry-run preflight notice] $1" >&2
    else
        echo "FATAL: $1" >&2
        exit 3
    fi
}

if [ ! -f "$SBATCH_SCRIPT" ]; then
    echo "FATAL: missing sbatch template: $SBATCH_SCRIPT" >&2
    exit 3
fi

if ! command -v uv >/dev/null 2>&1; then
    preflight_fail "uv is not on PATH"
fi

if [ "$DRY_RUN" -eq 0 ] && ! command -v sbatch >/dev/null 2>&1; then
    preflight_fail "sbatch is not on PATH"
fi

if [ "$HAS_TIER3" -eq 1 ]; then
    CLAUDE_BIN=$(command -v claude || true)
    if [ -z "$CLAUDE_BIN" ]; then
        preflight_fail "claude CLI is not on PATH (required for Tier 3)"
    else
        CLAUDE_VER=$("$CLAUDE_BIN" --version 2>/dev/null | cut -d' ' -f1)
        FLOOR_SCRIPT="$HERE/scripts/hpc_loop/check_cli_floor.py"
        if [ -f "$FLOOR_SCRIPT" ]; then
            if ! python3 "$FLOOR_SCRIPT" "$CLAUDE_VER" >/dev/null 2>&1; then
                preflight_fail "claude CLI '$CLAUDE_VER' is below the 2.1.335 floor"
            fi
        fi
    fi
    if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
        preflight_fail "ANTHROPIC_API_KEY is unset (required for unattended HPC Tier 3)"
    fi
fi

# Must invoke sbatch FROM the checkout root so SLURM_SUBMIT_DIR resolves to $HERE.
cd "$HERE" || exit 1

echo "checkout  $HERE"
echo "sha       $SHA"
echo "tiers     $TIERS"
echo "data_mode $DATA_MODE"
echo "out_root  $OUT_ROOT"
echo "rows      $ROWS"
echo ""

IFS=',' read -r -a ROW_LIST <<< "$ROWS"
SUBMITTED=0

for raw_row in "${ROW_LIST[@]}"; do
    row=$(echo "$raw_row" | tr -d '[:space:]')
    [ -z "$row" ] && continue

    SBATCH_FLAGS=()
    ROW_DIR=""
    ENV_CLASS=""
    TORCH_BACKEND=""
    OPTIMIZER=""
    ROW_LABEL=""

    case "$row" in
        cpu8)
            ROW_DIR="$OUT_ROOT/hpc-cpu-8c"
            ENV_CLASS="hpc_cpu_8c"
            TORCH_BACKEND="cpu"
            OPTIMIZER="ledidi"
            ROW_LABEL="HPC Linux CPU (8 cores, 32 GiB)"
            SBATCH_FLAGS=(
                --job-name="envbench-cpu8"
                --partition="$CPU_PARTITION"
                --cpus-per-task=8
                --mem=32G
                --time="$WALL_TIME"
                --output="$ROW_DIR/logs/slurm_%j.out"
            )
            ;;
        cpu16)
            ROW_DIR="$OUT_ROOT/hpc-cpu-16c"
            ENV_CLASS="hpc_cpu_16c"
            TORCH_BACKEND="cpu"
            OPTIMIZER="ledidi"
            ROW_LABEL="HPC Linux CPU (16 cores, 64 GiB)"
            SBATCH_FLAGS=(
                --job-name="envbench-cpu16"
                --partition="$CPU_PARTITION"
                --cpus-per-task=16
                --mem=64G
                --time="$WALL_TIME"
                --output="$ROW_DIR/logs/slurm_%j.out"
            )
            ;;
        midgpu)
            ROW_DIR="$OUT_ROOT/hpc-mid-gpu"
            ENV_CLASS="hpc_mid_gpu"
            TORCH_BACKEND="cu124"
            OPTIMIZER="auto"
            ROW_LABEL="HPC Mid-GPU (RTX A6000 48 GB)"
            SBATCH_FLAGS=(
                --job-name="envbench-midgpu"
                --partition="$GPU_PARTITION"
                --gres="$MID_GPU_GRES"
                --cpus-per-task=8
                --mem=64G
                --time="$WALL_TIME"
                --exclude="$GPU_EXCLUDE"
                --output="$ROW_DIR/logs/slurm_%j.out"
            )
            ;;
        highgpu)
            ROW_DIR="$OUT_ROOT/hpc-high-gpu"
            ENV_CLASS="hpc_high_gpu"
            TORCH_BACKEND="cu124"
            OPTIMIZER="auto"
            ROW_LABEL="HPC High-GPU (H200 141 GB)"
            SBATCH_FLAGS=(
                --job-name="envbench-highgpu"
                --partition="$GPU_PARTITION"
                --gres="$HIGH_GPU_GRES"
                --cpus-per-task=8
                --mem=64G
                --time="$WALL_TIME"
                --exclude="$GPU_EXCLUDE"
                --output="$ROW_DIR/logs/slurm_%j.out"
            )
            ;;
        *)
            echo "FATAL: unknown row '$row' (expected subset of cpu8,cpu16,midgpu,highgpu)" >&2
            exit 2
            ;;
    esac

    # Pass BENCH_* via environment (sbatch --export=ALL inherits them cleanly,
    # including labels containing spaces or commas, without sbatch comma-splitting bugs).
    CMD=(
        sbatch
        "${SBATCH_FLAGS[@]}"
        --export=ALL
        scripts/env_benchmark/hpc_row.sbatch
        "$ROW_DIR"
    )

    if [ "$DRY_RUN" -eq 1 ]; then
        echo "# Row: $row ($ENV_CLASS)"
        printf 'BENCH_ENV_CLASS=%q BENCH_LABEL=%q BENCH_TIERS=%q BENCH_TORCH_BACKEND=%q BENCH_DATA_MODE=%q BENCH_OPTIMIZER=%q BENCH_MODEL=%q BENCH_MAX_TURNS=%q BENCH_MAX_OPT_ITERS=%q BENCH_MAX_OPT_INITS=%q BENCH_SHA=%q BENCH_REPO=%q ' \
            "$ENV_CLASS" "$ROW_LABEL" "$TIERS" "$TORCH_BACKEND" "$DATA_MODE" "$OPTIMIZER" \
            "$MODEL" "$MAX_TURNS" "$MAX_OPT_ITERS" "$MAX_OPT_INITS" "$SHA" "$HERE"
        printf '%q ' "${CMD[@]}"
        printf '\n\n'
    else
        mkdir -p "$ROW_DIR/logs"
        BENCH_ENV_CLASS="$ENV_CLASS" \
        BENCH_LABEL="$ROW_LABEL" \
        BENCH_TIERS="$TIERS" \
        BENCH_TORCH_BACKEND="$TORCH_BACKEND" \
        BENCH_DATA_MODE="$DATA_MODE" \
        BENCH_OPTIMIZER="$OPTIMIZER" \
        BENCH_MODEL="$MODEL" \
        BENCH_MAX_TURNS="$MAX_TURNS" \
        BENCH_MAX_OPT_ITERS="$MAX_OPT_ITERS" \
        BENCH_MAX_OPT_INITS="$MAX_OPT_INITS" \
        BENCH_SHA="$SHA" \
        BENCH_REPO="$HERE" \
        "${CMD[@]}"
    fi
    SUBMITTED=$((SUBMITTED + 1))
done

if [ "$SUBMITTED" -eq 0 ]; then
    echo "FATAL: no rows selected from --rows '$ROWS'" >&2
    exit 2
fi

if [ "$DRY_RUN" -eq 1 ]; then
    echo "Dry run complete: $SUBMITTED row(s) printed."
else
    echo "Submitted $SUBMITTED row(s) under $OUT_ROOT"
fi
