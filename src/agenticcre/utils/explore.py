"""
Gene exploration orchestration.

Wraps existing SDK tools (decima_list_celltypes, decima_filter_tasks,
decima_predict, extract_promoters) into a single explore_target() call.

All SDK imports are lazy (inside function bodies) so this module is
importable without a GPU.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from agenticcre.utils.gene_lookup import (
    get_marker_genes,
    get_tissue_group,
    get_tissue_group_info,
    lookup_target_celltype,
)


@dataclass
class GeneTarget:
    """Configuration for a gene exploration run.

    Args:
        gene_name: Gene symbol (e.g. "tbxta", "myod1").
        target_celltype: Target cell type. Auto-detected from gene_name if None.
        timepoints: Decima timepoints to query (default: ["16hpf", "24hpf"]).
        upstream: bp upstream of TSS to extract (default: 200).
        downstream: bp downstream of TSS to extract (default: 0).
        species: Species for genome/annotation lookup (default: "zebrafish").
    """

    gene_name: str
    target_celltype: Optional[str] = None
    timepoints: List[str] = field(default_factory=lambda: ["16hpf", "24hpf"])
    upstream: int = 200
    downstream: int = 0
    species: str = "zebrafish"

    def __repr__(self) -> str:
        ct = self.target_celltype or "(auto)"
        return f"GeneTarget({self.gene_name!r}, celltype={ct})"


@dataclass
class TimepointResult:
    """Per-timepoint prediction summary."""

    timepoint: str
    celltypes: List[str]
    target_indices: List[int]
    background_indices: List[int]
    target_activity: float
    background_activity: float
    specificity: float
    predictions: np.ndarray  # full prediction vector for this timepoint


@dataclass
class ExplorationResult:
    """Full result of explore_target()."""

    gene: str
    target_celltype: str
    tissue_group: Optional[str]
    tissue_group_info: Optional[dict]
    sequence: str
    sequence_coords: Dict[str, Any]
    timepoint_results: List[TimepointResult]
    marker_genes: List[str]
    summary: Dict[str, Any]


# ---------------------------------------------------------------------------
# Internal helpers (each wraps one SDK tool)
# ---------------------------------------------------------------------------

def _resolve_gene_info(target: GeneTarget) -> str:
    """Auto-detect target_celltype if not set. Returns resolved celltype."""
    if target.target_celltype is not None:
        return target.target_celltype

    ct = lookup_target_celltype(target.gene_name)
    if ct is None:
        raise ValueError(
            f"Could not auto-detect cell type for gene {target.gene_name!r}. "
            "Please set target_celltype explicitly."
        )
    return ct


def _query_celltypes(timepoint: str) -> Dict[str, Any]:
    """Wrap decima_list_celltypes (lazy import)."""
    from agenticcre.sdk.tools.decima_tools import decima_list_celltypes
    return decima_list_celltypes(timepoint=timepoint)


def _filter_tasks(target_celltype: str, timepoint: str) -> Dict[str, Any]:
    """Wrap decima_filter_tasks (lazy import).

    Handles name normalization: KNOWN_MARKERS uses underscores
    (e.g. "neural_crest") but Decima cell type names use spaces
    (e.g. "neural crest"). We try the original name first, then
    swap underscores/spaces if no targets are found.
    """
    from agenticcre.sdk.tools.decima_tools import decima_filter_tasks

    result = decima_filter_tasks(target_celltype=target_celltype, timepoint=timepoint)
    if result["target_count"] > 0:
        return result

    # Try alternate form (underscore ↔ space)
    alt = (
        target_celltype.replace("_", " ")
        if "_" in target_celltype
        else target_celltype.replace(" ", "_")
    )
    alt_result = decima_filter_tasks(target_celltype=alt, timepoint=timepoint)
    if alt_result["target_count"] > 0:
        return alt_result

    # Return original (caller can inspect target_count == 0)
    return result


def _extract_sequence(gene_name: str, upstream: int, downstream: int, species: str) -> Dict[str, Any]:
    """Wrap extract_promoters for a single gene (lazy import)."""
    from agenticcre.sdk.tools.promoter_tools import extract_promoters

    result = extract_promoters(
        genes=[gene_name],
        species=species,
        upstream=upstream,
        downstream=downstream,
    )
    if "error" in result:
        raise RuntimeError(f"Promoter extraction failed: {result['error']}")
    if result["n_found"] == 0:
        raise ValueError(
            f"Gene {gene_name!r} not found in {species} annotations. "
            f"Missing: {result['missing_genes']}"
        )
    return result["promoters"][0]


def _predict_full(sequence: str) -> Dict[str, Any]:
    """Wrap decima_predict with return_full=True (lazy import)."""
    from agenticcre.sdk.tools.decima_tools import decima_predict
    return decima_predict(sequence=sequence, return_full=True)


def _score_timepoint(
    predictions: np.ndarray,
    tasks: Dict[str, Any],
    timepoint: str,
    celltypes: List[str],
) -> TimepointResult:
    """Compute specificity for one timepoint."""
    target_idx = tasks["target_indices"]
    bg_idx = tasks["background_indices"]

    target_act = float(predictions[target_idx].mean()) if target_idx else 0.0
    bg_act = float(predictions[bg_idx].mean()) if bg_idx else 0.0

    return TimepointResult(
        timepoint=timepoint,
        celltypes=celltypes,
        target_indices=target_idx,
        background_indices=bg_idx,
        target_activity=target_act,
        background_activity=bg_act,
        specificity=target_act - bg_act,
        predictions=predictions,
    )


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def explore_target(target: GeneTarget) -> ExplorationResult:
    """
    Run the full gene exploration workflow.

    Steps:
        1. Resolve target cell type (auto-detect if needed)
        2. Extract endogenous promoter sequence
        3. For each timepoint: query cell types, filter tasks, predict, score

    Args:
        target: GeneTarget configuration.

    Returns:
        ExplorationResult with predictions, specificity, and metadata.
    """
    # 1. Resolve cell type
    celltype = _resolve_gene_info(target)
    tissue_grp = get_tissue_group(celltype)
    tissue_grp_info = get_tissue_group_info(tissue_grp) if tissue_grp else None
    markers = get_marker_genes(celltype)

    print(f"Gene:        {target.gene_name}")
    print(f"Cell type:   {celltype}")
    print(f"Tissue grp:  {tissue_grp or '(unknown)'}")
    print(f"Markers:     {', '.join(markers[:8])}{'...' if len(markers) > 8 else ''}")
    print()

    # 2. Extract endogenous sequence
    print(f"Extracting {target.upstream}bp upstream / {target.downstream}bp downstream of TSS...")
    promoter = _extract_sequence(
        target.gene_name, target.upstream, target.downstream, target.species,
    )
    seq = promoter["sequence"]
    coords = {
        "chrom": promoter["chrom"],
        "start": promoter["start"],
        "end": promoter["end"],
        "strand": promoter["strand"],
        "tss": promoter["tss"],
        "gene_id": promoter["gene_id"],
    }
    print(f"Sequence:    {seq[:40]}... ({len(seq)} bp)")
    print(f"Coords:      {coords['chrom']}:{coords['start']}-{coords['end']} ({coords['strand']})")
    print()

    # 3. Predict & score per timepoint
    timepoint_results: List[TimepointResult] = []

    for tp in target.timepoints:
        print(f"--- {tp} ---")
        ct_info = _query_celltypes(tp)
        print(f"  Cell types: {ct_info['count']}")

        tasks = _filter_tasks(celltype, tp)
        print(f"  Target tasks: {tasks['target_count']}, Background: {tasks['background_count']}")

        if tasks["target_count"] == 0:
            print(f"  WARNING: no target tasks for {celltype!r} at {tp}, skipping prediction")
            continue

        pred = _predict_full(seq)
        preds_arr = np.array(pred["predictions"])

        tp_result = _score_timepoint(preds_arr, tasks, tp, ct_info["celltypes"])
        timepoint_results.append(tp_result)

        print(f"  Target activity:  {tp_result.target_activity:.4f}")
        print(f"  Background:       {tp_result.background_activity:.4f}")
        print(f"  Specificity:      {tp_result.specificity:.4f}")
        print()

    # 4. Build summary
    summary = {
        "gene": target.gene_name,
        "target_celltype": celltype,
        "tissue_group": tissue_grp,
        "sequence_length": len(seq),
        "timepoints_analyzed": len(timepoint_results),
        "per_timepoint": [
            {
                "timepoint": r.timepoint,
                "target_activity": r.target_activity,
                "background_activity": r.background_activity,
                "specificity": r.specificity,
                "n_target_tasks": len(r.target_indices),
                "n_background_tasks": len(r.background_indices),
            }
            for r in timepoint_results
        ],
    }

    return ExplorationResult(
        gene=target.gene_name,
        target_celltype=celltype,
        tissue_group=tissue_grp,
        tissue_group_info=tissue_grp_info,
        sequence=seq,
        sequence_coords=coords,
        timepoint_results=timepoint_results,
        marker_genes=markers,
        summary=summary,
    )


# ---------------------------------------------------------------------------
# Seed generation
# ---------------------------------------------------------------------------

@dataclass
class Seed:
    """A named seed sequence for optimization."""

    name: str                       # e.g. "endogenous_tbxta", "marker_noto", "random_0"
    sequence: str                   # DNA sequence (typically 200bp)
    source: str                     # "endogenous" | "marker_promoter" | "random"
    gene: Optional[str] = None      # source gene name (if from a promoter)


def _make_random_seed(length: int, index: int, rng: np.random.RandomState) -> Seed:
    """Generate a single random DNA seed."""
    seq = "".join(rng.choice(list("ACGT"), size=length))
    return Seed(name=f"random_{index}", sequence=seq, source="random")


def generate_seeds(
    target: GeneTarget,
    strategy: str = "marker_promoters",
    n_markers: int = 5,
    n_random: int = 1,
    random_seed: int = 42,
) -> List[Seed]:
    """
    Generate seed sequences for optimization.

    Strategies:
        "endogenous"      — target gene's own promoter only
        "marker_promoters" — endogenous + top N co-marker promoters + random controls
        "random"           — only random sequences

    Args:
        target: GeneTarget with gene_name, upstream, downstream, species.
        strategy: Seed generation strategy.
        n_markers: Number of marker-gene promoters (for "marker_promoters").
        n_random: Number of random seeds to append.
        random_seed: RNG seed for reproducibility.

    Returns:
        List of Seed objects, ready to pass to decima_optimize().
    """
    # Validate strategy early (before any I/O)
    valid_strategies = ("endogenous", "marker_promoters", "random", "atac_peaks")
    if strategy not in valid_strategies:
        raise ValueError(f"Unknown strategy: {strategy!r}. "
                         f"Choose from: {valid_strategies}")

    if strategy == "atac_peaks":
        raise NotImplementedError(
            "scATAC-seq peak lookup is not yet implemented. "
            "See docs/design/gene-initialize/seed-strategy-design.md"
        )

    rng = np.random.RandomState(random_seed)
    seq_len = target.upstream + target.downstream

    if strategy == "random":
        return [_make_random_seed(seq_len, i, rng) for i in range(n_random)]

    # --- Endogenous seed (shared by "endogenous" and "marker_promoters") ---
    promoter = _extract_sequence(
        target.gene_name, target.upstream, target.downstream, target.species,
    )
    seeds: List[Seed] = [
        Seed(
            name=f"endogenous_{target.gene_name}",
            sequence=promoter["sequence"],
            source="endogenous",
            gene=target.gene_name,
        )
    ]

    if strategy == "endogenous":
        return seeds

    # strategy == "marker_promoters"
    celltype = _resolve_gene_info(target)
    markers = get_marker_genes(celltype)

    # Remove the target gene itself to avoid duplication
    gene_lower = target.gene_name.lower()
    markers = [m for m in markers if m.lower() != gene_lower]
    markers = markers[:n_markers]

    if markers:
        from agenticcre.sdk.tools.promoter_tools import extract_promoters

        result = extract_promoters(
            genes=markers,
            species=target.species,
            upstream=target.upstream,
            downstream=target.downstream,
        )
        if "error" not in result:
            for p in result["promoters"]:
                seeds.append(
                    Seed(
                        name=f"marker_{p['gene']}",
                        sequence=p["sequence"],
                        source="marker_promoter",
                        gene=p["gene"],
                    )
                )

    # Append random controls
    for i in range(n_random):
        seeds.append(_make_random_seed(seq_len, i, rng))

    return seeds
