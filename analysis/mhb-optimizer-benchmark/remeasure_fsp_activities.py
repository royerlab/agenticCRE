#!/usr/bin/env python3
"""Re-measure the two FastSeqProp sequences' T and B in eval() mode.

Narrow by design. It does not rerun either optimizer and does not touch any
log_gap. It scores the two already-committed FastSeqProp sequences from
``sequences/final_sequences.fasta`` with the oracle in ``eval()``, so that
``final_scores.csv`` can carry absolute activities measured the same way every
other arm's were.

Why it is needed. ``optimize_sequence_gradient`` leaves the oracle in ``train()``
(zebrafish_decima_tools.py:2141) and its hard evaluation runs inside that window,
so the committed T and B for FastSeqProp-STE and FastSeqProp-Gumbel were produced
with dropout active and BatchNorm using batch statistics. Measured on a control
sequence, that inflates absolute activity by ~95% (T 0.082716 -> 0.161456).

Why log_gap is not affected, and is deliberately left alone. log_gap is a
difference of logs and both T and B inflate together, so the effect cancels to
0.0014 -- 0.3% of FSP-STE's 0.5352. The pre-registered criterion in
measure_train_vs_eval.py called that NEGLIGIBLE, and this script honours it: the
log_gap column is not rewritten.

Cost: two forward passes. Everything else here is bookkeeping.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))

CHECKPOINT_DIR = (
    "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/"
    "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)
TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"
CHROMOSOME, TSS_START = "4", 29480218
TSS_OFFSET, WINDOW_SIZE = 163840, 524288
RATIO_EPSILON = 0.1
METHODS = ("FastSeqProp-STE", "FastSeqProp-Gumbel")


def read_fasta(path: Path) -> dict[str, str]:
    seqs, name = {}, None
    for line in path.read_text().splitlines():
        if line.startswith(">"):
            name = line[1:].split("|")[0].strip()
            seqs[name] = ""
        elif line.strip() and name:
            seqs[name] += line.strip()
    return seqs


def main() -> int:
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ

    seqs = read_fasta(HERE / "sequences" / "final_sequences.fasta")
    missing = [m for m in METHODS if m not in seqs]
    if missing:
        raise SystemExit(f"sequences absent from the FASTA: {missing}")

    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR, genome="GRCz11",
        tss_location=(CHROMOSOME, TSS_START),
        window_size=WINDOW_SIZE, tss_offset=TSS_OFFSET, device="cuda",
    )
    tools._load_model()
    tools.model.eval()                      # the whole point of this script
    assert not tools.model.training, "oracle is not in eval mode"

    tgt, bg = tools.filter_celltypes(TARGET_CELLTYPE, TIMEPOINT)
    ti, bi = tgt.index.values, bg.index.values

    out = {}
    for method in METHODS:
        preds = tools.predict_activity(seqs[method], cargo_seq=EBFP_CARGO_SEQ)
        score, t, b = tools._compute_objective(
            preds, ti, bi, "log_gap", RATIO_EPSILON)
        out[method] = {
            "target_mean_eval": float(t),
            "background_mean_eval": float(b),
            "log_gap_eval": float(score),
        }
        print(f"{method:22} eval  T {t:.6f}  B {b:.6f}  log_gap {score:.6f}")

    # Compare against the committed train-mode values, WITHOUT rewriting log_gap.
    import pandas as pd
    f = pd.read_csv(HERE / "sequences" / "final_scores.csv").set_index("method")
    print()
    for method in METHODS:
        row, new = f.loc[method], out[method]
        out[method]["target_mean_train_committed"] = float(row["target_mean"])
        out[method]["background_mean_train_committed"] = float(row["background_mean"])
        out[method]["log_gap_committed"] = float(row["final_log_gap"])
        out[method]["T_inflation_train_over_eval"] = (
            float(row["target_mean"]) / new["target_mean_eval"])
        out[method]["log_gap_delta"] = (
            new["log_gap_eval"] - float(row["final_log_gap"]))
        print(f"{method:22} committed T {row['target_mean']:.6f} -> eval "
              f"{new['target_mean_eval']:.6f}  "
              f"({out[method]['T_inflation_train_over_eval']:.3f}x)   "
              f"log_gap delta {out[method]['log_gap_delta']:+.6f}")

    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "fsp_activities_eval.json").write_text(json.dumps(out, indent=2))
    print(f"\nwrote {dest / 'fsp_activities_eval.json'}")

    deltas = [abs(out[m]["log_gap_delta"]) for m in METHODS]
    if max(deltas) >= 0.02:
        print(f"\nNOTE: a log_gap moved by {max(deltas):.4f}, at or beyond the 0.02 "
              f"NEGLIGIBLE threshold. The train-vs-eval verdict was measured on a "
              f"different sequence; report this rather than silently updating.")
    else:
        print(f"\nlog_gap moved by at most {max(deltas):.4f}, below the 0.02 "
              f"threshold — consistent with the NEGLIGIBLE verdict.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
