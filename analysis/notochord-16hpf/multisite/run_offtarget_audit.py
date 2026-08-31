#!/usr/bin/env python
"""Off-target audit (comp-biologist Q3) for the pIGLET14a locus-matched winners.

Re-predicts each ISM-final sequence at the pIGLET14a context and checks the
mandatory 50%-of-target rule: does ANY cell type at 16hpf score > 50% of the
notochord (target) activity? (Per docs/lessons/objective-function-evaluation-
protocol.md; the comp-biologist SKILL Step 3 re-prediction is mandatory because
ISM stops at a possibly-adversarial local optimum.)

Uses the SAME legacy EBFP cargo the optimization used (this worktree predates
the PR #218 scaffold-default change), so the audit context matches the run.
Also cross-checks the re-predicted target_mean against the optimization's
recorded T as a consistency guard.
"""
import os
import sys
import json
import numpy as np
from pathlib import Path

if "CLAUDECODE" in os.environ:
    del os.environ["CLAUDECODE"]
_REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(_REPO / "src"))

SCRATCH = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf_multisite/direct_34658342"
OUT = os.environ.get("AGENTICCRE_AUDIT_OUT", SCRATCH + "/offtarget_audit")
os.makedirs(OUT, exist_ok=True)

# The two pIGLET14a locus-matched winners (best_sequence from the array run),
# with the optimization's recorded target_mean for the consistency check.
WINNERS = ["ihhb_pIGLET14a", "col2a1b_pIGLET14a"]

from agenticcre.sdk.tools.decima_tools import get_tools_instance, EBFP_CARGO_SEQ  # noqa: E402

tools = get_tools_instance(insertion_site="pIGLET14a")  # one instance; both winners share the locus


def _celltype_col(tdf):
    for c in ("zebrafish_anatomy_ontology_class_fine", "identity.super", "cell_type"):
        if c in tdf.columns:
            return c
    raise ValueError(f"no celltype column in {list(tdf.columns)}")


CCOL = None  # resolved after the first predict_activity (model/task_df load lazily)
report = {"insertion_site": "pIGLET14a", "timepoint": "16hpf", "cargo": "EBFP (legacy)",
          "rule": "off-target celltype > 50% of target => FLAG", "designs": []}

for tag in WINNERS:
    rec = json.load(open(f"{SCRATCH}/result_{tag}.json"))
    seq = rec["best_sequence"]
    opt_T = rec["target_mean"]  # optimization's recorded T for consistency check

    pred = np.asarray(tools.predict_activity(seq, EBFP_CARGO_SEQ))  # loads model + task_df
    if CCOL is None:
        CCOL = _celltype_col(tools.task_df)
    tt, bt = tools.filter_celltypes("notochord", "16hpf")
    ti, bi = tt.index.values, bt.index.values

    target_mean = float(pred[ti].mean())
    offtargets = sorted(
        ((str(bt.loc[i, CCOL]), float(pred[i])) for i in bi),
        key=lambda x: -x[1],
    )
    flags = [{"celltype": ct, "activity": round(v, 4), "pct_of_target": round(100 * v / target_mean, 1)}
             for ct, v in offtargets if v > 0.5 * target_mean]
    worst_ct, worst_v = offtargets[0]

    consistency = abs(target_mean - opt_T) / opt_T if opt_T else None
    d = {
        "design": tag,
        "target_mean_reaudit": round(target_mean, 4),
        "target_mean_optimization": round(opt_T, 4),
        "consistency_rel_err": round(consistency, 3) if consistency is not None else None,
        "worst_offtarget": {"celltype": worst_ct, "activity": round(worst_v, 4),
                            "pct_of_target": round(100 * worst_v / target_mean, 1)},
        "n_celltypes_over_50pct": len(flags),
        "flags_over_50pct": flags,
        "verdict": "PASS" if not flags else "FAIL",
        "top5_offtargets": [{"celltype": ct, "pct_of_target": round(100 * v / target_mean, 1)}
                            for ct, v in offtargets[:5]],
    }
    report["designs"].append(d)
    print(f"\n=== {tag} ===")
    print(f"  target_mean (re-audit) = {target_mean:.4f} | optimization T = {opt_T:.4f} "
          f"| rel.err = {consistency:.3f}")
    print(f"  worst off-target: {worst_ct} @ {100*worst_v/target_mean:.1f}% of target")
    print(f"  celltypes > 50% of target: {len(flags)}  => {d['verdict']}")
    for f in flags:
        print(f"    FLAG {f['celltype']}: {f['pct_of_target']}%")

with open(f"{OUT}/offtarget_audit.json", "w") as fh:
    json.dump(report, fh, indent=2)
print(f"\nWrote {OUT}/offtarget_audit.json")
