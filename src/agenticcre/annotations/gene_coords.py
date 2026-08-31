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
# The assembly NCBI Gene reports by DEFAULT -- i.e. its current annotation
# release. Not a preference; a fact about the source.
ASSEMBLY_BY_SPECIES = {"human": "GRCh38", "mouse": "GRCm39"}

# Older assemblies retrievable from the esummary ``LocationHist`` block, keyed by
# the assembly accession NCBI reports there. This is what makes an mm10 gene
# window available without a liftover: ENCODE SCREEN serves mouse on mm10 only,
# so querying it with GRCm39 coordinates asks the right database about the wrong
# locus. Verified against NCBI for Tnnt2:
#     GCF_000001635.27  NC_000067.7  GRCm39  start 135,763,932
#     GCF_000001635.26  NC_000067.6  mm10    start 135,836,314
#
# NOTE this covers gene WINDOWS only. RefSeq Functional Elements are annotated
# solely on the current assembly -- measured on Tnnt2 +/-100 kb, GRCm39 returns 8
# regulatory features and mm10 returns 0 -- so ncbi_rfe stays on GRCm39 and says
# so in its output. That holdout is NCBI policy, not something callers can fix.
_HISTORICAL_ASSEMBLIES = {
    ("mouse", "mm10"): "GCF_000001635.26",
    ("mouse", "grcm38"): "GCF_000001635.26",
    ("human", "hg19"): "GCF_000001405.25",
    ("human", "grch37"): "GCF_000001405.25",
}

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


def _historical_genomic_info(doc: Mapping[str, Any], asm_acc: str) -> Mapping[str, Any] | None:
    """Pull an older assembly's coordinates out of the ``LocationHist`` block."""
    for entry in doc.get("LocationHist", []) or []:
        if str(entry.get("AssemblyAccVer", "")) == asm_acc:
            return entry
    return None


def resolve_gene_window(
    gene_symbol: str,
    species: str,
    window_kb: int = 100,
    assembly: str | None = None,
) -> GeneWindow:
    """Resolve ``gene_symbol`` to a TSS-centred genomic window via NCBI Gene.

    Args:
        assembly: request an older build (e.g. ``"mm10"``) instead of NCBI's
            current one. Served from the esummary ``LocationHist`` block, so no
            liftover is involved and no coordinate is converted -- these are
            NCBI's own coordinates on that assembly. Raises if the requested
            build is not in the history rather than silently returning the
            current one, since a wrong-build window is not detectable
            downstream: it returns real sequence from the wrong locus.
    """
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
    resolved_assembly = ASSEMBLY_BY_SPECIES[norm_species]
    if assembly and assembly.strip().lower() != resolved_assembly.lower():
        want = assembly.strip().lower()
        asm_acc = _HISTORICAL_ASSEMBLIES.get((norm_species, want))
        if not asm_acc:
            raise ValueError(
                f"No historical NCBI assembly mapping for {norm_species}/{assembly!r}. "
                f"Known: {sorted(a for (sp, a) in _HISTORICAL_ASSEMBLIES if sp == norm_species)}. "
                f"NCBI's current build for {norm_species} is {resolved_assembly}."
            )
        info = _historical_genomic_info(doc, asm_acc)
        if info is None:
            raise LookupError(
                f"NCBI Gene has no {assembly} ({asm_acc}) record for {gene_symbol!r}; "
                f"only {resolved_assembly} is available. Falling back to the current "
                "build would return a real sequence from the wrong locus."
            )
        resolved_assembly = assembly.strip()
    else:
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
        assembly=resolved_assembly,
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
