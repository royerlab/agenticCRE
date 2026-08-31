#!/usr/bin/env python3
"""Run SA at ``proposals_per_step=1`` to decide whether the name is defensible.

The shipped SA configuration draws 32 proposals per step, takes ``np.argmax``, and
applies the Metropolis test to that maximum. Metropolis-Hastings assumes a
symmetric proposal; the maximum of 32 draws is an order statistic biased upward,
so the walk is rarely offered a worse state and the acceptance test rarely runs.
On a mock landscape, sweeping ``temp_init`` over 10^-3..10^2 moved the outcome by
0.039 at 32 proposals and by 0.740 at 1. A method whose temperature does not
change its answer is not annealing.

This run asks the narrower question the manuscript needs: **does the shipped code,
in a configuration where the Metropolis test actually governs, behave like
simulated annealing on the real oracle?**

Configuration is the shipped default in every respect except the proposal count --
``temp_init=1.0``, ``temp_exponent=0.5``, ``mutations_per_step=3`` -- because the
question is whether the shipped annealer anneals, not whether some tuned variant
can be made to.

Budget is matched to the published SA arm: 32,000 oracle calls, which that arm
spent as 1000 steps x 32 proposals and which this spends as 32,000 steps x 1. So
the resulting score is directly comparable to the published 0.3771.

PRE-REGISTERED CRITERIA (written before the run).

  N1. The acceptance test governs. At least 1% of steps must be accepted uphill
      moves (delta < 0 and accepted). If that count is ~0, the Metropolis test is
      inert at one proposal too, and the name fails for BOTH configurations.

  N2. The cooling schedule bites. Among steps offered a worse move inside a narrow
      delta band -- so the size of the offered penalty is held roughly fixed --
      the acceptance rate in the first half must exceed the second half by >= 0.10,
      with mean temperature higher in the first half. This is the same conditioned
      test the mock probe uses, and it exists because an unconditioned early-vs-late
      comparison passes even with temperature pinned constant (delta itself drifts
      as the walk climbs).

  VERDICT. N1 and N2 both hold -> "simulated annealing" IS defensible for
  proposals_per_step=1, and the manuscript must either adopt that configuration or
  label the batched one as a greedy variant. Either fails -> the name is not
  defensible for either configuration and the arm should be renamed.

  THE SCORE IS NOT PART OF THE NAMING VERDICT. A slow annealer is still an
  annealer. The score is reported so the batched-vs-single trade-off is on record,
  and it is the thing to quote if the manuscript switches configurations.

Wall clock: ~32,000 unbatched 524 kb forward passes. At the ~0.28 s/forward
measured in job 35398444 that is ~2.5 h, against the batched arm's 39 min for the
same oracle-call count. That gap is itself the cost of making the name true.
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
SEED42_CONFIG = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/"
    "auto_design/benchmark/seed42_mhb/config_ism.json"
)
TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"
CHROMOSOME, TSS_START = "4", 29480218
TSS_OFFSET, WINDOW_SIZE = 163840, 524288
RATIO_EPSILON = 0.1

MATCHED_ORACLE_CALLS = 32_000        # the published SA arm's budget (1000 x 32)
PUBLISHED_BATCHED_SCORE = 0.3770839047106953
DELTA_BAND = 0.10                    # |delta| band for the conditioned test
MIN_UPHILL_FRACTION = 0.01           # criterion N1
MIN_EARLY_LATE_GAP = 0.10            # criterion N2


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

    res = tools.optimize_sequence_sa(
        start_sequence=start,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=EBFP_CARGO_SEQ,
        max_iterations=MATCHED_ORACLE_CALLS,
        proposals_per_step=1,            # the only departure from the shipped default
        mutations_per_step=3,
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        temp_init=1.0,
        temp_exponent=0.5,
        output_csv=None,                 # save once at the end; per-10-step writes are O(n^2)
        verbose=True,
        seed=42,
    )

    hist = res["history"].iloc[:-1]       # drop the appended best-ever row
    worse = hist[hist["delta"] < 0]
    uphill = worse[worse["accepted"]]
    uphill_fraction = len(uphill) / max(len(hist), 1)

    band = hist[(hist["delta"] > -DELTA_BAND) & (hist["delta"] < 0)]
    half = len(band) // 2
    early, late = band.iloc[:half], band.iloc[half:]
    early_acc = float(early["accepted"].mean()) if half else float("nan")
    late_acc = float(late["accepted"].mean()) if half else float("nan")
    early_t = float(early["temperature"].mean()) if half else float("nan")
    late_t = float(late["temperature"].mean()) if half else float("nan")
    gap = early_acc - late_acc

    n1 = uphill_fraction >= MIN_UPHILL_FRACTION
    n2 = bool(half >= 25 and early_t > late_t and gap >= MIN_EARLY_LATE_GAP)
    verdict = ("DEFENSIBLE at proposals_per_step=1" if (n1 and n2)
               else "NOT DEFENSIBLE — rename the arm")

    out = {
        "config": {
            "proposals_per_step": 1, "max_iterations": MATCHED_ORACLE_CALLS,
            "temp_init": 1.0, "temp_exponent": 0.5, "mutations_per_step": 3,
            "objective_mode": "log_gap", "ratio_epsilon": RATIO_EPSILON, "seed": 42,
        },
        "score": {
            "best_log_gap": float(res["best_score"]),
            "target_mean": float(res["target_mean"]),
            "background_mean": float(res["background_mean"]),
            "accept_rate_overall": float(res["accept_rate"]),
            "published_batched_log_gap": PUBLISHED_BATCHED_SCORE,
            "delta_vs_batched": float(res["best_score"]) - PUBLISHED_BATCHED_SCORE,
        },
        "N1_acceptance_test_governs": {
            "steps": int(len(hist)),
            "offered_worse": int(len(worse)),
            "accepted_uphill": int(len(uphill)),
            "uphill_fraction": uphill_fraction,
            "threshold": MIN_UPHILL_FRACTION,
            "pass": bool(n1),
        },
        "N2_schedule_bites": {
            "band": [-DELTA_BAND, 0.0], "n_in_band": int(len(band)),
            "early_accept": early_acc, "late_accept": late_acc, "gap": gap,
            "early_mean_temp": early_t, "late_mean_temp": late_t,
            "threshold": MIN_EARLY_LATE_GAP,
            "pass": n2,
        },
        "verdict": verdict,
        "note": "The score is deliberately excluded from the naming verdict.",
    }

    print("\n" + "=" * 72)
    print(f"score        best log_gap {out['score']['best_log_gap']:.6f}  "
          f"(batched arm {PUBLISHED_BATCHED_SCORE:.4f}, "
          f"delta {out['score']['delta_vs_batched']:+.4f})")
    print(f"N1  uphill accepts {len(uphill)}/{len(hist)} = {uphill_fraction:.4f} "
          f"(>= {MIN_UPHILL_FRACTION})  pass={n1}")
    print(f"N2  band n={len(band)}  early {early_acc:.3f} @T{early_t:.4f}  "
          f"late {late_acc:.3f} @T{late_t:.4f}  gap {gap:+.3f} "
          f"(>= {MIN_EARLY_LATE_GAP})  pass={n2}")
    print(f"VERDICT: {verdict}")
    print("=" * 72 + "\n")

    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "sa_single_proposal.json").write_text(json.dumps(out, indent=2))
    res["history"].to_csv(dest / "trajectory.csv", index=False)
    print(f"wrote {dest / 'sa_single_proposal.json'} and trajectory.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
