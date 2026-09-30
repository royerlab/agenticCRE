"""DanioDecima forward pass on biologist candidate sequences.

Reads the BiologistReport JSON produced by ``02_run_biologist_only.py``,
runs DanioDecima (DanioCell-fine-tuned checkpoint) on each candidate
500-bp sequence, and writes a per-candidate CSV with target activity +
specificity at the MHB (14-21 hpf) celltype.

Expects to be invoked from a SLURM GPU job (see
``submit_03_validate_candidates_daniodecima.sh``). The env wrapper sets
``DECIMA_CHECKPOINT_DIR`` to the DanioCell-fine-tuned checkpoint and
prepends the V3-schema agenticcre source to ``PYTHONPATH``.

Usage::

    python scripts/biologist_peaks_distal/03_validate_candidates_daniodecima.py \\
        --report analysis/biologist_peaks_distal_mhb/agent_run_v2_with_de/.../biologist_report.json \\
        --output analysis/biologist_peaks_distal_mhb/daniodecima_validation \\
        --celltype "midbrain-hindbrain boundary" \\
        --timepoint "14-21"
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd


def _candidate_row(idx: int, cand: Dict[str, Any]) -> Dict[str, Any]:
    """Flatten one BiologistReport candidate into a row for the working table.

    Handles both the canonical schema (``gene``, ``coords``,
    ``peak_metadata``) and the v2 agent-rendered schema (top-level
    ``anchor_gene``, ``chrom`` / ``start`` / ``end``, ``provenance``).
    """
    prov = cand.get("provenance", {}) or {}
    peak_md = cand.get("peak_metadata", {}) or {}

    # Coordinate fallback chain
    chrom = (
        cand.get("chrom")
        or peak_md.get("chrom")
        or _parse_coords_chrom(cand.get("coords"))
    )
    start = (
        cand.get("start") or peak_md.get("start") or _parse_coords_start(cand.get("coords"))
    )
    end = cand.get("end") or peak_md.get("end") or _parse_coords_end(cand.get("coords"))

    return {
        "idx": idx,
        "candidate_id": cand.get("candidate_id") or f"cand_{idx:03d}",
        "anchor_gene": cand.get("anchor_gene") or cand.get("gene") or prov.get("anchor_gene"),
        "chrom": str(chrom) if chrom is not None else None,
        "start": int(start) if start is not None else None,
        "end": int(end) if end is not None else None,
        "candidate_type": cand.get("candidate_type") or peak_md.get("peak_type"),
        "v3_z_score": (
            cand.get("atac_peak_score")
            or prov.get("mhb_z_score")
            or peak_md.get("top1_z")
            or peak_md.get("max_z")
        ),
        "v3_top1_celltype": peak_md.get("top1_celltype") or prov.get("v3_top1_celltype"),
        "peak_id": prov.get("peak_id") or peak_md.get("peak_id"),
        "distance_to_tss": cand.get("distance_to_tss") or peak_md.get("distance_to_tss"),
        "side_of_tss": prov.get("side_of_tss") or peak_md.get("side"),
        "n_motif_hits": prov.get("motif_hit_count"),
        "n_mhb_motif_hits": prov.get("celltype_weighted_motif_count"),
        "sequence": cand.get("sequence", ""),
        "seq_len": len(cand.get("sequence", "")),
    }


def _parse_coords_chrom(coords):
    if not coords:
        return None
    return str(coords).split(":")[0].lstrip("chr") if ":" in str(coords) else None


def _parse_coords_start(coords):
    if not coords or ":" not in str(coords) or "-" not in str(coords):
        return None
    try:
        return int(str(coords).split(":")[1].split("-")[0].replace(",", ""))
    except Exception:
        return None


def _parse_coords_end(coords):
    if not coords or ":" not in str(coords) or "-" not in str(coords):
        return None
    try:
        return int(str(coords).split(":")[1].split("-")[1].replace(",", ""))
    except Exception:
        return None


def run_decima_validation(
    report_path: Path,
    output_dir: Path,
    celltype: str,
    timepoint: str,
    insertion_site: str | None,
) -> int:
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 72)
    print(f"DanioDecima validation of biologist candidates")
    print(f"Report:      {report_path}")
    print(f"Output:      {output_dir}")
    print(f"Celltype:    {celltype!r}")
    print(f"Timepoint:   {timepoint!r}")
    print(f"Checkpoint:  {os.environ.get('DECIMA_CHECKPOINT_DIR', '<default>')}")
    if insertion_site:
        print(f"Insertion:   {insertion_site}")
    print("=" * 72)
    print(flush=True)

    with open(report_path) as f:
        report = json.load(f)

    cands = report.get("candidates", [])
    rows = [_candidate_row(i, c) for i, c in enumerate(cands)]
    table = pd.DataFrame(rows)
    print(f"Loaded {len(table)} candidates from {report_path}")
    print(f"  source organism : {report.get('organism')}")
    print(f"  motif_db_used   : {report.get('motif_db_used')}")
    print(f"  seq_len range   : [{table['seq_len'].min()}, {table['seq_len'].max()}]")
    print(flush=True)

    # Imports here so the env-var override in the SLURM wrapper has taken effect.
    from agenticcre.sdk.tools.decima_tools import (
        decima_predict,
        decima_filter_tasks,
        get_tools_instance,
        reset_tools_instance,
    )

    tools = get_tools_instance(insertion_site=insertion_site)
    tools._load_model()
    task_df = tools.task_df.copy()
    if "task_index" not in task_df.columns:
        task_df = task_df.reset_index().rename(columns={"index": "task_index"})

    task_info = decima_filter_tasks(target_celltype=celltype, timepoint=timepoint)
    target_idx = task_info["target_indices"]
    background_idx = task_info["background_indices"]
    n_target = task_info["target_count"]
    n_bg = task_info["background_count"]
    print(f"Target tasks: {n_target}, Background tasks: {n_bg}")
    if n_target == 0:
        print(
            f"ERROR: no tasks match celltype={celltype!r} timepoint={timepoint!r}.",
            file=sys.stderr,
        )
        return 1
    print(flush=True)

    epsilon = 0.01
    predict_kwargs = {"return_full": True}
    if insertion_site:
        predict_kwargs["insertion_site"] = insertion_site

    n_tasks = len(task_df)
    full_predictions = np.zeros((len(table), n_tasks), dtype=np.float32)
    decima_rows: List[Dict[str, Any]] = []

    for i, row in table.iterrows():
        seq = row["sequence"]
        cand_id = row["candidate_id"]
        if not seq or len(seq) < 100:
            print(f"  [{i+1}/{len(table)}] {cand_id}: SKIP (seq_len={len(seq)})")
            continue

        t0 = time.time()
        pred = decima_predict(sequence=seq, **predict_kwargs)
        elapsed = time.time() - t0

        preds_all = np.asarray(pred["predictions"], dtype=np.float32)
        if preds_all.shape[0] != n_tasks:
            print(f"  WARNING: prediction shape {preds_all.shape} != n_tasks ({n_tasks})")
        full_predictions[i, : preds_all.shape[0]] = preds_all[:n_tasks]

        target_mean = float(np.mean(preds_all[target_idx]))
        background_mean = float(np.mean(preds_all[background_idx]))
        log_gap = float(np.log(target_mean + epsilon) - np.log(background_mean + epsilon))
        target_max = float(np.max(preds_all[target_idx]))
        background_max = float(np.max(preds_all[background_idx]))

        decima_rows.append(
            {
                **row.to_dict(),
                "decima_target_mean": target_mean,
                "decima_target_max": target_max,
                "decima_background_mean": background_mean,
                "decima_background_max": background_max,
                "decima_log_gap": log_gap,
                "decima_overall_mean": float(pred["mean"]),
            }
        )
        print(
            f"  [{i+1}/{len(table)}] {cand_id} ({row['anchor_gene']}): "
            f"target={target_mean:.3f} bg={background_mean:.3f} "
            f"log_gap={log_gap:.3f}  ({elapsed:.1f}s)",
            flush=True,
        )

    df = pd.DataFrame(decima_rows)
    if df.empty:
        print("ERROR: no valid candidates to score", file=sys.stderr)
        return 1

    df["rank_v3_z"] = df["v3_z_score"].rank(ascending=False, method="min").astype("Int64")
    df["rank_decima_target_mean"] = df["decima_target_mean"].rank(ascending=False, method="min").astype("Int64")
    df["rank_decima_log_gap"] = df["decima_log_gap"].rank(ascending=False, method="min").astype("Int64")

    # Persist
    csv_path = output_dir / "decima_candidates_daniocell.csv"
    df.to_csv(csv_path, index=False)
    print()
    print(f"Wrote {csv_path}")

    npy_path = output_dir / "decima_predictions_daniocell.npy"
    np.save(npy_path, full_predictions[: len(df)])
    print(f"Wrote {npy_path}  shape={full_predictions[:len(df)].shape}")

    tasks_path = output_dir / "decima_tasks_daniocell.csv"
    task_df.to_csv(tasks_path, index=False)
    print(f"Wrote {tasks_path}  ({n_tasks} tasks)")

    order_path = output_dir / "decima_predictions_daniocell.candidate_order.txt"
    order_path.write_text("\n".join(df["candidate_id"].astype(str)) + "\n")
    print(f"Wrote {order_path}")

    summary = {
        "n_candidates": len(df),
        "celltype": celltype,
        "timepoint": timepoint,
        "n_target_tasks": int(n_target),
        "n_background_tasks": int(n_bg),
        "decima_checkpoint": os.environ.get("DECIMA_CHECKPOINT_DIR", ""),
        "insertion_site": insertion_site,
        "decima_target_mean": {
            "mean": float(df["decima_target_mean"].mean()),
            "min": float(df["decima_target_mean"].min()),
            "max": float(df["decima_target_mean"].max()),
        },
        "decima_log_gap": {
            "mean": float(df["decima_log_gap"].mean()),
            "min": float(df["decima_log_gap"].min()),
            "max": float(df["decima_log_gap"].max()),
            "n_positive": int((df["decima_log_gap"] > 0).sum()),
        },
    }
    summary_path = output_dir / "summary_daniocell.json"
    summary_path.write_text(json.dumps(summary, indent=2))
    print(f"Wrote {summary_path}")

    print()
    print("=" * 72)
    print("Per-candidate Decima results (sorted by target_mean desc)")
    print("=" * 72)
    cols = [
        "candidate_id", "anchor_gene", "v3_z_score",
        "decima_target_mean", "decima_background_mean", "decima_log_gap",
    ]
    print(df[cols].sort_values("decima_target_mean", ascending=False).to_string(index=False))

    reset_tools_instance()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True,
                        help="Path to biologist_report.json")
    parser.add_argument("--output", type=Path, required=True,
                        help="Output directory for CSVs + summary")
    parser.add_argument("--celltype", type=str, default="midbrain-hindbrain boundary",
                        help="DanioCell celltype label (default: MHB)")
    parser.add_argument("--timepoint", type=str, default="14-21",
                        help="DanioCell timepoint bin (default: 14-21)")
    parser.add_argument("--insertion-site", type=str, default=None,
                        help="Construct insertion site (default: chr4 MHB default)")
    args = parser.parse_args()

    return run_decima_validation(
        report_path=args.report,
        output_dir=args.output,
        celltype=args.celltype,
        timepoint=args.timepoint,
        insertion_site=args.insertion_site,
    )


if __name__ == "__main__":
    raise SystemExit(main())
