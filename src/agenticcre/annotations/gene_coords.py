"""Gene-to-window helpers for mammalian annotation sources.

The source-specific annotation clients need a genomic window around a gene's
TSS. This module centralises NCBI Gene lookup and Entrez throttling so SCREEN
and RefSeq Functional Elements use the same organism naming and coordinates.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any, Mapping

try:  # Biopython is present in the HPC env; keep import optional for packaging.
    from Bio import Entrez  # type: ignore
except Exception:  # pragma: no cover - exercised only when Biopython absent
    Entrez = None  # type: ignore[assignment]

TAXON_BY_SPECIES = {"human": "9606", "mouse": "10090"}
ASSEMBLY_BY_SPECIES = {"human": "GRCh38", "mouse": "GRCm39"}

_LAST_ENTREZ_REQUEST = 0.0


@dataclass(frozen=True)
class GeneWindow:
    """A TSS-centred genomic interval for annotation lookups."""

    gene_symbol: str
    species: str
    gene_id: str
    chrom: str
    tss: int
    start: int
    end: int
    strand: str
    accession: str
    assembly: str

    @property
    def region(self) -> str:
        return f"{self.chrom}:{self.start}-{self.end}"


def normalise_species(species: str) -> str:
    value = species.strip().lower().replace(" ", "_")
    aliases = {
        "homo_sapiens": "human",
        "hsapiens": "human",
        "mus_musculus": "mouse",
        "mmusculus": "mouse",
    }
    value = aliases.get(value, value)
    if value not in TAXON_BY_SPECIES:
        raise ValueError(
            f"species must be one of {sorted(TAXON_BY_SPECIES)}; got {species!r}"
        )
    return value


def configure_entrez() -> Any:
    """Configure and return ``Bio.Entrez`` with email/API key metadata."""
    if Entrez is None:  # pragma: no cover - depends on optional dependency
        raise ImportError(
            "Biopython is required for mammalian annotation lookups. Install "
            "with `pip install biopython` or use the project gReLu env."
        )
    Entrez.email = os.environ.get("NCBI_EMAIL", "agenticcre@example.org")
    api_key = os.environ.get("NCBI_API_KEY")
    if api_key:
        Entrez.api_key = api_key
    return Entrez


def throttle_entrez(max_requests_per_second: float = 3.0) -> None:
    """Throttle Entrez calls to NCBI's unauthenticated 3 req/s limit."""
    global _LAST_ENTREZ_REQUEST
    min_interval = 1.0 / max_requests_per_second
    now = time.monotonic()
    elapsed = now - _LAST_ENTREZ_REQUEST
    if _LAST_ENTREZ_REQUEST and elapsed < min_interval:
        time.sleep(min_interval - elapsed)
    _LAST_ENTREZ_REQUEST = time.monotonic()


def entrez_request(method: Any, *args: Any, **kwargs: Any) -> Any:
    """Run an Entrez request with shared configuration + throttling."""
    configure_entrez()
    throttle_entrez()
    return method(*args, **kwargs)


def _read_entrez(handle: Any) -> Any:
    entrez = configure_entrez()
    try:
        return entrez.read(handle)
    finally:
        close = getattr(handle, "close", None)
        if close is not None:
            close()


def _first_id(search_result: Mapping[str, Any], gene_symbol: str, species: str) -> str:
    ids = list(search_result.get("IdList", []))
    if not ids:
        raise LookupError(f"No NCBI Gene ID found for {gene_symbol!r} in {species}.")
    return str(ids[0])


def _document_summaries(summary_result: Any) -> list[Mapping[str, Any]]:
    if isinstance(summary_result, Mapping):
        dss = summary_result.get("DocumentSummarySet", {})
        docs = dss.get("DocumentSummary", []) if isinstance(dss, Mapping) else []
        return list(docs)
    return []


def _first_genomic_info(doc: Mapping[str, Any]) -> Mapping[str, Any]:
    infos = doc.get("GenomicInfo", [])
    for info in infos:
        if info.get("ChrAccVer") and info.get("ChrStart") and info.get("ChrStop"):
            return info
    raise LookupError("NCBI Gene summary did not include usable GenomicInfo.")


def _normalise_chrom(chrom: str) -> str:
    chrom = str(chrom).strip()
    if not chrom:
        return chrom
    return chrom if chrom.startswith("chr") else f"chr{chrom}"


def resolve_gene_window(gene_symbol: str, species: str, window_kb: int = 100) -> GeneWindow:
    """Resolve ``gene_symbol`` to a TSS-centred genomic window via NCBI Gene."""
    norm_species = normalise_species(species)
    if window_kb <= 0:
        raise ValueError(f"window_kb must be positive; got {window_kb!r}")

    entrez = configure_entrez()
    taxon = TAXON_BY_SPECIES[norm_species]
    term = f"{gene_symbol}[sym] AND {taxon}[Taxonomy ID]"

    search_handle = entrez_request(entrez.esearch, db="gene", term=term, retmode="xml")
    gene_id = _first_id(_read_entrez(search_handle), gene_symbol, norm_species)

    summary_handle = entrez_request(entrez.esummary, db="gene", id=gene_id, retmode="xml")
    docs = _document_summaries(_read_entrez(summary_handle))
    if not docs:
        raise LookupError(f"No NCBI Gene summary found for GeneID {gene_id}.")

    doc = docs[0]
    info = _first_genomic_info(doc)
    raw_start = int(info["ChrStart"])
    raw_stop = int(info["ChrStop"])
    explicit_strand = str(info.get("Strand", "")).lower()
    strand = "-" if explicit_strand.startswith("minus") or raw_start > raw_stop else "+"

    # NCBI Gene reports 0-based coordinates in many summaries. Use +1 so the
    # interval is safe for Entrez efetch seq_start/seq_stop (1-based inclusive).
    tss = (raw_start if strand == "+" else max(raw_start, raw_stop)) + 1
    half_window = int(window_kb) * 1000
    start = max(1, tss - half_window)
    end = tss + half_window

    chrom = _normalise_chrom(str(info.get("ChrLoc") or doc.get("Chromosome") or ""))
    if not chrom:
        # Last-resort accession-derived label; still useful in returned metadata.
        chrom = str(info["ChrAccVer"])

    return GeneWindow(
        gene_symbol=gene_symbol,
        species=norm_species,
        gene_id=gene_id,
        chrom=chrom,
        tss=tss,
        start=start,
        end=end,
        strand=strand,
        accession=str(info["ChrAccVer"]),
        assembly=ASSEMBLY_BY_SPECIES[norm_species],
    )


__all__ = [
    "ASSEMBLY_BY_SPECIES",
    "GeneWindow",
    "TAXON_BY_SPECIES",
    "configure_entrez",
    "entrez_request",
    "normalise_species",
    "resolve_gene_window",
    "throttle_entrez",
]
