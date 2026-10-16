#!/usr/bin/env python3
"""Stage-level Census expression profile; mirrors CensusTools.validate_expression."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import pathlib
import sys
import time
import traceback

START = time.monotonic()


def emit(event: str, **data: object) -> None:
    print(json.dumps({"event": event, "elapsed_s": round(time.monotonic() - START, 4), **data}, default=str, allow_nan=False), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cells", type=int, required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--tissue", default=None)
    parser.add_argument("--genes", nargs="+", required=True)
    parser.add_argument("--artifact-dir", type=pathlib.Path, required=True)
    args = parser.parse_args()
    if args.cells < 2:
        parser.error("--cells must be >= 2")
    if not args.genes or len(set(args.genes)) != len(args.genes):
        parser.error("--genes must be nonempty and unique")
    args.artifact_dir.mkdir(parents=True, exist_ok=True)

    import numpy as np
    import cellxgene_census
    import tiledbsoma
    from cellxgene_census.experimental.pp import mean_variance
    from agenticcre.tools.census_tools import (
        DEFAULT_CENSUS_VERSION,
        EXPRESSION_TILEDB_CONFIG,
        _normalize_organism,
    )

    source = pathlib.Path(sys.modules["agenticcre.tools.census_tools"].__file__)
    emit("imports_complete", python=sys.version, executable=sys.executable,
         source=str(source), source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
         versions={p: importlib.metadata.version(p) for p in
                   ["cellxgene-census", "tiledbsoma", "numpy", "pandas"]},
         census_version=DEFAULT_CENSUS_VERSION,
         thread_env={k: os.environ.get(k) for k in
                     ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"]})

    org_tiledb, org_api = _normalize_organism("human")
    filters = ["is_primary_data == True", f"cell_type == {args.target!r}"]
    if args.tissue is not None:
        filters.append(f"tissue_general == {args.tissue!r}")
    filter_expr = " and ".join(filters)
    var_filter = "feature_id in [" + ", ".join(repr(g) for g in args.genes) + "]"
    t = time.monotonic()
    emit("open_started", case=args.case, cells_cap=args.cells, genes=args.genes,
         target=args.target, tissue=args.tissue, seed=0, obs_filter=filter_expr,
         var_filter=var_filter, tiledb_config=EXPRESSION_TILEDB_CONFIG)
    with cellxgene_census.open_soma(
        census_version=DEFAULT_CENSUS_VERSION,
        tiledb_config=dict(EXPRESSION_TILEDB_CONFIG),
    ) as census:
        emit("open_finished", seconds=round(time.monotonic() - t, 4))

        t = time.monotonic()
        obs = cellxgene_census.get_obs(
            census, org_api, column_names=["soma_joinid"], value_filter=filter_expr,
        )
        emit("metadata_query_finished", seconds=round(time.monotonic() - t, 4),
             matching_rows=len(obs), columns=list(obs.columns))
        if len(obs) < 2:
            raise AssertionError(f"at least two matching cells required, found {len(obs)}")

        t = time.monotonic()
        all_ids = np.sort(obs["soma_joinid"].to_numpy(dtype=np.int64))
        ids = all_ids
        if len(ids) > args.cells:
            ids = np.sort(np.random.default_rng(0).choice(ids, args.cells, replace=False))
        emit("sampling_finished", seconds=round(time.monotonic() - t, 4),
             n_matching=len(all_ids), n_selected=len(ids),
             selected_joinids_sha256=hashlib.sha256(ids.astype("<i8").tobytes()).hexdigest())
        matching_hash = hashlib.sha256(all_ids.astype("<i8").tobytes()).hexdigest()
        emit("matching_population", count=len(all_ids), sorted_joinids_sha256=matching_hash)
        (args.artifact_dir / f"{args.case}_joinids.json").write_text(
            json.dumps({"n_matching": len(all_ids),
                        "matching_joinids_sha256": matching_hash,
                        "selected_joinids": ids.tolist()}, separators=(",", ":")))

        t = time.monotonic()
        query_ctx = census["census_data"][org_tiledb].axis_query(
            measurement_name="RNA",
            obs_query=tiledbsoma.AxisQuery(coords=(ids,)),
            var_query=tiledbsoma.AxisQuery(value_filter=var_filter),
        )
        query = query_ctx.__enter__()
        emit("query_created", seconds=round(time.monotonic() - t,
                                             4))
        try:
            t = time.monotonic()
            n_cells, n_vars = int(query.n_obs), int(query.n_vars)
            emit("query_shape_read", seconds=round(time.monotonic() - t, 4),
                 n_cells=n_cells, n_vars=n_vars)
            if n_cells != len(ids):
                raise AssertionError(f"query cells {n_cells} != selected joinids {len(ids)}")
            query_ids = np.sort(np.asarray(query.obs_joinids(), dtype=np.int64))
            if not np.array_equal(query_ids, ids):
                raise AssertionError("query obs join IDs do not equal selected IDs")
            if n_vars != len(args.genes):
                raise AssertionError(f"query variables {n_vars} != requested genes {len(args.genes)}")

            t = time.monotonic()
            mv = mean_variance(query, axis=0, calculate_mean=True,
                               calculate_variance=n_cells > 1, ddof=1)
            emit("stream_aggregation_finished", seconds=round(time.monotonic() - t, 4),
                 n_result_rows=len(mv), columns=list(mv.columns))

            t = time.monotonic()
            var = (query.var(column_names=["feature_id", "feature_name", "soma_joinid"])
                   .concat().to_pandas().set_index("soma_joinid"))
            emit("gene_metadata_finished", seconds=round(time.monotonic() - t, 4),
                 n_var_rows=len(var))

            t = time.monotonic()
            merged = var.join(mv)
            if len(var) != len(args.genes) or set(var["feature_id"].astype(str)) != set(args.genes):
                raise AssertionError(f"query var metadata does not cover requested feature IDs: {var.to_dict(orient='records')}")
            if len(merged) != len(args.genes) or merged.index.has_duplicates:
                raise AssertionError("joined gene statistics have an unexpected row count or duplicate var index")
            if merged[["mean", "variance"]].isna().any().any():
                raise AssertionError("merged expression output contains missing statistics")
            genes = [{"feature_id": str(row["feature_id"]),
                      "feature_name": str(row.get("feature_name", "")),
                      "mean": float(row["mean"]),
                      "variance": float(row["variance"]) if n_cells > 1 else None}
                     for _, row in merged.iterrows()]
            genes.sort(key=lambda g: g["mean"], reverse=True)
            if len(genes) != len(args.genes) or {g["feature_id"] for g in genes} != set(args.genes):
                raise AssertionError("final gene rows do not exactly cover requested IDs")
            if any(not np.isfinite(g["mean"]) or (n_cells > 1 and (g["variance"] is None or not np.isfinite(g["variance"]))) for g in genes):
                raise AssertionError(f"nonfinite expression statistics: {genes}")
            emit("join_and_output_finished", seconds=round(time.monotonic() - t, 4),
                 genes=genes, n_genes_found=len(genes))

        finally:
            query_ctx.__exit__(None, None, None)
    emit("completed", status="passed")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        emit("failed", error=repr(exc), traceback=traceback.format_exc())
        raise
