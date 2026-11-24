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

# Interactive expression queries must not inherit Census's 1 GiB initial
# buffers and TileDB's multi-GiB/host-wide parallel reader defaults. These are
# backend budgets, not a hard process RSS limit (metadata/Python remain extra).
EXPRESSION_TILEDB_CONFIG = {
    "py.init_buffer_bytes": 8 * 1024**2,
    "soma.init_buffer_bytes": 8 * 1024**2,
    # The pinned human Census needs ~197 MiB just for fragment R-tree metadata.
    "sm.mem.total_budget": 512 * 1024**2,
    "sm.memory_budget": 64 * 1024**2,
    "sm.memory_budget_var": 64 * 1024**2,
    # The sparse reader charges the ~197 MiB fragment index and ~133 MiB
    # tile offsets to its array-data share. The default 10% of 512 MiB fails.
    "sm.mem.reader.sparse_unordered_with_dups.ratio_array_data": 0.8,
    "sm.mem.reader.sparse_unordered_with_dups.ratio_coords": 0.1,
    "sm.mem.tile_upper_memory_limit": 256 * 1024**2,
    "sm.compute_concurrency_level": 2,
    "sm.io_concurrency_level": 2,
}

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


# Cap on the enumerated tissue vocabulary returned to the caller. Human
# `tissue_general` holds 70 values (Census 2025-11-08); the fine `tissue`
# column (`use_tissue_general=False`) holds far more, so bound the emitted
# list and let `n_valid_tissue_values` report the untruncated count.
_MAX_TISSUE_VOCAB = 120

# Row cap on a Census `get_obs` read that has neither a `tissue` nor a
# `cell_type` clause (Mode D / the shared fetch above it). Without either
# clause the read pulls the whole organism primary-data obs table before
# `top_n` narrows anything — this bounds that read to a fixed row range
# instead of leaving it unbounded. It is a mitigation, not a guarantee of a
# representative sample: `coords` slices by `soma_joinid`, not by tissue or
# celltype diversity.
_MAX_UNSCOPED_CENSUS_ROWS = 2_000_000


def _tissue_vocabulary(obs: "Any", tissue_col: str) -> List[str]:
    """Every value ``tissue_col`` can take, read off the categorical dtype.

    Census obs columns are dictionary-encoded and the dictionary survives a
    filtered read that matches zero rows (verified against Census 2025-11-08
    on 2026-08-31: a `tissue_general == 'muscle'` read returns 0 rows and
    still carries all 70 categories), so this costs no extra query. Returns
    [] when the column is missing or not categorical.
    """
    if obs is None or tissue_col not in getattr(obs, "columns", []):
        return []
    col = obs[tissue_col]
    cats = getattr(getattr(col, "cat", None), "categories", None)
    if cats is not None:
        return sorted(str(c) for c in cats)
    try:
        return sorted({str(v) for v in col.unique()})
    except Exception:  # pragma: no cover - defensive
        return []


def _closest_tissue_values(query: str, vocabulary: Iterable[str]) -> List[str]:
    """Unverified string-similarity candidates for an unrecognised tissue.

    This is deliberately NOT a single best-match answer. Against the real
    70-value human vocabulary, `difflib.get_close_matches("skeletal muscle",
    vocab, cutoff=0.6)` returns only `['skeletal system']` (ratio 0.667) —
    "musculature" scores 0.462 and is dropped by the cutoff, so a
    single-ranked-answer suggester would confidently point at bone for a
    muscle query. To recover it, union difflib's candidates with any
    vocabulary value that shares a >=4-character word-prefix with any
    whitespace-split token of the query ("muscle" and "musculature" both
    start "musc"). The caller must still check the result against
    `valid_tissue_values` rather than trust a single name.
    """
    import difflib

    vocab = [str(v) for v in vocabulary]
    q = (query or "").lower().strip()
    if not q:
        return []

    # Substring both ways catches "lungs" -> "lung".
    hits = [v for v in vocab if q in v.lower() or v.lower() in q]

    lowered = {v.lower(): v for v in vocab}
    for low in difflib.get_close_matches(q, list(lowered), n=5, cutoff=0.6):
        match = lowered[low]
        if match not in hits:
            hits.append(match)

    q_tokens = [t for t in q.split() if len(t) >= 4]
    for v in vocab:
        if v in hits:
            continue
        v_words = [w for w in v.lower().split() if len(w) >= 4]
        if any(t[:4] == w[:4] for t in q_tokens for w in v_words):
            hits.append(v)

    return hits[:8]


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


# scanpy's Wilcoxon rank_genes_groups needs a usable sample per group; a group
# of 1 cell raises rather than degrading. Groups below this are dropped from the
# comparison and reported, instead of poisoning the whole call.
MIN_GROUP_CELLS = 3


def _stratified_cell_ids(
    obs: "Any",
    target_celltype: str,
    max_cells: int,
    seed: int,
    per_celltype: bool = False,
) -> tuple["Any", list[str]]:
    """Pick <= ``max_cells`` soma_joinids, returning ``(ids, dropped_celltypes)``.

    Selection happens on an obs-only frame so the caller can restrict the
    expression fetch with ``obs_coords``.  Fetching first and subsampling after
    materializes the full cells x genes matrix -- measured at 95 GB RSS for a
    ``max_cells=4000`` request against human heart, because the "rest" strategy
    matches every cell in the tissue.

    Two balancing modes, because the two reference strategies group differently:

    ``per_celltype=False`` (the "rest" strategy) -- target vs everything-else,
    since downstream collapses off-targets into a single ``other`` group. An even
    split protects a rare target, which a uniform sample can miss entirely.

    ``per_celltype=True`` (the "explicit" strategy) -- an even split across EVERY
    named celltype, because downstream groups by ``cell_type`` and each off-target
    is its own group. Pooling them and sampling once lets a rare off-target land
    with a single cell, which makes scanpy raise. Observed live: a real agent run
    requesting three explicit cardiac off-targets failed with "many groups with
    n=1 after subsampling" while the same query in rest-mode succeeded.

    Groups that cannot reach ``MIN_GROUP_CELLS`` are dropped and returned so the
    caller can report them rather than fail opaquely.
    """
    import numpy as np

    rng = np.random.default_rng(seed)
    ids_by_ct = {
        str(ct): grp["soma_joinid"].to_numpy()
        for ct, grp in obs.groupby("cell_type", observed=True)
    }
    ids_by_ct = {ct: ids for ct, ids in ids_by_ct.items() if len(ids)}

    if not per_celltype:
        target_ids = ids_by_ct.get(target_celltype, np.array([], dtype=np.int64))
        off_ids = np.concatenate(
            [ids for ct, ids in ids_by_ct.items() if ct != target_celltype]
        ) if len(ids_by_ct) > (1 if target_celltype in ids_by_ct else 0) else np.array([], dtype=np.int64)

        if len(target_ids) + len(off_ids) <= max_cells:
            return np.concatenate([target_ids, off_ids]), []

        half = max(1, max_cells // 2)
        n_target = min(len(target_ids), half)
        n_off = min(len(off_ids), max_cells - n_target)
        n_target = min(len(target_ids), max_cells - n_off)
        if len(target_ids) > n_target:
            target_ids = rng.choice(target_ids, size=n_target, replace=False)
        if len(off_ids) > n_off:
            off_ids = rng.choice(off_ids, size=n_off, replace=False)
        return np.concatenate([target_ids, off_ids]), []

    # Per-celltype: drop groups too small to survive, then split the budget
    # evenly over the survivors, redistributing whatever small groups don't use.
    dropped = sorted(ct for ct, ids in ids_by_ct.items() if len(ids) < MIN_GROUP_CELLS)
    keep = {ct: ids for ct, ids in ids_by_ct.items() if len(ids) >= MIN_GROUP_CELLS}
    if not keep:
        return np.array([], dtype=np.int64), dropped

    remaining, groups_left = max_cells, len(keep)
    chosen = []
    # Smallest first: each takes at most its fair share, and any shortfall rolls
    # forward to the larger groups instead of being lost.
    for ct in sorted(keep, key=lambda c: len(keep[c])):
        share = max(MIN_GROUP_CELLS, remaining // max(1, groups_left))
        take = min(len(keep[ct]), share)
        ids = keep[ct]
        chosen.append(rng.choice(ids, size=take, replace=False) if len(ids) > take else ids)
        remaining -= take
        groups_left -= 1
    return np.concatenate(chosen), dropped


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
            clauses.append(f"{tissue_col} == {tissue!r}")
        if cell_type is not None:
            clauses.append(f"cell_type == {cell_type!r}")
        value_filter = " and ".join(clauses)

        # Neither filter narrows the query (Mode D below): the read pulls
        # the whole organism primary-data obs table before `top_n` is ever
        # applied. Bound it with a row cap rather than leaving it unbounded
        # — this is the read that took the whole-organism route to 1800s+
        # when reached tissue-free (see census_tools.py Mode D docstring).
        unscoped_read = tissue is None and cell_type is None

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
        get_obs_kwargs: Dict[str, Any] = {
            "column_names": _wanted_cols,
            "value_filter": value_filter,
        }
        if unscoped_read:
            get_obs_kwargs["coords"] = slice(0, _MAX_UNSCOPED_CENSUS_ROWS)

        with cellxgene_census.open_soma(census_version=self.census_version) as census:
            obs = cellxgene_census.get_obs(census, org_api, **get_obs_kwargs)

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

            # `n_cells == 0` means the TISSUE filter matched nothing before
            # any celltype filter ran, so an empty `counts` says nothing
            # about `contains`. Blaming `contains` here (the old behaviour)
            # named the one parameter the caller may not have set, and
            # pointed toward re-issuing the call without a tissue — which
            # lands on the unbounded Mode D read below. Only compute the
            # vocabulary lookup when it is actually needed: a recognised
            # tissue with zero matches is a genuine `contains` miss.
            #
            # An empty vocabulary is NOT evidence that the tissue is wrong.
            # `_tissue_vocabulary` returns [] when the column is absent or not
            # dictionary-encoded, and the fallback it uses then reads
            # `.unique()` on a frame that has zero rows by construction, so it
            # returns [] as well. Reading "no vocabulary" as "not in the
            # vocabulary" would tell the caller that a valid tissue does not
            # exist and point it at an empty `valid_tissue_values`. The three
            # states are reported apart: True, False, and None for undecided.
            tissue_recognised: Optional[bool]
            if n_cells > 0:
                tissue_recognised = True
                tissue_vocab: List[str] = []
                near_tissues: List[str] = []
            else:
                tissue_vocab = _tissue_vocabulary(obs, tissue_col)
                if not tissue_vocab:
                    tissue_recognised = None
                    near_tissues = []
                else:
                    tissue_recognised = str(tissue) in tissue_vocab
                    near_tissues = (
                        [] if tissue_recognised
                        else _closest_tissue_values(str(tissue), tissue_vocab)
                    )

            if tissue_recognised is None:
                # Zero cells matched the tissue clause and the vocabulary could
                # not be read, so neither the tissue name nor `contains` is
                # established as the cause. Say that, and name no list to pick
                # from, because there is none.
                guidance = (
                    f"The {tissue_col} filter {str(tissue)!r} matched zero "
                    f"cells before any celltype filter ran, so the `contains` "
                    f"filter is not the cause. Census did not return a "
                    f"{tissue_col} vocabulary for this read, so this tool "
                    f"CANNOT say whether {str(tissue)!r} is a real "
                    f"{tissue_col} value: `tissue_recognised` is null and "
                    f"`valid_tissue_values` is empty for that reason, not "
                    f"because the vocabulary is empty. Check the spelling "
                    f"against the CZ CELLxGENE schema before concluding that "
                    f"this tissue holds no cells."
                )
            elif not tissue_recognised:
                contains_note = (
                    "it was not set" if contains is None else f"it was {contains!r}"
                )
                near_note = (
                    f" Possible matches by string similarity (unverified — "
                    f"check against `valid_tissue_values` before using): "
                    f"{', '.join(near_tissues)}."
                    if near_tissues else ""
                )
                fine_note = (
                    " If this is a fine-grained tissue name (e.g. 'caudate "
                    "lobe of liver') rather than a broad category, retry "
                    "with use_tissue_general=False instead."
                    if tissue_col == "tissue_general" else ""
                )
                guidance = (
                    f"Census has no {tissue_col} value {str(tissue)!r}: this "
                    f"query matched zero cells before any celltype filter "
                    f"ran, so the `contains` filter is not the cause "
                    f"({contains_note}). Re-issue this call with a tissue "
                    f"from `valid_tissue_values`.{near_note}{fine_note} Do "
                    f"not simply drop the tissue and retry this same lookup "
                    f"with `contains` alone — on model=\"census\" that "
                    f"switches to the unscoped read, which this tool caps "
                    f"at {_MAX_UNSCOPED_CENSUS_ROWS:,} rows but which can "
                    f"still take minutes."
                )
            elif counts.shape[0] == 0:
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
                "tissue_recognised": tissue_recognised,
                "valid_tissue_values": (
                    [] if tissue_recognised is True
                    else tissue_vocab[:_MAX_TISSUE_VOCAB]
                ),
                # Emit 0 alongside the suppressed [] in the recognised case
                # rather than the full vocabulary count next to an empty
                # list — the vocabulary is only computed at all when the
                # tissue was NOT recognised (see above). It is also 0 when
                # `tissue_recognised` is null, because no vocabulary was read.
                "n_valid_tissue_values": (
                    0 if tissue_recognised is True else len(tissue_vocab)
                ),
                "closest_tissue_values": near_tissues,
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
        guidance += (
            f" This read has no `tissue` or `cell_type` filter, so it is "
            f"capped at the first {_MAX_UNSCOPED_CENSUS_ROWS:,} cells "
            f"server-side before ranking — pass `tissue=` for a complete, "
            f"per-tissue count instead of this atlas-wide cap."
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

    # ------------------------------------------------------------------
    # Tool 2: validate_expression — mean/var of a gene list in a celltype
    # ------------------------------------------------------------------
    def validate_expression(
        self,
        gene_ids: List[str],
        target_celltype: str,
        organism: str = "human",
        tissue: Optional[str] = None,
        use_tissue_general: bool = True,
        max_cells: int = 100_000,
        seed: int = 0,
    ) -> Dict[str, Any]:
        """Population mean/variance for each gene in a target celltype.

        Useful for sanity-checking a gReLU-designed sequence: after design,
        look up the expression level of nearby marker genes in the target
        celltype to confirm the agent's biological premise.

        Backed by `cellxgene_census.experimental.pp.mean_variance` over a
        SOMA query filtered by celltype (and optionally tissue). Always
        applies `is_primary_data == True` to dedupe.

        Args:
            gene_ids: list of Ensembl IDs (e.g., ['ENSG00000118137']).
                Symbols are NOT accepted — Census uses Ensembl.
            target_celltype: exact celltype label.
            organism: "human" or "mouse".
            tissue: optional tissue restriction.
            use_tissue_general: True → coarse `tissue_general`; False → fine.

        Returns:
            Dict with: organism, target_celltype, tissue, n_cells,
            n_genes_requested, n_genes_found, genes [list of dicts],
            missing_gene_ids, guidance, census_version.

        max_cells caps expression streaming (default 100,000); seed controls
        uniform sampling without replacement. Variance uses ddof=1 and is null
        when only one cell matches. Observation IDs alone are read
        for all matches. Rare genes and donor imbalance can remain uncertain.

        The 100k-cell, three-gene latency target has not been validated;
        native sparse-array reads can take over 100 seconds.
        """
        if isinstance(max_cells, bool) or not isinstance(max_cells, int) or max_cells < 2:
            raise ValueError("max_cells must be an integer >= 2")
        if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
            raise ValueError("seed must be a nonnegative integer")
        if not isinstance(gene_ids, (list, tuple)) or not gene_ids or any(not isinstance(g, str) or not g.strip() for g in gene_ids):
            raise ValueError("gene_ids must contain nonempty Ensembl IDs")
        import numpy as np
        import hashlib
        import cellxgene_census
        import tiledbsoma
        from cellxgene_census.experimental.pp import mean_variance

        org_tiledb, org_api = _normalize_organism(organism)
        tissue_col = "tissue_general" if use_tissue_general else "tissue"

        # SOMA parses Python string literals. repr preserves quotes and
        # backslashes as label text instead of changing the filter expression.
        clauses = [
            "is_primary_data == True",
            f"cell_type == {target_celltype!r}",
        ]
        if tissue is not None:
            clauses.append(f"{tissue_col} == {tissue!r}")
        obs_value_filter = " and ".join(clauses)

        ids_quoted = ", ".join(repr(gid) for gid in gene_ids)
        var_value_filter = f"feature_id in [{ids_quoted}]"

        with cellxgene_census.open_soma(
            census_version=self.census_version, tiledb_config=dict(EXPRESSION_TILEDB_CONFIG)
        ) as census:
            obs = cellxgene_census.get_obs(
                census, org_api, column_names=["soma_joinid"],
                value_filter=obs_value_filter,
            )
            ids = np.sort(obs["soma_joinid"].to_numpy(dtype=np.int64))
            n_matching = len(ids)
            if n_matching > max_cells:
                ids = np.sort(np.random.default_rng(seed).choice(ids, max_cells, replace=False))
            sampling = {
                "tiledb_config": dict(EXPRESSION_TILEDB_CONFIG),
                "n_cells_matching": n_matching, "max_cells": max_cells,
                "seed": seed, "subsampled": n_matching > max_cells,
                "sampling_method": "uniform_without_replacement",
                "variance_ddof": 1,
                "sample_joinids_sha256": hashlib.sha256(ids.astype("<i8").tobytes()).hexdigest(),
            }
            # Avoid constructing an expression query for an empty selection.
            if n_matching == 0:
                return {
                    **sampling,
                    "organism": organism,
                    "target_celltype": target_celltype,
                    "tissue": tissue,
                    "n_cells": 0,
                    "n_genes_requested": len(gene_ids),
                    "n_genes_found": 0,
                    "genes": [],
                    "missing_gene_ids": list(gene_ids),
                    "guidance": (
                        "No cells found for this celltype × tissue "
                        "combination. Run census_browse first to confirm "
                        "the celltype label exists."
                    ),
                    "census_version": self.census_version,
                }

            with census["census_data"][org_tiledb].axis_query(
                measurement_name="RNA",
                obs_query=tiledbsoma.AxisQuery(coords=(ids,)),
                var_query=tiledbsoma.AxisQuery(value_filter=var_value_filter),
            ) as query:
                n_cells = int(query.n_obs)
                n_vars = int(query.n_vars)

                if n_vars == 0:
                    return {
                        **sampling,
                        "organism": organism,
                        "target_celltype": target_celltype,
                        "tissue": tissue,
                        "n_cells": n_cells,
                        "n_genes_requested": len(gene_ids),
                        "n_genes_found": 0,
                        "genes": [],
                        "missing_gene_ids": list(gene_ids),
                        "guidance": (
                            "None of the requested gene IDs were found in "
                            "Census. Confirm Ensembl IDs (Census uses "
                            "feature_id, not gene symbols)."
                        ),
                        "census_version": self.census_version,
                    }

                mv = mean_variance(
                    query, axis=0, calculate_mean=True,
                    calculate_variance=n_cells > 1, ddof=1,
                )
                var = (
                    query.var(column_names=["feature_id", "feature_name", "soma_joinid"])
                    .concat()
                    .to_pandas()
                    .set_index("soma_joinid")
                )

        merged = var.join(mv)
        found_ids = set(merged["feature_id"].tolist())
        missing = [gid for gid in gene_ids if gid not in found_ids]

        genes = [
            {
                "feature_id": str(row["feature_id"]),
                "feature_name": str(row.get("feature_name", "")),
                "mean": float(row["mean"]),
                "variance": float(row["variance"]) if n_cells > 1 else None,
            }
            for _, row in merged.iterrows()
        ]
        genes.sort(key=lambda g: g["mean"], reverse=True)

        return {
            **sampling,
            "organism": organism,
            "target_celltype": target_celltype,
            "tissue": tissue,
            "n_cells": n_cells,
            "n_genes_requested": len(gene_ids),
            "n_genes_found": len(genes),
            "genes": genes,
            "missing_gene_ids": missing,
            "guidance": (
                f"Computed expression for {len(genes)}/{len(gene_ids)} "
                f"requested genes across {n_cells:,} {target_celltype} cells."
                + (" Variance is undefined for one cell (ddof=1); reported as null." if n_cells == 1 else "")
                + (" Uniform cell subsampling estimates pooled-cell expression; it does not guarantee a relative-error bound or donor balance." if sampling["subsampled"] else "")
                + (f" {len(missing)} gene IDs not found in Census var table."
                   if missing else "")
            ),
            "census_version": self.census_version,
        }

    # ------------------------------------------------------------------
    # Tool 3: de_genes — Wilcoxon top-N markers via scanpy
    # ------------------------------------------------------------------
    def de_genes(
        self,
        target_celltype: str,
        organism: str = "human",
        off_target_celltypes: Optional[List[str]] = None,
        tissue: Optional[str] = None,
        n_genes: int = 50,
        max_cells: int = 50000,
        use_tissue_general: bool = True,
        seed: int = 0,
    ) -> Dict[str, Any]:
        """Wilcoxon top-N marker genes for target vs off-target celltypes.

        Subsamples to `max_cells` total before running scanpy
        `rank_genes_groups(method="wilcoxon")`. Returns top-N genes by
        score with log-fold-change and adjusted p-value.

        Useful for picking endogenous regulatory regions: top markers'
        promoters are good candidate ISM seeds for cell-type-specific
        enhancer design.

        Args:
            target_celltype: exact celltype label.
            organism: "human" or "mouse".
            off_target_celltypes: list of celltypes to compare against.
                If None, target is compared vs every other celltype in the
                query result ("rest" strategy).
            tissue: optional tissue restriction.
            n_genes: top-N genes to return.
            max_cells: subsample cap (default 50,000).
            use_tissue_general: coarse vs fine tissue column.
            seed: random seed for subsampling reproducibility.

        Returns:
            Dict with: organism, target_celltype, off_target_celltypes,
            tissue, method, n_cells_used, n_cells_target, n_cells_off,
            subsampled, max_cells, top_genes [list with feature_id,
            feature_name, score, log2fc, pval, adj_pval, rank], guidance.

        Performance: ~30-90s for max_cells=50,000; ~10s for max_cells=5,000.
        Cells > max_cells are always subsampled.
        """
        import cellxgene_census
        import numpy as np
        import scanpy as sc

        org_tiledb, org_api = _normalize_organism(organism)
        tissue_col = "tissue_general" if use_tissue_general else "tissue"

        if off_target_celltypes:
            cts = [target_celltype] + list(off_target_celltypes)
            ct_quoted = ", ".join(repr(c) for c in cts)
            ct_clause = f"cell_type in [{ct_quoted}]"
            reference_strategy = "explicit"
        else:
            ct_clause = None
            reference_strategy = "rest"

        clauses = ["is_primary_data == True"]
        if ct_clause is not None:
            clauses.append(ct_clause)
        if tissue is not None:
            clauses.append(f"{tissue_col} == {tissue!r}")
        obs_value_filter = " and ".join(clauses)

        # Two-stage fetch. Stage 1 reads obs only (2 columns) to choose which
        # cells to pull; stage 2 pulls expression for just those cells via
        # obs_coords. Passing obs_value_filter straight to get_anndata
        # materializes every matching cell x every gene BEFORE max_cells is
        # applied -- 95 GB RSS for a max_cells=4000 human-heart request, because
        # the "rest" strategy matches the whole tissue.
        with cellxgene_census.open_soma(census_version=self.census_version) as census:
            obs_index = cellxgene_census.get_obs(
                census,
                org_api,
                column_names=["soma_joinid", "cell_type"],
                value_filter=obs_value_filter,
            )
            n_matching = int(len(obs_index))
            selected_ids, dropped_celltypes, adata = [], [], None
            if n_matching:
                # The explicit strategy groups by cell_type downstream, so every
                # named off-target is its own scanpy group and must be sampled
                # in its own right.
                selected_ids, dropped_celltypes = _stratified_cell_ids(
                    obs_index,
                    target_celltype,
                    max_cells,
                    seed,
                    per_celltype=(reference_strategy == "explicit"),
                )
            if len(selected_ids):
                adata = cellxgene_census.get_anndata(
                    census,
                    organism=org_api,
                    obs_coords=selected_ids,
                    obs_column_names=["cell_type"],
                    var_column_names=["feature_id", "feature_name"],
                )

        if adata is None:
            if dropped_celltypes:
                guidance = (
                    f"Every celltype in the query had fewer than {MIN_GROUP_CELLS} "
                    f"cells and was dropped: {dropped_celltypes}. Wilcoxon DE needs "
                    "a usable sample per group. Broaden the tissue filter, or "
                    "confirm these labels exist at scale via census_browse."
                )
            else:
                guidance = (
                    "No cells matched the filter. Confirm celltype labels "
                    "via census_browse before retrying."
                )
            return {
                "organism": organism,
                "target_celltype": target_celltype,
                "off_target_celltypes": off_target_celltypes,
                "tissue": tissue,
                "method": "wilcoxon",
                "n_cells_used": 0,
                "dropped_celltypes": dropped_celltypes,
                "top_genes": [],
                "guidance": guidance,
                "census_version": self.census_version,
            }

        subsampled = len(selected_ids) < n_matching

        # adata.var.index defaults to positional string IDs ('0','1',...).
        # Reindex by feature_id so scanpy's rank_genes_groups output uses
        # Ensembl IDs as gene names.
        if "feature_id" in adata.var.columns:
            adata.var_names = adata.var["feature_id"].astype(str).values
            adata.var.index.name = "feature_id"

        if adata.n_obs == 0:
            return {
                "organism": organism,
                "target_celltype": target_celltype,
                "off_target_celltypes": off_target_celltypes,
                "tissue": tissue,
                "method": "wilcoxon",
                "n_cells_used": 0,
                "top_genes": [],
                "guidance": (
                    "No cells matched the filter. Confirm celltype labels "
                    "via census_browse before retrying."
                ),
                "census_version": self.census_version,
            }

        n_target = int((adata.obs["cell_type"] == target_celltype).sum())
        n_off = int(adata.n_obs - n_target)
        if n_target == 0:
            return {
                "organism": organism,
                "target_celltype": target_celltype,
                "off_target_celltypes": off_target_celltypes,
                "tissue": tissue,
                "method": "wilcoxon",
                "n_cells_used": int(adata.n_obs),
                "n_cells_target": 0,
                "n_cells_off": n_off,
                "top_genes": [],
                "guidance": (
                    f"No cells of celltype {target_celltype!r} after "
                    "filter+subsample. Increase max_cells or remove "
                    "off_target restrictions."
                ),
                "census_version": self.census_version,
            }
        if n_off == 0:
            return {
                "organism": organism,
                "target_celltype": target_celltype,
                "off_target_celltypes": off_target_celltypes,
                "tissue": tissue,
                "method": "wilcoxon",
                "n_cells_used": int(adata.n_obs),
                "n_cells_target": n_target,
                "n_cells_off": 0,
                "top_genes": [],
                "guidance": (
                    "No off-target cells in the query — DE requires both "
                    "groups. Provide off_target_celltypes explicitly or "
                    "remove the tissue filter."
                ),
                "census_version": self.census_version,
            }

        sc.pp.normalize_total(adata, target_sum=1e4)
        sc.pp.log1p(adata)

        if reference_strategy == "rest":
            adata.obs["_de_group"] = np.where(
                adata.obs["cell_type"] == target_celltype, target_celltype, "other"
            )
            groupby = "_de_group"
            reference = "other"
        else:
            # Census returns cell_type as a pandas Categorical carrying EVERY
            # celltype in the organism's schema, not just the ones we fetched.
            # scanpy iterates the categories, so grouping on the raw column asks
            # it to compute statistics for hundreds of empty groups and it
            # raises: "Could not calculate statistics for groups <...>".
            #
            # This is why rest-mode worked while explicit-mode failed: rest-mode
            # builds a fresh _de_group column above, which has no unused levels.
            adata.obs["cell_type"] = (
                adata.obs["cell_type"].astype("category").cat.remove_unused_categories()
            )
            groupby = "cell_type"
            reference = "rest"

        sc.tl.rank_genes_groups(
            adata, groupby=groupby, method="wilcoxon",
            reference=reference, n_genes=n_genes,
        )

        df = sc.get.rank_genes_groups_df(adata, group=target_celltype).head(n_genes)

        # adata.var_names is now feature_id (set above); df["names"] from
        # rank_genes_groups uses var_names. Join against adata.var by index
        # to recover feature_name.
        if "feature_name" in adata.var.columns:
            feature_name_map = adata.var["feature_name"].to_dict()
            df["feature_name"] = df["names"].map(feature_name_map).fillna("")
        else:
            df["feature_name"] = ""
        # Add a feature_id column mirroring df["names"] for downstream
        # consumers that expect the explicit name.
        df["feature_id"] = df["names"]

        top_genes = [
            {
                "feature_id": str(row["names"]),
                "feature_name": str(row.get("feature_name", "") or ""),
                "score": float(row["scores"]),
                "log2fc": float(row["logfoldchanges"]),
                "pval": float(row["pvals"]),
                "adj_pval": float(row["pvals_adj"]),
                "rank": i + 1,
            }
            for i, (_, row) in enumerate(df.iterrows())
        ]

        return {
            "organism": organism,
            "target_celltype": target_celltype,
            "off_target_celltypes": off_target_celltypes if off_target_celltypes else "all_other",
            "tissue": tissue,
            "method": "wilcoxon",
            "n_cells_used": int(adata.n_obs),
            "n_cells_target": n_target,
            "n_cells_off": n_off,
            "data_source": "CELLxGENE Census",
            "cell_type_counts": {
                str(label): int(count)
                for label, count in adata.obs["cell_type"].value_counts().items()
                if count > 0
            },
            "subsampled": subsampled,
            "max_cells": max_cells,
            "dropped_celltypes": dropped_celltypes,
            "top_genes": top_genes,
            "guidance": (
                f"Computed top-{len(top_genes)} {target_celltype} markers "
                f"via Wilcoxon over {adata.n_obs:,} cells "
                f"({n_target:,} target / {n_off:,} off-target)."
                + (" Subsampled — re-run with larger max_cells for more power."
                   if subsampled else "")
                + (f" Dropped {len(dropped_celltypes)} celltype(s) with fewer than "
                   f"{MIN_GROUP_CELLS} cells: {dropped_celltypes}."
                   if dropped_celltypes else "")
            ),
            "census_version": self.census_version,
        }
