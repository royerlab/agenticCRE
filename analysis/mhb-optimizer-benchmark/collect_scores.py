#!/usr/bin/env python3
"""Generic best-score collector for optimizer runs.

Point it at glob(s) of run directories; for each it reads either `trajectory.csv`
(best = max of --score-col, plus that row's target/background if present) or
`summary.json` (best_score / target_mean / background_mean). Prints a sorted
markdown-ish table and optionally writes a tidy CSV.

Unlike `harmonize.py` (hardcoded to the 6-method benchmark) and
`collect_budget.py` (hardcoded to the budget ladder), this makes NO assumptions
about method names or directory layout — use it for ad-hoc sweeps / HP grids.

    python collect_scores.py 'outputs/*/' --score-col specificity --out scores.csv
"""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import pandas as pd

# score-column fallbacks if the requested one is absent
_SCORE_FALLBACKS = ("specificity", "log_gap", "score", "best_score")


def _f(x):
    return float(x) if x is not None else None


def _drop_seed_row(df: pd.DataFrame) -> pd.DataFrame:
    """Drop an ISM producer's round-0 row (the UNMUTATED seed).

    zebrafish_decima_tools.optimize_sequence writes the seed as round 0 so a
    consumer can see the true starting point. It is not a step of the search:
    counting it inflates n_rows for the ISM arm alone, and an argmax over the
    score column can return the seed as the run's best on a declining
    trajectory. Producers whose trajectories start at round 1 are unaffected,
    and a `step`-column producer such as FastSeqProp is never touched.
    """
    if "round" not in df.columns:
        return df
    rounds = pd.to_numeric(df["round"], errors="coerce")
    return df[rounds != 0]


def best_from_dir(d: Path, score_col: str) -> dict | None:
    """Best score for one run dir, or None if no readable result is present."""
    traj = d / "trajectory.csv"
    summ = d / "summary.json"
    if traj.exists():
        df = _drop_seed_row(pd.read_csv(traj))
        col = score_col if score_col in df.columns else next(
            (c for c in _SCORE_FALLBACKS if c in df.columns), None)
        if col is None:
            return None
        r = df.loc[df[col].idxmax()]
        return {
            "run": d.name, "score": float(r[col]),
            "target_mean": float(r["target_mean"]) if "target_mean" in df.columns else None,
            "background_mean": float(r["background_mean"]) if "background_mean" in df.columns else None,
            "source": "trajectory.csv", "n_rows": int(len(df)),
        }
    if summ.exists():
        j = json.loads(summ.read_text())
        score = j.get("best_score", j.get(score_col))
        if score is None:
            return None
        return {
            "run": d.name, "score": float(score),
            "target_mean": _f(j.get("target_mean")), "background_mean": _f(j.get("background_mean")),
            "source": "summary.json", "n_rows": None,
        }
    return None


def collect(patterns, score_col: str) -> pd.DataFrame:
    dirs = []
    for p in patterns:
        dirs += [Path(x) for x in glob.glob(p)]
    rows = []
    for d in sorted(set(dirs)):
        if not d.is_dir():
            continue
        r = best_from_dir(d, score_col)
        if r is None:
            print(f"WARN: no trajectory.csv/summary.json with a score in {d}")
            continue
        rows.append(r)
    return pd.DataFrame(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("patterns", nargs="+", help="glob(s) of run directories")
    ap.add_argument("--score-col", default="specificity")
    ap.add_argument("--out", default=None, help="write tidy CSV here")
    args = ap.parse_args(argv)

    df = collect(args.patterns, args.score_col)
    if df.empty:
        print("no runs found")
        return 1
    df = df.sort_values("score", ascending=False).reset_index(drop=True)
    print(df.to_string(index=False))
    if args.out:
        df.to_csv(args.out, index=False)
        print(f"\nwrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
