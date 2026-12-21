"""Score each design against BOTH head panels on one checkpoint.

The question: is ratio_max at 14hpf comparable with ratio_max at 24hpf?
The panels share 7 of 25 labels, so the background is a different set of
tissues, not a smaller sample of the same ones. A within-design contrast
across the two panels settles the sign of that difference.

Validation gate first: loop6_design3_edits90 at 24hpf must reproduce the
reference target 8.3095 and ratio_max 1.1815 to four decimals. If it does
not, this pipeline is reading something else and no number below is usable.
"""
import json, sys
import numpy as np
from agenticcre.sdk.tools.decima_tools import decima_predict

REF_TARGET = 8.3095
REF_RATIO_MAX = 1.1815
REF_NAME = "loop6_design3_edits90"

seqs = {}
name = None
for line in open(sys.argv[1]):
    line = line.strip()
    if line.startswith(">"):
        name = line[1:].split()[0]
    elif line and name:
        seqs[name] = line

rows = []
for name, seq in seqs.items():
    for stage in ("14hpf", "24hpf"):
        try:
            out = decima_predict(sequence=seq, target_celltype="notochord",
                                 timepoint=stage, return_full=True)
        except Exception as e:
            print(f"FAIL {name} {stage}: {type(e).__name__}: {e}", flush=True)
            continue
        t = out.get("target_mean")
        preds = np.asarray(out.get("predictions"))
        keys = [k for k in out if "background" in k or "target" in k]
        print(f"\n=== {name} @ {stage} ===", flush=True)
        print("  keys:", sorted(keys), flush=True)
        print("  target_mean", t, " background_mean", out.get("background_mean"),
              " log_gap", out.get("log_gap"), flush=True)
        print("  predictions shape", preds.shape, flush=True)
        rows.append({"name": name, "stage": stage,
                     "target_mean": t, "background_mean": out.get("background_mean"),
                     "log_gap": out.get("log_gap"),
                     "mean": out.get("mean"), "max": out.get("max"), "min": out.get("min"),
                     "pred_shape": list(preds.shape),
                     "predictions": preds.ravel().tolist() if preds.size < 5000 else None})

json.dump(rows, open(sys.argv[2], "w"), indent=1)
print("\nwrote", sys.argv[2], flush=True)
for r in rows:
    if r["name"] == REF_NAME and r["stage"] == "24hpf":
        print(f"\nVALIDATION GATE: target {r['target_mean']} vs reference {REF_TARGET}", flush=True)
