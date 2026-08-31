#!/usr/bin/env python3
"""Measure what ``model.train()`` does to a DanioDecima prediction.

Single-purpose. It answers one question: were FastSeqProp-STE 0.5352 and
FastSeqProp-Gumbel 0.0600 measured through the wrong function?

``optimize_sequence_gradient`` calls ``self.model.train()`` at
zebrafish_decima_tools.py:2141 and does not restore ``eval()`` until the loop
ends at :2318. Its periodic hard evaluation at :2238 calls ``predict_activity``
INSIDE that window. ``predict_activity`` wraps the forward in
``torch.no_grad()``, which stops gradients but does nothing about mode: dropout
stays active and BatchNorm uses batch statistics while mutating its running
buffers. So the ``hard_score`` that became the published number was produced in
train mode. This script measures that same call in both modes.

Three measurements, one model load:

  A. log_gap of one fixed sequence in eval mode, repeated. Eval is
     deterministic, so this is the internal control -- a non-zero spread here
     means something other than mode is stochastic and the rest is unreadable.
  B. log_gap of the SAME sequence in train mode, repeated. This is the
     FastSeqProp hard-eval path. Spread across repeats is the dropout noise the
     optimizer's "best score" was selected against.
  C. Whether repeated train-mode forwards corrupt the model for LATER eval use:
     measure eval, run N train-mode forwards, measure eval again. A shift means
     BatchNorm running buffers drift, so any prediction made after a
     FastSeqProp run in the same process is suspect.

PRE-REGISTERED CRITERIA (written before the run; see the audit report §12):

  Let d = |log_gap(train, mean) - log_gap(eval)| on the same sequence.

  d < 0.02        NEGLIGIBLE. 0.5352 and 0.0600 stand as measured; no rerun.
                  0.02 is ~4% of FSP-STE's 0.5352 and ~2% of the 0.02-0.99
                  spread the benchmark reports across methods.
  0.02 <= d < 0.05  MATERIAL BUT NOT DISQUALIFYING. Report the magnitude as a
                  stated caveat on both FastSeqProp arms. No rerun.
  d >= 0.05       DISQUALIFYING. ~10% of FSP-STE's 0.5352. Both FastSeqProp arms
                  were scored through a different function than every other arm
                  and must be rerun in eval mode before appearing in SI-3.

  Independently, if measurement C shifts eval-mode log_gap by >= 0.01, the
  BatchNorm buffers are being corrupted. That is a bug to fix regardless of d,
  because it silently contaminates any later prediction in the same process.

  Train-mode repeat spread (B) >= 0.05 means the published "best score" was
  partly a lucky dropout mask, independent of the mean shift.

SCOPE, stated up front: this measures the shared oracle scoring path that
FastSeqProp's hard evaluation actually uses, so it does transfer to the
FastSeqProp numbers. It does NOT decompose the effect into dropout versus
BatchNorm drift -- measurement C separates them only partially. And it is not
the same quantity as the 27.9% figure in the audit report, which came from
Ledidi's run and conflated both mechanisms.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

CHECKPOINT_DIR = (
    "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/"
    "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)
SEED42_CONFIG = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/"
    "auto_design/benchmark/seed42_mhb/config_ism.json"
)
TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"
CHROMOSOME, TSS_START = "4", 29480218
TSS_OFFSET, WINDOW_SIZE = 163840, 524288
RATIO_EPSILON = 0.1
N_REPEATS = 8
N_DRIFT_FORWARDS = 40


def main() -> int:
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ

    seq = json.loads(SEED42_CONFIG.read_text())["start_sequence"]
    assert len(seq) == 200, f"unexpected start length {len(seq)}"

    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR, genome="GRCz11",
        tss_location=(CHROMOSOME, TSS_START),
        window_size=WINDOW_SIZE, tss_offset=TSS_OFFSET, device="cuda",
    )
    tools._load_model()
    tgt, bg = tools.filter_celltypes(TARGET_CELLTYPE, TIMEPOINT)
    ti, bi = tgt.index.values, bg.index.values

    def score():
        """One predict_activity call, scored exactly as the benchmark scores."""
        preds = tools.predict_activity(seq, cargo_seq=EBFP_CARGO_SEQ)
        s, t, b = tools._compute_objective(
            preds, ti, bi, "log_gap", RATIO_EPSILON)
        return float(s), float(t), float(b)

    torch.manual_seed(42)
    np.random.seed(42)
    out = {}

    # --- A. eval mode, repeated (internal control: must be deterministic) ---
    tools.model.eval()
    ev = [score() for _ in range(N_REPEATS)]
    out["eval"] = {
        "log_gap": [r[0] for r in ev],
        "target_mean": [r[1] for r in ev],
        "background_mean": [r[2] for r in ev],
    }

    # --- B. train mode, repeated (the FastSeqProp hard-eval path) ---
    tools.model.train()
    tr = [score() for _ in range(N_REPEATS)]
    out["train"] = {
        "log_gap": [r[0] for r in tr],
        "target_mean": [r[1] for r in tr],
        "background_mean": [r[2] for r in tr],
    }

    # --- C. does train-mode traffic corrupt the model for later eval use? ---
    tools.model.eval()
    eval_before = score()
    tools.model.train()
    for _ in range(N_DRIFT_FORWARDS):
        score()
    tools.model.eval()
    eval_after = score()
    out["drift"] = {
        "n_train_forwards": N_DRIFT_FORWARDS,
        "eval_before": eval_before,
        "eval_after": eval_after,
        "delta_log_gap": eval_after[0] - eval_before[0],
    }

    # --- verdict against the pre-registered thresholds ---
    ev_lg = np.array(out["eval"]["log_gap"])
    tr_lg = np.array(out["train"]["log_gap"])
    d = abs(float(tr_lg.mean()) - float(ev_lg.mean()))
    verdict = ("NEGLIGIBLE — no rerun" if d < 0.02 else
               "MATERIAL — caveat, no rerun" if d < 0.05 else
               "DISQUALIFYING — rerun both FastSeqProp arms in eval mode")
    out["summary"] = {
        "eval_log_gap_mean": float(ev_lg.mean()),
        "eval_log_gap_spread": float(ev_lg.max() - ev_lg.min()),
        "train_log_gap_mean": float(tr_lg.mean()),
        "train_log_gap_spread": float(tr_lg.max() - tr_lg.min()),
        "d_abs": d,
        "d_relative_to_fsp_ste_0.5352": d / 0.5352,
        "verdict": verdict,
        "eval_deterministic": bool(ev_lg.max() - ev_lg.min() < 1e-9),
        "bn_buffers_drift": bool(abs(out["drift"]["delta_log_gap"]) >= 0.01),
        "train_spread_disqualifies_best_score": bool(
            tr_lg.max() - tr_lg.min() >= 0.05),
    }

    print("\n" + "=" * 72)
    print("A. eval mode  (control, must be deterministic)")
    print(f"   log_gap mean {ev_lg.mean():.6f}  spread {ev_lg.max()-ev_lg.min():.2e}"
          f"  deterministic={out['summary']['eval_deterministic']}")
    print(f"   T {np.mean(out['eval']['target_mean']):.6f}  "
          f"B {np.mean(out['eval']['background_mean']):.6f}")
    print("\nB. train mode  (the FastSeqProp hard-eval path)")
    print(f"   log_gap mean {tr_lg.mean():.6f}  spread {tr_lg.max()-tr_lg.min():.6f}")
    print(f"   T {np.mean(out['train']['target_mean']):.6f}  "
          f"B {np.mean(out['train']['background_mean']):.6f}")
    print("\nC. BatchNorm drift after "
          f"{N_DRIFT_FORWARDS} train-mode forwards")
    print(f"   eval log_gap {eval_before[0]:.6f} -> {eval_after[0]:.6f}"
          f"   delta {out['drift']['delta_log_gap']:+.6f}"
          f"   drift={out['summary']['bn_buffers_drift']}")
    print("\n" + "-" * 72)
    print(f"d = |train - eval| = {d:.6f}   ({100*d/0.5352:.1f}% of FSP-STE 0.5352)")
    print(f"VERDICT: {verdict}")
    print("=" * 72 + "\n")

    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "train_vs_eval.json").write_text(json.dumps(out, indent=2))
    print(f"wrote {dest / 'train_vs_eval.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
