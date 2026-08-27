#!/usr/bin/env python3
"""One arm of the multi-target soft-min beta sweep.

Runs the SHIPPED ISM path (``ZebrafishDecimaTools.optimize_sequence``) with
``softmin_beta`` set from ``--beta``, then scores the run on quantities the
objective did not optimize. Nothing here reimplements the objective; the only
code change an arm makes is ``--beta hard``, which shadows ``soft_min`` on the
tools instance with an exact minimum.

Why the outcome metrics are not the soft-min score: the soft-min value changes
with beta at fixed predictions, so ranking arms on ``best_score`` would rank the
aggregation constant. ``best_score`` is recorded to show the ordering it would
have produced, and never used to choose.

Usage:
    run_beta_arm.py --level hard --beta 6 --rounds 20 --outdir DIR
    run_beta_arm.py --level hard --beta hard --rounds 20 --start-index 1 --outdir DIR
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent / "mhb-optimizer-benchmark"
sys.path.insert(0, str(BENCH))

TARGET_SETS = {
    "easy": ["neural tube", "spinal cord neural tube"],
    "moderate": ["notochord", "myotome"],
    "hard": ["notochord", "heart"],
    "k3": ["notochord", "myotome", "heart"],
}
TIMEPOINT = "16hpf"
BETA_LADDER = ("1", "2", "4", "6", "10", "20", "hard")
# One ISM round = 200 positions x 3 alternate bases. Asserted against the start
# sequence length below rather than trusted.
CALLS_PER_BASE = 3
# optimize_sequence re-scores its peak element once before returning
# (zebrafish_decima_tools.py:1550), so the measured design budget is
# 3 * L * rounds + 1. Without this term the budget check fires on every run.
PEAK_RESCORE_CALLS = 1
FLAT_EPS = 1e-9


def _install_hard_min(tools) -> None:
    """Shadow ``soft_min`` with an EXACT minimum for the hard-min arm.

    ``_compute_multitarget_objective`` calls ``self.soft_min(...)``, so an
    instance attribute takes precedence over the class staticmethod. An explicit
    minimum rather than a huge beta: a huge beta is numerically safe (the shipped
    implementation shifts by the max before exponentiating) but its agreement
    with the exact minimum is a claim, and the arm should mean what it is called.
    """
    tools.soft_min = lambda values, beta: float(np.min(np.asarray(values, float)))


def _per_target_from_predictions(preds, target_groups, background_indices,
                                 ratio_epsilon):
    """Per-target T, the shared background summary, and per-target log_gap."""
    preds = np.asarray(preds)
    bg = preds[background_indices]
    mean_b = float(bg.mean())
    out = {"mean_B": mean_b, "max_B": float(bg.max()), "per_target_T": {}, "gaps": {}}
    for name, idx in target_groups.items():
        t = float(preds[idx].mean())
        out["per_target_T"][name] = t
        out["gaps"][name] = float(
            np.log(t + ratio_epsilon) - np.log(mean_b + ratio_epsilon)
        )
    ts = list(out["per_target_T"].values())
    out["min_T"] = min(ts)
    out["max_T"] = max(ts)
    out["balance"] = min(ts) / max(ts) if max(ts) > 0 else float("nan")
    out["weak_target"] = min(out["per_target_T"], key=out["per_target_T"].get)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--level", required=True, choices=sorted(TARGET_SETS))
    ap.add_argument("--beta", required=True, choices=list(BETA_LADDER))
    ap.add_argument("--rounds", type=int, required=True)
    ap.add_argument("--start-index", type=int, default=0)
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args(argv)

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    import agenticcre
    assert "agenticCRE-beta-sweep" in agenticcre.__file__, (
        f"wrong worktree: {agenticcre.__file__}"
    )
    import torch
    from si3_config import (
        CHECKPOINT_DIR,
        DEFAULT_START_FASTA,
        RATIO_EPSILON,
        TSS_OFFSET,
        WINDOW_SIZE,
        load_start_sequence,
        resolve_scaffold,
    )
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

    spec = resolve_scaffold("real")
    start, provenance = load_start_sequence(DEFAULT_START_FASTA, args.start_index)
    targets = TARGET_SETS[args.level]

    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR,
        genome="GRCz11",
        tss_location=(spec.chromosome, spec.tss_start),
        window_size=WINDOW_SIZE,
        tss_offset=TSS_OFFSET,
        device="cuda",
    )
    tools.minimal_promoter_seq = spec.minimal_promoter_seq

    hard_min = args.beta == "hard"
    beta_value = 6.0 if hard_min else float(args.beta)
    if hard_min:
        _install_hard_min(tools)
        assert "soft_min" in vars(tools), "hard-min override did not install"

    tools._load_model()
    resolution = tools.resolve_targets(targets, timepoint=TIMEPOINT)
    if resolution["n_resolved"] != len(targets):
        raise SystemExit(
            f"only {resolution['n_resolved']}/{len(targets)} targets resolved at "
            f"{TIMEPOINT}: {resolution.get('unresolved')}"
        )
    if resolution.get("targets_substituted"):
        raise SystemExit(
            "an auto-substitution fired; the arm would not be the requested "
            f"design: {resolution['targets_substituted']}"
        )
    target_groups = resolution["target_groups"]
    background_indices = np.array(resolution["background_indices"])

    # Round 0: the shared start sequence, scored under this arm's target set.
    start_preds = tools.predict_activity(start, cargo_seq=spec.cargo_seq)
    round0 = _per_target_from_predictions(
        start_preds, target_groups, background_indices, RATIO_EPSILON
    )
    start_score = float(
        tools.soft_min(np.array(list(round0["gaps"].values())), beta=beta_value)
    )

    traj_csv = outdir / "trajectory_rounds.csv"
    tools.reset_oracle_calls()
    t0 = time.time()
    res = tools.optimize_sequence(
        start_sequence=start,
        target_celltype=targets,
        timepoint=TIMEPOINT,
        cargo_seq=spec.cargo_seq,
        max_iterations=args.rounds,
        # Disabled: every arm must spend the same budget, so compute cannot be a
        # confound. Stalling is measured from the trajectory instead.
        early_stopping_patience=args.rounds + 1,
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        softmin_beta=beta_value,
        output_csv=str(traj_csv),
        verbose=True,
    )
    wall_s = time.time() - t0
    design_calls = int(tools.oracle_calls)

    # --- per-round per-target T -------------------------------------------
    # The shipped trajectory CSV carries only the AGGREGATE target_mean, so the
    # per-target trajectory is reconstructed by re-scoring each round's element.
    # One forward pass per round; recorded separately from the design budget.
    hist = pd.read_csv(traj_csv)
    seqs = hist["sequence"].astype(str).tolist()
    rescored = []
    for i in range(0, len(seqs), 8):
        chunk = seqs[i:i + 8]
        preds = tools.predict_activity_batch(chunk, cargo_seq=spec.cargo_seq,
                                             batch_size=8)
        preds = np.asarray(preds)
        if preds.ndim == 1:
            preds = preds.reshape(1, -1)
        for row in preds:
            rescored.append(
                _per_target_from_predictions(
                    row, target_groups, background_indices, RATIO_EPSILON
                )
            )
    rescore_calls = int(tools.oracle_calls) - design_calls

    per_round = pd.DataFrame(
        {
            "round": [0] + hist["round"].tolist(),
            "score": [start_score] + hist["specificity"].tolist(),
            "aggregate_target_mean": [
                float(np.asarray(start_preds)[resolution["target_indices"]].mean())
            ] + hist["target_mean"].tolist(),
            "mean_B": [round0["mean_B"]] + [r["mean_B"] for r in rescored],
            "max_B": [round0["max_B"]] + [r["max_B"] for r in rescored],
            "min_T": [round0["min_T"]] + [r["min_T"] for r in rescored],
            "max_T": [round0["max_T"]] + [r["max_T"] for r in rescored],
            "balance": [round0["balance"]] + [r["balance"] for r in rescored],
        }
    )
    for name in target_groups:
        per_round[f"T[{name}]"] = (
            [round0["per_target_T"][name]] + [r["per_target_T"][name] for r in rescored]
        )
    per_round.to_csv(outdir / "per_round_targets.csv", index=False)

    # --- stall telemetry ---------------------------------------------------
    scores = per_round["score"].to_numpy(dtype=float)
    deltas = np.diff(scores)
    flat = deltas <= FLAT_EPS
    trailing = 0
    for f in flat[::-1]:
        if f:
            trailing += 1
        else:
            break

    # --- final readout on the peak element ---------------------------------
    peak_preds = tools.predict_activity(res["best_sequence"], cargo_seq=spec.cargo_seq)
    peak = _per_target_from_predictions(
        peak_preds, target_groups, background_indices, RATIO_EPSILON
    )
    # Cross-check against the value the shipped code reports for the same element.
    shipped_per_target = {k: float(v) for k, v in res.get("per_target_T", {}).items()}
    agreement = max(
        (abs(peak["per_target_T"][k] - v) for k, v in shipped_per_target.items()),
        default=float("nan"),
    )

    summary = {
        "arm": f"{args.level}_beta{args.beta}_s{args.start_index}",
        "level": args.level,
        "targets": targets,
        "beta_label": args.beta,
        "beta_value": None if hard_min else beta_value,
        "hard_min": hard_min,
        "rounds_requested": args.rounds,
        "rounds_run": int(res["num_iterations"]),
        "start_index": args.start_index,
        "start_provenance": provenance,
        "scaffold": spec.describe(),
        "timepoint": TIMEPOINT,
        "objective_mode": "log_gap",
        "ratio_epsilon": RATIO_EPSILON,
        "n_background_heads": int(len(background_indices)),
        "heads_per_target": {k: len(v) for k, v in target_groups.items()},
        # outcome metrics -- what beta did NOT optimize
        "min_T": peak["min_T"],
        "max_T": peak["max_T"],
        "balance": peak["balance"],
        "max_B": peak["max_B"],
        "mean_B": peak["mean_B"],
        "per_target_T": peak["per_target_T"],
        "per_target_gap": peak["gaps"],
        "weak_target": peak["weak_target"],
        # start-point reference
        "start_min_T": round0["min_T"],
        "start_max_T": round0["max_T"],
        "start_balance": round0["balance"],
        "start_max_B": round0["max_B"],
        "start_mean_B": round0["mean_B"],
        "start_per_target_T": round0["per_target_T"],
        "start_score": start_score,
        # the swept score -- recorded, never used to rank across arms
        "softmin_best_score": float(res["best_score"]),
        "softmin_final_round_score": float(res["final_round_score"]),
        # convergence / stall telemetry
        "peak_round": int(res["best_round"]),
        "n_flat_rounds": int(flat.sum()),
        "trailing_flat_rounds": int(trailing),
        "n_improving_rounds": int((~flat).sum()),
        "score_total_delta": float(scores[-1] - scores[0]),
        # accounting
        "oracle_calls_design": design_calls,
        "oracle_calls_expected": (
            CALLS_PER_BASE * len(start) * int(res["num_iterations"])
            + PEAK_RESCORE_CALLS
        ),
        "calls_per_round": CALLS_PER_BASE * len(start),
        "oracle_calls_rescoring": rescore_calls,
        "wall_s": round(wall_s, 1),
        "s_per_round": round(wall_s / max(int(res["num_iterations"]), 1), 1),
        # provenance / integrity
        "shipped_per_target_T": shipped_per_target,
        "shipped_vs_rescore_max_abs_diff": agreement,
        "dark_targets": res.get("dark_targets"),
        "targets_dropped": res.get("targets_dropped"),
        "best_sequence": res["best_sequence"],
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "peak_gpu_gb": (
            round(torch.cuda.max_memory_allocated() / 1e9, 2)
            if torch.cuda.is_available() else None
        ),
        "host": platform.node(),
        "slurm_job_id": __import__("os").environ.get("SLURM_JOB_ID"),
        "slurm_array_task_id": __import__("os").environ.get("SLURM_ARRAY_TASK_ID"),
    }

    # The design budget is a measured quantity; if it disagrees with
    # 600 x rounds the arm is not iso-compute with the others.
    if summary["oracle_calls_design"] != summary["oracle_calls_expected"]:
        summary["budget_warning"] = (
            f"measured {summary['oracle_calls_design']} design calls, expected "
            f"{summary['oracle_calls_expected']}"
        )

    (outdir / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    print(json.dumps({k: v for k, v in summary.items() if k != "best_sequence"},
                     indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
