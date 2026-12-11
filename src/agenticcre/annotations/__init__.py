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


def _short_text(value: object, limit: int) -> str:
    """One bounded line. These strings land in an agent's context window."""
    text = " ".join(str(value).split()) or type(value).__name__
    return text if len(text) <= limit else text[: limit - 1] + "\u2026"


def _failure_reason(exc: BaseException, limit: int) -> str:
    """One bounded line that always names the exception type.

    ``str(exc)`` alone is unactionable for the exceptions this broad
    ``except`` can now catch: ``KeyError("chrom")`` stringifies to
    ``"'chrom'"``, so the note read ``ncbi_rfe: 'chrom'`` and told the caller
    neither what failed nor whether it was a network fault or a bug in the
    parser. ``encode_screen._classify_failure`` already names the type on its
    generic path; this keeps the two consistent. Skipped when the message
    already opens with the type name, so a wrapped error is not double-labelled.
    """
    name = type(exc).__name__
    text = _short_text(exc, limit)
    if text == name or text.startswith(f"{name}:"):
        return text
    return _short_text(f"{name}: {text}", limit)


# What the tool layer prints above the records when a source failed. It has to
# explain itself where it is read, the way ``tss_note`` does, because no skill,
# prompt or tool description mentions this field.
PARTIAL_COVERAGE_PREFIX = (
    "PARTIAL COVERAGE. These records come from the requested sources that "
    "answered; the source(s) named below returned nothing because the request "
    "failed. This is an infrastructure failure, NOT evidence about the region: "
    "do not report an empty or short list as 'no known CREs near this gene'. "
    "Failed sources: "
)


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
    failures: list[tuple[str, str]] = []
    for source in requested:
        source_key = source.strip().lower()
        if source_key == "encode_screen":
            from agenticcre.annotations.encode_screen import fetch_encode_screen_cres

            fetch = fetch_encode_screen_cres
        elif source_key == "ncbi_rfe":
            from agenticcre.annotations.ncbi_rfe import fetch_ncbi_rfe_cres

            fetch = fetch_ncbi_rfe_cres
        else:
            # A bad source name is a caller error, so it is raised before any
            # request and never lands in ``failures``. An agent that guesses
            # sources=["refseq"] needs to be told it guessed.
            raise ValueError(
                "Unsupported known-CRE source "
                f"{source!r}; expected one of {DEFAULT_SOURCES}."
            )

        # One source's outage must not take the others down with it. In an
        # earlier evaluation run the ENCODE SCREEN RuntimeError propagated out
        # of this loop before fetch_ncbi_rfe_cres was ever called, and the agent
        # then reported "ENCODE SCREEN / RefSeq Functional Elements endpoint was
        # unreachable" for a service no request had been sent to. RefSeq was up
        # the whole time: another agent got elements for every gene from it
        # after passing sources=["ncbi_rfe"] by hand.
        try:
            frames.append(
                fetch(
                    gene_symbol=gene_symbol,
                    species=norm_species,
                    window_kb=window_kb,
                )
            )
        except Exception as exc:  # noqa: BLE001 - re-reported per source below
            failures.append((source_key, _failure_reason(exc, 700)))

    if not frames:
        if failures:
            # Every requested source failed. Still loud, but each source is named
            # with its own reason, so one source's outage cannot be attributed to
            # another that was never contacted.
            raise RuntimeError(
                "known-CRE lookup failed for every requested source -- "
                + "; ".join(f"{name}: {message}" for name, message in failures)
            )
        return pd.DataFrame(columns=KNOWN_CRE_COLUMNS)

    out = pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]
    for col in KNOWN_CRE_COLUMNS:
        if col not in out.columns:
            out[col] = None
    annotated = _annotate_tss_relation(out[KNOWN_CRE_COLUMNS], gene_symbol, norm_species)
    annotated = annotated[KNOWN_CRE_ANNOTATED_COLUMNS]
    if failures:
        # Partial coverage has to say so on the record itself, and it has to say
        # so where a 0-row result can still carry it. A surviving source that
        # returns an empty frame is normal -- ``fetch_ncbi_rfe_cres`` does exactly that
        # for any window with no `regulatory` features -- so a per-row column
        # would vanish precisely when the note matters most, and the caller
        # would read the gap as "that source returned nothing", which is a
        # different, false claim. ``attrs`` survives a 0-row frame;
        # mammalian_known_cres lifts it to a top-level payload key.
        annotated = annotated.copy()
        annotated.attrs["source_errors"] = "; ".join(
            f"{name}: {message}" for name, message in failures
        )
    return annotated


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
    "PARTIAL_COVERAGE_PREFIX",
    "TSS_RELATION_COLUMNS",
    "SUPPORTED_SPECIES",
    "fetch_known_cres",
]
