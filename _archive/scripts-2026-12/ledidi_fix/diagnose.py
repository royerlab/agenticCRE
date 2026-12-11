"""Separate the competing explanations for ledidi_edit returning its input.

Issue royerlab/agenticCRE#517 names two hypotheses: a loss broadcast against the
wrong shape, and a learning_rate default of 1.0 where the docstring says 100.0.
A third is visible by reading FullSequenceWrapper.forward: the edit penalty
lambda=0.1 is added to an objective whose whole dynamic range is ~0.1, so one
edit costs more than any edit can buy.

This script does not change the code. It runs one model load and then a factorial
over (learning_rate, l), records hamming for each arm, and captures the shape of
every oracle output and every torch broadcast warning. Read the rows, not the
summary.
"""
import json
import os
import sys
import time
import traceback
import warnings

OUT = os.environ["PROBE_OUT"]
ITERS = int(os.environ.get("PROBE_ITERS", "200"))
TARGET = os.environ.get("PROBE_TARGET", "midbrain hindbrain boundary")
TP = os.environ.get("PROBE_TP", "16hpf")

# The exact start sequence from the issue's reproduce block.
START = (
    "GCTGTCAATGGCCTAATGGCACTTTCAGAGCTGACTGGCATTGACCTGAGTCAGTCCAGGTTGACC"
    "AATCAGGCCTAGGTTGACCCAGTGGCACATTTCAGGCTGACTAATCAGACCTGTGGCTAATCCAGG"
    "TTGACTCATGGGCACTTTCAGAGCTGAC"
)

rec = {"start_sequence": START, "start_bp": len(START), "arms": [], "shapes": {}}


def dump():
    with open(OUT, "w") as fh:
        json.dump(rec, fh, indent=2, default=str)


def hamming(a, b):
    if a is None or b is None or len(a) != len(b):
        return None
    return sum(1 for x, y in zip(a, b) if x != y)


print("=" * 70, flush=True)
print("environment", flush=True)
print("=" * 70, flush=True)
import torch  # noqa: E402
import agenticcre  # noqa: E402
import ledidi as _ledidi_pkg  # noqa: E402

rec["env"] = {
    "torch": torch.__version__,
    "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
    "agenticcre_file": agenticcre.__file__,
    "ledidi_file": _ledidi_pkg.__file__,
    "checkpoint_dir": os.environ.get("DECIMA_CHECKPOINT_DIR"),
}
print(json.dumps(rec["env"], indent=2), flush=True)
dump()

from agenticcre.sdk.tools import decima_tools as _decima_tools  # noqa: E402
from agenticcre.sdk.tools.ledidi_tools import ledidi_edit  # noqa: E402

# ----------------------------------------------------------------- shape probe
# A forward hook on the oracle records what ledidi_edit's wrapper actually adds
# the edit penalty to. The wrapper does
#     target_mean = pred[:, target_idx].mean(dim=1, keepdim=True)
#     combined    = neg_specificity + lambda * edit_penalty   # (batch, 1)
# which only has the advertised shape if pred is 2-D. If pred is 3-D the two
# terms broadcast into (batch, batch, 1) and each sample is charged another
# sample's edit count.
_tools = _decima_tools.get_tools_instance(insertion_site=None)
_tools._load_model()
_seen = {}


def _record_shape(_module, _inp, out):
    if "oracle_out" not in _seen:
        _seen["oracle_out"] = tuple(out.shape)


_handle = _tools.model.register_forward_hook(_record_shape)


# --------------------------------------------------------------------- the arms
ARMS = [
    # name,             learning_rate, l
    ("baseline_defaults", 1.0, 0.1),
    ("lr100_only", 100.0, 0.1),
    ("lambda0_only", 1.0, 0.0),
    ("lr100_lambda0", 100.0, 0.0),
    ("lambda1e-3_only", 1.0, 0.001),
]

for name, lr, lam in ARMS:
    print("\n" + "=" * 70, flush=True)
    print(f"ARM {name}  learning_rate={lr}  l={lam}  max_iter={ITERS}", flush=True)
    print("=" * 70, flush=True)
    entry = {"name": name, "learning_rate": lr, "l": lam, "max_iter": ITERS}
    t0 = time.time()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            r = ledidi_edit(
                sequence=START,
                target_celltype=TARGET,
                timepoint=TP,
                max_iter=ITERS,
                learning_rate=lr,
                l=lam,
                verbose=True,
                output_csv=os.path.join(
                    os.path.dirname(OUT), f"history_{name}.csv"
                ),
            )
            entry["status"] = "ran"
            seq = r.get("edited_sequence")
            entry["hamming"] = hamming(START, seq)
            entry["num_edits"] = r.get("num_edits")
            entry["start_score"] = r.get("start_score")
            entry["final_score"] = r.get("final_score")
            entry["improvement"] = r.get("improvement")
            entry["target_activity"] = r.get("target_activity")
            entry["background_activity"] = r.get("background_activity")
            entry["scores_are_measurements"] = r.get("scores_are_measurements")
            entry["error_field"] = r.get("error")
            entry["edited_sequence"] = seq
            entry["placement"] = r.get("placement")
        except Exception as exc:
            entry["status"] = "raised"
            entry["exc"] = f"{type(exc).__name__}: {str(exc)[:1500]}"
            traceback.print_exc()
    entry["elapsed_s"] = round(time.time() - t0, 1)
    entry["warnings"] = sorted({str(w.message)[:300] for w in caught})
    rec["arms"].append(entry)
    rec["shapes"] = dict(_seen)
    print(json.dumps({k: v for k, v in entry.items() if k != "edited_sequence"},
                     indent=2, default=str), flush=True)
    dump()

_handle.remove()

print("\n\nSUMMARY  (hamming is the measurement; everything else is context)")
print(f"  oracle forward output shape: {_seen.get('oracle_out')}")
for a in rec["arms"]:
    print(
        f"  {a['name']:22s} lr={a['learning_rate']:<6} l={a['l']:<6} "
        f"status={a['status']:6s} hamming={a.get('hamming')} "
        f"final_score={a.get('final_score')}"
    )
dump()
print(f"\nwrote {OUT}")
