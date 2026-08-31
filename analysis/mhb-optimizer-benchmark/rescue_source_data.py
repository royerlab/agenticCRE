#!/usr/bin/env python3
"""Rescue SI-3 optimizer-benchmark source data out of gitignored / untracked locations.

Three of SI-3's six panels depend on data that exists in exactly one place on disk:
  * `combined_trajectories.csv` -- one copy, in the `agenticCRE-mhb-optimizer-benchmark` worktree
  * the 10 budget-ladder trajectories + the Gumbel HP sweep -- `agenticCRE-optimizer-deep-dive`
  * the entire Feb-2026 Ledidi run set -- `agent_test/`, which has ZERO git-tracked files and was
    already deleted once by commit 56e9e62

This writes small DERIVED CSVs (public-repo rule: summaries, not raw run logs) plus a raw backup
of the at-risk sources.

Spec: docs/superpowers/specs/2026-08-10-si3-optimizer-choice-figure-design.md (step 0)
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

REPOS = Path("/hpc/projects/data.science/yangjoon.kim/github_repos")
DEEP_DIVE = REPOS / "agenticCRE-optimizer-deep-dive/analysis/mhb-optimizer-benchmark/outputs"
BENCH_WT = REPOS / "agenticCRE-mhb-optimizer-benchmark/analysis/mhb-optimizer-benchmark/outputs"
AUTO_DESIGN = REPOS / "agenticCRE-auto-design/auto_design/benchmark/seed42_mhb"
AGENT_TEST = REPOS / "agenticCRE/agent_test/results"

# Nominal oracle-call budgets, mirroring budget_sweep/collect_budget.py
LADDER = {
    "ism_b2k": ("ISM", 1800), "ism_b8k": ("ISM", 7800), "ism_b20k": ("ISM", 19800),
    "sa_b2k": ("SA", 2000), "sa_b20k": ("SA", 20000), "sa_b60k": ("SA", 60000),
    "ada_b2k": ("AdaLead", 2000), "ada_b8k": ("AdaLead", 8000),
    "ada_b20k": ("AdaLead", 20000), "ada_b60k": ("AdaLead", 60000),
}
# The three E0 operating points were reused, not re-run as ladder rungs.
REUSED = {"ism": ("ISM", 60000), "sa": ("SA", 8000), "adalead": ("AdaLead", 240)}

LEDIDI_RUN = "ledidi_vs_ism_20260211_001546"
LEDIDI_FIXED_RUN = "ledidi_fixed_20260212_100755"


def _best_row(traj: Path, score_col: str, time_col: str = "time_elapsed") -> dict:
    """Best-over-trajectory score, with BOTH time-to-best and run-total wall-clock.

    harmonize.py conflates these -- it takes score at idxmax but wall_s as the run max, so its
    (score, wall_s) pairs are different operating points. Keeping them separate is the whole
    point of panel (c).
    """
    raw = pd.read_csv(traj)
    # Drop an ISM producer's round-0 row (the UNMUTATED seed, D12). It is a
    # starting point, not a step: an argmax over the score column would return
    # it as the run's best on a declining trajectory, and n_rows would count it
    # as a step for the ISM arm alone. SA, stochastic hill-climbing and AdaLead
    # start at round 1, so this is a no-op for them. wall_total_s is still
    # taken over the whole frame, because the seed row carries time_elapsed 0.0
    # and the run total is the max. Same guard as harmonize.py and
    # collect_scores.py.
    if "round" in raw.columns:
        df = raw[pd.to_numeric(raw["round"], errors="coerce") != 0]
    else:
        df = raw
    idx = df[score_col].idxmax()
    return {
        "log_gap": float(df.loc[idx, score_col]),
        "time_to_best_s": float(df.loc[idx, time_col]),
        "wall_total_s": float(raw[time_col].max()),
        "n_rows": int(len(df)),
        # 1-indexed step number of the best row. Pre-D12 the ISM trajectory
        # started at round 1 in row 0, so int(idx)+1 was the round number;
        # with the seed row present the round column is the direct answer and
        # int(idx)+1 would be one too high.
        "best_at_row": (
            int(df.loc[idx, "round"]) if "round" in df.columns else int(idx) + 1
        ),
    }


def rescue_budget_walltime(out: Path) -> pd.DataFrame:
    """Panel (c): wall-clock vs oracle calls. The load-bearing new fact."""
    rows = []
    for run, (method, budget) in LADDER.items():
        traj = DEEP_DIVE / "budget_sweep" / run / "trajectory.csv"
        if not traj.exists():
            print(f"  MISSING ladder rung: {traj}", file=sys.stderr)
            continue
        rows.append({"method": method, "budget_calls": budget, "source": "ladder",
                     "run": run, **_best_row(traj, "specificity")})
    for run, (method, budget) in REUSED.items():
        traj = AUTO_DESIGN / run / "trajectory.csv"
        if not traj.exists():
            print(f"  MISSING reused trajectory: {traj}", file=sys.stderr)
            continue
        rows.append({"method": method, "budget_calls": budget, "source": "benchmark_reused",
                     "run": run, **_best_row(traj, "specificity")})
    df = pd.DataFrame(rows).sort_values(["method", "budget_calls"]).reset_index(drop=True)
    df = df[["method", "budget_calls", "log_gap", "time_to_best_s", "wall_total_s",
             "n_rows", "best_at_row", "source", "run"]]
    df.to_csv(out, index=False)
    return df


def rescue_gumbel_sweep(out: Path) -> pd.DataFrame:
    """Panels (a) and (f): the 6-config Gumbel sweep that refuted the mis-tuning hypothesis."""
    rows = []
    for d in sorted((DEEP_DIVE / "gumbel_sweep").glob("*/")):
        traj = d / "trajectory.csv"
        if not traj.exists():
            continue
        df = pd.read_csv(traj)
        idx = df["hard_score"].idxmax()
        rows.append({
            "run": d.name,
            "arm": "STE (regression control)" if d.name == "ste_regression" else "Gumbel",
            "best_hard_score": float(df.loc[idx, "hard_score"]),
            "best_step": int(df.loc[idx, "step"]),
            "target_mean": float(df.loc[idx, "target_mean"]),
            "background_mean": float(df.loc[idx, "background_mean"]),
            "wall_total_s": float(df["time_elapsed"].max()),
        })
    out_df = pd.DataFrame(rows).sort_values("best_hard_score", ascending=False)
    out_df.to_csv(out, index=False)
    return out_df


def rescue_ledidi(out_traj: Path, out_cross: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Panel (e): the loss-divergence mechanism plus the n=2 cross-target failure."""
    matches = sorted((AGENT_TEST / LEDIDI_RUN).glob("ledidi_history_*.csv"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"expected exactly one ledidi_history_*.csv in {AGENT_TEST / LEDIDI_RUN}, "
            f"found {[m.name for m in matches]}")
    hist = pd.read_csv(matches[0])
    hist.to_csv(out_traj, index=False)

    vs = pd.read_csv(AGENT_TEST / LEDIDI_RUN / "comparison_summary_20260211_030729.csv")
    fixed = pd.read_csv(AGENT_TEST / LEDIDI_FIXED_RUN / "comparison_summary_20260212_100755.csv")
    led = vs.set_index("method").loc["ledidi"]
    ism = vs.set_index("method").loc["ism"]
    fx = fixed.set_index("method").loc["Fixed Ledidi"]

    rows = [
        {"condition": "myotome / simple", "target_celltype": "myotome", "objective": "simple",
         "ledidi_variant": "full-context edit penalty (l=1e-5)",
         "ledidi_score": float(led.final_score), "ledidi_start_score": float(led.start_score),
         "ledidi_edits": int(led.num_edits), "ledidi_wall_s": float(led.runtime_seconds),
         "ism_score": float(ism.final_score), "ism_start_score": float(ism.start_score),
         "ism_wall_s": float(ism.runtime_seconds), "source": LEDIDI_RUN},
        {"condition": "myotome / simple (element-only penalty)", "target_celltype": "myotome",
         "objective": "simple", "ledidi_variant": "element-only edit penalty (l=0.1)",
         "ledidi_score": float(fx.final_score), "ledidi_start_score": float("nan"),
         "ledidi_edits": int(fx.num_edits), "ledidi_wall_s": float(fx.runtime_seconds),
         "ism_score": float(ism.final_score), "ism_start_score": float("nan"),
         "ism_wall_s": float(ism.runtime_seconds), "source": LEDIDI_FIXED_RUN},
        {"condition": "MHB / log_gap", "target_celltype": "midbrain hindbrain boundary",
         "objective": "log_gap (eps=0.1)",
         "ledidi_variant": "full-context edit penalty (l=1e-5), EBFP cargo",
         "ledidi_score": -0.01743053138178996, "ledidi_start_score": float("nan"),
         "ledidi_edits": 155, "ledidi_wall_s": 384.56379556655884,
         "ism_score": 0.9893695290027144, "ism_start_score": float("nan"),
         "ism_wall_s": 18273.23535680771, "source": "E0 final_scores.csv"},
    ]
    cross = pd.DataFrame(rows)
    cross.to_csv(out_cross, index=False)
    return hist, cross


def rescue_reproducibility(out: Path, committed_scores: Path) -> pd.DataFrame:
    """Panel (f): FSP-STE re-run at identical config and seed 42 is not bit-reproducible."""
    s = json.loads((DEEP_DIVE / "validate_fsp_ste" / "summary.json").read_text())
    e0 = pd.read_csv(committed_scores).set_index("method").loc["FastSeqProp-STE"]
    df = pd.DataFrame([
        {"run": "E0 (committed)", "varies": "nothing (reference)",
         "log_gap": float(e0.final_log_gap), "target_mean": float(e0.target_mean),
         "background_mean": float(e0.background_mean), "best_step": 260,
         "wall_total_s": float(e0.wall_s)},
        {"run": "re-run (validate_fsp_ste)", "varies": "nothing -- identical config, seed 42",
         "log_gap": float(s["best_score"]), "target_mean": float(s["target_mean"]),
         "background_mean": float(s["background_mean"]), "best_step": int(s["best_step"]),
         "wall_total_s": float(s["wall_time_s"])},
    ])
    df.to_csv(out, index=False)
    return df


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out-dir", type=Path, required=True,
                   help="destination for derived CSVs (analysis/mhb-optimizer-benchmark/sequences)")
    p.add_argument("--raw-backup", type=Path, default=None,
                   help="if set, copy the at-risk raw sources here as well")
    p.add_argument("--committed-scores", type=Path, default=None,
                   help="path to the committed final_scores.csv (defaults to <out-dir>/final_scores.csv)")
    a = p.parse_args(argv)

    out = a.out_dir
    out.mkdir(parents=True, exist_ok=True)
    committed = a.committed_scores or (out / "final_scores.csv")

    print("=== derived CSVs ===")
    bw = rescue_budget_walltime(out / "budget_walltime.csv")
    print(f"  budget_walltime.csv        {len(bw):3d} rows")
    gs = rescue_gumbel_sweep(out / "gumbel_sweep_scores.csv")
    print(f"  gumbel_sweep_scores.csv    {len(gs):3d} rows")
    hist, cross = rescue_ledidi(out / "ledidi_loss_trajectory.csv", out / "ledidi_cross_target.csv")
    print(f"  ledidi_loss_trajectory.csv {len(hist):3d} rows")
    print(f"  ledidi_cross_target.csv    {len(cross):3d} rows")
    rp = rescue_reproducibility(out / "reproducibility_spread.csv", committed)
    print(f"  reproducibility_spread.csv {len(rp):3d} rows")

    ct_src = BENCH_WT / "combined_trajectories.csv"
    if ct_src.exists():
        shutil.copy2(ct_src, out / "combined_trajectories.csv")
        n = len(pd.read_csv(out / "combined_trajectories.csv"))
        print(f"  combined_trajectories.csv  {n:3d} rows  (was the ONLY copy on disk)")
    else:
        print(f"  MISSING: {ct_src}", file=sys.stderr)

    if a.raw_backup:
        print("\n=== raw backup ===")
        rb = a.raw_backup
        rb.mkdir(parents=True, exist_ok=True)
        for label, src in [
            ("budget_sweep", DEEP_DIVE / "budget_sweep"),
            ("gumbel_sweep", DEEP_DIVE / "gumbel_sweep"),
            ("validate_fsp_ste", DEEP_DIVE / "validate_fsp_ste"),
            ("agent_test_results", AGENT_TEST),
            ("auto_design_seed42_mhb", AUTO_DESIGN),
        ]:
            dst = rb / label
            if dst.exists():
                shutil.rmtree(dst)
            if src.exists():
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.pt", "*.ckpt"))
                size = sum(f.stat().st_size for f in dst.rglob("*") if f.is_file())
                print(f"  {label:24s} {size/1e6:7.1f} MB")
            else:
                print(f"  MISSING: {src}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
