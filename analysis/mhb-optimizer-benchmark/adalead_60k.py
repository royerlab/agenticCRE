#!/usr/bin/env python3
"""Rerun AdaLead at a matched 60,000-oracle-call budget, with the paper's mechanisms.

Why this run exists. The greedy rollout and the adaptive parent threshold are
AdaLead's two defining mechanisms and neither was implemented before 2026-08-12.
They are now, so the published 0.0414 was produced by a different algorithm than
the one the name refers to and the arm must be remeasured.

The threshold is implemented as ``best - kappa*|best|``, NOT as the paper's literal
``(1-kappa)*best``. The two agree exactly for positive scores. They diverge when
the best score is negative, which log_gap is early in a run: at best=-0.5, kappa=0.05
the literal form gives -0.475, which sits ABOVE the maximum and empties the parent
pool, while this form gives -0.525 and the pool survives. The deviation preserves
the paper's semantics everywhere the paper is defined. Documented at
zebrafish_decima_tools.py:1683 and :1838.

Why 60,000 and not 240. The published number used 240 oracle calls against ISM's
60,000, so it measures starvation rather than the method: the ladder in
``sequences/budget_scores.csv`` shows the same shipped GA reaching 0.888 at 60k and
BEATING ISM below 20k. Rerunning at 240 would reproduce a budget artifact under a
now-accurate name. 60,000 makes the result directly comparable to ISM 0.9894 and
Ledidi 0.9809.

``max_oracle_calls`` enforces the ceiling exactly, because the rollout makes the
spend data dependent -- it can no longer be predicted from
``n_population * n_generations``.

PREDICTION, on record before the run:

  Expect >= 0.888, modestly. The shipped GA reaches 0.888 at 60k on the real
  ladder. On a mock landscape with a known optimum, the faithful version beats the
  legacy one by ~3 points of the optimum range at >= 2,000 calls (98.4% against
  95.2%) and LOSES below ~600 (65.4% against 72.3%), because the rollout spends
  calls deepening promising lineages instead of exploring.

  This is WEAK evidence for the real landscape. The mock oracle is additive, smooth
  and separable -- the easiest possible case -- while MHB is rugged, which is
  exactly where a rollout's exploit-over-explore bias could go either way.

  A result materially above 0.888 is the finding. A result BELOW 0.888 means the
  rollout hurts on a rugged landscape; that is also a finding and must be reported
  as one rather than retuned away. Hyperparameters are frozen below for that reason.

Configuration is otherwise matched to every other arm: seed42 start sequence,
MHB @ 16 hpf, log_gap with eps=0.1, EBFP cargo, legacy chr4 locus.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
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

MATCHED_ORACLE_CALLS = 60_000
LADDER_SHIPPED_GA_AT_60K = 0.8876860563083266     # budget_scores.csv, run ada_b60k
PUBLISHED_STARVED_SCORE = 0.0414060345800857      # the 240-call number

# Frozen. The prediction above is only meaningful against fixed hyperparameters.
HPARAMS = dict(
    n_population=8,               # matches the ladder's ada_b60k population
    n_generations=100_000,        # effectively unbounded; the budget cap stops it
    mutations_per_offspring=3,
    recombination_rate=0.1,
    kappa=0.05,                   # paper default
    rollout=True,
    max_rollout_depth=20,
    max_oracle_calls=MATCHED_ORACLE_CALLS,
)


def main() -> int:
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ

    start = json.loads(SEED42_CONFIG.read_text())["start_sequence"]
    assert len(start) == 200, f"unexpected start length {len(start)}"

    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR, genome="GRCz11",
        tss_location=(CHROMOSOME, TSS_START),
        window_size=WINDOW_SIZE, tss_offset=TSS_OFFSET, device="cuda",
    )

    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    dest.mkdir(parents=True, exist_ok=True)

    res = tools.optimize_sequence_adalead(
        start_sequence=start,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=EBFP_CARGO_SEQ,
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        output_csv=str(dest / "trajectory.csv"),
        verbose=True,
        seed=42,
        **HPARAMS,
    )

    score = float(res["best_score"])
    hist = res["history"]
    out = {
        "config": {**{k: v for k, v in HPARAMS.items()}, "seed": 42,
                   "target_celltype": TARGET_CELLTYPE, "timepoint": TIMEPOINT,
                   "objective_mode": "log_gap", "ratio_epsilon": RATIO_EPSILON,
                   "scaffold": "legacy chr4:29480218 + EBFP cargo, no minimal promoter"},
        "result": {
            "best_log_gap": score,
            "target_mean": float(res["target_mean"]),
            "background_mean": float(res["background_mean"]),
            "oracle_calls": int(res["oracle_calls"]),
            "generations_run": int(res["num_generations"]),
            "best_sequence": res["best_sequence"],
        },
        "comparison": {
            "shipped_GA_at_60k_ladder": LADDER_SHIPPED_GA_AT_60K,
            "delta_vs_shipped_GA": score - LADDER_SHIPPED_GA_AT_60K,
            "published_starved_240_call_score": PUBLISHED_STARVED_SCORE,
            "ism_60k": 0.9893695290027144,
            "ledidi_fixed": 0.980911,
        },
        "rollout_behaviour": None,   # filled just below so the verdict can read it
    }
    b = {
        "mean_rollout_depth": float(hist["rollout_depth"].mean()),
        "max_rollout_depth_seen": int(hist["rollout_depth"].max()),
        "mean_n_parents": float(hist["n_parents"].mean()),
        "mean_scored_per_generation": float(hist["n_scored_this_gen"].mean()),
    }
    out["rollout_behaviour"] = b
    # Verdict gated on the MECHANISM, not only on the score.
    #
    # The first version of this rule compared scores alone, and on the real run it
    # printed "ROLLOUT HELPS" while the telemetry showed the rollout never fired:
    # mean depth 1.02, and 97.6% of generations stopping at depth 1. A rule that can
    # only ever attribute the delta to the mechanism -- whatever the mechanism did --
    # is a check that cannot fail. So the causal claim now requires evidence that the
    # mechanism operated.
    delta = out["comparison"]["delta_vs_shipped_GA"]
    rollout_fired = b["mean_rollout_depth"] > 1.20        # lineages extended on average
    kappa_selective = b["mean_n_parents"] < 0.75 * HPARAMS["n_population"]
    out["mechanism_active"] = {
        "rollout_fired": bool(rollout_fired),
        "kappa_was_selective": bool(kappa_selective),
        "note": ("mean_rollout_depth ~1 means children did not beat their parents, so "
                 "the rollout stopped immediately; mean_n_parents ~= n_population means "
                 "kappa admitted the whole population, which is what the legacy "
                 "top_k=min(10, n_population) already did."),
    }
    if not (rollout_fired or kappa_selective):
        out["verdict"] = (
            f"SCORE MOVED {delta:+.3f} BUT NEITHER MECHANISM FIRED — the delta is NOT "
            f"attributable to the rollout or the adaptive threshold. Candidate causes: "
            f"different hyperparameters from the ladder run, or RNG-path divergence "
            f"(the rewritten loop draws from rng in a different order, so the same seed "
            f"gives a different trajectory). n=1, no replicate."
        )
    else:
        out["verdict"] = (
            "ROLLOUT/THRESHOLD HELPS on the real landscape" if delta > 0.02 else
            "ROLLOUT/THRESHOLD HURTS — report, do not retune" if delta < -0.02 else
            "NO MATERIAL DIFFERENCE at 60k"
        )

    print("\n" + "=" * 72)
    print(f"best log_gap {score:.6f}  (T {res['target_mean']:.4f} "
          f"B {res['background_mean']:.4f})  in {res['oracle_calls']} oracle calls")
    print(f"shipped GA at 60k on the ladder: {LADDER_SHIPPED_GA_AT_60K:.6f}   "
          f"delta {delta:+.6f}")
    print(f"published starved 240-call score: {PUBLISHED_STARVED_SCORE:.6f}")
    print(f"rollout depth mean {out['rollout_behaviour']['mean_rollout_depth']:.2f} "
          f"max {out['rollout_behaviour']['max_rollout_depth_seen']}   "
          f"parents mean {out['rollout_behaviour']['mean_n_parents']:.2f}")
    print(f"VERDICT: {out['verdict']}")
    print("=" * 72 + "\n")

    (dest / "adalead_60k.json").write_text(json.dumps(out, indent=2))
    print(f"wrote {dest / 'adalead_60k.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
