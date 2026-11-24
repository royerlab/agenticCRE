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

Zero-result contract (2026-09-17)
---------------------------------
An empty ``peaks`` list is never reported as a plain success. Every return
carries three machine-readable fields:

* ``status``    -- ``"ok"`` when at least one peak is returned, else ``"empty"``.
* ``error``     -- ``None``, or a code naming a condition that makes the result
  unusable: ``"cache_not_found"``, ``"gtf_unresolved"``, ``"tss_unresolved"``,
  ``"no_peaks_returned"``.
* ``zero_reason`` -- ``None`` when peaks are returned, else the reason the list
  is empty (which filter dropped the rows, or that the TSS never resolved).
* ``reference_ok`` -- ``False`` for every reference or configuration failure,
  so one boolean gates them all.

``gtf_status`` reports the GTF separately, so a caller can tell "this gene has
no peaks" from "your reference GTF is broken".

``gene_name`` is not a key (2026-10-22)
---------------------------------------
A GTF gene symbol can be carried by more than one ``gene`` record, so the
lookup refuses to choose. Measured in this session on the GRCz11
``genes.gtf.gz``: 32,057 ``gene`` features carry 31,249 distinct ``gene_name``
values, and 545 of those names sit on more than one record, covering 1,276
records. ``csmd3a`` is one of them, at ``ENSDARG00000077905`` on chr16 and
``ENSDARG00000077920`` on chr19.

``_lookup_tss`` used to return on the first matching record, so every
``csmd3a`` peak was oriented against the chr16 locus whatever chromosome it sat
on. A symbol on two records now resolves to no TSS at all: its peaks come back
with ``side="unknown"``, ``strand=None`` and ``tss_position=None``, the symbol
is listed in ``genes_ambiguous`` with the competing ``gene_id`` values and
loci, and the run reports ``error="tss_ambiguous"`` with
``gtf_status="gene_name_ambiguous"`` and ``reference_ok=False``. Pick a locus
by ``gene_id`` upstream of this tool and query that.

``no_peaks_returned`` means one thing only (2026-09-17)
-------------------------------------------------------
``error="no_peaks_returned"`` now means the query genuinely has no qualifying
peak. A reference failure never carries it. Before this, a gene whose GTF
record had no usable strand returned ``zero_reason="tss_unresolved"`` with
``error="no_peaks_returned"``, ``gtf_status="ok"`` and an empty
``genes_without_tss`` — byte-for-byte the same ``error`` a min_z drop returns,
so a caller gating on ``error`` read a broken reference as "no qualifying
peak". Such a gene now returns ``error="tss_unresolved"``,
``gtf_status="tss_unusable"``, ``reference_ok=False``, and its symbol in both
``genes_without_tss`` and ``genes_without_strand``.
"""

from __future__ import annotations

import gzip
import importlib
import importlib.util
import json
import os
import re
import sys
from collections import Counter
from difflib import get_close_matches
from functools import lru_cache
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

# Widened defaults (2026-09-17). The cache has exactly four peak_type values
# (intronic 257818, intergenic 221262, exonic 118236, promoter 43514), so this
# list keeps all of them. The `side` field is still computed and reported per
# peak; only the side FILTER is off by default.
#
# WHAT THE OLD DEFAULTS ACTUALLY COST. An earlier version of this comment said
# the previous defaults ["intergenic", "promoter"] plus side="upstream"
# "returned zero peaks for 9 of 9 genes" in the Vera multicolor batch. That
# over-blamed the filters. Re-measured 2026-09-17 against the real 77 MB cache
# and a WORKING GTF, the old defaults give 3 of 9 zeros, not 9 of 9:
#   pax2a 4, rbm24a 2, map2 1, cldnb 3, postnb 0, six1b 3, pacsin3 0,
#   sox10 9, etv2 0
# The other six zeros in the original observation came from the unresolved
# reference path (no TSS -> every side "unknown" -> the side filter dropped
# every row), not from the filters. Fixing the GTF removes those six. A future
# maintainer tightening these defaults should know the filters were responsible
# for 3 of the 9, and that only postnb, pacsin3 and etv2 need the widening.
DEFAULT_PEAK_TYPE_KEEP: List[str] = ["promoter", "intergenic", "intronic", "exonic"]
DEFAULT_SIDE = "both"

# The pre-2026-09-17 defaults, kept so a caller can reproduce old answers.
LEGACY_PEAK_TYPE_KEEP: List[str] = ["intergenic", "promoter"]
LEGACY_SIDE = "upstream"

_VALID_SIDES = ("upstream", "downstream", "both")

# Row budget for the serialised ``peaks`` list. An oversized MCP result is
# rejected outright, so the rows are trimmed before that happens. Measured on
# the armA_L3 16-gene call: side="both" with return_wide=True serialises to
# 201,274 bytes uncapped, and 25 wide rows measure 44,087.
_MAX_ROWS_BYTES = 40_000

# Default row cap. The return was previously unbounded, so this CHANGES what
# existing callers get: 5 of the 23 accepted Run3 calls returned more than 25
# rows. ``per_gene_counts``, ``genes_trimmed_out``, ``n_trimmed_by_limit`` and
# ``offset`` are what make that cut auditable and reversible. Pass
# ``limit=None`` for the old unbounded behaviour; the byte budget still applies.
_DEFAULT_LIMIT = 25

# ``limit=None`` must mean "no row cap", which a plain ``None`` default cannot
# express, so the signature carries a sentinel instead.
_UNSET: Any = object()

# filter_summary key -> zero_reason code
_DROP_REASON: Dict[str, str] = {
    "n_dropped_side": "dropped_by_side",
    "n_dropped_distance": "dropped_by_distance",
    "n_dropped_peak_type": "dropped_by_peak_type",
    "n_dropped_min_z": "dropped_by_min_z",
}

# gtf_status values that mean "the GTF file itself is unusable"
_GTF_BROKEN_STATUSES = ("not_configured", "not_found", "no_genes_resolved")

# gtf_status for a readable GTF that holds a record with no usable strand, so
# the orientation-dependent fields (side, strand, tss_position) carry nothing.
_TSS_UNUSABLE_STATUS = "tss_unusable"

# gtf_status for a readable GTF in which a queried symbol names more than one
# gene record. The file is fine; the symbol does not identify a locus.
_AMBIGUOUS_STATUS = "gene_name_ambiguous"

# A GTF record orients a TSS only on these two strands. '.' and '?' are legal
# in GTF column 7 and give no 5'/3' direction, so `side` cannot be computed.
_ORIENTED_STRANDS = ("+", "-")

# zero_reason -> error. Anything absent maps to "no_peaks_returned", which
# therefore means exactly one thing: the query genuinely has no qualifying
# peak. A reference failure never reaches that code.
_ZERO_REASON_ERROR: Dict[str, str] = {
    "cache_not_found": "cache_not_found",
    "gtf_unresolved": "gtf_unresolved",
    "tss_unresolved": "tss_unresolved",
    "tss_ambiguous": "tss_ambiguous",
}

# error codes that mean "the reference or the configuration is broken", not
# "no such peaks". `reference_ok` in the return is `error not in` this tuple.
_REFERENCE_ERRORS = (
    "cache_not_found", "gtf_unresolved", "tss_unresolved", "tss_ambiguous",
)


# Memo key is (gene, gtf_path): keying on the gene alone returned a stale TSS
# after a caller switched gtf_path inside one process, which made a broken-GTF
# run look resolvable.
_TSS_CACHE: Dict[Tuple[str, str], Tuple[str, int, str]] = {}

# Every `gene` record a symbol names, memoized on the same key. A symbol with
# no record maps to an empty list, which is also memoized, so an absent gene
# costs one scan rather than one per call.
_LOCI_CACHE: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}

_GENE_NAME_RE = re.compile(r'gene_name "([^"]+)"')
_GENE_ID_RE = re.compile(r'gene_id "([^"]+)"')


@lru_cache(maxsize=1)
def _isolated_marker_utility(module, cache_identity):
    """Give a legacy single-frame cache its own namespace per parquet identity."""
    private = importlib.util.module_from_spec(module.__spec__)
    module.__spec__.loader.exec_module(private)
    return private.peaks_for_genes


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
    if hasattr(module, "_CACHE"):
        # The V3 lab utility stores one frame in _CACHE for every
        # cache_path. A private module keeps concurrent requests independent
        # without resetting or replacing an already-imported module's state.
        def query_cache(*, cache_path, **args):
            stat = os.stat(cache_path)
            identity = (
                os.path.realpath(cache_path), stat.st_dev, stat.st_ino,
                stat.st_size, stat.st_mtime_ns,
            )
            query = _isolated_marker_utility(module, identity)
            return query(cache_path=cache_path, **args)

        return query_cache
    return module.peaks_for_genes


def _norm_gene(value: Any) -> str:
    """The one spelling of a query gene symbol used as a lookup key.

    The TSS table is built from the stripped symbol, so every per-row lookup
    must strip too. Before 2026-09-17 the table was keyed on the stripped value
    while the row loop looked up the raw one, so a padded symbol (" pax2a ")
    missed on every row: each peak reported ``side="unknown"`` with
    ``strand=None`` while ``genes_without_tss`` stayed empty and ``gtf_status``
    stayed ``"ok"`` — a run that looked clean and carried no side information.
    """
    return "" if value is None else str(value).strip()


def _resolve_gtf_path() -> Optional[str]:
    """The GRCz11 GTF path, resolved at CALL time rather than import time.

    Order: the ``zebrafish_gtf`` key, then ``reference_root`` plus the canonical
    GRCz11 layout, then the import-time module default. Resolving here means a
    path written to the config after this module was imported is still picked
    up, and that a worktree configuring only ``zebrafish_gtf`` works.
    """
    direct = paths.resolve("zebrafish_gtf")
    if direct:
        return direct
    root = paths.resolve("reference_root")
    if root:
        return os.path.join(root, "zebrafish_genome_GRCz11", "genes", "genes.gtf.gz")
    return _DEFAULT_GTF


def _lookup_gene_loci(
    genes: List[str], gtf_path: str = _DEFAULT_GTF
) -> Dict[str, List[Dict[str, Any]]]:
    """Return every ``gene`` record each symbol names, keyed by symbol.

    One pass over the GTF serves the whole list, so a query costs one scan
    however many genes it carries. The scan reads to the end of the file: a
    symbol is only known to be unique once no second record can appear. Each
    record is ``{"gene_id", "chrom", "start", "end", "strand",
    "tss_position"}``, with ``tss_position`` the gene start on the ``+`` strand
    and the gene end otherwise. Records are sorted by ``(chrom, start,
    gene_id)`` so a caller reports them in a fixed order. Results are memoized
    per ``(gene, gtf_path)``.

    An unreadable file yields an empty list for every symbol; the caller tells
    that apart from an absent gene through ``gtf_status``.
    """
    wanted = {_norm_gene(g) for g in genes if _norm_gene(g)}
    if not gtf_path:
        return {g: [] for g in wanted}
    missing = {g for g in wanted if (g, gtf_path) not in _LOCI_CACHE}
    if missing:
        found: Dict[str, List[Dict[str, Any]]] = {g: [] for g in missing}
        try:
            opener = gzip.open if gtf_path.endswith(".gz") else open
            with opener(gtf_path, "rt") as fh:  # type: ignore[arg-type]
                for line in fh:
                    if line.startswith("#"):
                        continue
                    fields = line.rstrip("\n").split("\t")
                    if len(fields) < 9 or fields[2] != "gene":
                        continue
                    name_match = _GENE_NAME_RE.search(fields[8])
                    if name_match is None or name_match.group(1) not in missing:
                        continue
                    id_match = _GENE_ID_RE.search(fields[8])
                    start = int(fields[3])
                    end = int(fields[4])
                    strand = fields[6]
                    found[name_match.group(1)].append({
                        "gene_id": id_match.group(1) if id_match else "",
                        "chrom": fields[0],
                        "start": start,
                        "end": end,
                        "strand": strand,
                        "tss_position": start if strand == "+" else end,
                    })
        except (OSError, EOFError):
            # Missing, unreadable or truncated GTF. Nothing is memoized, so a
            # later call against a repaired file still reads it.
            return {g: _LOCI_CACHE.get((g, gtf_path), []) for g in wanted}
        for gene, records in found.items():
            records.sort(key=lambda r: (r["chrom"], r["start"], r["gene_id"]))
            _LOCI_CACHE[(gene, gtf_path)] = records
    return {g: _LOCI_CACHE[(g, gtf_path)] for g in wanted}


def _tss_of(records: List[Dict[str, Any]]) -> Optional[Tuple[str, int, str]]:
    """``(chrom, tss_position, strand)`` for exactly one record, else ``None``.

    The single rule that turns GTF records into a TSS, so every caller applies
    it the same way. No record means the symbol is absent from the file; more
    than one means it names two loci and cannot orient a peak. Both give
    ``None``; a caller separates them by the length of ``records``.
    """
    if len(records) != 1:
        return None
    only = records[0]
    return (only["chrom"], only["tss_position"], only["strand"])


def _lookup_tss(gene: str, gtf_path: str = _DEFAULT_GTF) -> Optional[Tuple[str, int, str]]:
    """Return ``(chrom, tss_position, strand)`` for ``gene`` or ``None``.

    ``None`` means the symbol names no gene record, or it names more than one.
    A symbol on two records cannot orient a peak: this function used to return
    the record that appeared first in the file, which oriented every ``csmd3a``
    peak against the chr16 locus whether or not it sat there. Call
    ``_lookup_gene_loci`` to tell the two ``None`` cases apart.

    On ``+`` strand, ``tss_position`` is the gene start; on ``-`` strand it is
    the gene end. The result is memoized per process.
    """
    if not gtf_path:
        return None
    key = (gene, gtf_path)
    if key in _TSS_CACHE:
        return _TSS_CACHE[key]
    tss = _tss_of(_lookup_gene_loci([gene], gtf_path=gtf_path).get(gene, []))
    if tss is None:
        return None
    _TSS_CACHE[key] = tss
    return tss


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


def _gtf_status(
    gtf_path: Optional[str],
    n_genes: int,
    n_resolved: int,
    n_strandless: int = 0,
    n_ambiguous: int = 0,
) -> str:
    """Classify the GTF: ``ok`` / ``not_configured`` / ``not_found`` /
    ``no_genes_resolved`` / ``tss_unusable`` / ``gene_name_ambiguous``.

    ``no_genes_resolved`` is the stub-file signature: the path exists but not
    one query gene has any record in it. One real example is the 80-byte
    one-gene stub at
    ``.../zebrahub_multiome/data/processed_data/realignment_v4.3.2/zebrafish_genome_GRCz11_multiome/genes/genes.gtf``
    (verified 2026-09-17: a single chr12 ``a1cf`` record). That stub sits under
    ``realignment_v4.3.2``, NOT under ``reference_root`` — there is no
    directory ending ``_multiome`` under ``reference_root`` at all, and its
    ``zebrafish_genome_GRCz11_v4.3.2`` sibling holds a real 8.9 MB annotation.

    ``tss_unusable`` means the file is readable and the record was found, but
    its strand is neither ``+`` nor ``-``, so no ``side`` can be computed.
    ``n_resolved`` counts only genes with an oriented TSS.

    ``gene_name_ambiguous`` means a queried symbol names more than one gene
    record, so no record can be chosen. The file is not at fault, which is why
    this is not one of ``_GTF_BROKEN_STATUSES``: the caller repairs it by
    naming a ``gene_id``, not by replacing the GTF. ``no_genes_resolved`` is
    held back when an ambiguous symbol is present, because it would send a
    reader to look for a stub file that is not there.

    ``tss_unusable`` takes precedence over ``gene_name_ambiguous`` when a query
    carries both. Either way both ``genes_without_strand`` and
    ``genes_ambiguous`` name their own genes.
    """
    if not gtf_path:
        return "not_configured"
    if not os.path.exists(gtf_path):
        return "not_found"
    if n_genes > 0 and n_resolved == 0 and n_strandless == 0 and n_ambiguous == 0:
        return "no_genes_resolved"
    if n_strandless > 0:
        return _TSS_UNUSABLE_STATUS
    if n_ambiguous > 0:
        return _AMBIGUOUS_STATUS
    return "ok"


def _zero_reason(
    n_total: int,
    drops: Dict[str, int],
    n_dropped_side_unknown: int,
    gtf_status: str,
) -> str:
    """Name the single reason ``peaks`` came back empty.

    Precedence: no matching rows at all, then an unresolved TSS (which makes
    every ``side`` ``"unknown"``), then the filter that did the dropping.
    """
    if n_total == 0:
        return "no_rows_for_genes"
    if n_dropped_side_unknown >= n_total:
        # Every row died because its side could not be computed.
        if gtf_status in _GTF_BROKEN_STATUSES:
            return "gtf_unresolved"
        if gtf_status == _AMBIGUOUS_STATUS:
            return "tss_ambiguous"
        return "tss_unresolved"
    active = [k for k, v in drops.items() if v > 0]
    if len(active) == 1:
        return _DROP_REASON[active[0]]
    if active:
        return "dropped_by_multiple_filters"
    return "no_peaks_after_filters"


def _coverage_first_priority(
    indexed_rows: List[Tuple[int, Dict[str, Any]]]
) -> List[Tuple[int, Dict[str, Any]]]:
    """Reorder ``(rank, row)`` pairs so each gene's best peak comes first.

    ``indexed_rows`` must already be in rank order. A flat row cap over a
    globally ranked list decides per-gene coverage inside the tool: on the
    armA_L3 16-gene call at the tool's own defaults, 69 rows pass every filter
    covering 14 query genes, and the top 25 cover 10 -- aldh1a2, cdx1a, cdx4 and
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


def _norm_celltype(label: str) -> str:
    return label.lower().replace("-", "_").replace(" ", "_")


def _cache_celltype_vocabulary(cache_path: Optional[str]) -> Dict[str, str]:
    """Read z_ column names from the parquet footer, even for a narrow query."""
    if not cache_path:
        return {}
    try:
        try:
            import pyarrow.parquet as pq

            columns = pq.read_schema(cache_path).names
        except ImportError:
            # pandas also supports fastparquet installations without pyarrow.
            from fastparquet import ParquetFile

            columns = ParquetFile(cache_path).columns
    except (ImportError, OSError, ValueError):
        return {}
    return {
        _norm_celltype(col[2:]): col[2:]
        for col in columns if col.startswith("z_") and col[2:]
    }


def _target_celltype_result(
    target: Optional[str], cache_path: Optional[str], rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Check all qualifying peaks and, on a miss, the full cache vocabulary."""
    status = None
    nearest = []
    if target:
        key = _norm_celltype(target)
        if any(_norm_celltype(row["top1_celltype"]) == key for row in rows):
            status = "matched"
        else:
            labels = _cache_celltype_vocabulary(cache_path)
            if not labels:
                status = "vocabulary_unavailable"
            elif key in labels:
                status = "in_vocabulary_no_top1_hit"
            else:
                status = "not_in_vocabulary"
                nearest = [labels[name] for name in get_close_matches(key, labels, n=3, cutoff=0)]
    return {"target_celltype_status": status, "nearest_celltype_labels": nearest}


def peaks_from_de_genes(
    genes: List[str],
    organism: str = "zebrafish",
    target_celltype: Optional[str] = None,
    min_z: float = 2.0,
    max_distance_bp: int = 50_000,
    peak_type_keep: Optional[List[str]] = None,
    side: str = DEFAULT_SIDE,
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
            ``top1_celltype`` matches first, then by ``max_z`` descending.
            Matching is case-insensitive and tolerates ``_`` vs space.
        min_z: V3 leave-one-out z-score floor (filter on ``max_z``).
        max_distance_bp: peaks beyond this absolute distance from any
            matching gene's TSS are dropped.
        peak_type_keep: peak categories to keep. Default
            ``["promoter", "intergenic", "intronic", "exonic"]`` — every
            category in the cache. Pass ``LEGACY_PEAK_TYPE_KEEP`` for the old
            "ignore peaks within the gene body" behaviour.
        side: ``"upstream"`` keeps only peaks 5' of the gene's TSS
            (strand-aware); ``"downstream"`` keeps only 3' peaks; ``"both"``
            (the default) disables the side filter. Each peak always reports
            its own ``side``, whatever this filter is set to.
        include_linked: match on Cicero co-accessibility ``linked_gene``.
        include_nearest: match on ``nearest_gene`` (off by default — nearest
            can mis-anchor for genes with overlapping neighbours).
        return_wide: include the full 31-celltype z-score matrix per row.
        limit: rows on this page. Defaults to ``_DEFAULT_LIMIT`` (25); pass
            ``None`` to disable the row cap. The byte budget still applies.
        offset: skip this many rows of the paging order before filling the
            page. ``limit`` and ``offset`` page through a COVERAGE-FIRST order
            (each query gene's highest-ranked peak first, then the remainder by
            rank), so a cap drops a gene's extra peaks before it drops the gene.
            Rows are returned in rank order whatever the paging order was.

    Returns:
        ``{"peaks": [...], "status": "ok"|"empty", "error": None|code,
        "reference_ok": bool, "zero_reason": None|code, "gtf_status": code,
        "strand_resolved": bool, "notes": str, "n_total": int,
        "n_matched": int, "n_returned": int, "n_trimmed_by_limit": int,
        "n_trimmed_by_bytes": int, "n_skipped_by_offset": int, "limit": int|None,
        "offset": int, "per_gene_counts": {...}, "genes_trimmed_out": [...],
        "genes_with_no_qualifying_peak": [...],
        "filter_summary": {...}, "side_summary": {...},
        "peak_type_summary": {...}, "genes_without_tss": [...],
        "genes_without_strand": [...], "genes_ambiguous": [...],
        "cache_path": str, "gtf_path": str}``.

        ``strand_resolved`` is ``True`` when at least one query gene's TSS
        resolved. When it is ``False`` every row carries ``side="unknown"`` and
        ``strand=None``, so no peak may be described as upstream or downstream.

        ``target_celltype_status`` reports ``matched`` across all qualifying
        peaks before paging, ``in_vocabulary_no_top1_hit``, ``not_in_vocabulary``,
        or ``vocabulary_unavailable``. It is null when no target was supplied.
        Only an unknown label gets ``nearest_celltype_labels``, ranked by spelling.

        ``per_gene_counts`` maps each query gene to ``[n_matched, n_returned]``
        and ``genes_trimmed_out`` names the genes whose matched peaks are off
        this page. A gene absent from ``peaks`` and from that list has no
        qualifying peak, which ``genes_with_no_qualifying_peak`` states
        directly. Read those before concluding that a gene has no peak:
        absence from ``peaks`` alone is also what paging looks like.

        ``genes_ambiguous`` holds one entry per symbol that names more than one
        GTF gene record: ``{"gene": str, "gene_ids": [...], "loci": [{...}]}``,
        each locus carrying ``gene_id``, ``chrom``, ``start``, ``end``,
        ``strand`` and ``tss_position``. Such a symbol gets no TSS, so its
        peaks report ``side="unknown"`` with ``strand`` and ``tss_position``
        ``None``. Choose one ``gene_id`` upstream and query that locus.

        Gate on ``error`` or ``reference_ok`` rather than on the prose in
        ``notes``. ``error`` separates a broken reference from an empty query,
        and each reference failure has its own code:

        ===================== ===================================================
        ``error``             meaning
        ===================== ===================================================
        ``None``              peaks returned, reference fine
        ``"cache_not_found"`` the parquet cache is missing
        ``"gtf_unresolved"``  the GTF file is missing, unset, or resolves nothing
        ``"tss_unresolved"``  the GTF is readable but a queried gene's record
                              has no usable strand, so no ``side`` exists
        ``"tss_ambiguous"``   a queried symbol names more than one gene record,
                              so no locus was chosen for it
        ``"no_peaks_returned"`` the query genuinely has no qualifying peak
        ===================== ===================================================

        ``reference_ok`` is ``False`` for the first five and ``True`` only when
        ``error`` is ``None`` or ``"no_peaks_returned"``. So
        ``no_peaks_returned`` with ``zero_reason="dropped_by_min_z"`` is a real
        biological answer, while ``tss_unresolved`` is a reference to repair.
        When ``error`` is ``"tss_unresolved"``, ``gtf_status`` reads
        ``"tss_unusable"`` and the gene appears in both ``genes_without_tss``
        and ``genes_without_strand``. When it is ``"tss_ambiguous"``,
        ``gtf_status`` reads ``"gene_name_ambiguous"`` and the gene appears in
        ``genes_without_tss`` and ``genes_ambiguous``.
    """
    if organism != "zebrafish":
        raise NotImplementedError(
            f"peaks_from_de_genes: organism={organism!r} is not supported. "
            "Only zebrafish has a Zebrahub-Multiome peaks parts list cache."
        )
    if peak_type_keep is None:
        peak_type_keep = list(DEFAULT_PEAK_TYPE_KEEP)
    if side not in _VALID_SIDES:
        raise ValueError(f"side must be upstream/downstream/both, got {side!r}")
    if limit is _UNSET:
        limit = _DEFAULT_LIMIT
    offset = max(0, int(offset or 0))

    # Keys the paging block fills, repeated on every early-exit return so a
    # caller reads the same fields on all of them.
    empty_paging: Dict[str, Any] = {
        "n_matched": 0,
        "n_trimmed_by_limit": 0,
        "n_trimmed_by_bytes": 0,
        "n_skipped_by_offset": 0,
        "limit": limit,
        "offset": offset,
        "per_gene_counts": {},
        "genes_trimmed_out": [],
        "genes_with_no_qualifying_peak": [],
    }

    empty_drops = {
        "n_dropped_side": 0,
        "n_dropped_distance": 0,
        "n_dropped_peak_type": 0,
        "n_dropped_min_z": 0,
    }
    # Keys every return carries, so a caller can read the same fields on the
    # early-exit paths as on the full one.
    empty_summary = dict(
        empty_drops, n_dropped_side_unknown=0, n_rows_no_gene_symbol=0
    )

    cache_path = cache_path or paths.peak_parts_paths()["cache"]
    # Resolve through the FUNCTION, not the constant. `_resolve_gtf_path` falls
    # back to `_DEFAULT_GTF` itself, so this loses nothing, and it is the seam
    # `_gtf_status` needs: with the constant inlined here an unconfigured GTF
    # still pointed at a real file, so the status came back `no_genes_resolved`
    # ("the file is there, your genes are not in it") instead of
    # `not_configured` ("there is no GTF"). Those send a reader to different
    # places.
    gtf_path = gtf_path or _resolve_gtf_path()
    if not cache_path or not os.path.isfile(cache_path):
        return {
            **_target_celltype_result(target_celltype, None, []),
            "peaks": [],
            "status": "empty",
            "error": "cache_not_found",
            "reference_ok": False,
            "zero_reason": "cache_not_found",
            "gtf_status": _gtf_status(gtf_path, 0, 0),
            "strand_resolved": False,
            "notes": f"Cache not found: {cache_path}",
            "n_total": 0,
            "n_returned": 0,
            **dict(
                empty_paging,
                per_gene_counts={str(g): [0, 0] for g in genes},
            ),
            "filter_summary": dict(empty_summary),
            "side_summary": {},
            "peak_type_summary": {},
            "genes_without_tss": [],
            "genes_without_strand": [],
            "genes_ambiguous": [],
            "cache_path": cache_path,
            "gtf_path": gtf_path,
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
            **_target_celltype_result(target_celltype, cache_path, []),
            "peaks": [],
            "status": "empty",
            "error": "no_peaks_returned",
            "reference_ok": True,
            "zero_reason": "no_rows_for_genes",
            "gtf_status": _gtf_status(gtf_path, 0, 0),
            "strand_resolved": False,
            "notes": (
                "No peaks matched the input gene list (check gene symbol case; "
                "zebrafish symbols are lowercase in the cache)"
            ),
            "n_total": 0,
            "n_returned": 0,
            **dict(
                empty_paging,
                per_gene_counts={str(g): [0, 0] for g in genes},
                genes_with_no_qualifying_peak=sorted({str(g) for g in genes}),
            ),
            "filter_summary": dict(empty_summary),
            "side_summary": {},
            "peak_type_summary": {},
            "genes_without_tss": [],
            "genes_without_strand": [],
            "genes_ambiguous": [],
            "cache_path": cache_path,
            "gtf_path": gtf_path,
        }

    # Look up TSS for every distinct query gene once.
    # Blank query_gene values are skipped: looking one up costs a full GTF scan
    # and would report an empty symbol as an unresolved gene. They are counted
    # instead, in filter_summary["n_rows_no_gene_symbol"].
    # Keys are normalised through _norm_gene, and every per-row lookup below
    # uses the same function, so a padded symbol cannot miss the table.
    query_genes = sorted(
        g for g in {_norm_gene(x) for x in df["query_gene"].dropna()} if g
    )
    loci_table = _lookup_gene_loci(query_genes, gtf_path=gtf_path)
    # Four outcomes per gene, not two: no record at all, more than one record,
    # a record whose strand gives no orientation, or a usable TSS. A symbol on
    # two records used to take the first one, which oriented its peaks against
    # a locus they may not sit at while gtf_status still read "ok".
    ambiguous_tss = sorted(g for g in query_genes if len(loci_table.get(g, [])) > 1)
    # Read the TSS off the records already in hand. Calling `_lookup_tss` here
    # resolved the same symbol a second time, behind a second memo and a second
    # `gtf_path` guard, and that guard is what broke the four side-filter tests
    # on a CI runner: the GTF scan was stubbed but no GTF path was configured,
    # so `_lookup_tss` returned None before it ever reached the stub and every
    # peak came back side="unknown". One derivation also means the TSS a peak
    # is oriented against and the ambiguity reported for its symbol can only
    # come from the same read of the file.
    tss_table: Dict[str, Optional[Tuple[str, int, str]]] = {
        g: _tss_of(loci_table.get(g, [])) for g in query_genes
    }
    absent_tss = sorted(
        g for g, v in tss_table.items() if v is None and g not in ambiguous_tss
    )
    strandless_tss = sorted(
        g for g, v in tss_table.items()
        if v is not None and v[2] not in _ORIENTED_STRANDS
    )
    missing_tss = sorted(
        set(absent_tss) | set(strandless_tss) | set(ambiguous_tss)
    )
    n_resolved = len(query_genes) - len(missing_tss)
    gtf_status = _gtf_status(
        gtf_path, len(query_genes), n_resolved,
        len(strandless_tss), len(ambiguous_tss),
    )
    genes_ambiguous = [
        {
            "gene": g,
            "gene_ids": [rec["gene_id"] for rec in loci_table[g]],
            "loci": [dict(rec) for rec in loci_table[g]],
        }
        for g in ambiguous_tss
    ]

    # Compute side per row, then sort by celltype match + max_z
    rows: List[Dict[str, Any]] = []
    drops = dict(empty_drops)
    n_dropped_side_unknown = 0
    n_rows_no_gene_symbol = 0
    side_counts: Dict[str, int] = {}
    type_counts: Dict[str, int] = {}
    for _, row in df.iterrows():
        gene = _norm_gene(row.get("query_gene", ""))
        if not gene:
            # A blank symbol is never in tss_table, so its side would be
            # "unknown" with nothing in genes_without_tss to explain it.
            n_rows_no_gene_symbol += 1
        tss = tss_table.get(gene)
        if tss is not None and tss[2] not in _ORIENTED_STRANDS:
            # Found the record but it gives no 5'/3' direction. Treat it as
            # unresolved so `side`, `strand` and `tss_position` stay honest.
            tss = None
        peak_center = (float(row["start"]) + float(row["end"])) / 2.0
        row_side = _compute_side(row["chrom"], peak_center, tss)

        # Side filter. The side itself is reported whether or not it filters.
        if side != "both" and row_side != side:
            drops["n_dropped_side"] += 1
            if row_side == "unknown":
                n_dropped_side_unknown += 1
            continue
        # Distance filter
        if float(row["distance_to_tss"]) > max_distance_bp:
            drops["n_dropped_distance"] += 1
            continue
        # Peak type filter
        if row["peak_type"] not in peak_type_keep:
            drops["n_dropped_peak_type"] += 1
            continue
        # Z-score floor
        if float(row["max_z"]) < min_z:
            drops["n_dropped_min_z"] += 1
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
        side_counts[row_side] = side_counts.get(row_side, 0) + 1
        type_counts[rec["peak_type"]] = type_counts.get(rec["peak_type"], 0) + 1
        rows.append(rec)

    # Sort: target_celltype match first, then max_z desc
    if target_celltype:
        tc_norm = _norm_celltype(target_celltype)
        rows.sort(
            key=lambda r: (
                0 if _norm_celltype(r["top1_celltype"]) == tc_norm else 1,
                -r["max_z"],
            )
        )
    else:
        rows.sort(key=lambda r: -r["max_z"])

    # ------------------------------------------------------------------
    # Page the payload. Two mechanisms can cut rows and they are counted
    # separately, because attributing a row-limit trim to the size cap is
    # false in the common case: the armA_L3 return is 37,306 bytes at the
    # defaults, far under any cap, and limit=25 alone cut 69 rows to 25.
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
    all_query_genes = sorted({str(g) for g in genes} | {str(g) for g in query_genes})
    per_gene_counts: Dict[str, List[int]] = {
        g: [int(matched_per_gene.get(g, 0)), int(returned_per_gene.get(g, 0))]
        for g in all_query_genes
    }
    genes_trimmed_out = sorted(
        g for g, (m, r) in per_gene_counts.items() if m > 0 and r == 0
    )
    # A gene with no matched row is a result about the data -- unless its TSS
    # never resolved AND the side filter was on, in which case the filter was
    # unsatisfiable for it and the absence says nothing biological.
    unresolved = set(missing_tss)
    genes_with_no_qualifying_peak = sorted(
        g
        for g, (m, _r) in per_gene_counts.items()
        if m == 0 and (side == "both" or g not in unresolved)
    )

    # Whether ANY query gene's TSS resolved. With none, every row carries
    # side="unknown" and strand=None, so the unconditional "side computed
    # strand-aware" note below described a field that holds no information.
    strand_resolved = any(
        v is not None and v[2] in _ORIENTED_STRANDS for v in tss_table.values()
    )
    side_note = (
        "side computed strand-aware"
        if strand_resolved
        else "side could NOT be computed: no TSS resolved, so every row carries "
        "side='unknown' and strand=null -- do not describe these peaks as "
        "upstream or downstream"
    )
    notes_parts = [
        "V3 peaks-parts-list cache (Zebrahub-Multiome); 31-celltype z-scores.",
        f"distance_to_tss is absolute (peak_center to TSS); {side_note}.",
        f"peak_type_keep={peak_type_keep}; side={side}; min_z={min_z}; "
        f"max_distance_bp={max_distance_bp}.",
    ]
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
            f"{len(genes_trimmed_out)} query gene(s) have qualifying peaks that "
            f"are NOT on this page: {genes_trimmed_out}. Absence from `peaks` "
            "here is a paging artefact, NOT evidence that the gene has no "
            "qualifying peak -- see per_gene_counts."
        )
    if genes_with_no_qualifying_peak:
        notes_parts.append(
            f"{len(genes_with_no_qualifying_peak)} query gene(s) have zero peaks "
            f"passing these filters: {genes_with_no_qualifying_peak}. That is a "
            "result about the data, not a paging artefact."
        )
    if missing_tss:
        notes_parts.append(
            f"GTF lookup failed for {len(missing_tss)} gene(s): "
            f"{missing_tss[:5]}{'...' if len(missing_tss) > 5 else ''}; "
            f"their peaks report side='unknown' (gtf_status={gtf_status})."
        )
    if genes_ambiguous:
        competing = "; ".join(
            f"{entry['gene']}: " + ", ".join(
                f"{rec['gene_id']} at {rec['chrom']}:{rec['start']}-{rec['end']}"
                for rec in entry["loci"]
            )
            for entry in genes_ambiguous[:5]
        )
        notes_parts.append(
            f"{len(genes_ambiguous)} gene symbol(s) name more than one GTF gene "
            f"record, so no TSS was chosen for them ({competing}"
            f"{'; ...' if len(genes_ambiguous) > 5 else ''}). Their peaks report "
            "side='unknown'; query by gene_id to pick a locus."
        )
    if strandless_tss:
        notes_parts.append(
            f"{len(strandless_tss)} gene(s) have a GTF record with no usable "
            f"strand: {strandless_tss[:5]}{'...' if len(strandless_tss) > 5 else ''}; "
            "no side can be computed for them. This is a reference defect, not "
            "an absent peak."
        )
    if n_rows_no_gene_symbol:
        notes_parts.append(
            f"{n_rows_no_gene_symbol} cache row(s) carry a blank query_gene, so "
            "they have no TSS to compare against and report side='unknown'."
        )

    zero_reason: Optional[str] = None
    error: Optional[str] = None
    if not rows:
        zero_reason = _zero_reason(n_total, drops, n_dropped_side_unknown, gtf_status)
        # "no_peaks_returned" is reserved for a genuinely empty query. Every
        # reference failure gets its own code, so gating on `error` separates
        # them without also having to read `zero_reason`.
        error = _ZERO_REASON_ERROR.get(zero_reason, "no_peaks_returned")
        notes_parts.append(f"Returned 0 peaks; zero_reason={zero_reason}.")
    elif not out_rows:
        # Peaks passed every filter, but paging left none on this page. The
        # zero-result contract says an empty `peaks` always carries a
        # `zero_reason`; `error` stays None because nothing failed, and
        # `n_matched` plus the notes say where the rows went.
        zero_reason = "trimmed_off_this_page"
    if gtf_status in _GTF_BROKEN_STATUSES:
        # Loud even when rows came back: every `side` is "unknown", so the
        # strand-aware field the caller is reading carries no information.
        error = "gtf_unresolved"
        notes_parts.append(
            f"GTF unusable (gtf_status={gtf_status}, gtf_path={gtf_path}); "
            "pass gtf_path= or configure zebrafish_gtf / reference_root."
        )
    elif gtf_status == _TSS_UNUSABLE_STATUS and error is None:
        # Same reasoning, one gene at a time: rows came back but their side is
        # uninformative, so the run must not report as clean.
        error = "tss_unresolved"
    elif gtf_status == _AMBIGUOUS_STATUS and error is None:
        # Rows came back for a symbol that names two loci. Pre-fix this read
        # error=None with gtf_status="ok", so the arbitrary choice was invisible.
        error = "tss_ambiguous"

    return {
        "peaks": out_rows,
        **_target_celltype_result(target_celltype, cache_path, rows),
        "status": "ok" if out_rows else "empty",
        "error": error,
        "reference_ok": error not in _REFERENCE_ERRORS,
        "zero_reason": zero_reason,
        "gtf_status": gtf_status,
        "strand_resolved": strand_resolved,
        "notes": " ".join(notes_parts),
        "n_total": n_total,
        # n_matched counts every row that passed the scientific filters.
        # n_returned counts the rows on this page. They differ by paging only.
        "n_matched": n_matched,
        "n_returned": len(out_rows),
        "n_trimmed_by_limit": n_trimmed_by_limit,
        "n_trimmed_by_bytes": n_trimmed_by_bytes,
        "n_skipped_by_offset": n_skipped_by_offset,
        "limit": limit,
        "offset": offset,
        "per_gene_counts": per_gene_counts,
        "genes_trimmed_out": genes_trimmed_out,
        "genes_with_no_qualifying_peak": genes_with_no_qualifying_peak,
        "filter_summary": {
            "n_dropped_side": drops["n_dropped_side"],
            "n_dropped_distance": drops["n_dropped_distance"],
            "n_dropped_peak_type": drops["n_dropped_peak_type"],
            "n_dropped_min_z": drops["n_dropped_min_z"],
            "n_dropped_side_unknown": n_dropped_side_unknown,
            "n_rows_no_gene_symbol": n_rows_no_gene_symbol,
        },
        "side_summary": side_counts,
        "peak_type_summary": type_counts,
        "genes_without_tss": missing_tss,
        "genes_without_strand": strandless_tss,
        "genes_ambiguous": genes_ambiguous,
        "cache_path": cache_path,
        "gtf_path": gtf_path,
    }
