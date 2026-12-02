#!/usr/bin/env python
"""Read the per-window scores and print the species control ladder.

Separated from `run_validation.py` on purpose: the scoring pass is expensive
and the reading is not, so every question asked of these numbers is answered
from the TSV rather than by re-scoring. Run `run_validation.py` once, then this
as often as needed.

The GC-matched and CpG-matched columns are a near-orthogonal CONTRAST, not two
points on a dose-response curve. GC-matched holds GC and releases CpG
(|dGC| 0.000, |dCpG| 0.310); CpG-matched does the reverse (|dGC| 0.094,
|dCpG| 0.004). Comparing the two AUROCs says which axis carries the separation:

  CpG-matched falls, GC-matched holds  -> CpG carries it, and the GC-matched
                                          column is measuring CpG while looking
                                          like a composition control.
  both hold                            -> neither single axis explains it; the
                                          (GC, CpG)-matched column is the one
                                          that counts.
  GC-matched falls, CpG-matched holds  -> GC carries it.

The other three columns differ on more than one axis at once, so read them
alongside the pair, not as a curve.

Two residuals that bound DIFFERENT things, and saying which is which saves a
reader an hour:
  (GC, CpG)-matched leaves |dCpG| ~0.05, so it bounds GC and CpG and nothing
      else. A 6-mer distance can still move on 0.05; the contrast above says
      how much that matters.
  dinucleotide 16-D leaves |dCpG| ~0.21, so it bounds OTHER composition while
      leaving CpG largely free. It is not a stronger version of the control.

Run:
    PYTHONPATH=src python analysis/polygraph-validation/summarize_species_contrast.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

OUT_DIR = Path(__file__).resolve().parent
SCORES = OUT_DIR / "ood_scores_with_species.tsv"

# Printed in ladder order, not alphabetical, because the order is the argument.
LADDER = ["", "_gcmatched", "_cpgmatched", "_gccpgmatched", "_dinucmatched"]
LADDER_LABEL = {
    "": "raw",
    "_gcmatched": "GC-matched",
    "_cpgmatched": "CpG-matched",
    "_gccpgmatched": "(GC, CpG)-matched",
    "_dinucmatched": "dinucleotide 16-D",
}
SPECIES = ["human_cre", "mouse_cre"]


def auroc(pos: np.ndarray, neg: np.ndarray) -> float:
    y = np.concatenate([np.zeros(len(pos)), np.ones(len(neg))])
    s = np.concatenate([pos, neg])
    return float(roc_auc_score(y, s))


def main() -> None:
    if not SCORES.exists():
        raise SystemExit(f"{SCORES} not found; run run_validation.py first")
    df = pd.read_csv(SCORES, sep="\t")

    for tool in df["tool"].unique():
        sub = df[df["tool"] == tool]
        pos = sub[sub["group_kind"] == "positive"]["ood_percentile"].to_numpy()
        print("\n" + "=" * 78)
        print(tool)
        print("=" * 78)

        deg = sub[sub["group_kind"] == "degenerate_negative"]
        if len(deg):
            print("\n  degenerate negatives (unchanged; the SI pooled number)")
            for g in deg["group"].unique():
                ns = deg[deg["group"] == g]["ood_percentile"].to_numpy()
                print(f"    {g:28s} AUROC={auroc(pos, ns):.4f}  n={len(ns)}")
            print(f"    {'pooled':28s} AUROC="
                  f"{auroc(pos, deg['ood_percentile'].to_numpy()):.4f}  n={len(deg)}")

        print("\n  species control ladder")
        print(f"    {'control':22s} " + "  ".join(f"{s:>12s}" for s in SPECIES))
        table = {}
        for suffix in LADDER:
            row = []
            for sp in SPECIES:
                g = f"{sp}{suffix}"
                ns = sub[sub["group"] == g]["ood_percentile"].to_numpy()
                row.append(auroc(pos, ns) if len(ns) else float("nan"))
            table[suffix] = row
            print(f"    {LADDER_LABEL[suffix]:22s} " + "  ".join(f"{v:12.4f}" for v in row))

        # The contrast: which axis carries the separation.
        print("\n  contrast (GC held / CpG free) vs (CpG held / GC free)")
        for i, sp in enumerate(SPECIES):
            raw, gcm, cpgm = table[""][i], table["_gcmatched"][i], table["_cpgmatched"][i]
            d_gc, d_cpg = gcm - raw, cpgm - raw
            if not np.isfinite(d_gc) or not np.isfinite(d_cpg):
                continue
            if d_cpg < -0.05 <= d_gc:
                verdict = ("CpG carries the separation; the GC-matched column is "
                           "measuring CpG while looking like a composition control")
            elif d_gc < -0.05 <= d_cpg:
                verdict = "GC carries the separation"
            elif d_gc < -0.05 and d_cpg < -0.05:
                verdict = "both axes contribute"
            else:
                verdict = ("neither single axis explains it; read the "
                           "(GC, CpG)-matched column")
            print(f"    {sp}: raw={raw:.4f}  GC-matched={gcm:+.4f} ({d_gc:+.4f})  "
                  f"CpG-matched={cpgm:+.4f} ({d_cpg:+.4f})")
            print(f"      -> {verdict}")

        q = sub[sub["group_kind"] == "unlabelled_query"]["ood_percentile"].to_numpy()
        if len(q):
            print(f"\n  ISM/AutoDesign query (n={len(q)}, unlabelled): "
                  f"mean={q.mean():.1f}, median={np.median(q):.1f}")
            print(f"  held-out positives   (n={len(pos)}):              "
                  f"mean={pos.mean():.1f}, median={np.median(pos):.1f}")


if __name__ == "__main__":
    main()
