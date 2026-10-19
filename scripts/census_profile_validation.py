"""Fail-closed validation for Census expression profile outputs."""
from __future__ import annotations

import math
from typing import Any, Iterable


def validate_expression_result(result: dict[str, Any], gene_ids: Iterable[str], max_cells: int) -> None:
    """Raise when a Census expression result is empty, incomplete, or nonfinite."""
    requested = list(gene_ids)
    if result.get("error"):
        raise AssertionError(f"Census result contains error: {result['error']}")
    matching = result.get("n_cells_matching")
    n_cells = result.get("n_cells")
    genes = result.get("genes")
    if not isinstance(matching, int) or matching < 2:
        raise AssertionError(f"invalid matching-cell count: {matching!r}")
    if not isinstance(n_cells, int) or n_cells != min(max_cells, matching):
        raise AssertionError(f"sampled cell count {n_cells!r} != min(cap,matching) {min(max_cells, matching)}")
    if not isinstance(genes, list) or len(genes) != len(requested):
        raise AssertionError("gene statistics are missing or have an unexpected row count")
    feature_ids = [row.get("feature_id") for row in genes]
    if len(set(feature_ids)) != len(requested) or set(feature_ids) != set(requested):
        raise AssertionError(f"gene statistics have unknown, missing, or duplicate IDs: {feature_ids!r}")
    digest = result.get("sample_joinids_sha256")
    if (not isinstance(digest, str) or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest.lower())):
        raise AssertionError(f"invalid selected-joinid digest: {digest!r}")
    if result.get("sampling_method") != "uniform_without_replacement":
        raise AssertionError(f"unexpected sampling method: {result.get('sampling_method')!r}")
    for row in genes:
        try:
            mean = float(row["mean"])
            variance = None if row.get("variance") is None else float(row["variance"])
        except (KeyError, TypeError, ValueError) as exc:
            raise AssertionError(f"missing or invalid expression statistic: {row!r}") from exc
        if not math.isfinite(mean):
            raise AssertionError(f"nonfinite mean: {row!r}")
        if n_cells > 1 and (variance is None or not math.isfinite(variance)):
            raise AssertionError(f"missing or nonfinite variance: {row!r}")
