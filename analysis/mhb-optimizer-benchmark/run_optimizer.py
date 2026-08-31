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

# Optimizer paths that build their own model input rather than going through
# predict_activity. They used to place element+cargo at the +1 unconditionally,
# so on --scaffold real they optimized under legacy placement and were scored
# under promoter-anchored placement. Both now read the scaffold through
# scaffold_layout / assemble_scaffolded_window; this set marks the paths whose
# construct is verified byte-for-byte before the run starts.
SELF_BUILT_INPUT_METHODS = frozenset(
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


def run_ledidi(tools, spec: ScaffoldSpec, start, cargo, outdir: Path,
               max_iter: int = 1000, early_stopping_iter: int = 300,
               target_specificity: float = 5.0) -> dict:
    from agenticcre.sdk.tools import decima_tools as _decima_tools
    from agenticcre.sdk.tools.ledidi_tools import ledidi_edit

    # ledidi_edit resolves its OWN ZebrafishDecimaTools through
    # get_tools_instance(). The OracleMeter and the ForwardPassCounter in main()
    # wrap a different instance, so without this the whole Ledidi arm reads as
    # zero oracle calls. get_tools_instance is a singleton keyed on the locus, so
    # pre-resolving it here returns the object ledidi_edit will use, and
    # _load_model() is the load it would do anyway -- no second copy on the GPU.
    led_tools = _decima_tools.get_tools_instance(
        insertion_site=spec.insertion_site_name)
    led_tools._load_model()
    led_fwd = ForwardPassCounter(led_tools.model)
    try:
        res = _ledidi_edit_call(
            ledidi_edit, spec, start, cargo, outdir, max_iter, early_stopping_iter,
            target_specificity)
    finally:
        led_fwd.uninstall()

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
        "placement": res.get("placement"),
        "optimizer_forward_rows": led_fwd.rows,
        "optimizer_forward_calls": led_fwd.calls,
        "hparams": {"max_iter": max_iter, "learning_rate": 0.1, "tau": 1.0,
                    "target_specificity": target_specificity,
                    "l": 0.00001, "batch_size": 1,
                    "early_stopping_iter": early_stopping_iter,
                    "eps": 0.01},
    }


def _ledidi_edit_call(ledidi_edit, spec: ScaffoldSpec, start, cargo, outdir: Path,
                      max_iter: int, early_stopping_iter: int,
                      target_specificity: float) -> dict:
    return ledidi_edit(
        sequence=start,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        max_iter=max_iter,
        learning_rate=0.1,        # >=1.0 NaNs on the 524 kb context
        tau=1.0,
        l=0.00001,                # tiny edit penalty (element-region only)
        # Ledidi minimises (out - y_bar)^2 and this wrapper's "out" is
        # -specificity, so this is the specificity it AIMS AT, not a ceiling it
        # approaches. Hardcoded at 1.0 until 2026-08-24, which is why every
        # Ledidi cell in the 2026-08-20 run landed at 0.97-1.00 with its loss
        # driven to ~4e-6. Set beyond anything reachable so the squared error is
        # monotone in specificity, i.e. an actual maximisation.
        target_specificity=target_specificity,
        batch_size=1,             # 524 kb backprop memory
        early_stopping_iter=early_stopping_iter,
        eps=0.01,
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        cargo_seq=cargo,
        # Pin the optimizer to the SAME locus this run scores at. ledidi_edit
        # resolves its own tools through the construct registry, whose default is
        # pIGLET14a; without this a legacy run is optimized at chr14 and scored
        # at chr4.
        insertion_site=spec.insertion_site_name,
        # And to the same PLACEMENT. ledidi_edit gets its tools from
        # get_tools_instance(), which resets minimal_promoter_seq to '' so state
        # cannot leak between tool calls; without this a real-scaffold run is
        # optimized element-at-TSS and scored promoter-anchored, 129 bp apart.
        minimal_promoter_seq=spec.minimal_promoter_seq,
        verbose=True,
        output_csv=str(outdir / "ledidi_history.csv"),
    )


# --- construct identity ------------------------------------------------------

def scored_construct(tools, spec: ScaffoldSpec, element: str) -> tuple[str, object]:
    """The exact window ``predict_activity`` scores for ``element``."""
    from agenticcre.tools.zebrafish_decima_tools import assemble_scaffolded_window
    return assemble_scaffolded_window(
        tools._get_full_sequence(), element, spec.minimal_promoter_seq,
        spec.cargo_seq, tools.tss_offset, tools.window_size,
    )


def _sha(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode()).hexdigest()


def _decode_column(col) -> str:
    """One one-hot column back to a base. An all-zero column is N, not A."""
    return "N" if float(col.sum()) == 0.0 else "ACGT"[int(col.argmax())]


def check_gradient_construct(tools, spec: ScaffoldSpec, element: str) -> dict:
    """Decode what ``_build_gradient_input`` builds and diff it against the scorer.

    FastSeqProp's gradient is taken through this tensor; its hard evaluation is
    taken through ``predict_activity``. Before the scaffold wiring the two were
    129 bp apart on the real reporter, so the arm measured the offset rather than
    the optimizer. This decodes the tensor back to DNA and compares bytes.
    """
    import torch
    from grelu.sequence.format import strings_to_one_hot
    from agenticcre.tools.zebrafish_decima_tools import scaffold_layout

    onehot = strings_to_one_hot(element, add_batch_axis=False).float()
    onehot = onehot.to(tools.device).unsqueeze(0)
    grad_input = tools._build_gradient_input(onehot, spec.cargo_seq)
    opt_onehot = grad_input[0, :4].detach().cpu()
    mask_opt = grad_input[0, 4].detach().cpu().numpy()

    scored, mask_scored = scored_construct(tools, spec, element)
    element_start, _, _ = scaffold_layout(
        len(element), spec.minimal_promoter_seq, spec.cargo_seq,
        tools.tss_offset, tools.window_size,
    )

    # Compare the ENCODED forms. Decoding first would be lossy: gReLU encodes N
    # as an all-zero column, so argmax returns 'A' and every genomic N in the
    # window reads as a false mismatch. chr4 (legacy) carries 200 of them.
    scored_onehot = strings_to_one_hot(scored, add_batch_axis=False).float().cpu()
    identical = bool(torch.equal(opt_onehot, scored_onehot))
    first_diff = None
    if not identical:
        diff_idx = (opt_onehot != scored_onehot).any(dim=0).nonzero().flatten()
        if len(diff_idx):
            i = int(diff_idx[0])
            first_diff = {
                "index": i,
                "optimized": _decode_column(opt_onehot[:, i]),
                "scored": _decode_column(scored_onehot[:, i]),
            }
    return {
        "path": "_build_gradient_input",
        "element_start": int(element_start),
        "start_construct_sha256": _sha(
            "".join(_decode_column(opt_onehot[:, i])
                    for i in range(opt_onehot.shape[1]))
        ),
        "scored_construct_sha256": _sha(scored),
        "constructs_identical": bool(identical),
        "masks_identical": bool(np.array_equal(mask_opt, mask_scored)),
        "first_difference": first_diff,
        "n_differences": (
            0 if identical
            else int((opt_onehot != scored_onehot).any(dim=0).sum())
        ),
    }


def check_ledidi_construct(tools, spec: ScaffoldSpec, element: str,
                           placement: dict | None) -> dict:
    """Compare the construct ``ledidi_edit`` REPORTS building against ours.

    ``ledidi_edit`` resolves its own tools instance, so this also cross-checks the
    locus: the hash covers the whole window, and two loci give two windows.
    """
    from agenticcre.tools.zebrafish_decima_tools import scaffold_layout

    scored, _ = scored_construct(tools, spec, element)
    expected = _sha(scored)
    if not placement:
        return {"path": "ledidi_edit", "constructs_identical": False,
                "error": "ledidi_edit returned no placement block"}
    reported = placement.get("start_construct_sha256")
    expected_start, _, _ = scaffold_layout(
        len(element), spec.minimal_promoter_seq, spec.cargo_seq,
        tools.tss_offset, tools.window_size,
    )
    reported_start = placement.get("element_start")
    return {
        "path": "ledidi_edit",
        "element_start": reported_start,
        "expected_element_start": int(expected_start),
        "element_start_identical": bool(reported_start == expected_start),
        "start_construct_sha256": reported,
        "scored_construct_sha256": expected,
        "constructs_identical": bool(
            reported == expected and reported_start == expected_start
        ),
        "optimizer_locus": placement.get("locus"),
        "scorer_locus": f"chr{tools.chrom}:{tools.tss_start}",
        "loci_identical": bool(
            placement.get("locus") == f"chr{tools.chrom}:{tools.tss_start}"
        ),
        "promoter_anchored": placement.get("promoter_anchored"),
        "minimal_promoter_bp": placement.get("minimal_promoter_bp"),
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
    ap.add_argument("--sa-proposals", type=int, default=1,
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
    # Ledidi's own budget. Defaults reproduce the frozen run exactly; they exist
    # so the dry-run gate can spend minutes instead of the full schedule.
    ap.add_argument("--ledidi-target-spec", type=float, default=5.0,
                    dest="ledidi_target_spec",
                    help="specificity setpoint Ledidi aims at; must exceed the "
                         "reachable maximum or the arm is capped there")
    ap.add_argument("--ledidi-max-iter", type=int, default=1000)
    ap.add_argument("--ledidi-early-stop", type=int, default=300)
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

    # The gradient paths build their own model input. Prove it is the SAME
    # construct this script scores, before spending the budget. FastSeqProp can
    # be checked up front; Ledidi reports its placement and is checked after.
    construct_check = None
    if args.method.startswith("fastseqprop"):
        construct_check = check_gradient_construct(tools, spec, start)
        print(f"construct identity [{construct_check['path']}]: "
              f"element_start={construct_check['element_start']} "
              f"identical={construct_check['constructs_identical']} "
              f"masks_identical={construct_check['masks_identical']}")
        print(f"  start sha256     {construct_check['start_construct_sha256']}")
        print(f"  scored    sha256 {construct_check['scored_construct_sha256']}")
        if not (construct_check["constructs_identical"]
                and construct_check["masks_identical"]):
            raise RuntimeError(
                "the construct handed to the optimizer is not the construct this "
                f"script scores: {construct_check}"
            )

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
            result = run_ledidi(
                tools, spec, start, cargo, outdir,
                max_iter=args.ledidi_max_iter,
                early_stopping_iter=args.ledidi_early_stop,
                target_specificity=args.ledidi_target_spec,
            )
    elapsed = time.time() - t0

    if args.method == "ledidi":
        construct_check = check_ledidi_construct(
            tools, spec, start, result.get("placement")
        )
        print(f"construct identity [{construct_check['path']}]: "
              f"element_start={construct_check.get('element_start')} "
              f"identical={construct_check['constructs_identical']} "
              f"loci_identical={construct_check.get('loci_identical')}")
        print(f"  start sha256     {construct_check.get('start_construct_sha256')}")
        print(f"  scored    sha256 {construct_check.get('scored_construct_sha256')}")
        if not construct_check["constructs_identical"]:
            raise RuntimeError(
                "ledidi optimized a different construct than this script scores: "
                f"{construct_check}"
            )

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
            # 0 == 0 is not agreement. ledidi_edit resolves its own tools
            # instance, so neither counter here observes it and both read 0;
            # reporting `true` would launder two empty sets as a passing check.
            "counters_agree": (
                None if calls_meter == 0 and calls_counter == 0
                else bool(calls_meter == calls_counter)
            ),
            "model_forward_rows": fwd_rows_opt,
            "model_forward_invocations": fwd_calls_opt,
            "forward_rows_match_oracle_calls": (
                None if fwd_rows_opt == 0 and calls_meter == 0
                else bool(fwd_rows_opt == calls_meter)
            ),
            "analytic_reference": (
                args.budget if args.method not in GRADIENT_METHODS else None
            ),
            "measured_minus_analytic": (
                calls_meter - args.budget if args.method not in GRADIENT_METHODS else None
            ),
            "total_including_posthoc_scoring": int(tools.oracle_calls),
            # What the counters observe, stated rather than implied.
            #   discrete arms: every scored sequence goes through predict_activity,
            #     so meter == counter == model.forward rows == the budget.
            #   fastseqprop: only the periodic HARD evaluations go through
            #     predict_activity. The gradient steps are extra model.forward
            #     rows the meter never sees, which is why forward_rows > meter and
            #     why this arm is off the iso-compute axis.
            #   ledidi: none of its work goes through predict_activity at all, so
            #     the meter reads 0 by construction. Its spend is recorded as
            #     optimizer_forward_rows, measured on the instance it actually uses.
            "meter_observes_optimizer": args.method not in GRADIENT_METHODS,
            "optimizer_forward_rows": result.get("optimizer_forward_rows"),
            "optimizer_forward_invocations": result.get("optimizer_forward_calls"),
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
        # Every path now resolves its placement through scaffold_layout /
        # assemble_scaffolded_window. For the three that build their own model
        # input, construct_identity is the byte-level proof rather than a claim.
        "scaffold_aware_optimizer": True,
        "builds_own_model_input": args.method in SELF_BUILT_INPUT_METHODS,
        "construct_identity": construct_check,
        "elapsed_s": elapsed,
        # Per-call wall time is only meaningful where the measured calls ARE the
        # spend. A gradient arm's four hard evaluations are not its work, so
        # dividing by them yields a per-call cost that describes nothing and an
        # extrapolation to 60k that is pure fiction (104 h for a 25 s run).
        "wall_s_per_oracle_call": (
            (elapsed / calls_meter)
            if calls_meter and args.method not in GRADIENT_METHODS else None
        ),
        "extrapolated_s_at_60k": (
            (elapsed / calls_meter) * MATCHED_BUDGET
            if calls_meter and args.method not in GRADIENT_METHODS else None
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
    if args.method in GRADIENT_METHODS:
        why = (
            "ledidi resolves its own tools instance, so the harness meters see "
            "none of its work"
            if args.method == "ledidi"
            else "hard evaluations only -- gradient steps do not go through "
                 "predict_activity"
        )
        print(f"measured oracle calls: meter={calls_meter} counter={calls_counter} "
              f"({why})")
        print(f"model.forward rows: harness-instrumented={fwd_rows_opt} "
              f"optimizer-instrumented={result.get('optimizer_forward_rows')}")
        print("this arm is OFF the iso-compute axis: a gradient step is not a "
              "forward-pass equivalent, so --budget does not apply and no "
              "60k extrapolation is reported")
    else:
        print(f"measured oracle calls: meter={calls_meter} counter={calls_counter} "
              f"forward_rows={fwd_rows_opt}  (requested {args.budget})")
    print(f"celltype vector: {panel['n_celltypes']} entries")
    rung_txt = "  ".join(
        f"{k}={'--' if v is None else format(v, '.4f')}" for k, v in rungs.items()
    )
    print(f"ladder rungs (best-so-far): {rung_txt}")
    if summary["extrapolated_s_at_60k"] is not None:
        print(f"elapsed {elapsed:.0f}s -> "
              f"{summary['extrapolated_s_at_60k'] / 3600:.2f} h extrapolated at 60k")
    else:
        print(f"elapsed {elapsed:.0f}s")
    print(f"wrote {outdir / 'summary.json'}")
    print("=" * 72 + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
