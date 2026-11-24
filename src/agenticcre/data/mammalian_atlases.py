"""Mammalian atlas helpers for celltype/tissue discovery.

This module owns the organism-string translation between the mammalian design
surface (``"human"`` / ``"mouse"``), Census internals
(``"homo_sapiens"`` / ``"mus_musculus"``), and gReLU tools. Keeping the mapping
here prevents SDK/MCP wrappers from scattering organism alias logic.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Iterable, Optional

import pandas as pd

from agenticcre.sdk.tools.census_tools import census_browse

DEFAULT_CENSUS_VERSION = "2025-11-08"


@dataclass(frozen=True)
class OrganismNames:
    """Canonical organism names used across mammalian subsystems."""

    grelu: str
    census: str
    census_api: str
    display: str


_ORGANISMS: dict[str, OrganismNames] = {
    "human": OrganismNames(
        grelu="human",
        census="homo_sapiens",
        census_api="Homo sapiens",
        display="human",
    ),
    "mouse": OrganismNames(
        grelu="mouse",
        census="mus_musculus",
        census_api="Mus musculus",
        display="mouse",
    ),
}

_ALIASES = {
    "human": "human",
    "homo_sapiens": "human",
    "homo sapiens": "human",
    "hsapiens": "human",
    "mouse": "mouse",
    "mus_musculus": "mouse",
    "mus musculus": "mouse",
    "mmusculus": "mouse",
}


def _normalise_key(organism: str) -> str:
    key = organism.strip().lower().replace("-", "_")
    return _ALIASES.get(key, key)


def normalise_mammalian_organism(organism: str) -> str:
    """Return ``"human"`` or ``"mouse"``; reject non-mammalian species."""
    key = _normalise_key(organism)
    if key not in _ORGANISMS:
        raise ValueError(
            "Mammalian atlas helpers support only 'human' and 'mouse' "
            f"(aliases accepted); got {organism!r}."
        )
    return key


def to_census_organism(organism: str) -> str:
    """Translate an organism alias to Census snake_case form."""
    return _ORGANISMS[normalise_mammalian_organism(organism)].census


def to_census_api_organism(organism: str) -> str:
    """Translate an organism alias to Census API display form."""
    return _ORGANISMS[normalise_mammalian_organism(organism)].census_api


def to_grelu_organism(organism: str) -> str:
    """Translate an organism alias to the gReLU tool form."""
    return _ORGANISMS[normalise_mammalian_organism(organism)].grelu


def _resolved_census_version(census_version: Optional[str] = None) -> str:
    return (
        census_version
        or os.environ.get("AGENTICCRE_CENSUS_VERSION")
        or DEFAULT_CENSUS_VERSION
    ).strip()


def _error_result(operation: str, organism: str, error: Any) -> dict[str, Any]:
    return {
        "operation": operation,
        "organism": normalise_mammalian_organism(organism),
        "census_organism": to_census_organism(organism),
        "resolved": False,
        "error": str(error),
    }


def _has_error(result: dict[str, Any]) -> bool:
    return "error" in result and result.get("error")


def resolve_celltype(
    label: str,
    organism: str,
    tissue: Optional[str] = None,
    *,
    top_n: int = 10,
    use_tissue_general: bool = True,
    census_version: Optional[str] = None,
) -> dict[str, Any]:
    """Resolve/validate a free-form celltype label against CZ CELLxGENE Census.

    The returned dictionary preserves Census guidance while exposing stable keys
    for downstream mammalian SDK wrappers.
    """
    org = normalise_mammalian_organism(organism)
    version = _resolved_census_version(census_version)

    result = census_browse(
        organism=to_grelu_organism(org),
        tissue=tissue,
        cell_type=label,
        top_n=top_n,
        use_tissue_general=use_tissue_general,
        census_version=version,
    )
    if _has_error(result):
        return _error_result("resolve_celltype", org, result.get("details") or result["error"])

    mode = result.get("mode")
    n_cells = int(result.get("n_cells", 0) or result.get("joint_count", 0) or 0)
    dominant_tissue = result.get("dominant_tissue")
    dominant_fraction = float(result.get("dominant_fraction", 0.0) or 0.0)
    resolved_tissue = tissue or (dominant_tissue if dominant_fraction >= 0.7 else None)

    if mode == "joint":
        resolved = bool(result.get("biologically_plausible", False))
    else:
        resolved = n_cells > 0

    return {
        "operation": "resolve_celltype",
        "organism": org,
        "grelu_organism": to_grelu_organism(org),
        "census_organism": to_census_organism(org),
        "census_version": result.get("census_version", version),
        "query": label,
        "resolved_celltype": label if resolved else None,
        "tissue": resolved_tissue,
        "resolved": resolved,
        "mode": mode,
        "n_cells": n_cells,
        "dominant_tissue": dominant_tissue,
        "dominant_fraction": dominant_fraction,
        "top_tissues": result.get("top_tissues", []),
        "guidance": result.get("guidance", ""),
        # `raw` used to duplicate the whole census_browse payload a second
        # time here. Grep found zero readers of it in src/, tests/, scripts/
        # — this call always reaches census_browse Mode B/C, whose payload
        # never approached the token cap, but the pattern is the same
        # lossless duplicate as tissue_to_celltypes below, so it is removed
        # here too. `n_distinct_tissues` was the one key that lived only in
        # `raw`; lift it instead of dropping it.
        "n_distinct_tissues": int(result.get("n_distinct_tissues", 0) or 0),
    }


def tissue_to_celltypes(
    tissue: str,
    organism: str,
    *,
    contains: Optional[str] = None,
    top_n: int = 30,
    use_tissue_general: bool = True,
    census_version: Optional[str] = None,
) -> dict[str, Any]:
    """Return ranked Census celltypes observed in a tissue."""
    org = normalise_mammalian_organism(organism)
    version = _resolved_census_version(census_version)

    result = census_browse(
        organism=to_grelu_organism(org),
        tissue=tissue,
        cell_type=None,
        contains=contains,
        top_n=top_n,
        use_tissue_general=use_tissue_general,
        census_version=version,
    )
    if _has_error(result):
        return _error_result("tissue_to_celltypes", org, result.get("details") or result["error"])

    celltypes = list(result.get("top_celltypes", []))
    out: dict[str, Any] = {
        "operation": "tissue_to_celltypes",
        "organism": org,
        "grelu_organism": to_grelu_organism(org),
        "census_organism": to_census_organism(org),
        "census_version": result.get("census_version", version),
        "tissue": tissue,
        "contains": contains,
        "celltypes": celltypes,
        "n_cells_in_tissue": int(result.get("n_cells_in_tissue", 0) or 0),
        "n_distinct_celltypes": int(result.get("n_distinct_celltypes", len(celltypes)) or 0),
        "guidance": result.get("guidance", ""),
        "mode": result.get("mode"),
    }
    # Surface the disambiguation-relevant keys at the top level. `raw` used
    # to carry the whole census_browse payload a second time, which pushed
    # a 171-celltype liver query to 98,903 characters and over the
    # tool-result cap (D22); every key it held is unpacked above or lifted
    # here instead.
    for key in (
        "coverage_summary",
        "tissue_recognised",
        "valid_tissue_values",
        "n_valid_tissue_values",
        "closest_tissue_values",
    ):
        if key in result:
            out[key] = result[key]
    return out


def _get_obs_with_compat(
    census: Any,
    organism_api: str,
    *,
    tissue_col: str,
    value_filter: str,
) -> pd.DataFrame:
    """Call ``cellxgene_census.get_obs`` across old/new kwarg names."""
    import cellxgene_census

    try:
        return cellxgene_census.get_obs(
            census,
            organism_api,
            obs_column_names=[tissue_col],
            value_filter=value_filter,
        )
    except TypeError:  # pragma: no cover - for older cellxgene_census versions
        return cellxgene_census.get_obs(
            census,
            organism_api,
            column_names=[tissue_col],
            value_filter=value_filter,
        )


def _load_tissue_counts(
    organism: str,
    *,
    use_tissue_general: bool,
    census_version: Optional[str],
) -> pd.Series:
    """Load tissue counts from Census. Kept small/patchable for unit tests."""
    import cellxgene_census

    tissue_col = "tissue_general" if use_tissue_general else "tissue"
    version = _resolved_census_version(census_version)
    with cellxgene_census.open_soma(census_version=version) as census:
        obs = _get_obs_with_compat(
            census,
            to_census_api_organism(organism),
            tissue_col=tissue_col,
            value_filter="is_primary_data == True",
        )
    return obs[tissue_col].value_counts()


def _series_to_tissues(counts: pd.Series, *, contains: Optional[str], top_n: int) -> list[dict[str, Any]]:
    if contains:
        counts = counts[counts.index.to_series().str.contains(contains, case=False, na=False)]
    top = counts.head(top_n)
    return [{"tissue": str(tissue), "n_cells": int(count)} for tissue, count in top.items()]


def list_tissues(
    organism: str,
    *,
    contains: Optional[str] = None,
    top_n: int = 200,
    use_tissue_general: bool = True,
    census_version: Optional[str] = None,
) -> dict[str, Any]:
    """List tissues available in Census for a mammalian organism."""
    org = normalise_mammalian_organism(organism)
    version = _resolved_census_version(census_version)
    counts = _load_tissue_counts(
        org,
        use_tissue_general=use_tissue_general,
        census_version=version,
    )
    tissues = _series_to_tissues(counts, contains=contains, top_n=top_n)
    return {
        "operation": "list_tissues",
        "organism": org,
        "grelu_organism": to_grelu_organism(org),
        "census_organism": to_census_organism(org),
        "census_version": version,
        "contains": contains,
        "use_tissue_general": use_tissue_general,
        "n_distinct_tissues": int(len(counts)),
        "tissues": tissues,
        "guidance": "Use tissue_to_celltypes(tissue, organism) to choose a target celltype.",
    }


__all__ = [
    "DEFAULT_CENSUS_VERSION",
    "OrganismNames",
    "list_tissues",
    "normalise_mammalian_organism",
    "resolve_celltype",
    "tissue_to_celltypes",
    "to_census_api_organism",
    "to_census_organism",
    "to_grelu_organism",
]
