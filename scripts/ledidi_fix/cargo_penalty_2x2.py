"""Does the edit penalty or the missing reporter make ledidi_edit inert?

Issue #517, the re-brief. My first sweep varied only `l`, on a construct with no
cargo. The team lead then measured target_activity 0.005219 with cargo_seq=""
against target_mean 1.250 for the SI-3 configuration, which carries the EBFP
cargo. A 240x difference in the objective's scale changes what any fixed `l`
means, so the two have to be crossed, not tested one at a time.

Arms, all at the forward-ported defaults unless named:

  A  l=0.001 (new default)  cargo=""      does the new default work bare?
  B  l=0.001 (new default)  cargo=EBFP    the acceptance criterion's case
  C  l=0.1   (old default)  cargo=""      the reproduction; expect a raise
  D  l=0.1   (old default)  cargo=EBFP    does a reporter alone rescue l=0.1?
  E  l=1e-05 (benchmark)    cargo=EBFP    the SI-3 setting

D is the cell that matters. If D edits, the penalty is only too large relative
to a flat objective and the reporter is the real fix. If D does not edit, the
penalty is too large on its own and both defaults are wrong.

Every arm runs at learning_rate=1.0, the signature default, because the third
open question is whether lr>=1.0 NaNs on this context as
run_optimizer.py:351 claims. Any NaN is recorded per arm rather than assumed.
"""
import json
import math
import os
import time
import traceback
import warnings

OUT = os.environ["PROBE_OUT"]
ITERS = int(os.environ.get("PROBE_ITERS", "200"))
TARGET = os.environ.get("PROBE_TARGET", "midbrain hindbrain boundary")
TP = os.environ.get("PROBE_TP", "16hpf")

START = (
    "GCTGTCAATGGCCTAATGGCACTTTCAGAGCTGACTGGCATTGACCTGAGTCAGTCCAGGTTGACC"
    "AATCAGGCCTAGGTTGACCCAGTGGCACATTTCAGGCTGACTAATCAGACCTGTGGCTAATCCAGG"
    "TTGACTCATGGGCACTTTCAGAGCTGAC"
)

rec = {"start_sequence": START, "arms": [], "notes": {}}


def dump():
    with open(OUT, "w") as fh:
        json.dump(rec, fh, indent=2, default=str)


def hamming(a, b):
    if a is None or b is None or len(a) != len(b):
        return None
    return sum(1 for x, y in zip(a, b) if x != y)


import torch  # noqa: E402
import agenticcre  # noqa: E402

rec["env"] = {
    "torch": torch.__version__,
    "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
    "agenticcre_file": agenticcre.__file__,
}
print(json.dumps(rec["env"], indent=2), flush=True)
dump()

from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ, decima_predict  # noqa: E402
from agenticcre.sdk.tools.ledidi_tools import (  # noqa: E402
    LedidiError,
    LedidiZeroEditError,
    ledidi_edit,
    ledidi_optimize,
)

rec["notes"]["ebfp_cargo_bp"] = len(EBFP_CARGO_SEQ)

ARMS = [
    ("A_new_default_no_cargo", 0.001, ""),
    ("B_new_default_ebfp", 0.001, EBFP_CARGO_SEQ),
    ("C_old_default_no_cargo", 0.1, ""),
    ("D_old_default_ebfp", 0.1, EBFP_CARGO_SEQ),
    ("E_benchmark_l_ebfp", 0.00001, EBFP_CARGO_SEQ),
]

for name, lam, cargo in ARMS:
    print("\n" + "=" * 70, flush=True)
    print(f"ARM {name}  l={lam}  cargo_bp={len(cargo)}  lr=1.0 (default)", flush=True)
    print("=" * 70, flush=True)
    entry = {"name": name, "l": lam, "cargo_bp": len(cargo), "learning_rate": 1.0}
    t0 = time.time()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            r = ledidi_edit(
                sequence=START, target_celltype=TARGET, timepoint=TP,
                max_iter=ITERS, l=lam, cargo_seq=cargo, verbose=True,
            )
            entry["status"] = "ran"
            seq = r["edited_sequence"]
            entry["hamming"] = hamming(START, seq)
            for k in ("num_edits", "start_score", "final_score", "improvement",
                      "target_activity", "background_activity", "iterations",
                      "edit_penalty_l", "scores_are_measurements"):
                entry[k] = r.get(k)
            entry["nan_in_scores"] = any(
                isinstance(r.get(k), float) and math.isnan(r.get(k))
                for k in ("start_score", "final_score", "target_activity",
                          "background_activity")
            )
            entry["edited_sequence"] = seq
        except LedidiZeroEditError as exc:
            entry["status"] = "raised_zero_edit"
            entry["exc"] = str(exc)[:600]
            print(f"RAISED LedidiZeroEditError: {str(exc)[:300]}", flush=True)
        except Exception as exc:
            entry["status"] = "raised_other"
            entry["exc"] = f"{type(exc).__name__}: {str(exc)[:800]}"
            traceback.print_exc()
    entry["elapsed_s"] = round(time.time() - t0, 1)
    entry["broadcast_warnings"] = sorted({
        str(w.message)[:200] for w in caught
        if "different to the input size" in str(w.message)
    })
    rec["arms"].append(entry)
    print(json.dumps({k: v for k, v in entry.items() if k != "edited_sequence"},
                     indent=2, default=str), flush=True)
    dump()


# --------------------------------------------- the rest of the acceptance list
def optimize_one_restart():
    r = ledidi_optimize(
        target_celltype=TARGET, start_sequence=START, timepoint=TP,
        max_iter=ITERS, n_restarts=1, verbose=True,
    )
    out = {k: v for k, v in r.items() if k not in ("all_results", "edit_positions")}
    out["_HAMMING"] = hamming(START, r["best_sequence"])
    return out


def rescore_best_arm():
    """Rescore the best edited sequence through the ordinary predict path."""
    best = None
    for a in rec["arms"]:
        if a.get("status") == "ran" and (a.get("hamming") or 0) > 0:
            if best is None or a["improvement"] > best["improvement"]:
                best = a
    if best is None:
        raise RuntimeError("no arm produced edits")
    # ledidi_edit places the element AT THE TSS with no minimal promoter
    # (minimal_promoter_seq defaults to '' on the resolved tools instance).
    # decima_predict treats cargo_seq=EBFP_CARGO_SEQ as the sentinel for the
    # REALISTIC scaffold, which inserts a 129 bp minimal promoter. Passing the
    # cargo alone therefore scores a different construct than the one that was
    # optimized, and the first run of this probe did exactly that: it reported
    # ledidi target 4.0404 against decima_predict 2.1926 and flagged a
    # disagreement that was its own scaffold mismatch, not a defect in the fix.
    # legacy_scaffold=True pins the bare element-at-TSS layout on both sides.
    cargo = EBFP_CARGO_SEQ if best["cargo_bp"] else ""
    kw = dict(target_celltype=TARGET, timepoint=TP,
              cargo_seq=cargo, legacy_scaffold=True)
    start = decima_predict(sequence=START, **kw)
    final = decima_predict(sequence=best["edited_sequence"], **kw)
    keep = ("target_mean", "background_mean", "log_gap")
    return {
        "arm": best["name"],
        "start": {k: start.get(k) for k in keep},
        "edited": {k: final.get(k) for k in keep},
        "ledidi_reported_target": best["target_activity"],
        "ledidi_reported_background": best["background_activity"],
        "agrees": (
            abs(final.get("target_mean", 0) - best["target_activity"]) < 1e-6
            and abs(final.get("background_mean", 0) - best["background_activity"]) < 1e-6
        ),
    }


for cname, fn in (("ledidi_optimize_one_restart", optimize_one_restart),
                  ("rescore_best_arm", rescore_best_arm)):
    print(f"\n{'=' * 70}\nCELL {cname}\n{'=' * 70}", flush=True)
    entry = {"name": cname}
    t0 = time.time()
    try:
        entry["result"] = fn()
        entry["status"] = "ran"
    except Exception as exc:
        entry["status"] = "raised"
        entry["exc"] = f"{type(exc).__name__}: {str(exc)[:800]}"
        traceback.print_exc()
    entry["elapsed_s"] = round(time.time() - t0, 1)
    rec["arms"].append(entry)
    print(json.dumps(entry, default=str)[:2000], flush=True)
    dump()

print("\n\nSUMMARY  (hamming is the measurement)")
for a in rec["arms"]:
    if "l" in a:
        print(f"  {a['name']:26s} l={a['l']:<8} cargo={a['cargo_bp']:>4} bp  "
              f"{a['status']:18s} hamming={a.get('hamming')} "
              f"improvement={a.get('improvement')}")
    else:
        print(f"  {a['name']:26s} {a['status']}")
dump()
print(f"\nwrote {OUT}")
