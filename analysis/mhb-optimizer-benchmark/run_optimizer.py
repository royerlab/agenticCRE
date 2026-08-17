#!/usr/bin/env python3
"""Run ONE optimizer on the matched MHB@16hpf log_gap benchmark (seed42).

Methods: ``fastseqprop_ste`` | ``fastseqprop_gumbel`` | ``ledidi``.

Every method consumes the *identical* seed42 start sequence + EBFP cargo + chr4
locus + Zebrahub DanioDecima oracle as the existing ISM/SA/AdaLead seed42
trajectories, so the results are directly comparable. Final scores are hard-
sequence ``log_gap`` evals (ε=0.1) at the matched locus.

    python run_optimizer.py --method ledidi --outdir outputs/ledidi
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

# Use THIS worktree's agenticcre (the Ledidi log_gap + cargo changes), regardless
# of where the editable install points.
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "src"))

# --- matched configuration (identical to the seed42 ISM/SA/AdaLead benchmark) ---
CHECKPOINT_DIR = (
    "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/"
    "decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"
)
SEED42_CONFIG = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-auto-design/"
    "auto_design/benchmark/seed42_mhb/config_ism.json"
)
TARGET_CELLTYPE = "midbrain hindbrain boundary"
TIMEPOINT = "16hpf"
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840
WINDOW_SIZE = 524288
RATIO_EPSILON = 0.1


def _load_start_sequence() -> str:
    """The exact seed42 start string the existing ISM/SA/AdaLead runs used."""
    seq = json.loads(SEED42_CONFIG.read_text())["start_sequence"]
    assert len(seq) == 200, f"unexpected start length {len(seq)} (expected 200)"
    return seq


def _ebfp_cargo() -> str:
    from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ
    return EBFP_CARGO_SEQ


def _make_tools():
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    return ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR,
        genome="GRCz11",
        tss_location=(CHROMOSOME, TSS_START),
        window_size=WINDOW_SIZE,
        tss_offset=TSS_OFFSET,
        device="cuda",
    )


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


def run_fastseqprop(method: str, outdir: Path, overrides: dict | None = None) -> dict:
    tools = _make_tools()
    start = _load_start_sequence()
    cargo = _ebfp_cargo()
    hparams = _fsp_hparams(method, overrides)
    res = tools.optimize_sequence_gradient(
        start_sequence=start,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        cargo_seq=cargo,
        objective_mode="log_gap",
        output_csv=str(outdir / "trajectory.csv"),
        verbose=True,
        ratio_epsilon=RATIO_EPSILON,
        **hparams,
    )
    return {
        "best_score": float(res["best_score"]),
        "best_step": int(res.get("best_step", -1)),
        "target_mean": float(res["target_mean"]),
        "background_mean": float(res["background_mean"]),
        "best_sequence": res["best_sequence"],
        "num_eval_steps": int(res.get("num_iterations", -1)),
        "wall_time_s": float(res.get("wall_time", 0.0)),
        "start_sequence": start,
        "hparams": hparams,
    }


def run_ledidi(outdir: Path) -> dict:
    from agenticcre.sdk.tools.ledidi_tools import ledidi_edit
    tools = _make_tools()
    start = _load_start_sequence()
    cargo = _ebfp_cargo()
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
        # Pin the optimizer to the SAME locus this function scores at below.
        # ledidi_edit resolves its tools through the construct registry, whose
        # default is pIGLET14a (chr14) since PR #218, while _make_tools() above
        # pins chr4. Without this the sequence is optimized at chr14 and scored
        # at chr4. MHB_default IS ("4", 29480218) -- see CHROMOSOME/TSS_START.
        insertion_site="MHB_default",
        verbose=True,
        output_csv=str(outdir / "ledidi_history.csv"),
    )
    if "error" in res:
        raise RuntimeError(f"ledidi_edit failed: {res['error']}")
    edited = res["edited_sequence"]
    # Authoritative final score: hard-sequence log_gap WITH cargo, via the same
    # path ISM/SA/AdaLead/FastSeqProp use.
    target_tasks, bg_tasks = tools.filter_celltypes(
        target_celltype=TARGET_CELLTYPE, timepoint=TIMEPOINT
    )
    preds = tools.predict_activity(edited, cargo_seq=cargo)
    score, tmean, bmean = tools._compute_objective(
        preds, target_tasks.index.values, bg_tasks.index.values,
        objective_mode="log_gap", ratio_epsilon=RATIO_EPSILON,
    )
    return {
        "best_score": float(score),
        "target_mean": float(tmean),
        "background_mean": float(bmean),
        "best_sequence": edited,
        "num_edits": int(res.get("num_edits", 0)),
        "start_sequence": start,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--method", required=True,
        choices=["fastseqprop_ste", "fastseqprop_gumbel", "ledidi"],
    )
    ap.add_argument("--outdir", required=True)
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

    # Build overrides from only the flags the user actually passed (non-None).
    overrides = {
        key: getattr(args, key)
        for key in (
            "learning_rate",
            "temperature",
            "temperature_anneal",
            "entropy_weight",
            "max_iterations",
            "early_stopping_patience",
        )
        if getattr(args, key) is not None
    }

    t0 = time.time()
    if args.method.startswith("fastseqprop"):
        summary = run_fastseqprop(args.method, outdir, overrides)
    else:
        summary = run_ledidi(outdir)

    summary.update(
        method=args.method,
        target_celltype=TARGET_CELLTYPE,
        timepoint=TIMEPOINT,
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        seed=42,
        elapsed_s=time.time() - t0,
        tag=args.tag,
    )
    (outdir / "summary.json").write_text(json.dumps(summary, indent=2))
    print(
        f"[{args.method}] final log_gap={summary['best_score']:.4f} "
        f"(T={summary['target_mean']:.4f} B={summary['background_mean']:.4f}) "
        f"elapsed={summary['elapsed_s']:.0f}s -> {outdir/'summary.json'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
