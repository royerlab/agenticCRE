"""Borzoi 524 kb safe-harbor context construction.

Borzoi models consume a full 524,288 bp genomic context.  Mammalian design
requests usually specify only a 200 bp mutable element plus an intended
safe-harbor insertion site (AAVS1 for human, Rosa26 for mouse).  This module
materializes the full context by fetching genomic flanks from a FASTA and
splicing the element into the center of the window.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from agenticcre.construct.registry import InsertionSite, get_insertion_site

BORZOI_CONTEXT_LENGTH = 524_288
BORZOI_DEFAULT_ELEMENT_LENGTH = 200

# Default FASTA candidates are sourced from environment variables (no personal
# or absolute lab paths are baked in).  Environment variables take precedence;
# mouse mm10 is intentionally not silently redirected to GRCm39 because the
# Rosa26 coordinate in configs/constructs.yaml is mm10.
def _default_fasta_by_assembly() -> dict[str, list[str]]:
    def _env_paths(*names: str) -> list[str]:
        return [v for v in (os.environ.get(n) for n in names) if v]

    human = _env_paths("AGENTICCRE_HG38_FASTA", "AGENTICCRE_HUMAN_FASTA")
    return {
        "hg38": list(human),
        "grch38": list(human),
        # Keep mm10 separate from GRCm39: the construct registry's Rosa26_mouse
        # coordinate is mm10, and silently fetching GRCm39 flanks would be an
        # assembly mismatch.
        "mm10": _env_paths("AGENTICCRE_MM10_FASTA", "AGENTICCRE_MOUSE_FASTA"),
        "grcm39": _env_paths("AGENTICCRE_GRCM39_FASTA", "AGENTICCRE_MOUSE_FASTA"),
    }

_ENV_BY_SPECIES = {
    "human": ("AGENTICCRE_HUMAN_FASTA", "AGENTICCRE_HG38_FASTA"),
    "mouse": ("AGENTICCRE_MOUSE_FASTA", "AGENTICCRE_MM10_FASTA"),
}


@dataclass(frozen=True)
class BorzoiContext:
    """A full Borzoi input plus metadata about the mutable element."""

    sequence: str
    element_window: tuple[int, int]
    insertion_site: str
    organism: str
    assembly: str
    chromosome: str
    insertion_position: int
    fasta_path: str

    def to_metadata(self) -> dict[str, object]:
        return {
            "borzoi_context_length": len(self.sequence),
            "element_window": list(self.element_window),
            "element_length": self.element_window[1] - self.element_window[0],
            "insertion_site": self.insertion_site,
            "organism": self.organism,
            "assembly": self.assembly,
            "chromosome": self.chromosome,
            "insertion_position": self.insertion_position,
            "fasta_path": self.fasta_path,
            "context_note": (
                "Full 524,288 bp Borzoi context materialized from genomic "
                "flanks with the mutable element spliced at the safe-harbor site."
            ),
        }


def _normalize_sequence(seq: str) -> str:
    if not isinstance(seq, str) or not seq:
        raise ValueError("element_sequence must be a non-empty DNA string")
    out = seq.upper().strip()
    invalid = set(out) - set("ACGTN")
    if invalid:
        raise ValueError(f"Invalid DNA bases in element_sequence: {sorted(invalid)}")
    return out


def resolve_borzoi_fasta_path(
    site: InsertionSite,
    fasta_path: Optional[str] = None,
) -> Path:
    """Resolve the FASTA path for a Borzoi safe-harbor context."""
    if fasta_path:
        path = Path(fasta_path)
        if not path.exists():
            raise FileNotFoundError(f"Borzoi FASTA not found: {path}")
        return path

    checked: list[str] = []
    for env_var in _ENV_BY_SPECIES.get(site.species, ()):  # species-specific overrides
        raw = os.environ.get(env_var, "").strip()
        if raw:
            path = Path(raw)
            checked.append(f"{env_var}={raw}")
            if path.exists():
                return path

    for default in _default_fasta_by_assembly().get(site.assembly.lower(), []):
        path = Path(default)
        checked.append(str(path))
        if path.exists():
            return path

    # Final fallback: consult the data manifest's legacy_default via paths.resolve,
    # which mirrors how every other artifact resolves (env -> cache -> legacy HPC path).
    try:
        from agenticcre import paths as _paths

        _artifact_by_assembly = {
            "hg38": "human_grch38_fasta",
            "grch38": "human_grch38_fasta",
            "mm10": "mouse_mm10_fasta",
            "grcm39": "mouse_grcm39_fasta",
        }
        _art = _artifact_by_assembly.get(site.assembly.lower())
        if _art:
            _hit = _paths.resolve(_art, env_vars=_ENV_BY_SPECIES.get(site.species, ()))
            if _hit is not None:
                return Path(_hit)
            checked.append(f"manifest:{_art}")
    except Exception as _exc:  # pragma: no cover - defensive
        checked.append(f"manifest-resolve-error:{_exc}")

    env_hint = ", ".join(_ENV_BY_SPECIES.get(site.species, ())) or "AGENTICCRE_<SPECIES>_FASTA"
    raise FileNotFoundError(
        "Could not resolve Borzoi FASTA for "
        f"{site.name} ({site.species}/{site.assembly}). Checked: {checked or '<none>'}. "
        f"Set one of: {env_hint}."
    )


def _fetch_window(fasta_path: Path, chrom: str, start0: int, end0: int) -> str:
    """Fetch a 0-based half-open FASTA interval, with chr-prefix fallback."""
    try:
        from pyfaidx import Fasta
    except ImportError as exc:  # pragma: no cover - exercised by env, not logic
        raise ImportError("pyfaidx is required to build Borzoi contexts") from exc

    fasta = Fasta(str(fasta_path), rebuild=False)
    query_chrom = chrom
    if query_chrom not in fasta:
        alt = f"chr{chrom}" if not chrom.startswith("chr") else chrom[3:]
        if alt in fasta:
            query_chrom = alt
        else:
            raise ValueError(
                f"Chromosome {chrom!r} (or alternate {alt!r}) not found in {fasta_path}"
            )

    chrom_len = len(fasta[query_chrom])
    if start0 < 0 or end0 > chrom_len:
        raise ValueError(
            f"Requested Borzoi context {query_chrom}:{start0}-{end0} exceeds "
            f"chromosome bounds (length={chrom_len})."
        )
    return str(fasta[query_chrom][start0:end0]).upper()


def build_borzoi_context(
    element_sequence: str,
    insertion_site: str = "AAVS1_human",
    *,
    organism: Optional[str] = None,
    fasta_path: Optional[str] = None,
    context_length: int = BORZOI_CONTEXT_LENGTH,
) -> BorzoiContext:
    """Build a full Borzoi input by inserting an element into safe-harbor flanks.

    Args:
        element_sequence: Mutable element sequence, typically 200 bp.
        insertion_site: Construct-registry insertion site name.
        organism: Optional expected organism; raises if it disagrees with the
            insertion site metadata.
        fasta_path: Optional explicit FASTA path.  If omitted, species-specific
            env vars and lab defaults are used.
        context_length: Borzoi context length; default 524,288.

    Returns:
        BorzoiContext with the full sequence and mutable element window.
    """
    if context_length <= 0 or context_length % 2 != 0:
        raise ValueError("context_length must be a positive even integer")

    element = _normalize_sequence(element_sequence)
    if len(element) > context_length:
        raise ValueError(
            f"element_sequence length {len(element)} exceeds context_length {context_length}"
        )

    site = get_insertion_site(insertion_site)
    if organism is not None and site.species != organism:
        raise ValueError(
            f"Insertion site {site.name!r} is species={site.species!r}, "
            f"but organism={organism!r}."
        )

    fasta = resolve_borzoi_fasta_path(site, fasta_path=fasta_path)

    half = context_length // 2
    site_pos0 = int(site.position) - 1  # registry coordinates are 1-based
    window_start0 = site_pos0 - half
    window_end0 = window_start0 + context_length
    flank_seq = _fetch_window(fasta, site.chromosome, window_start0, window_end0)
    if len(flank_seq) != context_length:
        raise ValueError(
            f"Expected {context_length} bp from FASTA, got {len(flank_seq)} bp"
        )

    element_start = half - (len(element) // 2)
    element_end = element_start + len(element)
    full_sequence = flank_seq[:element_start] + element + flank_seq[element_end:]

    return BorzoiContext(
        sequence=full_sequence,
        element_window=(element_start, element_end),
        insertion_site=site.name,
        organism=site.species,
        assembly=site.assembly,
        chromosome=site.chromosome,
        insertion_position=site.position,
        fasta_path=str(fasta),
    )
