"""Borzoi 524 kb safe-harbor context construction.

Borzoi models consume a full 524,288 bp genomic context.  Mammalian design
requests usually specify only a 200 bp mutable element plus an intended
safe-harbor insertion site (AAVS1 for human, Rosa26 for mouse).  This module
materializes the full context by fetching genomic flanks from a FASTA and
splicing the element into the center of the window.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from agenticcre import paths
from agenticcre.construct.registry import InsertionSite, get_insertion_site

logger = logging.getLogger(__name__)

BORZOI_CONTEXT_LENGTH = 524_288
BORZOI_DEFAULT_ELEMENT_LENGTH = 200

# FASTA resolution is keyed on the insertion site's ASSEMBLY, never on its
# species.  Species-keyed lookup was an assembly-mismatch bug: AGENTICCRE_MOUSE_FASTA
# is a declared alias of both mouse_mm10_fasta and mouse_grcm39_fasta in
# data_manifest.yaml, so a species-first probe could serve mm10 flanks at a GRCm39
# coordinate (a silent ~22.7 kb mis-centring inside the 524 kb window).
_ASSEMBLY_ENV_VARS: dict[str, tuple[str, ...]] = {
    "hg38": ("AGENTICCRE_HG38_FASTA",),
    "grch38": ("AGENTICCRE_HG38_FASTA",),
    "mm10": ("AGENTICCRE_MM10_FASTA",),
    "grcm39": ("AGENTICCRE_GRCM39_FASTA",),
}

# Manifest artifact backing each assembly.  paths.resolve() honours the artifact's
# own env_var, then the fetch-data cache, then legacy_default (the lab/HPC path) --
# so a stock HPC checkout resolves with zero environment configuration.
_ASSEMBLY_ARTIFACTS: dict[str, str] = {
    "hg38": "human_grch38_fasta",
    "grch38": "human_grch38_fasta",
    "mm10": "mouse_mm10_fasta",
    "grcm39": "mouse_grcm39_fasta",
}

# Assembly-ambiguous, species-scoped overrides.  Consulted only as a last resort,
# and always with a warning, because they cannot distinguish mm10 from GRCm39.
_AMBIGUOUS_SPECIES_ENV_VARS: dict[str, tuple[str, ...]] = {
    "human": ("AGENTICCRE_HUMAN_FASTA",),
    "mouse": ("AGENTICCRE_MOUSE_FASTA",),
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
    """Resolve the FASTA path for a Borzoi safe-harbor context.

    Precedence, all keyed on ``site.assembly`` so the returned FASTA always
    matches the coordinate system of ``site``:

    1. explicit ``fasta_path`` argument
    2. the assembly's own env var (e.g. ``AGENTICCRE_GRCM39_FASTA``)
    3. the assembly-ambiguous species env var (e.g. ``AGENTICCRE_MOUSE_FASTA``),
       with a warning, since it cannot distinguish mm10 from GRCm39.  An
       explicitly-set env var still outranks the manifest: setting one is a
       deliberate act and must not be silently overridden by a lab default.
    4. the manifest artifact via :func:`agenticcre.paths.resolve` -- which itself
       checks the artifact env var, the ``fetch-data`` cache, then the lab/HPC
       ``legacy_default``.  This is what makes a stock checkout work with no
       environment configuration at all.

    What is deliberately *not* consulted is another assembly's env var.  The
    previous species-keyed table listed ``AGENTICCRE_MM10_FASTA`` under
    ``mouse``, so a GRCm39 site was served mm10 flanks.
    """
    if fasta_path:
        path = Path(fasta_path)
        if not path.exists():
            raise FileNotFoundError(f"Borzoi FASTA not found: {path}")
        return path

    assembly = (site.assembly or "").lower()
    checked: list[str] = []

    # 2. Assembly-specific env override.
    for env_var in _ASSEMBLY_ENV_VARS.get(assembly, ()):
        raw = os.environ.get(env_var, "").strip()
        if raw:
            checked.append(f"{env_var}={raw}")
            path = Path(raw)
            if path.exists():
                return path

    # 3. Assembly-ambiguous species override.
    for env_var in _AMBIGUOUS_SPECIES_ENV_VARS.get(site.species, ()):
        raw = os.environ.get(env_var, "").strip()
        if raw:
            checked.append(f"{env_var}={raw}")
            path = Path(raw)
            if path.exists():
                logger.warning(
                    "Resolved Borzoi FASTA for %s from %s, which is assembly-ambiguous "
                    "(it aliases more than one build). Verify it is %s; "
                    "set %s to be explicit.",
                    site.name,
                    env_var,
                    site.assembly,
                    " or ".join(_ASSEMBLY_ENV_VARS.get(assembly, ("the assembly-specific var",))),
                )
                return path

    # 4. Manifest artifact (env_var -> cache -> legacy_default).
    artifact = _ASSEMBLY_ARTIFACTS.get(assembly)
    if artifact:
        resolved = paths.resolve(artifact)
        checked.append(f"manifest:{artifact}={resolved or '<unresolved>'}")
        if resolved is not None:
            return Path(resolved)

    env_hint = ", ".join(
        _ASSEMBLY_ENV_VARS.get(assembly, ()) + _AMBIGUOUS_SPECIES_ENV_VARS.get(site.species, ())
    ) or "AGENTICCRE_<ASSEMBLY>_FASTA"
    raise FileNotFoundError(
        "Could not resolve Borzoi FASTA for "
        f"{site.name} ({site.species}/{site.assembly}). Checked: {checked or '<none>'}. "
        f"Set one of: {env_hint}, or run "
        f"`agenticcre fetch-data --artifact {artifact or '<assembly-artifact>'}`. "
        # D24: a run3 copy of this message carried no marker at all, and the
        # commit of the intended tree was recorded elsewhere (run_metadata.
        # harness_commit) but never checked against the date the manifest
        # fallback above landed -- so a resolver that predated it, running
        # under a correctly-pinned but stale worktree, looked identical to one
        # running current code. Naming the module path alone would still miss
        # that case: it identifies a worktree, not a commit. Name both.
        #
        # This reaches an agent verbatim (sdk/tools/mammalian_tools.py has no
        # handler for this exception) and is therefore part of the input to
        # the design decision this error triggers, not only diagnostic text.
        # It puts an absolute /hpc path into agent-visible output; `__file__`
        # is computed rather than hardcoded, so this does not literally breach
        # the repo's never-hardcode-/hpc rule, but it is a disclosure change
        # worth stating plainly.
        f"(raised by {__file__}; build sha {os.environ.get('AGENTICCRE_BUILD_SHA', 'unknown')})"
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
