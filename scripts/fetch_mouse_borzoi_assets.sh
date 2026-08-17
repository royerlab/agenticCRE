#!/usr/bin/env bash
# Stage the mouse Borzoi assets into the shared scratch cache.
#
# Two things, for different reasons:
#
#   1. mm10 genome FASTA. Borzoi's mouse head was trained on mm10, but only
#      GRCm39 exists on this filesystem, so mouse safe-harbor flanks were being
#      synthesized from the wrong build. gReLU's registry declares
#      "genome": "mm10" for Borzoi-mouse, but nothing in the codebase ever reads
#      that field, so the mismatch was silent.
#
#   2. Borzoi mouse replicates 1-3. Only rep0 was cached. Staging all four makes
#      ensembling possible without a download step later.
#
# NOT downloaded, deliberately: Calico's original .h5 weights from
# storage.googleapis.com/seqnn-share/borzoi/. They are the same parameters
# repackaged for TF/Keras (Calico mouse 705,639,408 B vs gReLU mouse state-dict
# 705,326,768 B -- a container delta, not different weights), they need a
# conflicting TF 2.15 environment, and they ship the 2,608-track metadata as a
# separate targets_mouse.txt instead of embedded in the checkpoint.
#
# Everything lands under ~/.cache, which is symlinked to
# /hpc/scratch/group.data.science/yang-joon.kim/.cache -- the same store as the
# Decima checkpoints.

set -uo pipefail

REPO_ROOT="${1:-$(pwd)}"
cd "$REPO_ROOT" || exit 1

# shellcheck disable=SC1091
source scripts/activate_grelu.sh "$REPO_ROOT"

echo "=============================================================="
echo "1/3  mm10 genome FASTA (via the manifest-driven fetch-data CLI)"
echo "=============================================================="
# The GTF is fetched alongside the FASTA, never separately: mouse TSS/promoter
# coordinates must land on the same build as the Borzoi flanks. Tnnt2's TSS is
# chr1:135,849,450 on mm10 and chr1:135,777,188 on GRCm39 -- 72 kb apart -- so a
# mixed pair silently mis-locates every coordinate handed to the bench.
python -m agenticcre.cli.fetch_data --artifact mouse_mm10_fasta --artifact mouse_mm10_gtf 2>&1 | tail -20
rc_mm10=$?

MM10="$(python - <<'PY'
from agenticcre import paths
p = paths.resolve("mouse_mm10_fasta") or paths.intended_path("mouse_mm10_fasta")
print(p)
PY
)"
echo "mm10 -> ${MM10}"

echo
echo "=============================================================="
echo "2/3  .fai index (pyfaidx needs it; build_borzoi_context opens"
echo "     the FASTA with rebuild=False and will fail without it)"
echo "=============================================================="
if [ -f "${MM10}" ]; then
    python - "$MM10" <<'PY'
import sys
from pyfaidx import Fasta
path = sys.argv[1]
fa = Fasta(path)                     # builds .fai on first open
names = list(fa.keys())
print(f"  contigs: {len(names)}  first: {names[:3]}")
# Rosa26 lives on chr6; confirm the contig exists and is long enough for a
# 524,288 bp window centred at the mm10 coordinate 113,076,028.
key = "chr6" if "chr6" in fa else ("6" if "6" in fa else None)
print(f"  chr6 key: {key!r} len: {len(fa[key]) if key else 'MISSING'}")
PY
else
    echo "  SKIP - mm10 FASTA not present"
fi

echo
echo "=============================================================="
echo "3/3  Borzoi mouse replicates 1-3 (gReLU/HF, correct .ckpt format)"
echo "=============================================================="
python - <<'PY'
from huggingface_hub import hf_hub_download
import os
for rep in (1, 2, 3):
    fn = f"mouse_rep{rep}.ckpt"
    try:
        p = hf_hub_download(repo_id="Genentech/borzoi-model", filename=fn)
        print(f"  OK   {fn}  {os.path.getsize(p)/1e9:.2f} GB  -> {p}")
    except Exception as exc:
        print(f"  FAIL {fn}: {type(exc).__name__}: {exc}")
PY

echo
echo "=============================================================="
echo "SUMMARY"
echo "=============================================================="
python - <<'PY'
from agenticcre import paths
import pathlib
mm10 = paths.resolve("mouse_mm10_fasta")
print(f"  mouse_mm10_fasta resolves: {mm10}")
hub = pathlib.Path("~/.cache/huggingface/hub/models--Genentech--borzoi-model").expanduser()
snaps = list(hub.glob("snapshots/*/*.ckpt"))
for s in sorted(snaps):
    print(f"  {s.name:24s} {s.stat().st_size/1e9:.2f} GB")
PY
