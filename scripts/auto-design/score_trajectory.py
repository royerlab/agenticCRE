#!/usr/bin/env python3
"""
score_trajectory.py — Score an ISM trajectory CSV for fanout evaluation.

Usage:
    python score_trajectory.py <trajectory.csv>

Prints a single float in [0.0, 1.0] to stdout. fanout reads this as the score.

Scoring formula:
    score = sigmoid(final_log_gap)
    where sigmoid(x) = 1 / (1 + exp(-x))

This maps:
    log_gap = 0.0 → score = 0.50 (baseline, random sequence)
    log_gap = 1.0 → score = 0.73 (good, current MHB best)
    log_gap = 1.5 → score = 0.82 (excellent)
    log_gap = 2.0 → score = 0.88 (outstanding)
    log_gap < 0.0 → score < 0.50 (worse than random)
"""

import csv
import math
import sys
from pathlib import Path
from typing import List, Dict


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def load_trajectory(path: str) -> List[Dict]:
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def get_final_specificity(rows: List[Dict]) -> float:
    """Extract final specificity (log_gap or specificity column) from trajectory."""
    if not rows:
        return 0.0
    last = rows[-1]
    # Try common column names (both PascalCase and lowercase)
    for col in ("specificity", "Specificity", "log_gap", "Log_Gap"):
        if col in last and last[col] not in ("", None):
            try:
                return float(last[col])
            except ValueError:
                pass
    return 0.0


def main():
    if len(sys.argv) < 2:
        print("0.0")
        sys.exit(1)

    csv_path = sys.argv[1]
    if not Path(csv_path).exists():
        print(f"[score] ERROR: file not found: {csv_path}", file=sys.stderr)
        print("0.0")
        sys.exit(0)  # return 0.0, not an error — fanout should keep running

    try:
        rows = load_trajectory(csv_path)
        final_spec = get_final_specificity(rows)
        score = sigmoid(final_spec)
        print(f"[score] final_specificity={final_spec:.4f} → score={score:.4f}", file=sys.stderr)
        print(f"{score:.6f}")
    except Exception as e:
        print(f"[score] ERROR: {e}", file=sys.stderr)
        print("0.0")


if __name__ == "__main__":
    main()
