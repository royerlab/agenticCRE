#!/usr/bin/env python3
"""
Compute aggregate evaluation metrics and inter-rater reliability.

Combines Tier 1 (automated) and Tier 2 (expert) scores.
Computes inter-rater reliability (Cohen's kappa / Krippendorff's alpha).

Usage:
    python compute_eval_metrics.py \
        --tier1 results/eval_plan_quality/tier1_scores.csv \
        --tier2 results/eval_plan_quality/expert_scores_reviewer1.csv \
               results/eval_plan_quality/expert_scores_reviewer2.csv \
        --output results/eval_plan_quality/eval_metrics.json
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def cohens_kappa(rater1: np.ndarray, rater2: np.ndarray) -> float:
    """Compute Cohen's kappa for two raters (ordinal, weighted)."""
    from sklearn.metrics import cohen_kappa_score
    return float(cohen_kappa_score(rater1, rater2, weights="quadratic"))


def compute_tier1_summary(tier1_df: pd.DataFrame) -> dict:
    """Compute Tier 1 aggregate metrics."""
    summary = {}

    for dim in ["oracle_score", "objective_score", "seed_strategy_score"]:
        valid = tier1_df[~tier1_df[dim].isin(["n/a", "error"])][dim]
        if len(valid) == 0:
            continue
        correct = (valid == "correct").sum()
        acceptable = (valid == "acceptable").sum()
        wrong = (valid == "wrong").sum()
        missing = (valid == "missing").sum()
        total = len(valid)
        dim_name = dim.replace("_score", "")
        summary[dim_name] = {
            "correct": int(correct),
            "acceptable": int(acceptable),
            "wrong": int(wrong),
            "missing": int(missing),
            "total": int(total),
            "accuracy_strict": round(correct / total, 3) if total > 0 else 0,
            "accuracy_lenient": round((correct + acceptable) / total, 3) if total > 0 else 0,
        }

    # Node F1
    f1_values = tier1_df[tier1_df["node_f1"] > 0]["node_f1"]
    if len(f1_values) > 0:
        summary["node_f1"] = {
            "mean": round(float(f1_values.mean()), 3),
            "median": round(float(f1_values.median()), 3),
            "std": round(float(f1_values.std()), 3),
            "n": int(len(f1_values)),
        }

    # Chain completeness
    cc_values = tier1_df[tier1_df["chain_completeness"] > 0]["chain_completeness"]
    if len(cc_values) > 0:
        summary["chain_completeness"] = {
            "mean": round(float(cc_values.mean()), 3),
            "n": int(len(cc_values)),
        }

    # By difficulty
    for diff in ["easy", "medium", "hard"]:
        diff_df = tier1_df[tier1_df["difficulty"] == diff]
        if len(diff_df) == 0:
            continue
        valid_oracle = diff_df[~diff_df["oracle_score"].isin(["n/a", "error"])]["oracle_score"]
        if len(valid_oracle) > 0:
            correct = (valid_oracle == "correct").sum() + (valid_oracle == "acceptable").sum()
            summary[f"accuracy_by_{diff}"] = round(correct / len(valid_oracle), 3)

    return summary


def compute_tier2_summary(tier2_dfs: list) -> dict:
    """Compute Tier 2 metrics and inter-rater reliability."""
    summary = {}
    dimensions = ["biological_accuracy", "decision_quality", "completeness", "justification"]

    if len(tier2_dfs) == 0:
        return summary

    # Per-dimension statistics (averaged across raters)
    all_scores = pd.concat(tier2_dfs)
    for dim in dimensions:
        values = pd.to_numeric(all_scores[dim], errors="coerce").dropna()
        if len(values) > 0:
            summary[dim] = {
                "mean": round(float(values.mean()), 2),
                "std": round(float(values.std()), 2),
                "median": round(float(values.median()), 2),
                "n": int(len(values)),
            }

    # Inter-rater reliability (if 2+ raters)
    if len(tier2_dfs) >= 2:
        irr = {}
        for dim in dimensions:
            rater_scores = []
            for df in tier2_dfs:
                scores = pd.to_numeric(df[dim], errors="coerce")
                rater_scores.append(scores.values)

            # Pairwise kappa for each pair
            kappas = []
            for i in range(len(rater_scores)):
                for j in range(i + 1, len(rater_scores)):
                    valid = ~(np.isnan(rater_scores[i]) | np.isnan(rater_scores[j]))
                    if valid.sum() >= 3:
                        try:
                            k = cohens_kappa(
                                rater_scores[i][valid].astype(int),
                                rater_scores[j][valid].astype(int),
                            )
                            kappas.append(k)
                        except Exception:
                            pass

            if kappas:
                irr[dim] = {
                    "mean_kappa": round(float(np.mean(kappas)), 3),
                    "min_kappa": round(float(np.min(kappas)), 3),
                    "n_pairs": len(kappas),
                }

        summary["inter_rater_reliability"] = irr

    return summary


def main():
    parser = argparse.ArgumentParser(description="Compute evaluation metrics")
    parser.add_argument("--tier1", type=str, required=True, help="Tier 1 scores CSV")
    parser.add_argument("--tier2", type=str, nargs="*", help="Tier 2 expert score CSVs")
    parser.add_argument("--output", type=str, required=True, help="Output JSON")
    args = parser.parse_args()

    # Tier 1
    tier1_df = pd.read_csv(args.tier1)
    tier1_summary = compute_tier1_summary(tier1_df)

    # Tier 2
    tier2_dfs = []
    if args.tier2:
        for path in args.tier2:
            tier2_dfs.append(pd.read_csv(path))
    tier2_summary = compute_tier2_summary(tier2_dfs)

    # Combined
    metrics = {
        "tier1": tier1_summary,
        "tier2": tier2_summary,
        "n_targets": len(tier1_df),
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"Saved: {output_path}")

    # Print summary
    print(f"\n{'='*60}")
    print("COMBINED EVALUATION METRICS")
    print(f"{'='*60}")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
