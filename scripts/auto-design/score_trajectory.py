#!/usr/bin/env python3
"""
score_trajectory.py — Score an ISM trajectory CSV for fanout evaluation.

Usage:
    python score_trajectory.py <trajectory.csv>

Prints a single float in [0.0, 1.0] to stdout. fanout reads this as the score.

## What we're optimizing for

We want sequences that are both:
  1. SPECIFIC  — high log_gap = log(T+ε) - log(B_mean+ε)
  2. BRIGHT    — high target_mean (absolute expression in target cell type)

These two objectives are partially in tension (specificity often trades against
brightness), which is why we track both. Since fanout only supports one eval script
at a time, we scalarize via a weighted combination:

    score = W_SPEC × sigmoid(log_gap) + W_EXPR × sigmoid(target_mean - EXPR_OFFSET)

Weights and reference values (calibrated to MHB @ 16hpf best-known results):
  - W_SPEC = 0.7   (specificity matters more for lightsheet imaging target selection)
  - W_EXPR = 0.3   (brightness matters for signal strength)
  - EXPR_OFFSET = 1.0  (centres sigmoid on "moderate" expression; log_gap=0 → 0.5)

Score interpretation:
    log_gap=1.18, target=1.62 (log-gap 200bp baseline) → score ≈ 0.73
    log_gap=1.74, target=2.44 (log-gap fwd 600bp)      → score ≈ 0.79
    random sequence (log_gap≈0, target≈0.1)             → score ≈ 0.50

## Phase 2 (Pareto)
For true multi-objective Pareto selection, two separate eval scripts are needed:
  - eval_specificity.sh → sigmoid(log_gap)
  - eval_expression.sh  → sigmoid(target_mean - EXPR_OFFSET)
This requires a small patch to fanout's CLI to support --eval-script twice.
"""

import csv
import math
import sys
from pathlib import Path
from typing import List, Dict

# Scoring weights — must sum to 1.0
W_SPEC = 0.7   # weight for specificity (log_gap)
W_EXPR = 0.3   # weight for expression (target_mean)
EXPR_OFFSET = 1.0  # centres the expression sigmoid at "moderate" expression


def sigmoid(x: float) -> float:
    # Clamp to avoid overflow at extreme values
    x = max(-20.0, min(20.0, x))
    return 1.0 / (1.0 + math.exp(-x))


def load_trajectory(path: str) -> List[Dict]:
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def _get_col(row: Dict, *candidates) -> float:
    """Try multiple column name variants, return float or 0.0."""
    for col in candidates:
        if col in row and row[col] not in ("", None):
            try:
                return float(row[col])
            except ValueError:
                pass
    return 0.0


def get_final_metrics(rows: List[Dict]):
    """Return (log_gap, target_mean) from last row of trajectory."""
    if not rows:
        return 0.0, 0.0
    last = rows[-1]
    log_gap = _get_col(last, "specificity", "Specificity", "log_gap", "Log_Gap")
    target_mean = _get_col(last, "target_mean", "Target_Mean", "target", "Target")
    return log_gap, target_mean


def compute_score(log_gap: float, target_mean: float) -> float:
    spec_score = sigmoid(log_gap)
    expr_score = sigmoid(target_mean - EXPR_OFFSET)
    return W_SPEC * spec_score + W_EXPR * expr_score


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
        log_gap, target_mean = get_final_metrics(rows)
        score = compute_score(log_gap, target_mean)
        print(
            f"[score] log_gap={log_gap:.4f} target_mean={target_mean:.4f} "
            f"→ spec={sigmoid(log_gap):.3f} expr={sigmoid(target_mean - EXPR_OFFSET):.3f} "
            f"→ combined={score:.4f}",
            file=sys.stderr,
        )
        print(f"{score:.6f}")
    except Exception as e:
        print(f"[score] ERROR: {e}", file=sys.stderr)
        print("0.0")


if __name__ == "__main__":
    main()
