"""
Zebrahub-Multiome peaks-parts-list query tool for the Biologist agent.

Wraps the lab's ``marker_gene_peaks.py`` utility (lives on shared HPC FS)
with side-awareness (strand-aware upstream/downstream), peak_type filtering,
and a stable dict return shape suitable for MCP serialisation.

Backed by a prebuilt 77 MB parquet cache covering 640 K Zebrahub-Multiome
peaks × 31-celltype V3 leave-one-out z-scores × Cicero linked_gene + nearest
TSS annotations.

Zebrafish-only as of 2026-05-26. ``organism != "zebrafish"`` raises
``NotImplementedError`` — no equivalent peak parts list exists for human/mouse
in this codebase.
"""

from __future__ import annotations

import gzip
import importlib
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agenticcre.data import paths


_REFERENCE_ROOT = paths.resolve("reference_root")
_DEFAULT_GTF = (
    os.path.join(
        _REFERENCE_ROOT, "zebrafish_genome_GRCz11", "genes", "genes.gtf.gz"
    )
    if _REFERENCE_ROOT
    else None
)


_TSS_CACHE: Dict[str, Tuple[str, int, str]] = {}


def _load_marker_utility():
    utility_path = paths.peak_parts_paths()["utility"]
    # Match preflight's installed-module fallback when the configured tree
    # supplies no utility. An existing configured file is authoritative.
    expected = Path(utility_path).resolve() if utility_path and Path(utility_path).is_file() else None

    def check_origin(module):
        origin = getattr(module, "__file__", None)
        if not origin or Path(origin).resolve() != expected:
            raise ImportError(
                f"marker_gene_peaks is loaded from {origin!r}, but the configured "
                f"utility is {str(expected)!r}. Start a fresh process with the "
                "intended AGENTICCRE_ZEBRAHUB_MULTIOME_DIR; the cached module was not replaced."
            )

    # Check BEFORE changing sys.path or executing another implementation.
    if expected is not None and "marker_gene_peaks" in sys.modules:
        check_origin(sys.modules["marker_gene_peaks"])
    utility_dir = str(Path(utility_path).parent) if utility_path else None
    if utility_dir:
        # A configured source already later on sys.path must still take priority.
        sys.path[:] = [utility_dir] + [entry for entry in sys.path if entry != utility_dir]
    module = importlib.import_module("marker_gene_peaks")
    if expected is not None:
        check_origin(module)
    return module.peaks_for_genes


def _lookup_tss(gene: str, gtf_path: str = _DEFAULT_GTF) -> Optional[Tuple[str, int, str]]:
    """Return ``(chrom, tss_position, strand)`` for ``gene`` or ``None``.

    On ``+`` strand, ``tss_position`` is the gene start; on ``-`` strand it is
    the gene end. The result is memoized per process.
    """
    if gene in _TSS_CACHE:
        return _TSS_CACHE[gene]
    if not gtf_path:
        return None

    needle = f'gene_name "{gene}"'
    try:
        opener = gzip.open if gtf_path.endswith(".gz") else open
        with opener(gtf_path, "rt") as fh:  # type: ignore[arg-type]
            for line in fh:
                if line.startswith("#"):
                    continue
                fields = line.rstrip("\n").split("\t")
                if len(fields) < 9 or fields[2] != "gene":
                    continue
                if needle not in fields[8]:
                    continue
                chrom = fields[0]
                start = int(fields[3])
                end = int(fields[4])
                strand = fields[6]
                tss = start if strand == "+" else end
                _TSS_CACHE[gene] = (chrom, tss, strand)
                return _TSS_CACHE[gene]
    except FileNotFoundError:
        return None
    return None


def _compute_side(
    peak_chrom: str,
    peak_center: float,
    tss: Optional[Tuple[str, int, str]],
) -> str:
    """Return ``"upstream"``, ``"downstream"``, ``"different_chrom"`` or ``"unknown"``.

    Strand-aware: on the ``+`` strand, upstream = peak_center < TSS; on the
    ``-`` strand, upstream = peak_center > TSS.
    """
    if tss is None:
        return "unknown"
    chrom, tss_pos, strand = tss
    # Cache stores chrom without the "chr" prefix; tolerate both
    pc = str(peak_chrom).lstrip("chr")
    tc = str(chrom).lstrip("chr")
    if pc != tc:
        return "different_chrom"
    if strand == "+":
        return "upstream" if peak_center < tss_pos else "downstream"
    if strand == "-":
        return "upstream" if peak_center > tss_pos else "downstream"
    return "unknown"


def peaks_from_de_genes(
    genes: List[str],
    organism: str = "zebrafish",
    target_celltype: Optional[str] = None,
    min_z: float = 2.0,
    max_distance_bp: int = 50_000,
    peak_type_keep: Optional[List[str]] = None,
    side: str = "upstream",
    include_linked: bool = True,
    include_nearest: bool = False,
    return_wide: bool = False,
    cache_path: Optional[str] = None,
    gtf_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Query Zebrahub-Multiome peaks-parts-list for a DE gene list.

    Args:
        genes: marker / DE gene symbols (case-sensitive; zebrafish symbols are
            lowercase in the cache, e.g. ``"pax2a"``).
        organism: only ``"zebrafish"`` is supported; other organisms raise
            ``NotImplementedError``.
        target_celltype: if given, peaks are sorted with peaks whose
            ``top1_celltype`` matches first, then by ``max_z`` descending.
            Matching is case-insensitive and tolerates ``_`` vs space.
        min_z: V3 leave-one-out z-score floor (filter on ``max_z``).
        max_distance_bp: peaks beyond this absolute distance from any
            matching gene's TSS are dropped.
        peak_type_keep: peak categories to keep. Default
            ``["intergenic", "promoter"]`` excludes ``exonic`` and ``intronic``
            (the "ignore peaks within gene body" rule).
        side: ``"upstream"`` keeps only peaks 5' of the gene's TSS
            (strand-aware); ``"downstream"`` keeps only 3' peaks; ``"both"``
            disables the side filter.
        include_linked: match on Cicero co-accessibility ``linked_gene``.
        include_nearest: match on ``nearest_gene`` (off by default — nearest
            can mis-anchor for genes with overlapping neighbours).
        return_wide: include the full 31-celltype z-score matrix per row.

    Returns:
        ``{"peaks": [...], "notes": str, "n_total": int, "n_returned": int,
        "filter_summary": {...}, "cache_path": str, "motif_db": None}``.
    """
    if organism != "zebrafish":
        raise NotImplementedError(
            f"peaks_from_de_genes: organism={organism!r} is not supported. "
            "Only zebrafish has a Zebrahub-Multiome peaks parts list cache."
        )
    if peak_type_keep is None:
        peak_type_keep = ["intergenic", "promoter"]
    if side not in ("upstream", "downstream", "both"):
        raise ValueError(f"side must be upstream/downstream/both, got {side!r}")

    cache_path = cache_path or paths.peak_parts_paths()["cache"]
    gtf_path = gtf_path or _DEFAULT_GTF
    if not cache_path or not os.path.isfile(cache_path):
        return {
            "peaks": [],
            "notes": f"Cache not found: {cache_path}",
            "n_total": 0,
            "n_returned": 0,
            "filter_summary": {},
            "cache_path": cache_path,
            "error": "cache_not_found",
        }

    peaks_for_genes = _load_marker_utility()
    df = peaks_for_genes(
        genes=list(genes),
        min_z=0.0,  # we'll apply min_z ourselves so we can report the drop
        include_linked=include_linked,
        include_nearest=include_nearest,
        wide=return_wide,
        cache_path=cache_path,
    )

    n_total = int(len(df))
    if n_total == 0:
        return {
            "peaks": [],
            "notes": "No peaks matched the input gene list (check gene symbol case)",
            "n_total": 0,
            "n_returned": 0,
            "filter_summary": {},
            "cache_path": cache_path,
        }

    # Look up TSS for every distinct query gene once
    tss_table: Dict[str, Optional[Tuple[str, int, str]]] = {
        g: _lookup_tss(g, gtf_path=gtf_path) for g in set(df["query_gene"].dropna())
    }
    missing_tss = [g for g, v in tss_table.items() if v is None]

    # Compute side per row, then sort by celltype match + max_z
    rows: List[Dict[str, Any]] = []
    n_dropped_side = 0
    n_dropped_distance = 0
    n_dropped_type = 0
    n_dropped_zfloor = 0
    for _, row in df.iterrows():
        gene = row.get("query_gene", "")
        tss = tss_table.get(gene)
        peak_center = (float(row["start"]) + float(row["end"])) / 2.0
        row_side = _compute_side(row["chrom"], peak_center, tss)

        # Side filter
        if side != "both" and row_side != side:
            n_dropped_side += 1
            continue
        # Distance filter
        if float(row["distance_to_tss"]) > max_distance_bp:
            n_dropped_distance += 1
            continue
        # Peak type filter
        if row["peak_type"] not in peak_type_keep:
            n_dropped_type += 1
            continue
        # Z-score floor
        if float(row["max_z"]) < min_z:
            n_dropped_zfloor += 1
            continue

        rec: Dict[str, Any] = {
            "peak_id": str(row["peak_id"]),
            "chrom": str(row["chrom"]),
            "start": int(row["start"]),
            "end": int(row["end"]),
            "length": int(row["length"]),
            "gene": gene,
            "peak_type": str(row["peak_type"]),
            "distance_to_tss": float(row["distance_to_tss"]),
            "side": row_side,
            "tss_position": tss[1] if tss else None,
            "strand": tss[2] if tss else None,
            "top1_celltype": str(row["top1_celltype"]),
            "top1_z": float(row["top1_z"]),
            "top2_celltype": str(row.get("top2_celltype", "")),
            "top2_z": float(row.get("top2_z", 0.0)),
            "top3_celltype": str(row.get("top3_celltype", "")),
            "top3_z": float(row.get("top3_z", 0.0)),
            "max_z": float(row["max_z"]),
            "tau": float(row.get("tau", 0.0) or 0.0),
            "gini": float(row.get("gini", 0.0) or 0.0),
            "via_linked": bool(row.get("via_linked", False)),
            "via_nearest": bool(row.get("via_nearest", False)),
        }
        if return_wide:
            for col in df.columns:
                if col.startswith("z_"):
                    rec[col] = float(row[col])
        rows.append(rec)

    # Sort: target_celltype match first, then max_z desc
    def _norm_ct(s: str) -> str:
        return s.lower().replace("-", "_").replace(" ", "_")

    if target_celltype:
        tc_norm = _norm_ct(target_celltype)
        rows.sort(
            key=lambda r: (
                0 if _norm_ct(r["top1_celltype"]) == tc_norm else 1,
                -r["max_z"],
            )
        )
    else:
        rows.sort(key=lambda r: -r["max_z"])

    notes_parts = [
        f"V3 peaks-parts-list cache (Zebrahub-Multiome); 31-celltype z-scores.",
        f"distance_to_tss is absolute (peak_center to TSS); side computed strand-aware.",
        f"peak_type_keep={peak_type_keep}; side={side}; min_z={min_z}; max_distance_bp={max_distance_bp}.",
    ]
    if missing_tss:
        notes_parts.append(
            f"GTF lookup failed for {len(missing_tss)} gene(s): "
            f"{sorted(missing_tss)[:5]}{'...' if len(missing_tss) > 5 else ''}; "
            "side='unknown' rows were dropped by the side filter."
        )

    return {
        "peaks": rows,
        "notes": " ".join(notes_parts),
        "n_total": n_total,
        "n_returned": len(rows),
        "filter_summary": {
            "n_dropped_side": n_dropped_side,
            "n_dropped_distance": n_dropped_distance,
            "n_dropped_peak_type": n_dropped_type,
            "n_dropped_min_z": n_dropped_zfloor,
        },
        "cache_path": cache_path,
        "gtf_path": gtf_path,
    }
