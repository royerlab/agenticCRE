#!/bin/bash
#SBATCH --job-name=ui-capture
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:25:00
#SBATCH --exclude=gpu-i-1
#SBATCH --output=%x_%j.out

set -uo pipefail

# Detect repo from submit dir (SLURM copies the script to /var/spool).
REPO="${SLURM_SUBMIT_DIR:-$PWD}"
echo "REPO=$REPO"
cd "$REPO"

# module + conda + LD_LIBRARY_PATH; then FORCE this worktree's src on PYTHONPATH
# so the capture exercises the ui-redesign PR code (not the stale editable install).
source scripts/activate_grelu.sh || { module load anaconda; module load data.science; conda activate gReLu; }
export LD_LIBRARY_PATH="${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
export PYTHONPATH="$REPO/src:${PYTHONPATH:-}"
# Already on a GPU node — don't submit nested SLURM jobs for GPU tools.
export AGENTICCRE_EXECUTION_MODE=direct
# NB: do NOT set TEST_MODE (we want REAL tools, not mocks).

OUT="$REPO/analysis/ui-dashboard-check/outputs"
mkdir -p "$OUT"

echo "=== nvidia-smi ==="; nvidia-smi --query-gpu=name,memory.total --format=csv,noheader || true
echo "=== python / package provenance ==="
python -c "import agenticcre, agenticcre.cli.dashboard as d; print('agenticcre:', agenticcre.__file__); print('dashboard:', d.__file__)"

echo "=== live capture (stop before ISM) ==="
python analysis/ui-dashboard-check/ui_capture.py \
  --mode live \
  --out "$OUT" \
  --goal "Design an MHB-specific synthetic enhancer at 16hpf" \
  --widths 100,120,140,160,200 \
  --model claude-sonnet-4-5 \
  --max-turns 30 \
  --record

echo "=== outputs ==="; ls -la "$OUT" | grep -E "live_|replay" || echo "(no outputs produced)"
echo "=== cast -> gif (Pillow rasterizer; agg is glibc-broken on RHEL8) ==="
if [ -f "$OUT/replay.cast" ]; then
  python analysis/ui-dashboard-check/cast_to_gif.py "$OUT/replay.cast" "$OUT/replay_live.gif" 700 || echo "gif conversion failed"
else
  echo "(no replay.cast produced)"
fi
echo "SLURM DONE"
