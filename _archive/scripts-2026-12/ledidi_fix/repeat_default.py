"""How often does the new default l=0.001 return zero edits?

Job 38252299 produced two outcomes from identical settings: `ledidi_edit` at
l=0.001 on a bare construct made 41 edits, and `ledidi_optimize`'s restart 0 at
the same l, same start sequence, same everything, made none and raised. Ledidi
is stochastic and cannot be seeded through its constructor -- `Ledidi.__init__`
takes no `random_state` despite its docstring documenting one, and `ledidi_edit`
calls `torch.manual_seed` nowhere -- so those are two draws, not a contradiction.

One draw each way is an anecdote. This measures the rate, because the question
the default has to answer is "does the default configuration work", and a
default that works most of the time is a different object from one that always
works.

Bare construct is the suspect case: arm B (EBFP cargo) reached 76 edits with an
improvement of 1.18, three orders of magnitude clear of the penalty, whereas the
bare construct's whole improvement was 8.6e-03 against a 41-edit charge of
0.041 -- the same order as the gain. Cargo repeats are included as the control
that should NOT straddle.

Each arm is seeded explicitly here so the SEQUENCE of draws is reproducible even
though the library cannot be seeded through its own API.
"""
import json
import os
import time
import traceback

OUT = os.environ["PROBE_OUT"]
ITERS = int(os.environ.get("PROBE_ITERS", "200"))
N_BARE = int(os.environ.get("PROBE_N_BARE", "8"))
N_CARGO = int(os.environ.get("PROBE_N_CARGO", "3"))
TARGET = os.environ.get("PROBE_TARGET", "midbrain hindbrain boundary")
TP = os.environ.get("PROBE_TP", "16hpf")

START = (
    "GCTGTCAATGGCCTAATGGCACTTTCAGAGCTGACTGGCATTGACCTGAGTCAGTCCAGGTTGACC"
    "AATCAGGCCTAGGTTGACCCAGTGGCACATTTCAGGCTGACTAATCAGACCTGTGGCTAATCCAGG"
    "TTGACTCATGGGCACTTTCAGAGCTGAC"
)

rec = {"start_sequence": START, "max_iter": ITERS, "runs": []}


def dump():
    with open(OUT, "w") as fh:
        json.dump(rec, fh, indent=2, default=str)


import torch  # noqa: E402

rec["env"] = {
    "torch": torch.__version__,
    "device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
}

from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ, decima_predict  # noqa: E402
from agenticcre.sdk.tools.ledidi_tools import (  # noqa: E402
    LedidiZeroEditError,
    ledidi_edit,
)


def one(seed, cargo, label):
    torch.manual_seed(seed)
    entry = {"label": label, "seed": seed, "cargo_bp": len(cargo)}
    t0 = time.time()
    try:
        r = ledidi_edit(
            sequence=START, target_celltype=TARGET, timepoint=TP,
            max_iter=ITERS, cargo_seq=cargo, verbose=False,
        )
        entry["status"] = "ran"
        entry["num_edits"] = r["num_edits"]
        entry["improvement"] = r["improvement"]
        entry["target_activity"] = r["target_activity"]
        entry["background_activity"] = r["background_activity"]
        entry["edit_penalty_charged"] = r["edit_penalty_l"] * r["num_edits"]
        entry["edited_sequence"] = r["edited_sequence"]
    except LedidiZeroEditError:
        entry["status"] = "zero_edits"
        entry["num_edits"] = 0
    except Exception as exc:
        entry["status"] = "raised_other"
        entry["exc"] = f"{type(exc).__name__}: {str(exc)[:400]}"
        traceback.print_exc()
    entry["elapsed_s"] = round(time.time() - t0, 1)
    rec["runs"].append(entry)
    print(json.dumps({k: v for k, v in entry.items() if k != "edited_sequence"},
                     default=str), flush=True)
    dump()
    return entry


print(f"\n### {N_BARE} repeats, bare construct (the suspect case)", flush=True)
for i in range(N_BARE):
    one(1000 + i, "", "bare")

print(f"\n### {N_CARGO} repeats, EBFP cargo (the control)", flush=True)
for i in range(N_CARGO):
    one(2000 + i, EBFP_CARGO_SEQ, "cargo")

# ------------------------------------------------- the corrected re-score
# Both sides pinned to bare element-at-TSS. The first attempt at this compared
# ledidi's legacy placement against decima_predict's REALISTIC scaffold, which
# the EBFP cargo selects by default, and reported a disagreement that was its
# own scaffold mismatch.
best = None
for r in rec["runs"]:
    if r["status"] == "ran" and (best is None or r["improvement"] > best["improvement"]):
        best = r
if best is not None:
    cargo = EBFP_CARGO_SEQ if best["cargo_bp"] else ""
    kw = dict(target_celltype=TARGET, timepoint=TP, cargo_seq=cargo,
              legacy_scaffold=True)
    s = decima_predict(sequence=START, **kw)
    f = decima_predict(sequence=best["edited_sequence"], **kw)
    rec["rescore"] = {
        "label": best["label"], "seed": best["seed"],
        "start": {k: s.get(k) for k in ("target_mean", "background_mean", "log_gap")},
        "edited": {k: f.get(k) for k in ("target_mean", "background_mean", "log_gap")},
        "ledidi_reported_target": best["target_activity"],
        "ledidi_reported_background": best["background_activity"],
        "target_agrees": abs(f["target_mean"] - best["target_activity"]) < 1e-6,
        "background_agrees": abs(f["background_mean"] - best["background_activity"]) < 1e-6,
    }
    print("\nRESCORE:", json.dumps(rec["rescore"], indent=2, default=str), flush=True)

bare = [r for r in rec["runs"] if r["label"] == "bare"]
cargo_runs = [r for r in rec["runs"] if r["label"] == "cargo"]
rec["summary"] = {
    "bare_n": len(bare),
    "bare_zero_edit": sum(1 for r in bare if r["num_edits"] == 0),
    "bare_edits": [r["num_edits"] for r in bare],
    "cargo_n": len(cargo_runs),
    "cargo_zero_edit": sum(1 for r in cargo_runs if r["num_edits"] == 0),
    "cargo_edits": [r["num_edits"] for r in cargo_runs],
}
print("\n\nSUMMARY", json.dumps(rec["summary"], indent=2), flush=True)
dump()
print(f"\nwrote {OUT}")
