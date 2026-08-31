#!/usr/bin/env python3
"""Collect best log_gap per (method, budget) for the matched compute-budget ladder.

Reads the 10 new ladder runs (outputs/budget_sweep/<name>/trajectory.csv) plus the 3
reused authoritative benchmark points (agenticCRE-auto-design seed42_mhb), takes the
best (max specificity) row of each trajectory, and writes a tidy
sequences/budget_scores.csv: method, budget_calls, log_gap, target_mean, background_mean,
source, run.

The reused-point sanity check (ISM~0.99 @60k, SA~0.38 @8k, AdaLead~0.04 @240) confirms
that "max specificity" reproduces the merged benchmark's reported finals.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent          # .../budget_sweep
THEME = HERE.parent                              # .../mhb-optimizer-benchmark
OUTBASE = THEME / "outputs" / "budget_sweep"
AUTO = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/"
    "auto_design/benchmark/seed42_mhb"
)

# new ladder runs: name -> (method, nominal oracle-call budget)
NEW = {
    "ism_b2k": ("ISM", 1800), "ism_b8k": ("ISM", 7800), "ism_b20k": ("ISM", 19800),
    "sa_b2k": ("SA", 2000), "sa_b20k": ("SA", 20000), "sa_b60k": ("SA", 60000),
    "ada_b2k": ("AdaLead", 2000), "ada_b8k": ("AdaLead", 8000),
    "ada_b20k": ("AdaLead", 20000), "ada_b60k": ("AdaLead", 60000),
}
# reused authoritative benchmark operating points: subdir -> (method, budget)
REUSED = {"ism": ("ISM", 60000), "sa": ("SA", 8000), "adalead": ("AdaLead", 240)}


def _drop_seed_row(df: pd.DataFrame) -> pd.DataFrame:
    """Drop an ISM producer's round-0 row (the UNMUTATED seed, D12).

    zebrafish_decima_tools.optimize_sequence writes the seed as round 0 so a
    consumer can see the true starting point. It is not a step of the search,
    so an argmax over the score column can return the seed as the run's best on
    a declining trajectory. SA, stochastic hill-climbing and AdaLead start at
    round 1, so this is a no-op for them. Same guard as harmonize.py and
    collect_scores.py.
    """
    if "round" not in df.columns:
        return df
    rounds = pd.to_numeric(df["round"], errors="coerce")
    return df[rounds != 0]


def best_row(csv_path: Path):
    df = _drop_seed_row(pd.read_csv(csv_path))
    r = df.loc[df["specificity"].idxmax()]
    return float(r["specificity"]), float(r["target_mean"]), float(r["background_mean"])


def main() -> int:
    rows = []
    for name, (method, budget) in NEW.items():
        p = OUTBASE / name / "trajectory.csv"
        if not p.exists():
            print(f"WARN missing {p}")
            continue
        lg, t, b = best_row(p)
        rows.append(dict(method=method, budget_calls=budget, log_gap=lg,
                         target_mean=t, background_mean=b, source="ladder", run=name))
    for sub, (method, budget) in REUSED.items():
        p = AUTO / sub / "trajectory.csv"
        if not p.exists():
            print(f"WARN missing reused {p}")
            continue
        lg, t, b = best_row(p)
        rows.append(dict(method=method, budget_calls=budget, log_gap=lg,
                         target_mean=t, background_mean=b, source="benchmark_reused", run=sub))

    df = pd.DataFrame(rows).sort_values(["method", "budget_calls"]).reset_index(drop=True)
    out = THEME / "sequences" / "budget_scores.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(df.to_string(index=False))
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
