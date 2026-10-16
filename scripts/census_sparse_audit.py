"""Independent reference aggregation for Census sparse expression exports.

This helper expands only the requested observation × feature matrix into a
small dense NumPy array. It intentionally does not call Census' pp accumulator,
so it can independently check means and sample variances, including implicit
sparse zeros, from raw ``query.X('raw').tables()`` coordinates.
"""
from __future__ import annotations

from hashlib import sha256
from typing import Dict, Iterable, Mapping, Sequence, Tuple

import numpy as np


_MAX_DENSE_BYTES = 64 * 1024**2


def _int64_vector(values: Sequence[int], name: str) -> np.ndarray:
    """Convert only an actual one-dimensional integer array to int64."""
    array = np.asarray(values)
    if array.ndim != 1 or array.dtype.kind not in "iu":
        raise ValueError(f"{name} must be a one-dimensional integer array")
    if array.dtype.kind == "u" and np.any(array > np.iinfo(np.int64).max):
        raise ValueError(f"{name} contains IDs outside int64 range")
    return array.astype(np.int64, copy=False)


def validate_sample_selection(
    matching_joinids: Sequence[int],
    selected_joinids: Sequence[int],
    query_obs_joinids: Sequence[int],
    max_cells: int,
    *,
    recorded_sha256: str | None = None,
) -> str:
    """Check the sampled IDs are a valid capped subset actually queried.

    Returns the same SHA-256 digest as ``validate_expression`` computes over
    sorted little-endian int64 selected join IDs, for immutable provenance.
    """
    if isinstance(max_cells, bool) or not isinstance(max_cells, int) or max_cells < 1:
        raise ValueError("max_cells must be a positive integer")
    matching = _int64_vector(matching_joinids, "matching_joinids")
    selected = _int64_vector(selected_joinids, "selected_joinids")
    queried = _int64_vector(query_obs_joinids, "query_obs_joinids")
    if len(np.unique(matching)) != len(matching):
        raise ValueError("duplicate matching observation join IDs")
    if len(np.unique(selected)) != len(selected):
        raise ValueError("duplicate selected observation join IDs")
    if len(np.unique(queried)) != len(queried):
        raise ValueError("duplicate query observation join IDs")
    if len(selected) != min(max_cells, len(matching)):
        raise ValueError("selected ID count does not match max_cells and population size")
    if not set(selected.tolist()).issubset(set(matching.tolist())):
        raise ValueError("selected IDs are not a subset of matching IDs")
    if set(queried.tolist()) != set(selected.tolist()):
        raise ValueError("query obs IDs do not match selected IDs")
    digest = sha256(np.sort(selected).astype("<i8").tobytes()).hexdigest()
    if recorded_sha256 is not None and digest != recorded_sha256:
        raise ValueError("selected join ID checksum does not match recorded digest")
    return digest


def aggregate_sparse_stats(
    obs_joinids: Sequence[int],
    var_joinids: Sequence[int],
    dim0: Sequence[int],
    dim1: Sequence[int],
    data: Sequence[float],
    *,
    max_dense_bytes: int = _MAX_DENSE_BYTES,
) -> Dict[int, Tuple[float, float]]:
    """Compute per-feature mean and ddof=1 variance from global SOMA IDs.

    ``dim0`` and ``dim1`` must be the global observation and feature join IDs
    returned by the raw sparse X reader. Every queried observation contributes
    to the denominator, including cells with no stored value for a feature.
    Duplicate coordinates and IDs outside the query axes are rejected because
    either condition makes the export's interpretation ambiguous.
    """
    obs_ids = _int64_vector(obs_joinids, "obs_joinids")
    var_ids = _int64_vector(var_joinids, "var_joinids")
    rows = _int64_vector(dim0, "soma_dim_0")
    cols = _int64_vector(dim1, "soma_dim_1")
    values = np.asarray(data, dtype=np.float64)

    if values.ndim != 1:
        raise ValueError("soma_data must be one-dimensional")
    if not np.all(np.isfinite(values)):
        raise ValueError("soma_data contains nonfinite values")
    if len(obs_ids) < 2:
        raise ValueError("at least two observations are required for ddof=1 variance")
    if len(np.unique(obs_ids)) != len(obs_ids):
        raise ValueError("duplicate observation join IDs")
    if len(np.unique(var_ids)) != len(var_ids):
        raise ValueError("duplicate feature join IDs")
    if not (len(rows) == len(cols) == len(values)):
        raise ValueError("sparse coordinate and value arrays must have equal lengths")
    if isinstance(max_dense_bytes, bool) or not isinstance(max_dense_bytes, int) or max_dense_bytes < 1:
        raise ValueError("max_dense_bytes must be a positive integer")
    dense_bytes = len(obs_ids) * len(var_ids) * np.dtype(np.float64).itemsize
    if dense_bytes > max_dense_bytes:
        raise ValueError(
            f"dense reference would require {dense_bytes} bytes; limit is {max_dense_bytes}"
        )

    obs_pos = {int(joinid): i for i, joinid in enumerate(obs_ids)}
    var_pos = {int(joinid): i for i, joinid in enumerate(var_ids)}
    if any(int(x) not in obs_pos for x in rows):
        raise ValueError("sparse X contains observation join IDs outside query obs")
    if any(int(x) not in var_pos for x in cols):
        raise ValueError("sparse X contains feature join IDs outside query var")
    coordinate_pairs = list(zip(rows.tolist(), cols.tolist()))
    if len(set(coordinate_pairs)) != len(coordinate_pairs):
        raise ValueError("duplicate sparse coordinates in raw X export")

    dense = np.zeros((len(obs_ids), len(var_ids)), dtype=np.float64)
    for obs_id, var_id, value in zip(rows, cols, values):
        dense[obs_pos[int(obs_id)], var_pos[int(var_id)]] = value
    means = dense.mean(axis=0)
    variances = dense.var(axis=0, ddof=1)
    return {
        int(joinid): (float(means[i]), float(variances[i]))
        for i, joinid in enumerate(var_ids)
    }


def compare_gene_stats(
    expected_by_joinid: Mapping[int, Tuple[float, float]],
    var_metadata: Iterable[Mapping[str, object]],
    tool_genes: Iterable[Mapping[str, object]],
    *,
    atol: float = 1e-10,
    rtol: float = 1e-7,
) -> list:
    """Compare tool output to independent stats after feature-ID resolution.

    Metadata must carry ``soma_joinid`` and ``feature_id``. Exact feature
    coverage is required so an empty or partial tool response cannot pass.
    Returns numeric mismatches; malformed inputs fail closed with ValueError.
    """
    if not np.isfinite(atol) or not np.isfinite(rtol) or atol < 0 or rtol < 0:
        raise ValueError("comparison tolerances must be finite and nonnegative")
    expected = {int(joinid): tuple(stats) for joinid, stats in expected_by_joinid.items()}
    feature_by_id = {}
    joins_seen = set()
    for row in var_metadata:
        feature_id = str(row["feature_id"])
        joinid = int(row["soma_joinid"])
        if feature_id in feature_by_id:
            raise ValueError(f"duplicate feature_id metadata: {feature_id}")
        if joinid in joins_seen:
            raise ValueError(f"duplicate feature join ID metadata: {joinid}")
        feature_by_id[feature_id] = joinid
        joins_seen.add(joinid)
    if joins_seen != set(expected):
        raise ValueError("query var metadata does not exactly cover independent feature stats")

    genes_by_id = {}
    for gene in tool_genes:
        feature_id = str(gene["feature_id"])
        if feature_id in genes_by_id:
            raise ValueError(f"duplicate tool feature_id: {feature_id}")
        genes_by_id[feature_id] = gene
    if set(genes_by_id) != set(feature_by_id):
        raise ValueError("tool genes do not exactly cover query var metadata")

    errors = []
    for feature_id, gene in genes_by_id.items():
        joinid = feature_by_id[feature_id]
        expected_mean, expected_variance = expected[joinid]
        for field, actual, reference in (
            ("mean", gene["mean"], expected_mean),
            ("variance", gene["variance"], expected_variance),
        ):
            try:
                actual_value = float(actual)
                reference_value = float(reference)
            except (TypeError, ValueError):
                errors.append(f"{feature_id} {field}: nonnumeric value")
                continue
            if not np.isfinite(actual_value) or not np.isfinite(reference_value):
                errors.append(f"{feature_id} {field}: nonfinite value")
            elif not np.isclose(actual_value, reference_value, rtol=rtol, atol=atol):
                errors.append(
                    f"{feature_id} {field}: tool={actual!r}, independent={reference!r}"
                )
    return errors
