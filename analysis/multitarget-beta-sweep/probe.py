#!/usr/bin/env python3
"""Pre-flight probe for the multi-target beta sweep. No optimization, no design.

Answers the five things the sweep cannot be sized or trusted without:

1. Which `agenticcre` is imported (a wrong worktree produces phantom failures).
2. Whether every label the design names resolves to exactly one 16hpf head, and
   how many background heads survive the exclusion.
3. Seconds per `predict_activity` call on the GPU we actually got -> seconds per
   ISM round (600 calls) -> the affordable `max_iterations`.
4. Whether `soft_min(gaps, beta)` converges to `min(gaps)` and where. This is the
   evidence for using an EXPLICIT hard-min arm rather than `beta=1e6`.
5. The start sequence's per-target T for all four target sets, so a sweep that
   fails to move `min_T` can be told apart from a sweep whose starting point was
   already at the ceiling.

Writes probe.json next to the outputs directory given as argv[1].
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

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


def main(outdir: Path) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    report: dict = {}

    import agenticcre
    report["agenticcre_file"] = agenticcre.__file__
    assert "agenticCRE-beta-sweep" in agenticcre.__file__, (
        f"wrong worktree: {agenticcre.__file__}"
    )

    import torch
    report["cuda_available"] = bool(torch.cuda.is_available())
    if torch.cuda.is_available():
        report["gpu_name"] = torch.cuda.get_device_name(0)
        report["gpu_total_gb"] = round(
            torch.cuda.get_device_properties(0).total_memory / 1e9, 1
        )

    from si3_config import (
        DEFAULT_START_FASTA,
        RATIO_EPSILON,
        load_start_sequence,
        resolve_scaffold,
    )
    from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools
    from si3_config import CHECKPOINT_DIR, TSS_OFFSET, WINDOW_SIZE

    spec = resolve_scaffold("real")
    report["scaffold"] = spec.describe()
    start, provenance = load_start_sequence(DEFAULT_START_FASTA, 0)
    report["start_provenance"] = provenance
    report["start_len"] = len(start)

    tools = ZebrafishDecimaTools(
        checkpoint_dir=CHECKPOINT_DIR,
        genome="GRCz11",
        tss_location=(spec.chromosome, spec.tss_start),
        window_size=WINDOW_SIZE,
        tss_offset=TSS_OFFSET,
        device="cuda",
    )
    tools.minimal_promoter_seq = spec.minimal_promoter_seq

    t0 = time.time()
    tools._load_model()
    report["model_load_s"] = round(time.time() - t0, 1)
    report["n_tasks"] = int(len(tools.task_df))

    ct_col, tp_col = tools._task_columns()
    report["task_columns"] = [ct_col, tp_col]
    at_tp = tools.task_df[tools.task_df[tp_col] == TIMEPOINT]
    vocab = sorted(str(c) for c in at_tp[ct_col].unique())
    report["n_16hpf_labels"] = len(vocab)
    report["vocab_16hpf"] = vocab

    # --- 2. every label resolves, one head each -----------------------------
    resolutions = {}
    for level, names in TARGET_SETS.items():
        res = tools.resolve_targets(names, timepoint=TIMEPOINT)
        assert res["n_resolved"] == len(names), (
            f"{level}: only {res['n_resolved']}/{len(names)} resolved: {res}"
        )
        assert not res.get("targets_substituted"), (
            f"{level}: an auto-substitution fired, the design would not be the "
            f"one requested: {res['targets_substituted']}"
        )
        head_counts = {k: len(v) for k, v in res["target_groups"].items()}
        resolutions[level] = {
            "target_groups": {k: [int(i) for i in v]
                              for k, v in res["target_groups"].items()},
            "heads_per_target": head_counts,
            "n_background": len(res["background_indices"]),
        }
        assert set(head_counts.values()) == {1}, (
            f"{level}: expected one head per target, got {head_counts}"
        )
    report["resolutions"] = resolutions

    # --- 3. timing ----------------------------------------------------------
    rng = np.random.default_rng(7)
    probes = []
    for _ in range(12):
        s = list(start)
        for pos in rng.choice(len(s), size=5, replace=False):
            s[int(pos)] = "ACGT"[int(rng.integers(4))]
        probes.append("".join(s))

    tools.reset_oracle_calls()
    t0 = time.time()
    single_preds = [tools.predict_activity(p, cargo_seq=spec.cargo_seq) for p in probes]
    single_s = time.time() - t0
    report["single_calls"] = len(probes)
    report["single_total_s"] = round(single_s, 2)
    report["single_s_per_call"] = round(single_s / len(probes), 4)

    t0 = time.time()
    batch_preds = tools.predict_activity_batch(
        probes, cargo_seq=spec.cargo_seq, batch_size=8
    )
    batch_s = time.time() - t0
    report["batch_total_s"] = round(batch_s, 2)
    report["batch_s_per_call"] = round(batch_s / len(probes), 4)
    report["batch_speedup"] = round(single_s / batch_s, 2)
    report["oracle_calls_measured"] = int(tools.oracle_calls)

    single_arr = np.asarray(single_preds)
    batch_arr = np.asarray(batch_preds)
    report["batch_vs_single_max_abs_diff"] = float(
        np.max(np.abs(single_arr - batch_arr))
    )

    sec_per_round = 600 * (single_s / len(probes))
    report["projected_s_per_ism_round"] = round(sec_per_round, 1)
    report["projected_rounds_per_hour"] = round(3600 / sec_per_round, 1)
    if torch.cuda.is_available():
        report["peak_gpu_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 2)

    # --- 4. soft_min convergence to the exact minimum -----------------------
    preds0 = np.asarray(tools.predict_activity(start, cargo_seq=spec.cargo_seq))
    softmin_check = {}
    hard_gaps_case = None
    for level, names in TARGET_SETS.items():
        res = tools.resolve_targets(names, timepoint=TIMEPOINT)
        bg = np.array(res["background_indices"])
        b = float(preds0[bg].mean())
        gaps = []
        per_t = {}
        for name, idx in res["target_groups"].items():
            t = float(preds0[idx].mean())
            per_t[name] = t
            gaps.append(
                float(np.log(t + RATIO_EPSILON) - np.log(b + RATIO_EPSILON))
            )
        gaps = np.array(gaps)
        if level == "hard":
            hard_gaps_case = gaps.tolist()
        softmin_check[level] = {
            "start_per_target_T": per_t,
            "start_min_T": min(per_t.values()),
            "start_max_T": max(per_t.values()),
            "start_balance": min(per_t.values()) / max(per_t.values()),
            "start_mean_B": b,
            "start_max_B": float(preds0[bg].max()),
            "start_gaps": gaps.tolist(),
            "exact_min_gap": float(gaps.min()),
            "softmin": {
                str(beta): float(ZebrafishDecimaTools.soft_min(gaps, beta=beta))
                for beta in (1, 2, 4, 6, 10, 20, 50, 200, 1000, 1e6)
            },
        }
        softmin_check[level]["abs_err_vs_exact_min"] = {
            k: abs(v - float(gaps.min()))
            for k, v in softmin_check[level]["softmin"].items()
        }
    report["softmin_check"] = softmin_check

    # A tie is the case where a hard min has no gradient. Verify the shipped
    # soft-min stays finite at large beta on tied and widely-spread gaps.
    tied = np.array([0.7, 0.7])
    spread = np.array([-800.0, 0.5])
    report["softmin_edge_cases"] = {
        "tied_gaps": {
            str(beta): float(ZebrafishDecimaTools.soft_min(tied, beta=beta))
            for beta in (1, 6, 20, 1000, 1e6)
        },
        "tied_exact_min": float(tied.min()),
        "wide_spread": {
            str(beta): float(ZebrafishDecimaTools.soft_min(spread, beta=beta))
            for beta in (1, 6, 20, 1000, 1e6)
        },
        "wide_spread_exact_min": float(spread.min()),
    }

    # The hard-min arm, exactly as the sweep will install it.
    tools.soft_min = lambda values, beta: float(np.min(np.asarray(values, float)))
    hard_score, _, _, _ = tools._compute_multitarget_objective(
        preds0,
        tools.resolve_targets(TARGET_SETS["hard"], timepoint=TIMEPOINT)["target_groups"],
        np.array(
            tools.resolve_targets(TARGET_SETS["hard"], timepoint=TIMEPOINT)[
                "background_indices"
            ]
        ),
        objective_mode="log_gap",
        ratio_epsilon=RATIO_EPSILON,
        softmin_beta=6.0,
    )
    report["hard_min_override"] = {
        "score": float(hard_score),
        "exact_min_of_gaps": float(np.min(hard_gaps_case)),
        "override_is_active": abs(float(hard_score) - float(np.min(hard_gaps_case)))
        < 1e-12,
    }
    del tools.soft_min
    assert "soft_min" not in vars(tools), "override not removed"

    out = outdir / "probe.json"
    out.write_text(json.dumps(report, indent=2, default=str))
    print(json.dumps(report, indent=2, default=str))
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1])))
