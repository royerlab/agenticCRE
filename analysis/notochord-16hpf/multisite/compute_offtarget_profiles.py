#!/usr/bin/env python
"""Full per-celltype off-target profiles for the off-target heatmap SI figure.

Computes activity as % of the notochord (target) for EVERY 16hpf cell type, for
6 designs = (ihhb, col2a1b) warm-starts x (MHB-default, pIGLET14a, pIGLET24b)
loci. Each design is re-predicted at ITS OWN insertion-site context with the
same legacy EBFP cargo the optimizations used. Writes a tidy long CSV.

The audit JSON only kept the >50% flags; this persists the complete vector so the
heatmap can show the passing MHB designs against the failing pIGLET designs on
one specificity scale.
"""
import os
import sys
import json
import csv
import numpy as np
from pathlib import Path

if "CLAUDECODE" in os.environ:
    del os.environ["CLAUDECODE"]
_REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(_REPO / "src"))

SCRATCH = "/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf_multisite/direct_34658342"
FASTA = str(_REPO / "analysis/notochord-16hpf/sequences/final_sequences.fasta")  # Run-1 MHB designs
OUT = os.environ.get("AGENTICCRE_PROFILES_OUT", SCRATCH)
os.makedirs(OUT, exist_ok=True)


def read_fasta(path):
    seqs, name, buf = {}, None, []
    for line in open(path):
        line = line.rstrip("\n")
        if line.startswith(">"):
            if name:
                seqs[name] = "".join(buf)
            name = line[1:].split()[0]
            buf = []
        elif line:
            buf.append(line)
    if name:
        seqs[name] = "".join(buf)
    return seqs


fasta = read_fasta(FASTA)

# design name -> (warmstart, insertion_site, sequence). MHB uses insertion_site=None
# (exactly how Run 1 optimized — the default chr4 locus).
DESIGNS = []
for nm in ("r1_seedY_ihhb", "r1_seedX_col2a1b"):
    warm = "ihhb" if "ihhb" in nm else "col2a1b"
    DESIGNS.append((nm, warm, None, fasta[nm]))
for warm in ("ihhb", "col2a1b"):
    for site in ("pIGLET14a", "pIGLET24b"):
        rec = json.load(open(f"{SCRATCH}/result_{warm}_{site}.json"))
        DESIGNS.append((f"{warm}_{site}", warm, site, rec["best_sequence"]))

for nm, warm, site, seq in DESIGNS:
    assert len(seq) == 200, f"{nm}: {len(seq)} bp (expected 200)"

from agenticcre.sdk.tools.decima_tools import get_tools_instance, EBFP_CARGO_SEQ  # noqa: E402


def celltype_col(tdf):
    for c in ("zebrafish_anatomy_ontology_class_fine", "identity.super", "cell_type"):
        if c in tdf.columns:
            return c
    raise ValueError(f"no celltype column in {list(tdf.columns)}")


rows = []  # tidy long
summary = {}
# group by locus so each insertion-site context loads once
by_site = {}
for d in DESIGNS:
    by_site.setdefault(d[2], []).append(d)

for site, designs in by_site.items():
    tools = get_tools_instance(insertion_site=site)
    site_label = site or "MHB_default"
    ccol = None
    tt = bt = None
    for nm, warm, _s, seq in designs:
        pred = np.asarray(tools.predict_activity(seq, EBFP_CARGO_SEQ))  # loads model on first call
        if ccol is None:
            ccol = celltype_col(tools.task_df)
            tt, bt = tools.filter_celltypes("notochord", "16hpf")
        ti, bi = tt.index.values, bt.index.values
        target_mean = float(pred[ti].mean())
        n_over = 0
        # target row (reference, 100%)
        rows.append([nm, warm, site_label, "notochord", 1, round(target_mean, 5), 100.0])
        for i in bi:
            ct = str(bt.loc[i, ccol])
            act = float(pred[i])
            pct = 100.0 * act / target_mean
            if pct > 50.0:
                n_over += 1
            rows.append([nm, warm, site_label, ct, 0, round(act, 5), round(pct, 2)])
        summary[nm] = {"insertion_site": site_label, "target_mean": round(target_mean, 4),
                       "n_over_50": n_over, "verdict": "PASS" if n_over == 0 else "FAIL"}
        print(f"{nm:20} [{site_label:12}] T={target_mean:6.3f}  n>50%={n_over:2d}  "
              f"{summary[nm]['verdict']}")

with open(f"{OUT}/offtarget_profiles.csv", "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["design", "warmstart", "insertion_site", "celltype", "is_target",
                "activity", "pct_of_target"])
    w.writerows(rows)
with open(f"{OUT}/offtarget_profiles_summary.json", "w") as fh:
    json.dump(summary, fh, indent=2)
print(f"\nWrote {OUT}/offtarget_profiles.csv ({len(rows)} rows) + summary")
