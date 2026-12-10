"""Does learning_rate >= 1.0 produce NaN on the 524 kb context?

Three sources disagree about ledidi_edit's learning rate (issue #517, item 3):

  signature            1.0
  docstring (pre-fix)  100.0, "High LR is needed because gradients are small"
  analysis/mhb-optimizer-benchmark/run_optimizer.py:351 learning_rate=0.1, "# >=1.0 NaNs on the 524 kb context"

The benchmark comment was written 2026-06-16. The torch log guard
(_torch_log_guarded) landed 2026-10-09, four months later, and the benchmark
runs objective_mode="log_gap", which is the only branch that takes a log and so
the only one that could emit NaN from a non-positive argument. The hypothesis is
therefore that the NaN was the unguarded log_gap, not the learning rate.

This crosses learning_rate against objective_mode and reports, per arm, whether
any score came back NaN and whether the log floor fired. A floored score is NOT
a NaN, and the two must not be conflated: the guard turns one into the other on
purpose, and `scores_are_measurements` is how a run says which it is.

Short budget on purpose. NaN appears immediately if it appears at all.
"""
import json
import math
import os
import time
import traceback

OUT = os.environ["PROBE_OUT"]
ITERS = int(os.environ.get("PROBE_ITERS", "60"))
TARGET = os.environ.get("PROBE_TARGET", "midbrain hindbrain boundary")
TP = os.environ.get("PROBE_TP", "16hpf")

START = (
    "GCTGTCAATGGCCTAATGGCACTTTCAGAGCTGACTGGCATTGACCTGAGTCAGTCCAGGTTGACC"
    "AATCAGGCCTAGGTTGACCCAGTGGCACATTTCAGGCTGACTAATCAGACCTGTGGCTAATCCAGG"
    "TTGACTCATGGGCACTTTCAGAGCTGAC"
)

rec = {"arms": []}


def dump():
    with open(OUT, "w") as fh:
        json.dump(rec, fh, indent=2, default=str)


import torch  # noqa: E402

rec["env"] = {
    "torch": torch.__version__,
    "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
}
print(json.dumps(rec["env"], indent=2), flush=True)

from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ  # noqa: E402
from agenticcre.sdk.tools.ledidi_tools import (  # noqa: E402
    LedidiZeroEditError,
    ledidi_edit,
)


def _isnan(v):
    return isinstance(v, float) and math.isnan(v)


for lr in (0.1, 1.0, 10.0):
    for mode in ("simple", "log_gap"):
        name = f"lr{lr}_{mode}"
        print(f"\n{'=' * 70}\nARM {name}\n{'=' * 70}", flush=True)
        entry = {"name": name, "learning_rate": lr, "objective_mode": mode}
        t0 = time.time()
        try:
            r = ledidi_edit(
                sequence=START, target_celltype=TARGET, timepoint=TP,
                max_iter=ITERS, learning_rate=lr, objective_mode=mode,
                cargo_seq=EBFP_CARGO_SEQ, allow_zero_edits=True, verbose=True,
            )
            entry["status"] = "ran"
            entry["num_edits"] = r.get("num_edits")
            for k in ("start_score", "final_score", "target_activity",
                      "background_activity"):
                entry[k] = r.get(k)
            entry["ANY_NAN"] = any(_isnan(r.get(k)) for k in (
                "start_score", "final_score", "improvement",
                "target_activity", "background_activity"))
            # A floored score is a substitute, not a NaN. Keep them apart.
            entry["scores_are_measurements"] = r.get("scores_are_measurements")
            entry["floor_fired_forward_passes"] = r.get("floor_fired_forward_passes")
            entry["floor_fired_reasons"] = r.get("floor_fired_reasons")
        except LedidiZeroEditError as exc:
            entry["status"] = "raised_zero_edit"
            entry["exc"] = str(exc)[:300]
        except Exception as exc:
            entry["status"] = "raised_other"
            entry["exc"] = f"{type(exc).__name__}: {str(exc)[:600]}"
            traceback.print_exc()
        entry["elapsed_s"] = round(time.time() - t0, 1)
        rec["arms"].append(entry)
        print(json.dumps(entry, indent=2, default=str), flush=True)
        dump()

print("\n\nSUMMARY")
print(f"{'arm':22s} {'status':18s} {'NaN?':6s} {'measured?':10s} {'floored passes':>14s}")
for a in rec["arms"]:
    print(f"{a['name']:22s} {a['status']:18s} {str(a.get('ANY_NAN')):6s} "
          f"{str(a.get('scores_are_measurements')):10s} "
          f"{str(a.get('floor_fired_forward_passes')):>14s}")
dump()
print(f"\nwrote {OUT}")
