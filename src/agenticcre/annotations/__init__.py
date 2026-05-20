"""Known-CRE annotation lookups for mammalian design.

Phase 2 fills in the source-specific clients. The public entry point is kept
small and returns a DataFrame with a stable schema across ENCODE SCREEN and NCBI
RefSeq Functional Elements.
"""

from __future__ import annotations

from typing import Iterable, Sequence

KNOWN_CRE_COLUMNS = [
    "source",
    "cre_id",
    "chrom",
    "start",
    "end",
    "biotype",
    "evidence",
]

DEFAULT_SOURCES = ("encode_screen", "ncbi_rfe")
SUPPORTED_SPECIES = frozenset({"human", "mouse"})


def _normalise_species(species: str) -> str:
    value = species.strip().lower().replace(" ", "_")
    aliases = {
        "homo_sapiens": "human",
        "hsapiens": "human",
        "mus_musculus": "mouse",
        "mmusculus": "mouse",
    }
    return aliases.get(value, value)


def fetch_known_cres(
    gene_symbol: str,
    species: str,
    sources: Sequence[str] | None = None,
    window_kb: int = 100,
):
    """Fetch known CRE annotations near ``gene_symbol``.

    Returns a pandas DataFrame with columns ``source, cre_id, chrom, start,
    end, biotype, evidence``. Source clients are imported lazily so importing
    ``agenticcre.annotations`` does not perform network/model setup.
    """
    import pandas as pd

    norm_species = _normalise_species(species)
    if norm_species not in SUPPORTED_SPECIES:
        raise ValueError(
            f"species must be one of {sorted(SUPPORTED_SPECIES)}; got {species!r}"
        )

    requested = tuple(sources or DEFAULT_SOURCES)
    frames = []
    for source in requested:
        source_key = source.strip().lower()
        if source_key == "encode_screen":
            from agenticcre.annotations.encode_screen import fetch_encode_screen_cres

            frames.append(
                fetch_encode_screen_cres(
                    gene_symbol=gene_symbol,
                    species=norm_species,
                    window_kb=window_kb,
                )
            )
        elif source_key == "ncbi_rfe":
            from agenticcre.annotations.ncbi_rfe import fetch_ncbi_rfe_cres

            frames.append(
                fetch_ncbi_rfe_cres(
                    gene_symbol=gene_symbol,
                    species=norm_species,
                    window_kb=window_kb,
                )
            )
        else:
            raise ValueError(
                "Unsupported known-CRE source "
                f"{source!r}; expected one of {DEFAULT_SOURCES}."
            )

    if not frames:
        return pd.DataFrame(columns=KNOWN_CRE_COLUMNS)

    out = pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]
    for col in KNOWN_CRE_COLUMNS:
        if col not in out.columns:
            out[col] = None
    return out[KNOWN_CRE_COLUMNS]


__all__ = [
    "DEFAULT_SOURCES",
    "KNOWN_CRE_COLUMNS",
    "SUPPORTED_SPECIES",
    "fetch_known_cres",
]
