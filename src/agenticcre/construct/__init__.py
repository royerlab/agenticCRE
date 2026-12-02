"""
Construct registry for fluorescent proteins, insertion sites, and UTR sequences.

Provides a central registry replacing hardcoded EBFP sequences and insertion
coordinates scattered across scripts.

Usage:
    from agenticcre.construct import build_construct, get_fp_sequence, list_fps

    # Simple cargo lookup
    cargo = get_fp_sequence("EBFP")

    # Full construct
    construct = build_construct(fp_name="eGFP", insertion_site="pIGLET14a", include_utr=True)
    construct.cargo_sequence  # eGFP + SV40 polyA
    construct.tss_location    # ("14", 32826253)
"""

from agenticcre.construct.borzoi_context import (
    BORZOI_CONTEXT_LENGTH,
    BorzoiContext,
    build_borzoi_context,
    resolve_borzoi_fasta_path,
)
from agenticcre.construct.registry import (
    Construct,
    ConstructRegistry,
    FluorescentProtein,
    InsertionSite,
    MinimalPromoter,
    Scaffold,
    UTRSequence,
    build_construct,
    build_scaffold,
    get_fp,
    get_fp_sequence,
    get_insertion_site,
    get_minimal_promoter,
    list_fps,
    list_insertion_sites,
    list_minimal_promoters,
    reset_registry,
)
from agenticcre.construct.reporter_import import ReporterCassette, load_reporter_cassette

__all__ = [
    "BORZOI_CONTEXT_LENGTH",
    "BorzoiContext",
    "Construct",
    "ConstructRegistry",
    "FluorescentProtein",
    "InsertionSite",
    "MinimalPromoter",
    "ReporterCassette",
    "Scaffold",
    "UTRSequence",
    "build_borzoi_context",
    "build_construct",
    "build_scaffold",
    "get_fp",
    "get_fp_sequence",
    "get_insertion_site",
    "get_minimal_promoter",
    "list_fps",
    "list_insertion_sites",
    "list_minimal_promoters",
    "load_reporter_cassette",
    "resolve_borzoi_fasta_path",
    "reset_registry",
]
