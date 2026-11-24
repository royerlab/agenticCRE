"""NCBI RefSeq Functional Elements lookup for mammalian design."""

from __future__ import annotations

from typing import Any, Iterable

import pandas as pd

from agenticcre.annotations import KNOWN_CRE_COLUMNS
from agenticcre.annotations.gene_coords import GeneWindow, entrez_request, normalise_species, resolve_gene_window

try:  # Optional for import-time friendliness; required at runtime.
    from Bio import Entrez, SeqIO  # type: ignore
except Exception:  # pragma: no cover - depends on optional dependency
    Entrez = None  # type: ignore[assignment]
    SeqIO = None  # type: ignore[assignment]


def _require_biopython() -> None:
    if Entrez is None or SeqIO is None:  # pragma: no cover - optional dep path
        raise ImportError(
            "Biopython is required for NCBI RefSeq Functional Elements lookup. "
            "Install with `pip install biopython` or use the project gReLu env."
        )


def _qualifier_first(feature: Any, keys: Iterable[str]) -> str | None:
    qualifiers = getattr(feature, "qualifiers", {}) or {}
    for key in keys:
        value = qualifiers.get(key)
        if isinstance(value, list) and value:
            return str(value[0])
        if value not in (None, ""):
            return str(value)
    return None


def _qualifier_join(feature: Any, keys: Iterable[str]) -> str | None:
    qualifiers = getattr(feature, "qualifiers", {}) or {}
    bits: list[str] = []
    for key in keys:
        value = qualifiers.get(key)
        if isinstance(value, list):
            bits.extend(str(v) for v in value if v not in (None, ""))
        elif value not in (None, ""):
            bits.append(str(value))
    return "; ".join(bits) if bits else None


def _feature_to_row(feature: Any, window: GeneWindow) -> dict[str, Any] | None:
    if getattr(feature, "type", None) != "regulatory":
        return None

    loc = feature.location
    rel_start = int(loc.start)
    rel_end = int(loc.end)
    # Biopython locations are zero-based and exclude the end. window.start
    # is the 1-based position of the first base of the efetch record.
    genomic_start = int(window.start) + rel_start
    genomic_end = int(window.start) + rel_end - 1

    biotype = _qualifier_first(feature, ("regulatory_class", "function", "note")) or "regulatory"
    evidence = _qualifier_join(
        feature,
        ("evidence", "experiment", "inference", "note", "bound_moiety", "function"),
    )
    cre_id = _qualifier_first(feature, ("db_xref", "locus_tag", "standard_name"))
    if cre_id is None:
        cre_id = f"NCBI_RFE:{window.accession}:{genomic_start}-{genomic_end}"

    return {
        "source": "ncbi_rfe",
        "cre_id": cre_id,
        "chrom": window.chrom,
        "start": genomic_start,
        "end": genomic_end,
        "biotype": biotype,
        "evidence": evidence,
        # The build these coordinates are on, carried per row. RefSeq Functional
        # Elements exist only on the current build (GRCm39 for mouse), while the
        # SCREEN client returns mm10, so the merged frame holds two builds.
        "assembly": window.assembly,
    }


def _parse_regulatory_features(handle: Any, window: GeneWindow) -> pd.DataFrame:
    _require_biopython()
    try:
        record = SeqIO.read(handle, "genbank")
    finally:
        close = getattr(handle, "close", None)
        if close is not None:
            close()

    rows = [_feature_to_row(feature, window) for feature in getattr(record, "features", [])]
    rows = [row for row in rows if row is not None]
    if not rows:
        return pd.DataFrame(columns=KNOWN_CRE_COLUMNS)
    return pd.DataFrame.from_records(rows)[KNOWN_CRE_COLUMNS]


def fetch_ncbi_rfe_cres(
    gene_symbol: str,
    species: str,
    window_kb: int = 100,
) -> pd.DataFrame:
    """Fetch RefSeq ``regulatory`` features near a mammalian gene.

    Implements the NCBI E-utilities flow selected for v1:
    ``esearch gene`` / ``esummary gene`` are handled by ``resolve_gene_window``;
    this function then ``efetch``es the flanking RefSeq GenBank interval and
    parses ``regulatory`` features into the shared known-CRE schema.
    """
    _require_biopython()
    norm_species = normalise_species(species)
    window = resolve_gene_window(gene_symbol, norm_species, window_kb=window_kb)

    handle = entrez_request(
        Entrez.efetch,
        db="nuccore",
        id=window.accession,
        rettype="gb",
        retmode="text",
        seq_start=int(window.start),
        seq_stop=int(window.end),
    )
    return _parse_regulatory_features(handle, window)


__all__ = ["fetch_ncbi_rfe_cres"]
