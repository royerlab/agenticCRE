#!/usr/bin/env python3
"""Forward-pass DanioDecima on parts-list candidate seeds.

Runs decima_predict() on every sequence in
results/peaks-parts-list/{tissue}/seeds.json and persists three artefacts per
{tissue, decima version}:

  - decima_predictions_{version}.npy : (n_peaks, n_tasks) full prediction array
  - decima_tasks_{version}.csv       : task metadata (cell_type, timepoint, ...)
  - decima_validation_{version}.csv  : one row per peak with target_mean,
                                       background_mean, decima_log_gap at the
                                       chosen target celltype/timepoint

Saving the full prediction vector lets us recompute log-gap at any other
celltype × timepoint pair post-hoc without another GPU forward pass.

Usage:
    python scripts/peaks_parts_list/03_validate_seeds_decima.py \\
        --tissue midbrain_hindbrain_boundary --decima-version daniocell
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy import stats


SUPPORTED_VERSIONS = ("zebrahub", "daniocell")


def load_config(config_path: str | None = None) -> dict:
    if config_path is None:
        script_dir = Path(__file__).resolve().parent
        repo_root = script_dir.parent.parent
        config_path = repo_root / "configs" / "celltype_mapping_parts_list_to_decima.yaml"
    with open(config_path) as f:
        return yaml.safe_load(f)


def resolve_target(tissue_config: dict, decima_version: str) -> tuple[str, str]:
    """Return (celltype, timepoint) string pair for the requested version."""
    if decima_version == "zebrahub":
        return tissue_config["decima_celltype"], tissue_config["decima_timepoint"]
    if decima_version == "daniocell":
        return tissue_config["daniocell_celltype"], tissue_config["daniocell_timepoint"]
    raise ValueError(f"Unknown decima version '{decima_version}'")


def resolve_checkpoint(checkpoints: dict, decima_version: str) -> str | None:
    """Return the checkpoint directory for a version, or None.

    A non-empty config value wins. An empty or missing value means "not
    configured": the path resolver then reads DECIMA_CHECKPOINT_DIR, then the
    decima_checkpoint key in configs/paths.yaml.
    """
    configured = checkpoints.get(decima_version)
    if configured:
        return configured
    from agenticcre.data import paths
    return paths.resolve("decima_checkpoint")


def validate_tissue(tissue_name: str, tissue_config: dict, construct_cfg: dict,
                    input_dir: Path, output_dir: Path,
                    decima_version: str) -> pd.DataFrame | None:
    # Imports here so the env-var override above is in effect.
    from agenticcre.sdk.tools.decima_tools import (
        decima_predict, decima_filter_tasks, reset_tools_instance,
        get_tools_instance,
    )

    celltype, timepoint = resolve_target(tissue_config, decima_version)
    label = tissue_config["tissue_label"]
    print(f"\n=== Validating {tissue_name} ({label}) ===")
    print(f"  Decima version: {decima_version}")
    print(f"  Target: '{celltype}' @ {timepoint}")
    print(f"  DECIMA_CHECKPOINT_DIR={os.environ.get('DECIMA_CHECKPOINT_DIR', '<default>')}")

    seeds_path = input_dir / tissue_name / "seeds.json"
    if not seeds_path.exists():
        print(f"  WARNING: {seeds_path} not found; run 02 first.")
        return None
    with open(seeds_path) as f:
        seeds_data = json.load(f)
    seeds = seeds_data["sequences"]
    print(f"  Loaded {len(seeds)} seed sequences")

    fp_name = construct_cfg.get("fp_name")
    insertion_site = construct_cfg.get("insertion_site")

    # Load model up-front so task_df is populated before any filtering. Passing
    # insertion_site here ensures the singleton is keyed to the correct TSS
    # before we read its task_df (otherwise a later call with a different TSS
    # would invalidate the singleton and we'd lose state).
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
    print(f"  Target tasks: {n_target}, Background tasks: {n_bg}")
    if n_target == 0:
        print(f"  ERROR: no tasks match celltype='{celltype}' timepoint='{timepoint}'.")
        # Diagnostic: dump available celltype values and timepoint values for the user
        for col_candidate in ("zebrafish_anatomy_ontology_class_fine",
                              "identity.super", "cell_type"):
            if col_candidate in task_df.columns:
                vals = task_df[col_candidate].dropna().astype(str).unique()
                print(f"  [{col_candidate}] {len(vals)} unique values; sample: {sorted(vals)[:8]}")
                break
        for col_candidate in ("timepoint", "stage.group"):
            if col_candidate in task_df.columns:
                vals = task_df[col_candidate].dropna().astype(str).unique()
                print(f"  [{col_candidate}] {len(vals)} unique values: {sorted(vals)}")
                break
        return None

    epsilon = 0.01
    predict_kwargs_common = {"return_full": True}
    if insertion_site:
        predict_kwargs_common["insertion_site"] = insertion_site

    n_tasks = len(task_df)
    predictions = np.zeros((len(seeds), n_tasks), dtype=np.float32)

    results = []
    for i, seed in enumerate(seeds):
        seq = seed["sequence"]
        peak_id = seed["peak_id"]

        t0 = time.time()
        pred = decima_predict(sequence=seq, **predict_kwargs_common)
        elapsed = time.time() - t0

        preds_all = np.asarray(pred["predictions"], dtype=np.float32)
        if preds_all.shape[0] != n_tasks:
            print(f"  WARNING: prediction shape {preds_all.shape} != n_tasks ({n_tasks})")
        predictions[i, :preds_all.shape[0]] = preds_all[:n_tasks]

        target_mean = float(np.mean(preds_all[target_idx]))
        background_mean = float(np.mean(preds_all[background_idx]))
        decima_log_gap = float(np.log(target_mean + epsilon) - np.log(background_mean + epsilon))

        results.append({
            "peak_id": peak_id,
            "chrom": seed["chrom"],
            "window_start_genomic": seed["window_start_genomic"],
            "window_end_genomic": seed["window_end_genomic"],
            "window_mode": seed["window_mode"],
            "v3_zscore": seed["v3_zscore"],
            "n_enriched_hits_in_window": seed["n_enriched_hits_in_window"],
            "decima_target_mean": target_mean,
            "decima_background_mean": background_mean,
            "decima_log_gap": decima_log_gap,
            "decima_overall_mean": float(pred["mean"]),
            "nearest_gene": seed.get("nearest_gene", ""),
            "linked_gene": seed.get("linked_gene", ""),
            "peak_type": seed.get("peak_type", ""),
        })

        if (i + 1) % 5 == 0 or i == 0:
            print(f"  [{i+1}/{len(seeds)}] {peak_id}: v3z={seed['v3_zscore']:.2f}, "
                  f"decima_log_gap={decima_log_gap:.3f}  ({elapsed:.1f}s)")

    df = pd.DataFrame(results)
    df["rank_v3"] = df["v3_zscore"].rank(ascending=False).astype(int)
    df["rank_decima"] = df["decima_log_gap"].rank(ascending=False).astype(int)
    df["decima_version"] = decima_version
    df["target_celltype"] = celltype
    df["target_timepoint"] = timepoint

    rho, p_val = stats.spearmanr(df["v3_zscore"], df["decima_log_gap"])
    print(f"\n  Spearman(V3 z-score, Decima log-gap) = {rho:.3f} (p = {p_val:.2e})")
    print(f"  Decima log_gap: mean={df['decima_log_gap'].mean():.3f}, "
          f"range=[{df['decima_log_gap'].min():.3f}, {df['decima_log_gap'].max():.3f}]")

    out_dir = output_dir / tissue_name
    out_dir.mkdir(parents=True, exist_ok=True)

    # Versioned outputs
    csv_path = out_dir / f"decima_validation_{decima_version}.csv"
    df.to_csv(csv_path, index=False)
    print(f"  Wrote {csv_path}")

    npy_path = out_dir / f"decima_predictions_{decima_version}.npy"
    np.save(npy_path, predictions)
    print(f"  Wrote {npy_path}  shape={predictions.shape}")

    tasks_path = out_dir / f"decima_tasks_{decima_version}.csv"
    task_df.to_csv(tasks_path, index=False)
    print(f"  Wrote {tasks_path}  ({len(task_df)} tasks)")

    # Save peak_id ordering so the .npy rows are interpretable
    order_path = out_dir / f"decima_predictions_{decima_version}.peak_order.txt"
    with open(order_path, "w") as f:
        f.write("\n".join(r["peak_id"] for r in results) + "\n")

    stats_path = out_dir / f"validation_stats_{decima_version}.json"
    with open(stats_path, "w") as f:
        json.dump({
            "tissue": tissue_name,
            "decima_version": decima_version,
            "checkpoint_dir": os.environ.get("DECIMA_CHECKPOINT_DIR", ""),
            "celltype": celltype,
            "timepoint": timepoint,
            "n_seeds": len(seeds),
            "n_tasks": int(n_tasks),
            "n_target_tasks": int(n_target),
            "n_background_tasks": int(n_bg),
            "spearman_rho_v3_vs_decima": float(rho),
            "spearman_pvalue": float(p_val),
            "decima_log_gap_mean": float(df["decima_log_gap"].mean()),
            "decima_log_gap_std": float(df["decima_log_gap"].std()),
            "decima_log_gap_range": [float(df["decima_log_gap"].min()),
                                     float(df["decima_log_gap"].max())],
            "fp_name": fp_name,
            "insertion_site": insertion_site,
        }, f, indent=2)

    # Backward-compat: 07_pareto_parts_list_vs_ism.py reads decima_validation.csv
    # (no suffix). Keep that pointing at the zebrahub run.
    if decima_version == "zebrahub":
        df.to_csv(out_dir / "decima_validation.csv", index=False)

    reset_tools_instance()
    return df


def main() -> int:
    parser = argparse.ArgumentParser(description="DanioDecima validation for parts-list seeds")
    parser.add_argument("--config", type=str, default=None)
    parser.add_argument("--tissue", type=str, default=None)
    parser.add_argument("--input-dir", type=str, default=None)
    parser.add_argument("--output-dir", type=str, default=None)
    parser.add_argument("--decima-version", type=str, default="zebrahub",
                        choices=SUPPORTED_VERSIONS)
    args = parser.parse_args()

    config = load_config(args.config)
    script_dir = Path(__file__).resolve().parent
    repo_root = script_dir.parent.parent
    input_dir = Path(args.input_dir) if args.input_dir else repo_root / "results" / "peaks-parts-list"
    output_dir = Path(args.output_dir) if args.output_dir else input_dir
    construct_cfg = config.get("construct", {})

    # Resolve and pin DECIMA_CHECKPOINT_DIR before validate_tissue imports the
    # Decima tools. resolve_checkpoint imports only agenticcre.data.paths.
    checkpoint = resolve_checkpoint(config.get("decima_checkpoints") or {},
                                    args.decima_version)
    if not checkpoint:
        print(f"ERROR: no checkpoint for version '{args.decima_version}'. Set "
              "DECIMA_CHECKPOINT_DIR, or give a path under decima_checkpoints "
              "in the config.", file=sys.stderr)
        return 1
    os.environ["DECIMA_CHECKPOINT_DIR"] = checkpoint
    print(f"Using DECIMA_CHECKPOINT_DIR={os.environ['DECIMA_CHECKPOINT_DIR']}")

    tissues = config["tissue_types"]
    if args.tissue:
        if args.tissue not in tissues:
            print(f"Unknown tissue '{args.tissue}'. Available: {list(tissues.keys())}")
            return 1
        tissues = {args.tissue: tissues[args.tissue]}

    all_results = []
    t0 = time.time()
    for name, tcfg in tissues.items():
        df = validate_tissue(name, tcfg, construct_cfg, input_dir, output_dir,
                             args.decima_version)
        if df is not None:
            df["tissue"] = name
            all_results.append(df)

    if all_results:
        combined = pd.concat(all_results, ignore_index=True)
        combined_path = output_dir / f"all_decima_validation_{args.decima_version}.csv"
        combined.to_csv(combined_path, index=False)
        elapsed = time.time() - t0
        print(f"\nTotal: {len(combined)} seeds validated in {elapsed:.0f}s")
        print(f"Wrote {combined_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
