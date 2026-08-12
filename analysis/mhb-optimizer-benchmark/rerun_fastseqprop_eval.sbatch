#!/bin/bash
#SBATCH --job-name=fsp-eval-rerun
#SBATCH --partition=gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=gpu-i-1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=%x_%j.out
#SBATCH --error=%x_%j.err
#
# Rerun BOTH FastSeqProp arms with the oracle held in eval() (fix-list item 9).
#
# Why the published numbers cannot stand. optimize_sequence_gradient called
# self.model.train() and its periodic hard evaluation ran inside that window, so
# dropout was active and BatchNorm used batch statistics while mutating its running
# buffers. Re-measuring the two committed sequences in eval mode (job 35398631)
# moved FSP-STE from 0.535186 to 0.861208 and Gumbel from 0.059961 to 0.018465.
#
# Why re-measuring was not enough. Those re-measured values are the honest scores of
# the sequences that were RETURNED, not of the method: each sequence was selected as
# the argmax over ~50 hard evaluations made against a noisy, drifting objective. A
# run that optimises the objective it is scored against can land elsewhere. So the
# arms are rerun rather than relabelled.
#
# Hyperparameters are the frozen blocks in run_optimizer.py (_STE_HPARAMS and
# _GUMBEL_HPARAMS), unchanged, so the only difference from the published runs is the
# oracle's mode. No overrides are passed.
#
# NO PREDICTION IS PRE-REGISTERED for the direction here, deliberately. The
# re-measurement moved STE up 0.326 and Gumbel down 0.041 on the same defect, so the
# effect is not monotone and I have no defensible basis for guessing which way a
# rerun goes. Reporting the numbers as measured is the whole point.
#
# --exclude=gpu-i-1: pro6000 / sm_120, no gReLu torch kernel (job 34270118 died there).
# Memory from measured use: comparable single-sequence jobs used 2.36 GB of 8 GB.
# Time: the published runs took 330 s and 406 s; 1 h covers both plus model loads.

set -euo pipefail

WT=/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-si3-refresh
OUT="$WT/analysis/mhb-optimizer-benchmark/outputs"

cd "$WT"
source scripts/activate_grelu.sh
export AGENTICCRE_EXECUTION_MODE=direct
export PYTHONPATH="$WT/src:${PYTHONPATH:-}"

# Per-job cache on node-local scratch. genomepy builds a sqlite diskcache at import
# time and ~/.cache is on Lustre, where concurrent writers race: job 35403325 died
# on "sqlite3.OperationalError: locking protocol" before running any science.
export XDG_CACHE_HOME="${TMPDIR:-/tmp}/agenticcre_cache_${SLURM_JOB_ID:-$$}"
mkdir -p "$XDG_CACHE_HOME"

nvidia-smi --query-gpu=name,memory.total --format=csv,noheader

# Preconditions on CPU, before the allocation does any work, plus a guard that this
# tree actually carries the item-9 fix -- rerunning against the old code would
# reproduce exactly the defect being corrected.
python - <<'GUARD'
import inspect
import sys
from pathlib import Path
sys.path.insert(0, str(Path("src").resolve()))
from agenticcre.data import paths
missing = [k for k in ("decima_src", "decima_checkpoint") if not paths.resolve(k)]
assert not missing, (
    f"paths.resolve returned None for {missing}. Check, in resolve() order: the "
    f"key's env var; this worktree's configs/paths.yaml; and the user-level "
    f"$AGENTICCRE_PATHS_FILE / $XDG_CONFIG_HOME/agenticcre/paths.yaml."
)
sys.path.insert(0, paths.resolve("decima_src"))
from lightning import LightningModel  # noqa: F401  (Decima's, not PyTorch Lightning's)

from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
src = inspect.getsource(ZebrafishDecimaTools.optimize_sequence_gradient)
# Check the BUG's signature, not the substring "self.model.train()" -- that also
# appears legitimately inside the mode-restore finally block, so a naive substring
# check rejects a correctly fixed tree. The bug was an unconditional train() call
# immediately before the parameter-freezing loop.
bug = "self.model.train()\n        for param in self.model.parameters():"
assert bug not in src, "item 9 is NOT fixed: unconditional train() before the freeze loop"
assert "_caller_was_training = self.model.training" in src, "mode capture missing"
assert "if _caller_was_training:" in src, "conditional mode restore missing"
assert "finally:" in src, "the restore is not in a finally block"
print("[guard] paths resolve; item 9 fixed (no unconditional train(), restore present)")
GUARD

for method in fastseqprop_ste fastseqprop_gumbel; do
    echo "=================== $method ==================="
    mkdir -p "$OUT/${method}_eval"
    python analysis/mhb-optimizer-benchmark/run_optimizer.py \
        --method "$method" \
        --outdir "$OUT/${method}_eval" \
        --tag "${method}-eval-mode-rerun"
done
