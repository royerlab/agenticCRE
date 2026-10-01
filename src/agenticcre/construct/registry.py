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
class MinimalPromoter:
    """A minimal/core promoter driving basal transcription of the reporter."""
    name: str
    sequence: str
    full_name: str = ""
    source: str = ""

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


@dataclass(frozen=True)
class Scaffold:
    """Reporter scaffold around a (variable) enhancer element for Decima ISM.

    Promoter-anchored (default): enhancer sits upstream of `minimal_promoter`
    (the TSS), and the transcript body (`leader` + FP + polyA) is downstream.
    Legacy: no minimal promoter; `transcript_body` is a bare FP cargo (EBFP),
    reproducing the pre-2026-07 element-at-TSS model.
    """
    fp: FluorescentProtein
    minimal_promoter: Optional["MinimalPromoter"] = None
    utr: Optional[UTRSequence] = None
    leader: str = ""
    legacy: bool = False

    @property
    def is_legacy(self) -> bool:
        return self.legacy or self.minimal_promoter is None

    @property
    def minimal_promoter_seq(self) -> str:
        """Sequence placed between the enhancer and the TSS ('' in legacy mode)."""
        return "" if self.is_legacy else self.minimal_promoter.sequence

    @property
    def transcript_body(self) -> str:
        """Downstream transcript: leader + FP + polyA (bare FP cargo in legacy)."""
        if self.is_legacy:
            return self.fp.sequence
        body = self.leader + self.fp.sequence
        if self.utr is not None:
            body += self.utr.sequence
        return body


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
        self._minimal_promoters: Optional[Dict[str, MinimalPromoter]] = None

    def _get_project_root(self) -> Path:
        """Resource root for an explicit config, wheel, or source checkout.

        Installed resources are package-relative; the working directory and
        unrelated ancestor configurations never determine the reporter model.
        """
        if self._config_path is not None:
            return self._config_path.parent.parent

        package_root = Path(__file__).resolve().parents[1]
        bundled_root = package_root / "_resources"
        if (bundled_root / "configs" / "constructs.yaml").is_file():
            return bundled_root

        # Editable installs retain the canonical files in the source tree.
        # Use its known layout, not an ancestor walk that can select another
        # application's configs after a wheel is installed into a venv.
        source_root = package_root.parent.parent
        if (source_root / "src" / "agenticcre").resolve() == package_root:
            if (source_root / "configs" / "constructs.yaml").is_file():
                return source_root

        raise FileNotFoundError(
            "Bundled reporter resources are missing from this installation. "
            "Reinstall agenticcre or pass config_path explicitly to ConstructRegistry."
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

    def get_default_minimal_promoter_name(self) -> Optional[str]:
        """Get the default minimal promoter name from config (None if unset)."""
        return self._load_config().get("defaults", {}).get("minimal_promoter")

    def get_default_leader(self) -> str:
        """Get the cloned minP-to-FP spacer; this does not establish the TSS."""
        return self._load_config().get("defaults", {}).get("transcript_leader", "")

    def _load_minimal_promoters(self) -> Dict[str, MinimalPromoter]:
        if self._minimal_promoters is None:
            config = self._load_config()
            root = self._config_path.parent.parent
            fasta_path = root / config["minimal_promoters"]["fasta_file"]
            sequences = _parse_fasta(fasta_path)
            self._minimal_promoters = {}
            for name, meta in config["minimal_promoters"]["entries"].items():
                if name not in sequences:
                    raise ValueError(
                        f"minimal promoter '{name}' listed in constructs.yaml "
                        f"but not found in {fasta_path}"
                    )
                self._minimal_promoters[name] = MinimalPromoter(
                    name=name,
                    sequence=sequences[name],
                    full_name=meta.get("full_name", ""),
                    source=meta.get("source", ""),
                )
        return self._minimal_promoters

    def get_minimal_promoter(self, name: str) -> MinimalPromoter:
        """Get a minimal promoter by name."""
        mps = self._load_minimal_promoters()
        if name not in mps:
            raise KeyError(
                f"Unknown minimal promoter: '{name}'. Available: {sorted(mps.keys())}"
            )
        return mps[name]

    def list_minimal_promoters(self) -> list:
        """List all available minimal promoter names."""
        return sorted(self._load_minimal_promoters().keys())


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


def get_minimal_promoter(name: str) -> MinimalPromoter:
    """Get a minimal promoter object by name."""
    return _get_registry().get_minimal_promoter(name)


def list_minimal_promoters() -> list:
    """List all available minimal promoter names."""
    return _get_registry().list_minimal_promoters()


def build_scaffold(
    minimal_promoter: Optional[str] = "__default__",
    fp_name: Optional[str] = None,
    include_polya: Optional[bool] = None,
    leader: Optional[str] = None,
    legacy: bool = False,
) -> Scaffold:
    """Build a reporter Scaffold (minimal promoter + FP + polyA) around an enhancer.

    Defaults come from configs/constructs.yaml. ``legacy=True`` reproduces the
    pre-2026-07 model: bare EBFP cargo, no minimal promoter (element-at-TSS).
    Pass ``minimal_promoter=None`` to drop the promoter while keeping a modern FP.
    """
    reg = _get_registry()
    if legacy:
        return Scaffold(
            fp=reg.get_fp("EBFP"), minimal_promoter=None, utr=None, leader="", legacy=True
        )
    if fp_name is None:
        fp_name = reg.get_default_fp_name()
    if minimal_promoter == "__default__":
        minimal_promoter = reg.get_default_minimal_promoter_name()
    if leader is None:
        leader = reg.get_default_leader()
    if include_polya is None:
        include_polya = reg._load_config().get("defaults", {}).get("include_utr", False)
    mp = reg.get_minimal_promoter(minimal_promoter) if minimal_promoter else None
    utr = reg.get_utr("SV40_polyA") if include_polya else None
    return Scaffold(
        fp=reg.get_fp(fp_name), minimal_promoter=mp, utr=utr, leader=leader, legacy=False
    )
