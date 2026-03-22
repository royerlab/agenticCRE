#!/usr/bin/env python3
"""
score_trajectory.py — Score an ISM trajectory CSV for fanout evaluation.

Usage:
    python score_trajectory.py [--metric specificity|expression|combined] <trajectory.csv>

Prints a single float in [0.0, 1.0] to stdout. fanout reads this as the score.

## Objectives

We optimize for TWO objectives using true Pareto selection:

  1. SPECIFICITY  sigmoid(log_gap)
       log_gap = log(T+ε) - log(B_mean+ε)
       Captures how cleanly MHB lights up vs all background cell types.
       log_gap=0.0 → 0.50 (random)  |  1.0 → 0.73  |  1.5 → 0.82  |  2.0 → 0.88

  2. EXPRESSION   sigmoid(target_mean - EXPR_OFFSET)
       target_mean = absolute predicted expression in target cell type
       Captures brightness — signal strength for lightsheet imaging.
       target=1.0 → 0.50  |  2.0 → 0.73  |  3.0 → 0.88  |  0.5 → 0.38

## Multi-objective Pareto setup

fanout's Pareto selection (`-s pareto`) needs two SEPARATE evaluator scores,
one per objective. This is achieved via two eval scripts:

    eval_strategy.sh   → score_trajectory.py --metric specificity  (score 1)
    eval_expression.sh → score_trajectory.py --metric expression   (score 2)

Both scripts share the same fanout workspace dir for a given solution. eval_strategy.sh
runs ISM and writes trajectory.csv to the workspace; eval_expression.sh reads it
without re-running the optimization.

The 'combined' metric (weighted sum) is kept for reference/debugging.
"""

import argparse
import csv
import math
import sys
from pathlib import Path
from typing import List, Dict

EXPR_OFFSET = 1.0  # centres the expression sigmoid at "moderate" expression


def sigmoid(x: float) -> float:
    x = max(-20.0, min(20.0, x))
    return 1.0 / (1.0 + math.exp(-x))


def load_trajectory(path: str) -> List[Dict]:
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def _get_col(row: Dict, *candidates) -> float:
    for col in candidates:
        if col in row and row[col] not in ("", None):
            try:
                return float(row[col])
            except ValueError:
                pass
    return 0.0


def get_final_metrics(rows: List[Dict]):
    """Return (log_gap, target_mean) from last row of trajectory.

    log_gap is always recomputed from target_mean and background_mean columns,
    NOT from the 'specificity' column. For min_gap/bent objectives the
    'specificity' column stores the raw objective value (e.g. T - max(B_top_k)),
    not the log-ratio. Computing from raw means ensures all strategies are
    scored on the same T/B ratio scale regardless of which ISM objective was used.
    """
    if not rows:
        return 0.0, 0.0
    last = rows[-1]
    target_mean = _get_col(last, "target_mean", "Target_Mean", "target", "Target")
    background_mean = _get_col(last, "background_mean", "Background_Mean", "background", "Background")
    log_gap = math.log(target_mean + 0.01) - math.log(background_mean + 0.01)
    return log_gap, target_mean


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", help="Path to trajectory CSV")
    parser.add_argument(
        "--metric",
        choices=["specificity", "expression", "combined"],
        default="specificity",
        help=(
            "specificity: sigmoid(log_gap) — Pareto objective 1\n"
            "expression:  sigmoid(target_mean - 1.0) — Pareto objective 2\n"
            "combined:    0.7×specificity + 0.3×expression (single-objective fallback)"
        ),
    )
    args = parser.parse_args()

    if not Path(args.csv_path).exists():
        print(f"[score] ERROR: file not found: {args.csv_path}", file=sys.stderr)
        print("0.0")
        sys.exit(0)

    try:
        rows = load_trajectory(args.csv_path)
        log_gap, target_mean = get_final_metrics(rows)

        spec_score = sigmoid(log_gap)
        expr_score = sigmoid(target_mean - EXPR_OFFSET)
        combined = 0.7 * spec_score + 0.3 * expr_score

        if args.metric == "specificity":
            score = spec_score
        elif args.metric == "expression":
            score = expr_score
        else:
            score = combined

        print(
            f"[score/{args.metric}] log_gap={log_gap:.4f} target_mean={target_mean:.4f} "
            f"→ spec={spec_score:.3f} expr={expr_score:.3f} combined={combined:.3f} "
            f"→ returning {args.metric}={score:.4f}",
            file=sys.stderr,
        )
        print(f"{score:.6f}")
    except Exception as e:
        print(f"[score] ERROR: {e}", file=sys.stderr)
        print("0.0")


if __name__ == "__main__":
    main()
