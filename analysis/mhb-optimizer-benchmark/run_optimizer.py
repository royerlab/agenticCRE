#!/usr/bin/env python3
"""Run ONE optimizer arm of the SI-3 replication (5 starts x 5 optimizers).

Methods: ``ism`` | ``sa`` | ``adalead`` | ``fastseqprop_ste`` |
``fastseqprop_gumbel`` | ``ledidi``.

Every arm reads the same start sequence, the same scaffold and the same
Zebrahub DanioDecima oracle, so a difference between arms is attributable to the
optimizer. Final scores are hard-sequence ``log_gap`` evals (eps=0.1).

Three things this script MEASURES rather than derives:

* **Oracle calls.** Every sequence that reaches the model is counted at the
  ``predict_activity`` boundary (``OracleMeter``) and, independently, at
  ``model.forward`` (``ForwardPassCounter``). The published AdaLead 60k point was
  computed analytically and "excludes offspring ... and is slightly flattered";
  nothing here is computed that way.
* **The trajectory.** Logged against cumulative measured calls, so the ladder
  rungs 1,800 / 7,800 / 19,800 / 60,000 are all readable from one 60k run.
* **The per-celltype prediction vector**, for the best and the final sequence,
  with the cell-type labels recorded in order.

    python run_optimizer.py --method ism --scaffold real \
        --start-fasta sequences/si3_start_sequences.fasta --start-index 0 \
        --budget 60000 --outdir outputs/ism_s0

Backward compatibility: with no ``--scaffold`` / ``--start-fasta`` flags the
defaults are ``legacy`` + the seed42 start, which reproduces the pre-2026-08-12
behaviour of this file exactly.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

# Use THIS worktree's agenticcre, regardless of where the editable install points.
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(HERE))

from si3_config import (                                          # noqa: E402
    CHECKPOINT_DIR,
    ISM_CALLS_PER_ROUND,
    LADDER_RUNGS,
    MATCHED_BUDGET,
    RATIO_EPSILON,
    TARGET_CELLTYPE,
    TIMEPOINT,
    TSS_OFFSET,
    WINDOW_SIZE,
    ForwardPassCounter,
    OracleMeter,
    ScaffoldSpec,
    load_start_sequence,
    resolve_scaffold,
)

# Optimizers whose spend is a gradient-step count, not a forward-pass count.
# Section 5 of the design spec: a gradient step is not a forward-pass
# equivalent, so these arms are plotted separately and never on the iso-compute
# axis. --budget does not apply to them.
GRADIENT_METHODS = frozenset({"fastseqprop_ste", "fastseqprop_gumbel", "ledidi"})

# Optimizer paths that build their own model input and do NOT read
# tools.minimal_promoter_seq (_build_gradient_input / Ledidi's _build_model_mask
# both place element+cargo at the +1). On the real scaffold these optimize under
# legacy placement and are then scored under promoter-anchored placement.
SCAFFOLD_UNAWARE_METHODS = frozenset(
    {"fastseqprop_ste", "fastseqprop_gumbel", "ledidi"}
)


def _make_tools(spec: ScaffoldSpec):
    """Build the oracle at the scaffold's locus, with its minimal promoter set."""
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR,
        genome="GRCz11",
        tss_location=(spec.chromosome, spec.tss_start),
        window_size=WINDOW_SIZE,
        tss_offset=TSS_OFFSET,
        device="cuda",
    )
    # predict_activity / predict_activity_batch read this as the per-instance
    # default, so the ISM / SA / AdaLead paths inherit the scaffold.
    tools.minimal_promoter_seq = spec.minimal_promoter_seq
    return tools


# --- per-method FastSeqProp hyperparameter blocks ---------------------------
# STE values are FROZEN: they match the seed42/MHB@16hpf/log_gap benchmark run.
# Gumbel is a SEPARATE block so it can be tuned independently (STE HPs are a
# known-bad starting point for Gumbel -- never reuse STE HPs for Gumbel).
_STE_HPARAMS = {
    "max_iterations": 500,
    "learning_rate": 0.01,
    "temperature": 1.0,
    "temperature_anneal": 0.995,
    "entropy_weight": 0.01,
    "eval_every": 10,
    "early_stopping_patience": 50,
    "logit_normalization": True,
    "use_gumbel": False,
}
_GUMBEL_HPARAMS = {
    "max_iterations": 500,
    "learning_rate": 0.01,
    "temperature": 1.0,
    "temperature_anneal": 0.995,
    "entropy_weight": 0.01,
    "eval_every": 10,
    "early_stopping_patience": 50,
    "logit_normalization": True,
    "use_gumbel": True,
}
# Only these keys may be overridden from the CLI.
_ALLOWED_OVERRIDE_KEYS = frozenset(
    {
        "learning_rate",
        "temperature",
        "temperature_anneal",
        "entropy_weight",
        "max_iterations",
        "early_stopping_patience",
    }
)


def _fsp_hparams(method: str, overrides: dict | None = None) -> dict:
    """Return the per-method FastSeqProp kwargs for optimize_sequence_gradient.

    ``method`` selects the frozen STE block or the separate Gumbel block.
    ``overrides`` updates the returned dict for ALLOWED keys only; an unknown
    key raises ValueError. The base blocks are never mutated (a copy is made).
    """
    if method == "fastseqprop_ste":
        hparams = dict(_STE_HPARAMS)
    elif method == "fastseqprop_gumbel":
        hparams = dict(_GUMBEL_HPARAMS)
    else:
        raise ValueError(f"unknown FastSeqProp method: {method!r}")

    for key, value in (overrides or {}).items():
        if key not in _ALLOWED_OVERRIDE_KEYS:
            raise ValueError(
                f"unknown override key {key!r}; allowed: {sorted(_ALLOWED_OVERRIDE_KEYS)}"
            )
        hparams[key] = value
    return hparams


# --- per-method drivers ------------------------------------------------------

def run_ism(tools, start, cargo, outdir: Path, budget: int, seed: int) -> dict:
    """Greedy ISM. Deterministic given the start, so ``seed`` is unused.

    ``budget`` is spent as ``budget / 600`` rounds of 200 positions x 3 alternate
    bases. Early stopping is disabled: ISM was still improving at round 100 in
    the original run, so every ISM number is a lower bound and the arm must spend
    its whole budget rather than stop on a patience heuristic.
    """
    if budget % ISM_CALLS_PER_ROUND != 0:
        raise ValueError(
            f"--budget {budget} is not a multiple of {ISM_CALLS_PER_ROUND} "
            "(ISM spends 200 positions x 3 bases per round)"
        )
    rounds = budget // ISM_CALLS_PER_ROUND
    res = tools.optimize_sequence(
        start_sequence=start,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=cargo,
        max_iterations=rounds,
        early_stopping_patience=rounds + 1,   # never fires; see docstring
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        output_csv=str(outdir / "trajectory_rounds.csv"),
        verbose=True,
    )
    return {
        "best_sequence": res["best_sequence"],
        "final_sequence": res["best_sequence"],   # greedy: current IS best
        "reported_best_score": float(res["best_score"]),
        "n_steps": int(res["num_iterations"]),
        "step_kind": "ism_round",
        "hparams": {"rounds": rounds, "early_stopping": "disabled"},
    }


def run_sa(tools, start, cargo, outdir: Path, budget: int, seed: int,
           proposals_per_step: int = 8) -> dict:
    """Simulated annealing. Spends ``proposals_per_step`` calls per step."""
    if budget % proposals_per_step != 0:
        raise ValueError(
            f"--budget {budget} is not a multiple of --sa-proposals "
            f"{proposals_per_step}"
        )
    steps = budget // proposals_per_step
    res = tools.optimize_sequence_sa(
        start_sequence=start,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=cargo,
        max_iterations=steps,
        proposals_per_step=proposals_per_step,
        mutations_per_step=3,
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        temp_init=1.0,
        temp_exponent=0.5,
        output_csv=str(outdir / "trajectory_rounds.csv"),
        verbose=True,
        seed=seed,
    )
    return {
        "best_sequence": res["best_sequence"],
        "final_sequence": res.get("final_sequence", res["best_sequence"]),
        "reported_best_score": float(res["best_score"]),
        "n_steps": int(res.get("num_iterations", steps)),
        "step_kind": "sa_step",
        "hparams": {"steps": steps, "proposals_per_step": proposals_per_step,
                    "mutations_per_step": 3, "temp_init": 1.0,
                    "temp_exponent": 0.5},
    }


def run_adalead(tools, start, cargo, outdir: Path, budget: int, seed: int,
                n_population: int = 8) -> dict:
    """AdaLead with the greedy rollout and the adaptive parent threshold.

    The rollout makes the spend data dependent, so ``max_oracle_calls`` caps it
    exactly; the loop stops mid-generation when the next batch would exceed it.
    """
    res = tools.optimize_sequence_adalead(
        start_sequence=start,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=cargo,
        n_population=n_population,
        n_generations=100_000,          # unbounded; the budget cap stops it
        mutations_per_offspring=3,
        recombination_rate=0.1,
        kappa=0.05,
        rollout=True,
        max_rollout_depth=20,
        max_oracle_calls=budget,
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        output_csv=str(outdir / "trajectory_rounds.csv"),
        verbose=True,
        seed=seed,
    )
    return {
        "best_sequence": res["best_sequence"],
        "final_sequence": res["best_sequence"],
        "reported_best_score": float(res["best_score"]),
        "n_steps": int(res.get("num_generations", -1)),
        "step_kind": "adalead_generation",
        "reported_oracle_calls": int(res.get("oracle_calls", -1)),
        "hparams": {"n_population": n_population, "kappa": 0.05,
                    "rollout": True, "max_rollout_depth": 20,
                    "mutations_per_offspring": 3, "recombination_rate": 0.1,
                    "max_oracle_calls": budget},
    }


def run_fastseqprop(tools, method: str, start, cargo, outdir: Path,
                    overrides: dict | None = None) -> dict:
    hparams = _fsp_hparams(method, overrides)
    res = tools.optimize_sequence_gradient(
        start_sequence=start,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=cargo,
        objective_mode="log_gap",
        output_csv=str(outdir / "trajectory_rounds.csv"),
        verbose=True,
        ratio_epsilon=RATIO_EPSILON,
        **hparams,
    )
    return {
        "best_sequence": res["best_sequence"],
        "final_sequence": res["best_sequence"],
        "reported_best_score": float(res["best_score"]),
        "n_steps": int(res.get("num_iterations", -1)),
        "step_kind": "gradient_step",
        "hparams": hparams,
    }


def run_ledidi(tools, spec: ScaffoldSpec, start, cargo, outdir: Path) -> dict:
    from agenticcre.sdk.tools.ledidi_tools import ledidi_edit
    res = ledidi_edit(
        sequence=start,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        max_iter=1000,
        learning_rate=0.1,        # >=1.0 NaNs on the 524 kb context
        tau=1.0,
        l=0.00001,                # tiny edit penalty (element-region only)
        batch_size=1,             # 524 kb backprop memory
        early_stopping_iter=300,
        eps=0.01,
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        cargo_seq=cargo,
        # Pin the optimizer to the SAME locus this run scores at. ledidi_edit
        # resolves its own tools through the construct registry, whose default is
        # pIGLET14a; without this a legacy run is optimized at chr14 and scored
        # at chr4.
        insertion_site=spec.insertion_site_name,
        verbose=True,
        output_csv=str(outdir / "ledidi_history.csv"),
    )
    if "error" in res:
        raise RuntimeError(f"ledidi_edit failed: {res['error']}")
    edited = res["edited_sequence"]
    return {
        "best_sequence": edited,
        "final_sequence": edited,
        "reported_best_score": float(res.get("final_score", float("nan"))),
        "n_steps": int(res.get("iterations", -1)),
        "step_kind": "gradient_step",
        "num_edits": int(res.get("num_edits", 0)),
        "hparams": {"max_iter": 1000, "learning_rate": 0.1, "tau": 1.0,
                    "l": 0.00001, "batch_size": 1, "early_stopping_iter": 300,
                    "eps": 0.01},
    }


# --- per-celltype readout ----------------------------------------------------

def celltype_panel(tools, target_tasks, background_tasks) -> dict:
    """Ordered cell-type panel at the run's timepoint. Order is recorded, not implied."""
    ct_col = next(
        c for c in ("zebrafish_anatomy_ontology_class_fine", "identity.super", "cell_type")
        if c in tools.task_df.columns
    )
    order = np.concatenate([target_tasks.index.values, background_tasks.index.values])
    order = np.sort(order)
    labels = [str(tools.task_df.loc[i, ct_col]) for i in order]
    is_target = [bool(i in set(target_tasks.index.values)) for i in order]
    return {
        "celltype_column": ct_col,
        "task_indices": [int(i) for i in order],
        "celltypes": labels,
        "is_target": is_target,
        "n_celltypes": int(len(order)),
        "n_tasks_all_timepoints": int(len(tools.task_df)),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--method", required=True,
        choices=["ism", "sa", "adalead", "fastseqprop_ste",
                 "fastseqprop_gumbel", "ledidi"],
    )
    ap.add_argument("--outdir", required=True)
    ap.add_argument(
        "--scaffold", choices=["legacy", "real"], default="legacy",
        help="legacy = EBFP at chr4:29480218, no minimal promoter (pre-2026-08 "
             "behaviour). real = pIGLET14a + beta-globin minP + mNeonGreen, "
             "resolved through the construct registry.",
    )
    ap.add_argument(
        "--start-fasta", type=str, default=None,
        help="FASTA of shared start sequences. Omit to use the legacy seed42 start.",
    )
    ap.add_argument("--start-index", type=int, default=0,
                    help="0-based index into --start-fasta.")
    ap.add_argument("--budget", type=int, default=MATCHED_BUDGET,
                    help="Target MEASURED oracle calls (discrete methods only).")
    ap.add_argument("--seed", type=int, default=None,
                    help="Optimizer RNG seed. Default: the start index.")
    ap.add_argument("--sa-proposals", type=int, default=8,
                    help="SA proposals per step (8 keeps SA on the 600-call ladder).")
    ap.add_argument("--adalead-population", type=int, default=8)
    # Optional FastSeqProp hparam overrides. Default None => omit from the
    # overrides dict so no-flag behavior is byte-identical to the frozen run.
    ap.add_argument("--lr", type=float, default=None, dest="learning_rate")
    ap.add_argument("--temperature", type=float, default=None)
    ap.add_argument("--temp-anneal", type=float, default=None, dest="temperature_anneal")
    ap.add_argument("--entropy-weight", type=float, default=None, dest="entropy_weight")
    ap.add_argument("--max-iter", type=int, default=None, dest="max_iterations")
    ap.add_argument("--patience", type=int, default=None, dest="early_stopping_patience")
    ap.add_argument("--tag", type=str, default=None, help="free-text label recorded in summary.json")
    args = ap.parse_args(argv)

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    seed = args.start_index if args.seed is None else args.seed

    # --- 1. resolve the scaffold THROUGH THE REGISTRY and print what it is ---
    spec = resolve_scaffold(args.scaffold)
    cargo = spec.cargo_seq
    print("=" * 72)
    print("RESOLVED SCAFFOLD (construct registry, not local constants)")
    for k, v in spec.describe().items():
        print(f"  {k:24s} {v}")
    print("=" * 72)
    if args.scaffold == "real" and args.method in SCAFFOLD_UNAWARE_METHODS:
        print(
            f"!! WARNING: '{args.method}' builds its own model input and does NOT "
            "read tools.minimal_promoter_seq. It OPTIMIZES under legacy "
            "element-at-TSS placement while this script SCORES under "
            "promoter-anchored placement. The two differ."
        )

    # --- 2. start sequence ---
    start_fasta = Path(args.start_fasta) if args.start_fasta else None
    start, start_provenance = load_start_sequence(start_fasta, args.start_index)
    print(f"start sequence: {start_provenance}")

    # --- 3. oracle, task panel, meters ---
    tools = _make_tools(spec)
    tools._load_model()
    target_tasks, background_tasks = tools.filter_celltypes(TARGET_CELLTYPE, TIMEPOINT)
    if len(target_tasks) == 0:
        raise RuntimeError(f"no tasks for {TARGET_CELLTYPE} at {TIMEPOINT}")
    target_idx = target_tasks.index.values
    background_idx = background_tasks.index.values
    panel = celltype_panel(tools, target_tasks, background_tasks)
    print(f"celltype panel at {TIMEPOINT}: {panel['n_celltypes']} heads "
          f"({len(target_idx)} target + {len(background_idx)} background) "
          f"of {panel['n_tasks_all_timepoints']} tasks total")

    fwd = ForwardPassCounter(tools.model)
    meter = OracleMeter(
        tools=tools, target_indices=target_idx, background_indices=background_idx,
        objective_mode="log_gap", ratio_epsilon=RATIO_EPSILON,
    )
    tools.reset_oracle_calls()

    # --- 4. run ---
    t0 = time.time()
    with meter:
        if args.method == "ism":
            result = run_ism(tools, start, cargo, outdir, args.budget, seed)
        elif args.method == "sa":
            result = run_sa(tools, start, cargo, outdir, args.budget, seed,
                            proposals_per_step=args.sa_proposals)
        elif args.method == "adalead":
            result = run_adalead(tools, start, cargo, outdir, args.budget, seed,
                                 n_population=args.adalead_population)
        elif args.method.startswith("fastseqprop"):
            overrides = {
                key: getattr(args, key)
                for key in (
                    "learning_rate", "temperature", "temperature_anneal",
                    "entropy_weight", "max_iterations", "early_stopping_patience",
                )
                if getattr(args, key) is not None
            }
            result = run_fastseqprop(tools, args.method, start, cargo, outdir, overrides)
        else:
            result = run_ledidi(tools, spec, start, cargo, outdir)
    elapsed = time.time() - t0

    # Snapshot the measured spend BEFORE the post-hoc scoring below, which would
    # otherwise inflate it.
    calls_meter = meter.n_calls
    calls_counter = int(tools.oracle_calls)
    fwd_rows_opt, fwd_calls_opt = fwd.rows, fwd.calls

    # --- 5. trajectory keyed on cumulative MEASURED calls ---
    traj = meter.trajectory_frame()
    traj_path = outdir / "trajectory_by_oracle_calls.csv"
    traj.to_csv(traj_path, index=False)
    rungs = {str(r): meter.score_at_rung(r) for r in LADDER_RUNGS}

    # --- 6. per-celltype prediction vectors, best and final ---
    def score_one(seq):
        preds = np.asarray(tools.predict_activity(seq, cargo_seq=cargo))
        score, tmean, bmean = tools._compute_objective(
            preds, target_idx, background_idx,
            objective_mode="log_gap", ratio_epsilon=RATIO_EPSILON,
        )
        return {
            "sequence": seq,
            "log_gap": float(score),
            "target_mean": float(tmean),
            "background_mean": float(bmean),
            "celltype_predictions": [float(preds[i]) for i in panel["task_indices"]],
            "all_task_predictions": [float(x) for x in preds],
        }

    best_seq = result["best_sequence"]
    final_seq = result["final_sequence"]
    best_eval = score_one(best_seq)
    final_eval = best_eval if final_seq == best_seq else score_one(final_seq)

    # The best sequence the METER saw, independent of what the optimizer reported.
    meter_best = {
        "log_gap": (None if meter.best_score == float("-inf") else meter.best_score),
        "call_index": meter.best_call_index,
        "matches_reported_best": bool(meter.best_sequence == best_seq),
    }

    summary = {
        "method": args.method,
        "tag": args.tag,
        "scaffold": spec.describe(),
        "start": {"provenance": start_provenance, "index": args.start_index,
                  "sequence": start, "length": len(start)},
        "seed": seed,
        "target_celltype": TARGET_CELLTYPE,
        "timepoint": TIMEPOINT,
        "objective_mode": "log_gap",
        "ratio_epsilon": RATIO_EPSILON,
        "budget_requested": (None if args.method in GRADIENT_METHODS else args.budget),
        "budget_kind": ("gradient_step" if args.method in GRADIENT_METHODS
                        else "measured_oracle_call"),
        "oracle_calls": {
            "measured_meter": calls_meter,
            "measured_counter": calls_counter,
            "counters_agree": bool(calls_meter == calls_counter),
            "model_forward_rows": fwd_rows_opt,
            "model_forward_invocations": fwd_calls_opt,
            "forward_rows_match_oracle_calls": bool(fwd_rows_opt == calls_meter),
            "analytic_reference": (
                args.budget if args.method not in GRADIENT_METHODS else None
            ),
            "measured_minus_analytic": (
                calls_meter - args.budget if args.method not in GRADIENT_METHODS else None
            ),
            "total_including_posthoc_scoring": int(tools.oracle_calls),
        },
        "ladder_rungs_best_so_far": rungs,
        "n_steps": result["n_steps"],
        "step_kind": result["step_kind"],
        "hparams": result["hparams"],
        "reported_best_score": result["reported_best_score"],
        "meter_best": meter_best,
        "best": best_eval,
        "final": final_eval,
        "celltype_panel": panel,
        "scaffold_aware_optimizer": args.method not in SCAFFOLD_UNAWARE_METHODS,
        "elapsed_s": elapsed,
        "wall_s_per_oracle_call": (elapsed / calls_meter) if calls_meter else None,
        "extrapolated_s_at_60k": (
            (elapsed / calls_meter) * MATCHED_BUDGET if calls_meter else None
        ),
        "trajectory_csv": str(traj_path),
    }
    if "reported_oracle_calls" in result:
        summary["oracle_calls"]["optimizer_reported"] = result["reported_oracle_calls"]
    if "num_edits" in result:
        summary["num_edits"] = result["num_edits"]

    (outdir / "summary.json").write_text(json.dumps(summary, indent=2))
    fwd.uninstall()

    print("\n" + "=" * 72)
    print(f"[{args.method}/{args.scaffold}/start{args.start_index}] "
          f"log_gap={best_eval['log_gap']:.4f} "
          f"(T={best_eval['target_mean']:.4f} B={best_eval['background_mean']:.4f})")
    print(f"measured oracle calls: meter={calls_meter} counter={calls_counter} "
          f"forward_rows={fwd_rows_opt}  (requested {args.budget})")
    print(f"celltype vector: {panel['n_celltypes']} entries")
    rung_txt = "  ".join(
        f"{k}={'--' if v is None else format(v, '.4f')}" for k, v in rungs.items()
    )
    print(f"ladder rungs (best-so-far): {rung_txt}")
    print(f"elapsed {elapsed:.0f}s -> {60_000 / max(calls_meter, 1) * elapsed / 3600:.2f} h "
          f"extrapolated at 60k")
    print(f"wrote {outdir / 'summary.json'}")
    print("=" * 72 + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
