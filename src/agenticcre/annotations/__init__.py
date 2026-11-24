"""Known-CRE annotation lookups for mammalian design.

Phase 2 fills in the source-specific clients. The public entry point is kept
small and returns a DataFrame with a stable schema across ENCODE SCREEN and NCBI
RefSeq Functional Elements.
"""

from __future__ import annotations

from typing import Iterable, Sequence

# What each source client (encode_screen, ncbi_rfe) produces. They index by this
# constant, so it is their contract: a new column here must be populated by every
# client in the same change.
#
# ``assembly`` is per ROW because mouse runs two builds at once. ENCODE SCREEN
# serves mouse on mm10 only; RefSeq Functional Elements are annotated only on
# GRCm39. Both are in DEFAULT_SOURCES, so one mouse frame holds both builds, and
# the Tnnt2 TSS sits 72,382 bp apart between them. A single build label on the
# merged frame put an mm10 element 10,100 bp UPSTREAM at "+62,282, downstream"
# and told the caller to pull its sequence from GRCm39.
KNOWN_CRE_COLUMNS = [
    "source",
    "cre_id",
    "chrom",
    "start",
    "end",
    "biotype",
    "evidence",
    "assembly",
]

# Position relative to the gene, computed rather than left inferable. Always
# present in fetch_known_cres output -- null when the TSS cannot be resolved --
# so a caller can tell "unknown" from "not offered". A live run that had only
# the raw intervals invented the relationship instead, describing elements
# 84-96 kb upstream as "proximal, overlapping the TSS region".
TSS_RELATION_COLUMNS = [
    "tss",
    "tss_source",
    "distance_to_tss",  # SIGNED on the gene's axis: negative = upstream
    "side",             # upstream | downstream | overlapping_tss
]

KNOWN_CRE_ANNOTATED_COLUMNS = KNOWN_CRE_COLUMNS + TSS_RELATION_COLUMNS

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
    end, biotype, evidence, assembly``. Source clients are imported lazily so
    importing ``agenticcre.annotations`` does not perform network/model setup.

    ``start`` and ``end`` are 1-based inclusive, on the same coordinate
    system as ``tss``. Each row's ``assembly`` identifies its build, which
    differs between sources for mouse. The TSS relation is computed per build, so a row's
    ``distance_to_tss`` is measured against the TSS on the row's own build.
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
    annotated = _annotate_tss_relation(out[KNOWN_CRE_COLUMNS], gene_symbol, norm_species)
    return annotated[KNOWN_CRE_ANNOTATED_COLUMNS]


def _row_builds(df) -> dict[str | None, list[int]]:
    """Group row positions by the build named in each row's ``assembly``.

    An unset build maps to ``None``, which ``resolve_gene_window`` reads as "the
    species' current NCBI build" -- the behaviour before the column existed.

    The key is case-folded, so "mm10" and "MM10" are one build and cost one TSS
    lookup. ``resolve_gene_window`` already compares its ``assembly`` argument
    case-insensitively, so the folded spelling resolves the same window.
    """
    groups: dict[str | None, list[int]] = {}
    values = df["assembly"].tolist() if "assembly" in df.columns else [None] * len(df)
    for pos, value in enumerate(values):
        key = value.strip().lower() if isinstance(value, str) and value.strip() else None
        groups.setdefault(key, []).append(pos)
    return groups


def _annotate_tss_relation(df, gene_symbol: str, species: str):
    """Add ``distance_to_tss`` / ``side`` / ``tss`` per element.

    Without these the caller has only raw intervals, and a live agent run filled
    the gap by inventing the relationship: it labelled five elements "proximal --
    overlapping the TSS region" when all five were 84-96 kb UPSTREAM (they were
    the farthest in the set), and called two upstream elements "downstream". It
    had never fetched the TSS. Every claim was plausible and none was computed.

    Direction is strand-aware, which is the part that is easy to get wrong: on a
    '-' strand gene, upstream means a HIGHER coordinate. This repo has already
    been bitten by the unsigned-distance version of this in the Zebrahub peak
    cache, where ``distance_to_tss`` is absolute and the direction has to come
    from a separate ``side`` field.

    The TSS is resolved ONCE PER BUILD present in the frame, and each row is
    measured against the TSS on its own build. One TSS for the whole frame was
    wrong for mouse, where SCREEN rows are mm10 and RefSeq rows are GRCm39: the
    Tnnt2 TSS differs by 72,382 bp between the two, which reported an mm10
    element 10,100 bp upstream as 62,282 bp downstream.

    Returns null TSS columns for the rows of any build whose TSS cannot be
    resolved -- a missing column is recoverable, a fabricated one is not.
    """
    import pandas as pd

    from agenticcre.annotations.gene_coords import resolve_gene_window

    def _blank(frame):
        """Columns always exist; null means 'could not resolve', not 'not offered'."""
        for col in TSS_RELATION_COLUMNS:
            frame[col] = None
        return frame

    if df.empty:
        return _blank(df)

    df = df.copy()
    starts = df["start"].astype(float).tolist()
    ends = df["end"].astype(float).tolist()
    tss_values: list[int | None] = [None] * len(df)
    distances: list[int | None] = [None] * len(df)
    sides: list[str | None] = [None] * len(df)

    for build, positions in _row_builds(df).items():
        try:
            window = resolve_gene_window(gene_symbol, species, assembly=build)
        except Exception:  # noqa: BLE001 - annotation is a bonus, never a hard failure
            continue  # Rows of this build stay null rather than borrow another build's TSS.
        tss, strand = int(window.tss), window.strand
        # Signed on the gene's own axis: negative = upstream, positive = downstream.
        orientation = -1 if strand == "-" else 1
        for pos in positions:
            start, end = starts[pos], ends[pos]
            signed = ((start + end) / 2.0 - tss) * orientation
            tss_values[pos] = tss
            distances[pos] = round(signed)
            if start <= tss <= end:
                sides[pos] = "overlapping_tss"
            else:
                sides[pos] = "upstream" if signed < 0 else "downstream"

    df["tss"] = pd.array(tss_values, dtype="Int64")
    # Which TSS this is measured from, stated. NCBI and GENCODE annotate
    # different transcript starts for the same gene on the same build -- Tnnt2 is
    # 135,763,933 (NCBI) vs 135,777,188 (GENCODE M31), 13,255 bp apart. These
    # elements are NCBI's, so NCBI's TSS is the self-consistent reference; but an
    # agent that quotes this distance beside a get_tss_coordinates TSS would have
    # arithmetic that does not close, with nothing saying why.
    df["tss_source"] = ["NCBI" if value is not None else None for value in tss_values]
    df["distance_to_tss"] = pd.array(distances, dtype="Int64")
    df["side"] = sides
    return df


__all__ = [
    "DEFAULT_SOURCES",
    "KNOWN_CRE_ANNOTATED_COLUMNS",
    "KNOWN_CRE_COLUMNS",
    "TSS_RELATION_COLUMNS",
    "SUPPORTED_SPECIES",
    "fetch_known_cres",
]
