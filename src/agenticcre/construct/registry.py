"""
Construct registry for fluorescent proteins, UTR sequences, and insertion sites.

Provides a central registry replacing hardcoded EBFP sequences and insertion
coordinates scattered across scripts. Loads sequences from FASTA files and
metadata from configs/constructs.yaml.

Usage:
    from agenticcre.construct import build_construct, get_fp_sequence, list_fps

    # Simple cargo lookup
    cargo = get_fp_sequence("EBFP")  # returns the 717bp string

    # Full construct
    construct = build_construct(fp_name="eGFP", insertion_site="pIGLET14a", include_utr=True)
    construct.cargo_sequence  # eGFP + SV40 polyA
    construct.tss_location    # ("14", 32826253)
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional, Tuple

import yaml


@dataclass(frozen=True)
class FluorescentProtein:
    """A fluorescent protein with sequence and metadata."""
    name: str
    sequence: str
    full_name: str = ""
    excitation_nm: int = 0
    emission_nm: int = 0

    @property
    def length(self) -> int:
        return len(self.sequence)


@dataclass(frozen=True)
class InsertionSite:
    """A genomic insertion site for construct integration."""
    name: str
    chromosome: str
    position: int
    description: str = ""
    species: str = "zebrafish"
    assembly: str = "GRCz11"
    source: str = ""

    @property
    def tss_location(self) -> Tuple[str, int]:
        """Return (chromosome, position) tuple for ZebrafishDecimaTools."""
        return (self.chromosome, self.position)


@dataclass(frozen=True)
class UTRSequence:
    """A UTR sequence (e.g., SV40 polyA signal)."""
    name: str
    sequence: str
    full_name: str = ""

    @property
    def length(self) -> int:
        return len(self.sequence)


@dataclass(frozen=True)
class Construct:
    """A complete construct: FP + optional UTR + insertion site."""
    fp: FluorescentProtein
    insertion_site: InsertionSite
    utr: Optional[UTRSequence] = None

    @property
    def cargo_sequence(self) -> str:
        """Return the full cargo sequence (FP + optional UTR)."""
        if self.utr is not None:
            return self.fp.sequence + self.utr.sequence
        return self.fp.sequence

    @property
    def tss_location(self) -> Tuple[str, int]:
        """Return insertion site coordinates as (chromosome, position) tuple."""
        return self.insertion_site.tss_location


def _parse_fasta(fasta_path: Path) -> Dict[str, str]:
    """Parse a FASTA file into a dict of {name: sequence}."""
    sequences = {}
    current_name = None
    current_seq = []

    with open(fasta_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if current_name is not None:
                    sequences[current_name] = "".join(current_seq)
                current_name = line[1:].split()[0]  # first word after >
                current_seq = []
            else:
                current_seq.append(line)

    if current_name is not None:
        sequences[current_name] = "".join(current_seq)

    return sequences


class ConstructRegistry:
    """
    Central registry for construct components.

    Lazy-loads configs/constructs.yaml and FASTA files on first access.
    """

    def __init__(self, config_path: Optional[Path] = None):
        self._config_path = config_path
        self._config: Optional[dict] = None
        self._fps: Optional[Dict[str, FluorescentProtein]] = None
        self._insertion_sites: Optional[Dict[str, InsertionSite]] = None
        self._utrs: Optional[Dict[str, UTRSequence]] = None

    def _get_project_root(self) -> Path:
        """Find the project root (directory containing configs/)."""
        if self._config_path is not None:
            return self._config_path.parent.parent

        # Walk up from this file to find configs/constructs.yaml
        current = Path(__file__).resolve().parent
        for _ in range(10):
            if (current / "configs" / "constructs.yaml").exists():
                return current
            current = current.parent

        raise FileNotFoundError(
            "Could not find configs/constructs.yaml. "
            "Pass config_path explicitly to ConstructRegistry."
        )

    def _load_config(self) -> dict:
        if self._config is None:
            if self._config_path is None:
                self._config_path = self._get_project_root() / "configs" / "constructs.yaml"
            with open(self._config_path) as f:
                self._config = yaml.safe_load(f)
        return self._config

    def _load_fps(self) -> Dict[str, FluorescentProtein]:
        if self._fps is None:
            config = self._load_config()
            root = self._config_path.parent.parent
            fasta_path = root / config["fluorescent_proteins"]["fasta_file"]
            sequences = _parse_fasta(fasta_path)

            self._fps = {}
            for name, meta in config["fluorescent_proteins"]["entries"].items():
                if name not in sequences:
                    raise ValueError(
                        f"FP '{name}' listed in constructs.yaml but not found in {fasta_path}"
                    )
                self._fps[name] = FluorescentProtein(
                    name=name,
                    sequence=sequences[name],
                    full_name=meta.get("full_name", ""),
                    excitation_nm=meta.get("excitation_nm", 0),
                    emission_nm=meta.get("emission_nm", 0),
                )
        return self._fps

    def _load_insertion_sites(self) -> Dict[str, InsertionSite]:
        if self._insertion_sites is None:
            config = self._load_config()
            self._insertion_sites = {}
            for name, meta in config["insertion_sites"].items():
                self._insertion_sites[name] = InsertionSite(
                    name=name,
                    chromosome=str(meta["chromosome"]),
                    position=int(meta["position"]),
                    description=meta.get("description", ""),
                    species=meta.get("species", "zebrafish"),
                    assembly=meta.get("assembly", "GRCz11"),
                    source=meta.get("source", ""),
                )
        return self._insertion_sites

    def _load_utrs(self) -> Dict[str, UTRSequence]:
        if self._utrs is None:
            config = self._load_config()
            root = self._config_path.parent.parent
            fasta_path = root / config["utr_sequences"]["fasta_file"]
            sequences = _parse_fasta(fasta_path)

            self._utrs = {}
            for name, meta in config["utr_sequences"]["entries"].items():
                if name not in sequences:
                    raise ValueError(
                        f"UTR '{name}' listed in constructs.yaml but not found in {fasta_path}"
                    )
                self._utrs[name] = UTRSequence(
                    name=name,
                    sequence=sequences[name],
                    full_name=meta.get("full_name", ""),
                )
        return self._utrs

    def get_fp(self, name: str) -> FluorescentProtein:
        """Get a fluorescent protein by name."""
        fps = self._load_fps()
        if name not in fps:
            raise KeyError(
                f"Unknown fluorescent protein: '{name}'. "
                f"Available: {sorted(fps.keys())}"
            )
        return fps[name]

    def get_insertion_site(self, name: str) -> InsertionSite:
        """Get an insertion site by name."""
        sites = self._load_insertion_sites()
        if name not in sites:
            raise KeyError(
                f"Unknown insertion site: '{name}'. "
                f"Available: {sorted(sites.keys())}"
            )
        return sites[name]

    def get_utr(self, name: str = "SV40_polyA") -> UTRSequence:
        """Get a UTR sequence by name."""
        utrs = self._load_utrs()
        if name not in utrs:
            raise KeyError(
                f"Unknown UTR sequence: '{name}'. "
                f"Available: {sorted(utrs.keys())}"
            )
        return utrs[name]

    def list_fps(self) -> list:
        """List all available fluorescent protein names."""
        return sorted(self._load_fps().keys())

    def list_insertion_sites(self) -> list:
        """List all available insertion site names."""
        return sorted(self._load_insertion_sites().keys())

    def list_utrs(self) -> list:
        """List all available UTR sequence names."""
        return sorted(self._load_utrs().keys())

    def get_default_fp_name(self) -> str:
        """Get the default fluorescent protein name from config."""
        config = self._load_config()
        return config.get("defaults", {}).get("fluorescent_protein", "EBFP")

    def get_default_insertion_site_name(self) -> str:
        """Get the default insertion site name from config."""
        config = self._load_config()
        return config.get("defaults", {}).get("insertion_site", "MHB_default")


# Module-level singleton
_registry: Optional[ConstructRegistry] = None


def _get_registry() -> ConstructRegistry:
    global _registry
    if _registry is None:
        _registry = ConstructRegistry()
    return _registry


def reset_registry(config_path: Optional[Path] = None) -> None:
    """Reset the global registry (for testing or reconfiguration)."""
    global _registry
    _registry = ConstructRegistry(config_path=config_path) if config_path else None


def get_fp_sequence(name: str) -> str:
    """Get fluorescent protein DNA sequence by name."""
    return _get_registry().get_fp(name).sequence


def get_fp(name: str) -> FluorescentProtein:
    """Get fluorescent protein object by name."""
    return _get_registry().get_fp(name)


def get_insertion_site(name: str) -> InsertionSite:
    """Get insertion site object by name."""
    return _get_registry().get_insertion_site(name)


def list_fps() -> list:
    """List all available fluorescent protein names."""
    return _get_registry().list_fps()


def list_insertion_sites() -> list:
    """List all available insertion site names."""
    return _get_registry().list_insertion_sites()


def build_construct(
    fp_name: Optional[str] = None,
    insertion_site: Optional[str] = None,
    include_utr: bool = False,
) -> Construct:
    """
    Build a construct from registry components.

    Args:
        fp_name: Fluorescent protein name (default from config)
        insertion_site: Insertion site name (default from config)
        include_utr: Whether to include SV40 polyA UTR

    Returns:
        Construct with the specified components
    """
    registry = _get_registry()

    if fp_name is None:
        fp_name = registry.get_default_fp_name()
    if insertion_site is None:
        insertion_site = registry.get_default_insertion_site_name()

    fp = registry.get_fp(fp_name)
    site = registry.get_insertion_site(insertion_site)
    utr = registry.get_utr("SV40_polyA") if include_utr else None

    return Construct(fp=fp, insertion_site=site, utr=utr)
