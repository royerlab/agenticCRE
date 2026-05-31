"""
CZ CELLxGENE Census Tool Wrappers.

Wraps the [`cellxgene_census`](https://chanzuckerberg.github.io/cellxgene-census/)
Python API for use in agenticCRE. Provides three primitives:

- `search_celltypes` — fast browse / filter of celltypes by organism + tissue
  (uses the pre-computed `census_info.summary_cell_counts` table; <1s).
- `validate_expression` — population-level mean/variance for a small gene list
  in a target celltype (uses `experimental.pp.mean_variance`).
- `de_genes` — Wilcoxon top-N marker genes for a target vs off-target celltypes
  (uses `get_anndata` + `scanpy.tl.rank_genes_groups`, ~30–120s for ≤50k cells).

See `docs/design/census-integration-plan.md` for architecture decisions.

Env requirements:
- `pip install cellxgene-census` (≥1.17.0)
- `pip install scanpy` (only needed for `de_genes`)
- Outbound network access to S3 — every Census call streams data on demand.
- LTS version pin via `AGENTICCRE_CENSUS_VERSION` env var; defaults to a known
  stable LTS release.
"""

from __future__ import annotations

import os
from typing import Any, Dict, Iterable, List, Optional, Tuple


# Default Census LTS version. Override via AGENTICCRE_CENSUS_VERSION env var.
# Update this string when a newer LTS is released and we've validated it.
DEFAULT_CENSUS_VERSION = "2025-11-08"

# organism short-name → (TileDB column value, get_anndata kwarg)
ORGANISM_MAP: Dict[str, Tuple[str, str]] = {
    "human": ("homo_sapiens", "Homo sapiens"),
    "mouse": ("mus_musculus", "Mus musculus"),
}

# Census `development_stage` labels have very regular prefixes per organism.
# A schema probe (2026-05-30) confirmed every prenatal stage label contains
# one of these substrings; every postnatal label ends in "-old stage".
# See docs/handoff/mammalian-track-review-handoff-2026-05-25.md for the
# motivating cardiomyocyte case (84K prenatal vs 1K adult, all under
# "cardiac muscle cell" not "cardiomyocyte").
_PRENATAL_STAGE_TOKENS: Tuple[str, ...] = (
    "week post-fertilization",
    "post-fertilization stage",
    "carnegie stage",
    "theiler stage",
    "embryonic",
)
_POSTNATAL_STAGE_TOKENS: Tuple[str, ...] = (
    "-old stage",
    "year-old",
    "month-old",
    "week-old",
    "day-old",
    "adult stage",
)


def _classify_stage(label: Optional[str]) -> str:
    """Map a Census `development_stage` string to prenatal / postnatal / other.

    Prefix-only classification — does not require fetching the HsapDv/MmusDv
    ontology graph. Validated against human heart + mouse liver/brain on
    Census version 2025-11-08.
    """
    if not label:
        return "other"
    s = str(label).lower()
    if any(tok in s for tok in _PRENATAL_STAGE_TOKENS):
        return "prenatal"
    if any(tok in s for tok in _POSTNATAL_STAGE_TOKENS):
        return "postnatal"
    return "other"


def _predominant_stage(breakdown: Dict[str, int], skew_threshold: float = 0.8) -> str:
    """Return 'prenatal' | 'postnatal' | 'mixed' | 'other' from a breakdown."""
    pre = int(breakdown.get("prenatal", 0))
    post = int(breakdown.get("postnatal", 0))
    other = int(breakdown.get("other", 0))
    total = pre + post + other
    if total == 0:
        return "other"
    if pre / total >= skew_threshold:
        return "prenatal"
    if post / total >= skew_threshold:
        return "postnatal"
    if pre > 0 and post > 0:
        return "mixed"
    return "other"


def _celltype_stats(obs: "Any", ct_names: Iterable[str]) -> Dict[str, Dict[str, Any]]:
    """Per-cell-type stage breakdown + canonical CL ontology ID.

    Expects ``obs`` to already carry a ``_stage_class`` column (one of
    ``prenatal`` / ``postnatal`` / ``other``).
    """
    stats: Dict[str, Dict[str, Any]] = {}
    if obs is None or getattr(obs, "empty", True):
        return {ct: {
            "cell_type_ontology_term_id": "",
            "stage_breakdown": {"prenatal": 0, "postnatal": 0, "other": 0},
            "predominant_stage": "other",
        } for ct in ct_names}

    for ct in ct_names:
        sub = obs[obs["cell_type"].astype(str) == str(ct)]
        if sub.empty:
            stats[ct] = {
                "cell_type_ontology_term_id": "",
                "stage_breakdown": {"prenatal": 0, "postnatal": 0, "other": 0},
                "predominant_stage": "other",
            }
            continue
        cl_col = sub.get("cell_type_ontology_term_id")
        cl_id = ""
        if cl_col is not None and not cl_col.empty:
            mode_vals = cl_col.astype(str).mode()
            if not mode_vals.empty:
                cl_id = str(mode_vals.iloc[0])
        sc = sub["_stage_class"].value_counts().to_dict()
        breakdown = {
            "prenatal": int(sc.get("prenatal", 0)),
            "postnatal": int(sc.get("postnatal", 0)),
            "other": int(sc.get("other", 0)),
        }
        stats[ct] = {
            "cell_type_ontology_term_id": cl_id,
            "stage_breakdown": breakdown,
            "predominant_stage": _predominant_stage(breakdown),
        }
    return stats


def _coverage_summary(
    obs: "Any",
    *,
    tissue_col: str,
    total_in_tissue: int,
    matched_ct_names: Iterable[str],
    matched_cells: int,
) -> Dict[str, Any]:
    """Aggregate ambiguity-relevant signals across the matched celltypes."""
    ct_names_list = list(matched_ct_names)
    if obs is None or getattr(obs, "empty", True):
        return {
            "tissue_scope": tissue_col,
            "total_cells_in_tissue": int(total_in_tissue),
            "matched_cells": int(matched_cells),
            "matched_fraction": 0.0,
            "n_distinct_celltypes_matched": 0,
            "stage_mix": {"prenatal": 0, "postnatal": 0, "other": 0},
            "predominant_stage_overall": "other",
        }
    if ct_names_list:
        matched_obs = obs[obs["cell_type"].astype(str).isin(
            [str(c) for c in ct_names_list]
        )]
    else:
        matched_obs = obs.iloc[0:0]
    sc = matched_obs["_stage_class"].value_counts().to_dict() if not matched_obs.empty else {}
    stage_mix = {
        "prenatal": int(sc.get("prenatal", 0)),
        "postnatal": int(sc.get("postnatal", 0)),
        "other": int(sc.get("other", 0)),
    }
    matched_fraction = (
        float(matched_cells) / float(total_in_tissue) if total_in_tissue > 0 else 0.0
    )
    return {
        "tissue_scope": tissue_col,
        "total_cells_in_tissue": int(total_in_tissue),
        "matched_cells": int(matched_cells),
        "matched_fraction": round(matched_fraction, 4),
        "n_distinct_celltypes_matched": len(ct_names_list),
        "stage_mix": stage_mix,
        "predominant_stage_overall": _predominant_stage(stage_mix),
    }


def _normalize_organism(organism: str) -> Tuple[str, str]:
    """Resolve a user-facing organism string to (TileDB value, API kwarg)."""
    key = organism.lower().strip()
    if key in ORGANISM_MAP:
        return ORGANISM_MAP[key]
    # Allow direct passthrough of the snake_case form
    inverse = {v[0]: v for v in ORGANISM_MAP.values()}
    if key in inverse:
        return inverse[key]
    raise ValueError(
        f"Unsupported organism: {organism!r}. Supported: {sorted(ORGANISM_MAP.keys())}"
    )


def _resolved_census_version() -> str:
    """Read the LTS version pin from the env, falling back to default."""
    return os.environ.get("AGENTICCRE_CENSUS_VERSION", DEFAULT_CENSUS_VERSION).strip()


class CensusTools:
    """Singleton-friendly wrapper around `cellxgene_census`.

    One instance per (process, census_version) pair. Caches the small
    `summary_cell_counts` and `datasets` tables to keep `search_celltypes`
    sub-second on repeated calls.

    Usage:
        tools = CensusTools()
        result = tools.search_celltypes(organism="human", tissue="lung", top_n=10)
    """

    def __init__(self, census_version: Optional[str] = None):
        self.census_version = census_version or _resolved_census_version()
        self._summary: Optional[Any] = None  # pandas.DataFrame, lazily loaded
        self._datasets: Optional[Any] = None  # pandas.DataFrame, lazily loaded

    # ------------------------------------------------------------------
    # Cache management
    # ------------------------------------------------------------------
    def _load_metadata_tables(self):
        """One-time load of the small `summary_cell_counts` and `datasets`
        tables. Both are <3,000 rows; safe to keep in-process forever."""
        if self._summary is not None and self._datasets is not None:
            return

        import cellxgene_census

        with cellxgene_census.open_soma(census_version=self.census_version) as census:
            self._summary = (
                census["census_info"]["summary_cell_counts"]
                .read()
                .concat()
                .to_pandas()
            )
            self._datasets = (
                census["census_info"]["datasets"]
                .read()
                .concat()
                .to_pandas()
            )

    # ------------------------------------------------------------------
    # Tool 1: browse_celltypes — joint tissue × cell_type crosstab
    # ------------------------------------------------------------------
    def browse_celltypes(
        self,
        organism: str = "human",
        tissue: Optional[str] = None,
        cell_type: Optional[str] = None,
        contains: Optional[str] = None,
        top_n: int = 30,
        use_tissue_general: bool = True,
    ) -> Dict[str, Any]:
        """Browse celltypes / tissues in Census via an `obs`-backed crosstab.

        Three usage modes, all using the same tool:

        - **`tissue` only** (e.g., user says "design for lung"): returns
          ranked celltypes available in that tissue. Agent should typically
          ask the user which celltype to target via AskUserQuestion.

        - **`cell_type` only** (e.g., "design for hepatocyte"): returns the
          tissues that celltype appears in, ranked by count. Useful for
          surfacing whether the celltype is unambiguously one tissue (e.g.,
          hepatocyte → 92% liver) or spread across many.

        - **both `tissue` and `cell_type`**: returns the joint count and a
          biological-plausibility flag. Agent should warn the user if the
          combination is rare (< some threshold of cells).

        - **`contains`** is an additional substring filter on celltype labels,
          orthogonal to the above. Useful with no other filters when the
          user gave a vague hint ("something hepatic").

        Backed by a single `get_obs` call with `is_primary_data == True` to
        deduplicate cells that appear in multiple datasets.

        Args:
            organism: "human" or "mouse".
            tissue: optional tissue name (e.g., "lung", "liver").
            cell_type: optional celltype name (e.g., "hepatocyte", "T cell").
            contains: optional case-insensitive substring on the celltype
                label (e.g., "hepato").
            top_n: cap on returned rows.
            use_tissue_general: filter on `tissue_general` (coarse) when
                True, else on `tissue` (fine, e.g., "caudate lobe of liver").
                Default True.

        Returns:
            Mode-dependent dict — see the function body for the exact shape
            in each case.
        """
        import cellxgene_census

        org_tiledb, org_api = _normalize_organism(organism)
        tissue_col = "tissue_general" if use_tissue_general else "tissue"

        # Build the obs value_filter
        clauses = ["is_primary_data == True"]
        if tissue is not None:
            clauses.append(f"{tissue_col} == '{tissue}'")
        if cell_type is not None:
            clauses.append(f"cell_type == '{cell_type}'")
        value_filter = " and ".join(clauses)

        # Pull the disambiguation-relevant columns once. Adding
        # cell_type_ontology_term_id + development_stage[_ontology_term_id]
        # is free at the SOMA layer (same network round-trip) but lets us
        # surface per-celltype age breakdowns so the agent can reason about
        # ambiguity (e.g., prenatal-only matches → clarify with the user).
        _wanted_cols = [
            "cell_type",
            "cell_type_ontology_term_id",
            tissue_col,
            "development_stage",
            "development_stage_ontology_term_id",
        ]
        with cellxgene_census.open_soma(census_version=self.census_version) as census:
            obs = cellxgene_census.get_obs(
                census,
                org_api,
                column_names=_wanted_cols,
                value_filter=value_filter,
            )

        # Pre-classify stages once for later groupby operations.
        if "development_stage" in obs.columns and len(obs) > 0:
            obs = obs.copy()
            obs["_stage_class"] = (
                obs["development_stage"].astype(str).map(_classify_stage)
            )
        elif len(obs) > 0:
            obs = obs.copy()
            obs["_stage_class"] = "other"

        n_cells = int(len(obs))

        # Mode A: only tissue → list celltypes in that tissue
        if tissue is not None and cell_type is None:
            counts = obs["cell_type"].value_counts()
            # Census obs columns are categorical; value_counts can include
            # unused categories with 0 cells. Drop them before substring
            # filtering so broad terms like "beta" do not surface
            # zero-count alpha-beta T-cell categories in pancreas queries.
            counts = counts[counts > 0]
            if contains is not None:
                counts = counts[
                    counts.index.to_series()
                    .str.contains(contains, case=False, na=False)
                ]
            top = counts.head(top_n)
            matched_cells = int(counts.sum())
            top_ct_names = [str(ct) for ct in top.index]
            ct_stats = _celltype_stats(obs, top_ct_names)
            coverage = _coverage_summary(
                obs,
                tissue_col=tissue_col,
                total_in_tissue=n_cells,
                matched_ct_names=top_ct_names,
                matched_cells=matched_cells,
            )
            if counts.shape[0] == 0:
                guidance = (
                    "No celltypes matched the tissue/contains filters. Broaden "
                    "or revise the `contains` term before optimization. For "
                    "example, Census may label pancreatic beta cells as "
                    "'type B pancreatic cell' rather than using the word 'beta'."
                )
            elif counts.shape[0] > 1:
                guidance = (
                    "Multiple celltypes match this tissue. If the user did "
                    "not specify a celltype, ask them which one to target "
                    "before invoking grelu_optimize."
                )
            else:
                guidance = "Only one celltype in this tissue — safe to proceed."
            top_celltypes_out = [
                {
                    "cell_type": ct,
                    "n_cells": int(c),
                    **ct_stats.get(ct, {
                        "cell_type_ontology_term_id": "",
                        "stage_breakdown": {"prenatal": 0, "postnatal": 0, "other": 0},
                        "predominant_stage": "other",
                    }),
                }
                for ct, c in zip(top_ct_names, top.values)
            ]
            return {
                "mode": "celltypes_in_tissue",
                "organism": organism,
                "tissue": tissue,
                "contains": contains,
                "n_cells_in_tissue": n_cells,
                "n_distinct_celltypes": int(counts.shape[0]),
                "top_celltypes": top_celltypes_out,
                "coverage_summary": coverage,
                "guidance": guidance,
                "census_version": self.census_version,
            }

        # Mode B: only cell_type → list tissues containing it
        if cell_type is not None and tissue is None:
            counts = obs[tissue_col].value_counts()
            counts = counts[counts > 0]
            top = counts.head(top_n)
            total = int(counts.sum())
            dominant_frac = float(top.iloc[0] / total) if total > 0 else 0.0
            if total == 0:
                guidance = (
                    "No cells matched this cell_type filter. Revise the label "
                    "using census_browse without cell_type or with a broader "
                    "contains query before optimization."
                )
            elif dominant_frac > 0.7:
                guidance = (
                    f"Celltype is dominantly in {top.index[0]!r} "
                    f"({dominant_frac:.1%} of cells) — safe to proceed with "
                    f"that tissue."
                )
            else:
                guidance = (
                    "Celltype is spread across multiple tissues; ask the "
                    "user which tissue context they want."
                )
            return {
                "mode": "tissues_for_celltype",
                "organism": organism,
                "cell_type": cell_type,
                "n_cells": n_cells,
                "n_distinct_tissues": int(counts.shape[0]),
                "dominant_tissue": str(top.index[0]) if total > 0 else None,
                "dominant_fraction": dominant_frac,
                "top_tissues": [
                    {"tissue": str(t), "n_cells": int(c)}
                    for t, c in top.items()
                ],
                "guidance": guidance,
                "census_version": self.census_version,
            }

        # Mode C: both → joint count, plausibility flag
        if cell_type is not None and tissue is not None:
            return {
                "mode": "joint",
                "organism": organism,
                "tissue": tissue,
                "cell_type": cell_type,
                "n_cells": n_cells,
                "biologically_plausible": n_cells >= 100,
                "guidance": (
                    f"Found {n_cells:,} cells matching the {cell_type!r} × "
                    f"{tissue!r} combination — proceed."
                    if n_cells >= 100 else
                    f"Only {n_cells:,} cells match this celltype × tissue. "
                    "This is biologically rare or possibly mislabeled. "
                    "Confirm with the user before designing."
                ),
                "census_version": self.census_version,
            }

        # Mode D: neither tissue nor cell_type — atlas-wide top celltypes
        # (with optional contains filter)
        counts = obs["cell_type"].value_counts()
        counts = counts[counts > 0]
        if contains is not None:
            counts = counts[
                counts.index.to_series()
                .str.contains(contains, case=False, na=False)
            ]
        top = counts.head(top_n)
        matched_cells = int(counts.sum())
        top_ct_names = [str(ct) for ct in top.index]
        ct_stats = _celltype_stats(obs, top_ct_names)
        coverage = _coverage_summary(
            obs,
            tissue_col=tissue_col,
            total_in_tissue=n_cells,
            matched_ct_names=top_ct_names,
            matched_cells=matched_cells,
        )
        guidance = (
            "No atlas celltypes matched the contains filter. Broaden or revise "
            "the query before optimizing."
            if counts.shape[0] == 0 else
            "No tissue or celltype filter given. If the user has a "
            "tissue or celltype in mind, ask them to specify."
        )
        top_celltypes_out = [
            {
                "cell_type": ct,
                "n_cells": int(c),
                **ct_stats.get(ct, {
                    "cell_type_ontology_term_id": "",
                    "stage_breakdown": {"prenatal": 0, "postnatal": 0, "other": 0},
                    "predominant_stage": "other",
                }),
            }
            for ct, c in zip(top_ct_names, top.values)
        ]
        return {
            "mode": "atlas_wide",
            "organism": organism,
            "contains": contains,
            "n_cells_total": n_cells,
            "n_distinct_celltypes": int(counts.shape[0]),
            "top_celltypes": top_celltypes_out,
            "coverage_summary": coverage,
            "guidance": guidance,
            "census_version": self.census_version,
        }

    # Backwards-compat alias (in case any caller already used this name)
    search_celltypes = browse_celltypes

    # `validate_expression` (mean/var lookup) and `de_genes` (Wilcoxon markers
    # via scanpy) are scoped for the follow-up PR — see
    # `docs/design/census-integration-plan.md` for the design.
