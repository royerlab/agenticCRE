"""Post-fix measurement, against the same start sequence as the pre-fix sweep.

Pre-fix baseline, job 38252159, defaults lr=1.0 l=0.1: hamming 0, improvement 0.0.

Everything here runs at the function's own defaults unless named. A run that has
to be coaxed with arguments has not fixed the default path.
"""
import json
import os
import time
import traceback

OUT = os.environ["PROBE_OUT"]
ITERS = int(os.environ.get("PROBE_ITERS", "200"))
TARGET = os.environ.get("PROBE_TARGET", "midbrain hindbrain boundary")
TP = os.environ.get("PROBE_TP", "16hpf")

START = (
    "GCTGTCAATGGCCTAATGGCACTTTCAGAGCTGACTGGCATTGACCTGAGTCAGTCCAGGTTGACC"
    "AATCAGGCCTAGGTTGACCCAGTGGCACATTTCAGGCTGACTAATCAGACCTGTGGCTAATCCAGG"
    "TTGACTCATGGGCACTTTCAGAGCTGAC"
)

# Bare element at the TSS, same locus, on both sides. ledidi_edit and
# decima_predict spell this differently; see tests/e2e/test_ledidi_real_weights.py.
LEDIDI_SCAFFOLD = dict(insertion_site="pIGLET14a", minimal_promoter_seq="", cargo_seq="")
PREDICT_SCAFFOLD = dict(insertion_site="pIGLET14a", cargo_seq="", legacy_scaffold=True)

rec = {"start_sequence": START, "cells": []}


def dump():
    with open(OUT, "w") as fh:
        json.dump(rec, fh, indent=2, default=str)


def hamming(a, b):
    if a is None or b is None or len(a) != len(b):
        return None
    return sum(1 for x, y in zip(a, b) if x != y)


def cell(name, fn):
    print(f"\n{'=' * 70}\nCELL {name}\n{'=' * 70}", flush=True)
    entry = {"name": name}
    t0 = time.time()
    try:
        entry["result"] = fn()
        entry["status"] = "ran"
    except Exception as exc:
        entry["status"] = "raised"
        entry["exc"] = f"{type(exc).__name__}: {str(exc)[:1500]}"
        traceback.print_exc()
    entry["elapsed_s"] = round(time.time() - t0, 1)
    rec["cells"].append(entry)
    print(json.dumps(entry, default=str)[:2500], flush=True)
    dump()


import torch  # noqa: E402
import agenticcre  # noqa: E402

rec["env"] = {
    "torch": torch.__version__,
    "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
    "agenticcre_file": agenticcre.__file__,
}
print(json.dumps(rec["env"], indent=2), flush=True)
dump()

from agenticcre.sdk.tools.decima_tools import decima_predict  # noqa: E402
from agenticcre.sdk.tools.ledidi_tools import (  # noqa: E402
    LedidiOptimizationError,
    ledidi_edit,
    ledidi_optimize,
)


def edit_at_defaults():
    r = ledidi_edit(
        sequence=START, target_celltype=TARGET, timepoint=TP,
        max_iter=ITERS, verbose=True, **LEDIDI_SCAFFOLD,
    )
    seq = r["edited_sequence"]
    out = {k: v for k, v in r.items()
           if k not in ("history", "edit_positions", "original_sequence")}
    out["_HAMMING"] = hamming(START, seq)
    out["_EDITED_SEQ"] = seq
    out["_EDIT_POSITIONS"] = [p["position"] for p in r["edit_positions"]]
    out["_ALL_EDITS_IN_ELEMENT"] = all(
        0 <= p["position"] < len(START) for p in r["edit_positions"]
    )
    rec["_edited_seq"] = seq
    return out


def rescore_through_decima_predict():
    """Acceptance 4: the edited sequence, through the ordinary predict path."""
    seq = rec.get("_edited_seq")
    if seq is None:
        raise RuntimeError("no edited sequence from the ledidi_edit cell")
    start = decima_predict(sequence=START, target_celltype=TARGET, timepoint=TP,
                           **PREDICT_SCAFFOLD)
    final = decima_predict(sequence=seq, target_celltype=TARGET, timepoint=TP,
                           **PREDICT_SCAFFOLD)
    keep = ("target_mean", "background_mean", "log_gap", "target_count",
            "background_count")
    return {
        "start": {k: start.get(k) for k in keep},
        "edited": {k: final.get(k) for k in keep},
        "delta_target": final.get("target_mean", 0) - start.get("target_mean", 0),
        "delta_simple_gap": (
            (final.get("target_mean", 0) - final.get("background_mean", 0))
            - (start.get("target_mean", 0) - start.get("background_mean", 0))
        ),
        "scaffold": final.get("scaffold_provenance") or final.get("scaffold"),
    }


def optimize_one_restart():
    r = ledidi_optimize(
        target_celltype=TARGET, start_sequence=START, timepoint=TP,
        max_iter=ITERS, n_restarts=1, verbose=True,
    )
    out = {k: v for k, v in r.items()
           if k not in ("all_results", "edit_positions")}
    out["_HAMMING"] = hamming(START, r["best_sequence"])
    return out


def total_failure_raises():
    """A target with no head must raise, not hand back the input."""
    try:
        r = ledidi_edit(
            sequence=START,
            target_celltype="a cell type this checkpoint has never heard of",
            timepoint=TP, max_iter=1, verbose=False,
        )
    except LedidiOptimizationError as exc:
        return {"raised": "LedidiOptimizationError", "message": str(exc)[:300]}
    return {
        "DID_NOT_RAISE": True,
        "returned_num_edits": r.get("num_edits"),
        "returned_input_unchanged": r.get("edited_sequence") == START,
    }


cell("ledidi_edit_at_defaults", edit_at_defaults)
cell("rescore_through_decima_predict", rescore_through_decima_predict)
cell("ledidi_optimize_one_restart", optimize_one_restart)
cell("total_failure_raises", total_failure_raises)

print("\n\nSUMMARY")
for c in rec["cells"]:
    r = c.get("result") if isinstance(c.get("result"), dict) else {}
    print(f"  {c['name']:34s} {c['status']:6s} "
          f"hamming={r.get('_HAMMING')} "
          f"improvement={r.get('improvement')} "
          f"{c['elapsed_s']}s")
dump()
print(f"\nwrote {OUT}")
