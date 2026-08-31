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

import difflib
import gzip
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agenticcre.data import paths


_MULTIOME_DIR = paths.resolve("zebrahub_multiome_dir")
_MARKER_UTIL_DIR = (
    os.path.join(_MULTIOME_DIR, "zebrahub-multiome-analysis", "scripts", "utils")
    if _MULTIOME_DIR
    else None
)
_DEFAULT_CACHE = (
    os.path.join(
        _MULTIOME_DIR,
        "zebrahub-multiome-analysis",
        "notebooks",
        "EDA_peak_parts_list",
        "outputs",
        "V3",
        "peak_metadata_cache.parquet",
    )
    if _MULTIOME_DIR
    else None
)
_REFERENCE_ROOT = paths.resolve("reference_root")
_LEGACY_COMPOSED_GTF = (
    os.path.join(
        _REFERENCE_ROOT, "zebrafish_genome_GRCz11", "genes", "genes.gtf.gz"
    )
    if _REFERENCE_ROOT
    else None
)
# ``zebrafish_gtf`` is the dedicated, configured key for this file. Composing a
# path from ``reference_root`` (documented OPTIONAL in configs/paths.example.yaml)
# yields None when the key is unset and a non-existent file when it points
# anywhere but a full alignment reference root, so it is only a fallback.
_DEFAULT_GTF = paths.resolve("zebrafish_gtf") or _LEGACY_COMPOSED_GTF

# The MCP layer serialises the whole return dict into one tool result. The
# largest accepted peaks_from_de_genes return observed in run3 was 54,524 bytes
# and the smallest rejected was 65,803, so keep the peak rows well under that
# and report what was trimmed.
_MAX_ROWS_BYTES = 40_000
_DEFAULT_LIMIT = 25

# Distinguishes "the caller did not pass limit" from "the caller passed
# limit=None to disable the cap". Keeping _DEFAULT_LIMIT out of the signature
# default makes it a live knob a test can turn off.
_UNSET: Any = object()


_TSS_CACHE: Dict[str, Tuple[str, int, str]] = {}
_VOCAB_CACHE: Dict[str, Tuple[str, ...]] = {}


# Colloquial or textbook celltype names that are NOT in the V3 vocabulary,
# mapped to the labels the cache actually carries. Only labels an agent has
# been observed to pass belong here: armA_L3_rep00 passed "paraxial mesoderm".
_CELLTYPE_ALIAS_HINTS: Dict[str, Tuple[str, ...]] = {
    "paraxial_mesoderm": ("PSM", "somites", "NMPs"),
    "presomitic_mesoderm": ("PSM",),
    "tailbud": ("tail_bud",),
    "mhb": ("midbrain_hindbrain_boundary",),
}


def _norm_ct(s: str) -> str:
    """Normalise a celltype label: lowercase, ``-``/space to ``_``."""
    return str(s).lower().replace("-", "_").replace(" ", "_")


def _load_marker_utility():
    if _MARKER_UTIL_DIR and _MARKER_UTIL_DIR not in sys.path:
        sys.path.insert(0, _MARKER_UTIL_DIR)
    from marker_gene_peaks import peaks_for_genes  # type: ignore

    return peaks_for_genes


def _gtf_unavailable(gtf_path: Optional[str]) -> Optional[str]:
    """Return a reason string if ``gtf_path`` cannot be read, else ``None``.

    Distinguishes an unreadable/unconfigured GTF **file** from a gene symbol
    that is simply absent from a readable GTF. Without this split every row
    gets ``side="unknown"`` and the failure is reported as N bad gene symbols.
    """
    if os.path.exists(gtf_path or ""):
        return None
    if not gtf_path:
        return (
            "no zebrafish GTF is configured; set $AGENTICCRE_ZEBRAFISH_GTF or add "
            "'zebrafish_gtf' to configs/paths.yaml"
        )
    return f"configured GTF does not exist: {gtf_path}"


def _cache_celltype_vocabulary(cache_path: Optional[str]) -> Optional[Tuple[str, ...]]:
    """Return the cache's celltype vocabulary, read from the parquet SCHEMA.

    The labels are the ``z_<celltype>`` column names (31 of them in the V3
    cache). Reading the schema costs about 40 ms and loads no row group.

    Do not try to take these from the returned dataframe: with the default
    ``return_wide=False`` that frame has ZERO ``z_`` columns, so a check built
    on it would silently degrade to a survivorship check.

    Returns ``None`` when the schema cannot be read, so the caller can say
    "vocabulary unknown" instead of asserting a vocabulary verdict.
    """
    if not cache_path:
        return None
    if cache_path in _VOCAB_CACHE:
        return _VOCAB_CACHE[cache_path] or None
    try:
        import pyarrow.parquet as pq

        names = list(pq.read_schema(cache_path).names)
    except Exception:
        _VOCAB_CACHE[cache_path] = ()
        return None
    vocab = tuple(n[2:] for n in names if n.startswith("z_"))
    _VOCAB_CACHE[cache_path] = vocab
    return vocab or None


def _nearest_vocabulary_labels(target: str, vocab: Tuple[str, ...]) -> List[str]:
    """Real labels closest to an out-of-vocabulary ``target``.

    Curated aliases first, then shared-word overlap, then string similarity.
    When nothing is close the whole vocabulary is returned: naming all 31 real
    labels is honest, whereas guessing a single nearest label is not.
    """
    tc = _norm_ct(target)
    hint = _CELLTYPE_ALIAS_HINTS.get(tc)
    if hint:
        wanted = {_norm_ct(h) for h in hint}
        present = [v for v in vocab if _norm_ct(v) in wanted]
        if present:
            return present
    tokens = {t for t in tc.split("_") if t}
    overlap = [v for v in vocab if tokens & set(_norm_ct(v).split("_"))]
    if overlap:
        return sorted(overlap)[:5]
    by_norm = {_norm_ct(v): v for v in vocab}
    close = difflib.get_close_matches(tc, list(by_norm), n=3, cutoff=0.6)
    if close:
        return [by_norm[c] for c in close]
    return sorted(vocab)


def _lookup_tss(gene: str, gtf_path: str = _DEFAULT_GTF) -> Optional[Tuple[str, int, str]]:
    """Return ``(chrom, tss_position, strand)`` for ``gene`` or ``None``.

    On ``+`` strand, ``tss_position`` is the gene start; on ``-`` strand it is
    the gene end. The result is memoized per process.

    Cost: one linear scan of the GTF per unresolved symbol. A 16-gene list can
    therefore read the file up to 16 times. On run3's ``zebrafish_gtf`` (a
    443 MB uncompressed ZebraBow GTF) that is the dominant cost of the call.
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


def _coverage_first_priority(
    indexed_rows: List[Tuple[int, Dict[str, Any]]]
) -> List[Tuple[int, Dict[str, Any]]]:
    """Reorder ``(rank, row)`` pairs so each gene's best peak comes first.

    ``indexed_rows`` must already be in rank order. A flat row cap over a
    globally ranked list decides per-gene coverage inside the tool: on the
    armA_L3 16-gene call at the tool's own defaults, 69 rows pass every filter
    covering 14 query genes and the top 25 cover 10 - aldh1a2, cdx1a, cdx4 and
    tcf15 disappear. Paging in this order makes ``limit`` and the byte budget
    drop a gene's extra peaks before they drop the gene.
    """
    first: List[Tuple[int, Dict[str, Any]]] = []
    rest: List[Tuple[int, Dict[str, Any]]] = []
    seen = set()
    for pair in indexed_rows:
        gene = pair[1].get("gene")
        if gene not in seen:
            seen.add(gene)
            first.append(pair)
        else:
            rest.append(pair)
    return first + rest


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
    limit: Any = _UNSET,
    offset: int = 0,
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
            ``top1_celltype`` matches first, then by ``max_z`` descending. The
            label is also checked against the cache's celltype vocabulary; see
            ``target_celltype_status`` below.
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
            Roughly triples the bytes per row.
        limit: maximum peak rows on this page. Omit for the module default
            (``_DEFAULT_LIMIT``, 25); pass ``None`` to disable the row cap. A
            byte budget still applies either way, because an oversized MCP
            result is rejected outright.
        offset: skip this many rows of the paging order before filling the
            page. ``limit``/``offset`` page through a coverage-first order (each
            query gene's best peak first, then the remainder by rank), so pages
            never repeat a row and page 0 covers as many genes as it has slots.

    Returns:
        ``{"peaks": [...], "notes": str, "n_total": int, "n_matched": int,
        "n_returned": int, "n_truncated": int, "n_trimmed_by_limit": int,
        "n_trimmed_by_bytes": int, "per_gene_counts": {...},
        "genes_trimmed_out": [...], "filter_summary": {...},
        "strand_resolved": bool, "target_celltype_status": str,
        "cache_path": str, "gtf_path": str}``.

        ``n_total`` counts pre-filter cache hits, ``n_matched`` counts rows
        passing every filter, and ``n_returned`` counts rows in ``peaks``.
        ``per_gene_counts`` maps each query gene to
        ``[n_matched_rows, n_returned_rows]`` and ``genes_trimmed_out`` names
        the genes with matched rows that this page does not carry — a gene
        missing from ``peaks`` but absent from that list has no qualifying peak,
        which is a statement about the data.

        ``target_celltype_status`` is one of ``"matched"``,
        ``"in_vocabulary_no_top1_hit"``, ``"not_in_vocabulary"``,
        ``"in_vocabulary_no_rows_survived_filters"`` or
        ``"vocabulary_unavailable"``. Membership is read from the parquet
        schema; survivorship is judged on the rows that passed every filter.
        The two are different findings and are reported separately.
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
    if limit is _UNSET:
        limit = _DEFAULT_LIMIT
    offset = max(0, int(offset or 0))

    cache_path = cache_path or _DEFAULT_CACHE
    gtf_path = gtf_path or _DEFAULT_GTF
    # ``cache_path`` is None when zebrahub_multiome_dir is unconfigured; guard so
    # this reports cache_not_found instead of raising TypeError from os.stat.
    if not os.path.exists(cache_path or ""):
        return {
            "peaks": [],
            "notes": f"Cache not found: {cache_path}",
            "n_total": 0,
            "n_matched": 0,
            "n_returned": 0,
            "n_truncated": 0,
            "n_trimmed_by_limit": 0,
            "n_trimmed_by_bytes": 0,
            "per_gene_counts": {},
            "genes_trimmed_out": [],
            "filter_summary": {},
            "limit": limit,
            "offset": offset,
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
            "n_matched": 0,
            "n_returned": 0,
            "n_truncated": 0,
            "n_trimmed_by_limit": 0,
            "n_trimmed_by_bytes": 0,
            "per_gene_counts": {str(g): [0, 0] for g in genes},
            "genes_trimmed_out": [],
            "filter_summary": {},
            "limit": limit,
            "offset": offset,
            "cache_path": cache_path,
        }

    # A missing or unconfigured GTF is a path configuration fault, not a bad
    # gene list. Without a GTF every row is side="unknown", so a side filter is
    # unsatisfiable and would return zero peaks while naming the query symbols.
    gtf_error = _gtf_unavailable(gtf_path)
    if gtf_error and side != "both":
        return {
            "peaks": [],
            "notes": (
                f"Cannot resolve TSS strand: {gtf_error}. "
                f"{n_total} peak(s) matched the gene list, so the gene symbols are "
                f"fine; side={side!r} cannot be evaluated without a GTF. Fix the "
                "path, or re-call with side='both' to get direction-agnostic rows "
                "(every row will carry side='unknown' and strand=null)."
            ),
            "n_total": n_total,
            "n_matched": 0,
            "n_returned": 0,
            "n_truncated": 0,
            "n_trimmed_by_limit": 0,
            "n_trimmed_by_bytes": 0,
            "per_gene_counts": {},
            "genes_trimmed_out": [],
            "filter_summary": {},
            "strand_resolved": False,
            "limit": limit,
            "offset": offset,
            "cache_path": cache_path,
            "gtf_path": gtf_path,
            "error": "gtf_unavailable",
        }

    # Look up TSS for every distinct query gene once
    tss_table: Dict[str, Optional[Tuple[str, int, str]]] = {
        g: _lookup_tss(g, gtf_path=gtf_path) for g in set(df["query_gene"].dropna())
    }
    missing_tss = [g for g, v in tss_table.items() if v is None]

    # Compute side per row, then sort by celltype match + max_z
    rows: List[Dict[str, Any]] = []
    n_dropped_side = 0
    n_dropped_unknown_side = 0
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
            if row_side == "unknown":
                n_dropped_unknown_side += 1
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

    # ------------------------------------------------------------------
    # target_celltype: membership (parquet schema) and survivorship (rows),
    # reported separately. They are different findings: z_hemangioblasts and
    # z_neural_crest are both real labels in this cache, so wording that
    # offers substitutes for an in-vocabulary label tells an agent to abandon
    # a correct target.
    # ------------------------------------------------------------------
    vocab = _cache_celltype_vocabulary(cache_path)
    target_celltype_matched: Optional[bool] = None
    target_celltype_in_vocabulary: Optional[bool] = None
    target_celltype_status: Optional[str] = None
    nearest_labels: List[str] = []
    observed_celltypes: List[str] = []
    if target_celltype:
        tc_norm = _norm_ct(target_celltype)
        observed = {r["top1_celltype"] for r in rows}
        # Unknowable when nothing survived the filters; None, not False.
        if observed:
            target_celltype_matched = any(_norm_ct(c) == tc_norm for c in observed)
        if vocab is not None:
            target_celltype_in_vocabulary = any(_norm_ct(v) == tc_norm for v in vocab)
        if target_celltype_matched:
            # A top1 hit proves membership whatever the schema read did.
            target_celltype_in_vocabulary = True
            target_celltype_status = "matched"
        elif vocab is None:
            target_celltype_status = "vocabulary_unavailable"
            observed_celltypes = sorted(observed)[:10]
        elif not target_celltype_in_vocabulary:
            target_celltype_status = "not_in_vocabulary"
            nearest_labels = _nearest_vocabulary_labels(target_celltype, vocab)
        elif observed:
            target_celltype_status = "in_vocabulary_no_top1_hit"
        else:
            target_celltype_status = "in_vocabulary_no_rows_survived_filters"

        rows.sort(
            key=lambda r: (
                0 if _norm_ct(r["top1_celltype"]) == tc_norm else 1,
                -r["max_z"],
            )
        )
    else:
        rows.sort(key=lambda r: -r["max_z"])

    # ------------------------------------------------------------------
    # Page the payload. Two independent mechanisms can cut rows and they are
    # counted separately, because attributing a row-limit trim to the size cap
    # is false: the armA_L3 return is 37,306 bytes at defaults, far under any
    # cap, and limit=25 alone cut 69 rows to 25.
    # ------------------------------------------------------------------
    n_matched = len(rows)
    indexed = list(enumerate(rows))
    priority = _coverage_first_priority(indexed)
    n_skipped_by_offset = min(offset, n_matched)
    page = priority[offset:]
    n_after_offset = len(page)
    if limit is not None and int(limit) >= 0:
        page = page[: int(limit)]
    n_trimmed_by_limit = n_after_offset - len(page)
    n_before_bytes = len(page)
    while len(page) > 1 and len(
        json.dumps([r for _, r in page], default=str)
    ) > _MAX_ROWS_BYTES:
        page = page[: max(1, int(len(page) * 0.8))]
    n_trimmed_by_bytes = n_before_bytes - len(page)
    # Present the page in rank order, not in paging order.
    page.sort(key=lambda pair: pair[0])
    out_rows = [r for _, r in page]

    # Per-gene accounting. Without it a gene missing from `peaks` because the
    # cap deleted it is indistinguishable from a gene with no qualifying peak.
    matched_per_gene = Counter(r["gene"] for r in rows)
    returned_per_gene = Counter(r["gene"] for r in out_rows)
    all_query_genes = sorted(
        {str(g) for g in genes} | {str(g) for g in tss_table}
    )
    per_gene_counts: Dict[str, List[int]] = {
        g: [int(matched_per_gene.get(g, 0)), int(returned_per_gene.get(g, 0))]
        for g in all_query_genes
    }
    genes_trimmed_out = sorted(
        g for g, (m, r) in per_gene_counts.items() if m > 0 and r == 0
    )
    # A gene with no matched row is a result about the data — unless its strand
    # never resolved, in which case the side filter was unsatisfiable for it and
    # the absence says nothing biological.
    unresolved = set(missing_tss)
    genes_with_no_qualifying_peak = sorted(
        g
        for g, (m, _r) in per_gene_counts.items()
        if m == 0 and (side == "both" or g not in unresolved)
    )

    n_resolved_tss = sum(1 for v in tss_table.values() if v is not None)
    side_note = (
        "side computed strand-aware"
        if n_resolved_tss
        else "side could NOT be computed: no TSS resolved, so every row carries "
        "side='unknown' and strand=null - do not describe these peaks as "
        "upstream or downstream"
    )
    notes_parts = [
        "V3 peaks-parts-list cache (Zebrahub-Multiome); 31-celltype z-scores.",
        f"distance_to_tss is absolute (peak_center to TSS); {side_note}.",
        f"peak_type_keep={peak_type_keep}; side={side}; min_z={min_z}; max_distance_bp={max_distance_bp}.",
    ]
    if gtf_error:
        notes_parts.append(
            f"GTF unavailable: {gtf_error}. This is a path configuration fault, "
            "NOT a gene-symbol problem."
        )
    elif missing_tss:
        dropped_clause = (
            f" {n_dropped_unknown_side} row(s) with side='unknown' were dropped by "
            f"side={side}."
            if side != "both"
            else " side='unknown' rows were kept because side='both'."
        )
        notes_parts.append(
            f"GTF lookup failed for {len(missing_tss)} of {len(tss_table)} gene "
            f"symbol(s): {sorted(missing_tss)[:5]}"
            f"{'...' if len(missing_tss) > 5 else ''}.{dropped_clause}"
        )
    if n_trimmed_by_limit or n_trimmed_by_bytes or n_skipped_by_offset:
        causes: List[str] = []
        if n_skipped_by_offset:
            causes.append(f"{n_skipped_by_offset} skipped by offset={offset}")
        if n_trimmed_by_limit:
            causes.append(f"{n_trimmed_by_limit} trimmed by limit={limit}")
        if n_trimmed_by_bytes:
            causes.append(
                f"{n_trimmed_by_bytes} trimmed by the {_MAX_ROWS_BYTES}-byte row "
                "budget (an oversized MCP result is rejected outright)"
            )
        notes_parts.append(
            f"{n_matched} peak(s) passed every filter and {len(out_rows)} are on "
            f"this page: {', '.join(causes)}. To see the rest, raise `limit` or "
            "page with `offset`; raising min_z or shortening the gene list also "
            "shortens the list but changes the scientific filter."
        )
    if genes_trimmed_out:
        notes_parts.append(
            f"{len(genes_trimmed_out)} query gene(s) have qualifying peaks that are "
            f"NOT on this page: {genes_trimmed_out}. Absence from `peaks` here is a "
            "paging artefact, NOT evidence that the gene has no qualifying peak - "
            "see per_gene_counts."
        )
    if genes_with_no_qualifying_peak:
        notes_parts.append(
            f"{len(genes_with_no_qualifying_peak)} query gene(s) have zero peaks "
            f"passing these filters: {genes_with_no_qualifying_peak}. That is a "
            "result about the data, not a paging artefact."
        )
    if target_celltype_status == "not_in_vocabulary":
        notes_parts.append(
            f"target_celltype={target_celltype!r} is NOT one of the {len(vocab or ())} "
            "celltype labels in this cache, so it constrained nothing and ranking "
            f"fell back to max_z alone. Nearest labels in the cache: {nearest_labels}. "
            "Re-call with one of those to rank by celltype."
        )
    elif target_celltype_status == "in_vocabulary_no_top1_hit":
        notes_parts.append(
            f"target_celltype={target_celltype!r} IS one of the {len(vocab or ())} "
            "celltype labels in this cache, and no peak passing these filters has it "
            "as its top1_celltype. That is a result about these peaks, not a bad "
            "label: do not substitute another celltype."
        )
    elif target_celltype_status == "in_vocabulary_no_rows_survived_filters":
        notes_parts.append(
            f"target_celltype={target_celltype!r} IS one of the {len(vocab or ())} "
            "celltype labels in this cache; no row survived the filters, so whether "
            "it is the top1_celltype of any peak here is unknown."
        )
    elif target_celltype_status == "vocabulary_unavailable":
        notes_parts.append(
            f"target_celltype={target_celltype!r} matched no row's top1_celltype, so "
            "ranking fell back to max_z alone. The cache's celltype vocabulary could "
            f"not be read from {cache_path}, so this is a survivorship result, NOT a "
            f"vocabulary verdict. Observed top1_celltype labels: {observed_celltypes}."
        )

    return {
        "peaks": out_rows,
        "notes": " ".join(notes_parts),
        "n_total": n_total,
        "n_matched": n_matched,
        "n_returned": len(out_rows),
        "n_truncated": n_matched - len(out_rows),
        "n_trimmed_by_limit": n_trimmed_by_limit,
        "n_trimmed_by_bytes": n_trimmed_by_bytes,
        "n_skipped_by_offset": n_skipped_by_offset,
        "limit": limit,
        "offset": offset,
        "per_gene_counts": per_gene_counts,
        "genes_trimmed_out": genes_trimmed_out,
        "genes_with_no_qualifying_peak": genes_with_no_qualifying_peak,
        "filter_summary": {
            "n_dropped_side": n_dropped_side,
            "n_dropped_side_unknown_strand": n_dropped_unknown_side,
            "n_dropped_distance": n_dropped_distance,
            "n_dropped_peak_type": n_dropped_type,
            "n_dropped_min_z": n_dropped_zfloor,
        },
        "strand_resolved": bool(n_resolved_tss),
        "target_celltype_matched": target_celltype_matched,
        "target_celltype_in_vocabulary": target_celltype_in_vocabulary,
        "target_celltype_status": target_celltype_status,
        "celltype_vocabulary_size": len(vocab) if vocab is not None else None,
        "cache_path": cache_path,
        "gtf_path": gtf_path,
    }
