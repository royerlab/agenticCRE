#!/usr/bin/env python3
"""Harmonize the 6 optimizer trajectories into one tidy frame + a final-scores table.

Inputs:
  - existing seed42 ISM/SA/AdaLead trajectories (agenticCRE-auto-design worktree)
  - new FastSeqProp-STE / FastSeqProp-Gumbel trajectory.csv (this benchmark's outputs/)
  - new Ledidi summary.json (endpoint only — its library logs a composite loss,
    not per-step log_gap, so Ledidi appears as an endpoint marker)

Outputs (in --outdir):
  - combined_trajectories.csv : method, step, log_gap, target_mean, background_mean, time_s
  - final_scores.csv          : method, final_log_gap, target_mean, background_mean,
                                n_steps, wall_s, has_trajectory
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

# Per-method source-column mapping -> tidy schema.
COLMAP = {
    "ism":     {"step": "round", "log_gap": "specificity", "t": "target_mean", "b": "background_mean", "time": "time_elapsed"},
    "sa":      {"step": "round", "log_gap": "specificity", "t": "target_mean", "b": "background_mean", "time": "time_elapsed"},
    "adalead": {"step": "round", "log_gap": "specificity", "t": "target_mean", "b": "background_mean", "time": "time_elapsed"},
    "fsp":     {"step": "step",  "log_gap": "hard_score",  "t": "target_mean", "b": "background_mean", "time": "time_elapsed"},
}


# The ISM producer writes a round-0 row holding the UNMUTATED seed
# (zebrafish_decima_tools.optimize_sequence, D12). SA, stochastic hill-climbing
# and AdaLead still start at round 1, so counting rows would give the ISM arm one
# extra step, and an argmax over log_gap could report the seed as the method's
# result on a declining trajectory. The filter is keyed on the step column being
# `round`: FastSeqProp owns its `step` column and its step 0 is a real
# optimization step, not a seed row.
SEED_STEP_COLUMN = "round"


def _drop_seed_rows(df: pd.DataFrame, step_col: str) -> pd.DataFrame:
    """Drop the producer's seed row (round == 0), if it wrote one."""
    if step_col != SEED_STEP_COLUMN or step_col not in df.columns:
        return df
    steps = pd.to_numeric(df[step_col], errors="coerce")
    return df[steps != 0]


def tidy_trajectory(df: pd.DataFrame, method: str, kind: str,
                    keep_seed_row: bool = False) -> pd.DataFrame:
    """Map a raw trajectory frame to the tidy schema.

    keep_seed_row=True retains the ISM seed row for plotting a trajectory from
    its true starting point; the default drops it so n_steps counts mutation
    rounds and final_row cannot return the seed.
    """
    c = COLMAP[kind]
    if not keep_seed_row:
        df = _drop_seed_rows(df, c["step"])
    return pd.DataFrame({
        "method": method,
        "step": df[c["step"]].to_numpy(),
        "log_gap": df[c["log_gap"]].to_numpy(),
        "target_mean": df[c["t"]].to_numpy(),
        "background_mean": df[c["b"]].to_numpy(),
        "time_s": df[c["time"]].to_numpy(),
    })


def final_row(tidy: pd.DataFrame) -> dict:
    """Best (max log_gap) point of a tidy trajectory = the method's final score.

    Step 0 is a starting point, not a result: the ISM seed row, or FastSeqProp's
    initialization. On a declining trajectory an unguarded idxmax reports it as
    the method's final score, so it is excluded here as well as in
    tidy_trajectory. A trajectory that holds nothing but a starting point has no
    final score, and saying so is the only honest answer.
    """
    candidates = tidy[pd.to_numeric(tidy["step"], errors="coerce") != 0]
    if candidates.empty:
        raise ValueError(
            f"trajectory for {tidy['method'].iloc[0]!r} holds only step 0 "
            "(the starting point), so it has no final score. Re-run the method "
            "for at least one step, or drop it from the comparison."
        )
    i = candidates["log_gap"].astype(float).idxmax()
    return {
        "method": tidy["method"].iloc[0],
        "final_log_gap": float(candidates.loc[i, "log_gap"]),
        "target_mean": float(candidates.loc[i, "target_mean"]),
        "background_mean": float(candidates.loc[i, "background_mean"]),
        "n_steps": int(len(candidates)),
        "wall_s": float(pd.to_numeric(tidy["time_s"], errors="coerce").max()),
        "has_trajectory": True,
    }


def _endpoint_final(summary: dict, method: str) -> dict:
    """Final row from a summary.json that has no per-step trajectory (Ledidi)."""
    return {
        "method": method,
        "final_log_gap": float(summary["best_score"]),
        "target_mean": float(summary["target_mean"]),
        "background_mean": float(summary["background_mean"]),
        "n_steps": int(summary.get("num_edits", 0)) or None,
        "wall_s": float(summary.get("elapsed_s", float("nan"))),
        "has_trajectory": False,
    }


# Existing multi-seed ISM/MHB/log_gap run (varied random+endogenous starts) — used to
# overlay ISM's seed spread on the figure. NOTE: these used different start sequences
# than the matched seed42 head-to-head, so they characterise ISM's seed distribution,
# not a matched error bar for the other methods.
ISM_SEEDDIST_CSV = (
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-seed-exploration/"
    "results/seed-exploration-log-gap-midbrain_hindbrain_boundary/figures/seed_exploration_summary.csv"
)


def load_ism_seed_distribution(path) -> pd.DataFrame:
    """Per-seed ISM final log_gap from the seed-exploration summary (column final_specificity)."""
    df = pd.read_csv(path)
    return pd.DataFrame({
        "seed": df["label"].astype(str),
        "type": df["type"],
        "final_log_gap": df["final_specificity"].astype(float),
        "target_mean": df["target_mean"].astype(float),
        "background_mean": df["background_mean"].astype(float),
    })


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--seed42-dir",
        default="/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/auto_design/benchmark/seed42_mhb",
        help="dir holding {ism,sa,adalead}/trajectory.csv",
    )
    ap.add_argument(
        "--new-dir",
        default=str(Path(__file__).parent / "outputs"),
        help="dir holding {fastseqprop_ste,fastseqprop_gumbel}/trajectory.csv + ledidi/summary.json",
    )
    ap.add_argument("--outdir", default=str(Path(__file__).parent / "outputs"))
    args = ap.parse_args(argv)

    seed42 = Path(args.seed42_dir)
    new = Path(args.new_dir)
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    # (display method name, raw path, kind)
    traj_sources = [
        ("ISM", seed42 / "ism" / "trajectory.csv", "ism"),
        ("SA", seed42 / "sa" / "trajectory.csv", "sa"),
        ("AdaLead", seed42 / "adalead" / "trajectory.csv", "adalead"),
        ("FastSeqProp-STE", new / "fastseqprop_ste" / "trajectory.csv", "fsp"),
        ("FastSeqProp-Gumbel", new / "fastseqprop_gumbel" / "trajectory.csv", "fsp"),
    ]

    tidy_frames, finals = [], []
    for name, path, kind in traj_sources:
        if not path.exists():
            print(f"  WARN: missing trajectory for {name}: {path}")
            continue
        tidy = tidy_trajectory(pd.read_csv(path), name, kind)
        tidy_frames.append(tidy)
        try:
            finals.append(final_row(tidy))
        except ValueError as exc:
            print(f"  WARN: {exc}")

    # Ledidi: endpoint from summary.json
    ledidi_summary = new / "ledidi" / "summary.json"
    if ledidi_summary.exists():
        finals.append(_endpoint_final(json.loads(ledidi_summary.read_text()), "Ledidi"))
    else:
        print(f"  WARN: missing Ledidi summary: {ledidi_summary}")

    combined = pd.concat(tidy_frames, ignore_index=True) if tidy_frames else pd.DataFrame()
    combined.to_csv(outdir / "combined_trajectories.csv", index=False)
    pd.DataFrame(finals).to_csv(outdir / "final_scores.csv", index=False)

    # ISM seed distribution (varied starts) for the Panel-A overlay
    if Path(ISM_SEEDDIST_CSV).exists():
        isd = load_ism_seed_distribution(ISM_SEEDDIST_CSV)
        isd.to_csv(outdir / "ism_seed_distribution.csv", index=False)
        print(f"wrote {outdir/'ism_seed_distribution.csv'} (ISM n={len(isd)} seeds, "
              f"log_gap {isd['final_log_gap'].min():.2f}–{isd['final_log_gap'].max():.2f}, "
              f"mean {isd['final_log_gap'].mean():.2f})")
    else:
        print(f"  WARN: ISM seed-distribution CSV not found: {ISM_SEEDDIST_CSV}")

    print(f"wrote {outdir/'combined_trajectories.csv'} ({len(combined)} rows, "
          f"{combined['method'].nunique() if len(combined) else 0} methods with curves)")
    print(f"wrote {outdir/'final_scores.csv'} ({len(finals)} methods)")
    for f in sorted(finals, key=lambda r: -r["final_log_gap"]):
        print(f"  {f['method']:<20} log_gap={f['final_log_gap']:.4f} "
              f"(T={f['target_mean']:.4f} B={f['background_mean']:.4f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
