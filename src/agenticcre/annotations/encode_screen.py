"""ENCODE SCREEN cCRE lookup for mammalian design.

The public client resolves a gene to a TSS-flanking window, POSTs the window to
SCREEN's cCRE table endpoint, and normalises returned rows into the shared
known-CRE schema used by ``fetch_known_cres``.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Iterable, Mapping, MutableMapping

import pandas as pd

from agenticcre.annotations import KNOWN_CRE_COLUMNS
from agenticcre.annotations.gene_coords import GeneWindow, normalise_species, resolve_gene_window

# The build SCREEN actually serves per species. Mouse is mm10 ONLY -- ENCODE has
# not migrated to GRCm39 -- so a GRCm39 window here asks the right database about
# the wrong locus, and gets real cCREs back from ~72 kb away rather than an error.
SCREEN_ASSEMBLY_BY_SPECIES = {"human": "GRCh38", "mouse": "mm10"}

SCREEN_PRIMARY_URL = "https://screen-v13.api.wenglab.org/dataws/cre_table"
SCREEN_FALLBACK_URL = "https://screen.encodeproject.org/api/dataws/cre_table"
CACHE_TTL_SECONDS = 7 * 24 * 60 * 60


def _cache_dir() -> Path:
    root = Path(os.environ.get("TMPDIR") or tempfile.gettempdir())
    return root / "agenticcre_screen_cache"


def _cache_path(payload: Mapping[str, Any]) -> Path:
    key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:24]
    return _cache_dir() / f"screen_{key}.json"


def _load_cache(payload: Mapping[str, Any], ttl_seconds: int) -> Any | None:
    path = _cache_path(payload)
    if not path.exists():
        return None
    if time.time() - path.stat().st_mtime > ttl_seconds:
        return None
    with path.open() as f:
        return json.load(f)


def _write_cache(payload: Mapping[str, Any], data: Any) -> None:
    path = _cache_path(payload)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w") as f:
        json.dump(data, f)
    tmp.replace(path)


def _build_payload(window: GeneWindow) -> dict[str, Any]:
    # genome is DERIVED from the window's own assembly, never hardcoded per
    # species. It used to be pinned to "mm10" while window.assembly was GRCm39,
    # so one payload declared two different builds and carried GRCm39
    # coordinates -- a cross-build query that returns wrong-locus elements
    # silently. Latent only because SCREEN has been unreachable.
    genome = {"grch38": "hg38", "hg38": "hg38"}.get(
        window.assembly.strip().lower(), window.assembly.strip().lower()
    )
    return {
        "species": window.species,
        "assembly": window.assembly,
        "genome": genome,
        "chrom": window.chrom,
        "start": int(window.start) - 1,
        "end": int(window.end),
        "region": window.region,
        "gene_symbol": window.gene_symbol,
        "page": 0,
        "page_size": 10000,
    }


def _post_json(url: str, payload: Mapping[str, Any], timeout: int) -> Any:
    import requests

    response = requests.post(url, json=dict(payload), timeout=timeout)
    response.raise_for_status()
    return response.json()


def _post_with_fallback(payload: Mapping[str, Any], timeout: int) -> Any:
    errors: list[str] = []
    for url in (SCREEN_PRIMARY_URL, SCREEN_FALLBACK_URL):
        try:
            return _post_json(url, payload, timeout=timeout)
        except Exception as exc:  # pragma: no cover - covered through fallback tests
            errors.append(f"{url}: {exc}")
    raise RuntimeError("ENCODE SCREEN lookup failed for all endpoints: " + "; ".join(errors))


def _extract_rows(data: Any) -> list[Mapping[str, Any]]:
    if data is None:
        return []
    if isinstance(data, list):
        return [row for row in data if isinstance(row, Mapping)]
    if isinstance(data, Mapping):
        for key in ("rows", "data", "results", "result", "cre_table", "ccres"):
            value = data.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, Mapping)]
            if isinstance(value, Mapping):
                nested = _extract_rows(value)
                if nested:
                    return nested
        if any(k in data for k in ("accession", "cre_id", "ccre_id", "chrom", "chr")):
            return [data]
    return []


def _first_value(row: Mapping[str, Any], keys: Iterable[str]) -> Any:
    for key in keys:
        if key in row and row[key] not in (None, ""):
            return row[key]
    return None


def _as_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(float(str(value).replace(",", "")))
    except (TypeError, ValueError):
        return None


def _normalise_row(row: Mapping[str, Any], window: GeneWindow) -> dict[str, Any] | None:
    cre_id = _first_value(row, ("cre_id", "ccre_id", "accession", "name", "uuid", "id"))
    chrom = _first_value(row, ("chrom", "chr", "chromosome", "seq_region_name")) or window.chrom
    start = _as_int(_first_value(row, ("start", "chromStart", "chrom_start", "start_pos")))
    end = _as_int(_first_value(row, ("end", "chromEnd", "chrom_end", "end_pos", "stop")))
    biotype = _first_value(
        row,
        (
            "biotype",
            "classification",
            "ccre_group",
            "group",
            "type",
            "regulatory_class",
        ),
    )
    evidence = _first_value(row, ("evidence", "description", "details", "note", "biosample"))
    if evidence is None:
        evidence_bits = []
        for key in ("rDHS", "promoter", "enhancer", "ctcf", "dnase", "h3k27ac", "h3k4me3"):
            value = row.get(key)
            if value not in (None, "", False):
                evidence_bits.append(f"{key}={value}")
        evidence = "; ".join(evidence_bits) if evidence_bits else None

    if start is None or end is None or start < 0 or end <= start:
        return None
    # SCREEN returns BED coordinates. Normalize to the 1-based inclusive
    # convention used by GeneWindow, the TSS, and extract_genomic_sequences.
    start += 1
    if end < window.start or start > window.end:
        return None

    return {
        "source": "encode_screen",
        "cre_id": str(cre_id or f"SCREEN:{chrom}:{start}-{end}"),
        "chrom": str(chrom),
        "start": int(start),
        "end": int(end),
        "biotype": str(biotype or "cCRE"),
        "evidence": None if evidence is None else str(evidence),
        # The build these coordinates are on, carried per row. For mouse it is
        # mm10 while the other source client returns GRCm39, so the merged frame
        # cannot carry one build label for the set.
        "assembly": window.assembly,
    }


def _rows_to_frame(rows: Iterable[Mapping[str, Any]], window: GeneWindow) -> pd.DataFrame:
    normalised = [_normalise_row(row, window) for row in rows]
    records = [row for row in normalised if row is not None]
    if not records:
        return pd.DataFrame(columns=KNOWN_CRE_COLUMNS)
    return pd.DataFrame.from_records(records)[KNOWN_CRE_COLUMNS]


def fetch_encode_screen_cres(
    gene_symbol: str,
    species: str,
    window_kb: int = 100,
    *,
    use_cache: bool = True,
    cache_ttl_seconds: int = CACHE_TTL_SECONDS,
    timeout: int = 30,
) -> pd.DataFrame:
    """Fetch ENCODE SCREEN cCREs near a mammalian gene.

    Parameters are intentionally simple because the higher-level SDK tool owns
    task orchestration. Network responses are cached for 7 days under
    ``$TMPDIR/agenticcre_screen_cache`` by default.
    """
    norm_species = normalise_species(species)
    # Resolve the window on the build SCREEN serves, not NCBI's current one.
    # NCBI returns mm10 coordinates from its own LocationHist, so this is a
    # lookup rather than a liftover -- no conversion, no dropped intervals.
    window = resolve_gene_window(
        gene_symbol,
        norm_species,
        window_kb=window_kb,
        assembly=SCREEN_ASSEMBLY_BY_SPECIES[norm_species],
    )
    payload = _build_payload(window)

    data = _load_cache(payload, cache_ttl_seconds) if use_cache else None
    if data is None:
        data = _post_with_fallback(payload, timeout=timeout)
        if use_cache:
            _write_cache(payload, data)

    return _rows_to_frame(_extract_rows(data), window)


__all__ = [
    "CACHE_TTL_SECONDS",
    "SCREEN_FALLBACK_URL",
    "SCREEN_PRIMARY_URL",
    "fetch_encode_screen_cres",
]
