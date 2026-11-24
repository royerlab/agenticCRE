"""
Reference sequence management for Polygraph OOD analysis.

Handles loading precomputed reference sequence sets and their metadata. The sets
are tracked in the repository under data/references/. The builder that made them
is archived at _archive/scripts-2026-05/polygraph/build_reference_set.py.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from agenticcre.data import paths


# The reference sets are tracked in the repository under data/references/ and
# are too large to copy into the wheel. State that in the error, so an installed
# user reads one instruction that works instead of a path that cannot exist.
_MISSING_HINT = (
    "The Polygraph reference sets are 40 MB and ship with the source checkout, "
    "not with the wheel. Clone https://github.com/royerlab/agenticCRE and run "
    "from it, or point $AGENTICCRE_REPO_ROOT at a checkout."
)

# Available reference sets and their files.
#
# Every asset here is zebrafish (GRCz11 genome / DanioDecima training windows).
# There is no human or mouse naturalness reference in this repo, so the
# "organism" key exists to let callers detect a species mismatch instead of
# scoring a mammalian design against a zebrafish distribution and reporting the
# number as a measurement. Only "tsv" and "metadata" are read for file
# resolution, so adding "organism" is additive.
REFERENCE_SETS: Dict[str, Dict[str, str]] = {
    "zebrafish_atac": {
        "description": "4998 sequences from zebrahub ATAC peaks (central 200bp, GRCz11)",
        "organism": "zebrafish",
        "tsv": "zebrafish_atac_reference.tsv",
        "fasta": "zebrafish_atac_reference.fa",
        "metadata": "zebrafish_atac_reference_metadata.csv",
    },
    "decima_train": {
        "description": "18352 TSS-proximal 200bp sequences from DanioDecima training split",
        "organism": "zebrafish",
        "tsv": "decima_train_tss_reference.tsv",
        "fasta": "decima_train_tss_reference.fa",
        "metadata": "decima_train_tss_reference_metadata.csv",
    },
    "decima_fullwindow": {
        "description": "19931 random 200bp from full 524kb DanioDecima training windows (GC=0.366)",
        "organism": "zebrafish",
        "tsv": "decima_fullwindow_train_20k_reference.tsv",
        "fasta": "decima_fullwindow_train_20k_reference.fa",
        "metadata": "decima_fullwindow_train_20k_reference_metadata.csv",
    },
    "decima_systematic": {
        "description": "20000 systematic non-overlapping 200bp tiles from 524kb training windows (reservoir-sampled from 48M tiles, GC=0.366)",
        "organism": "zebrafish",
        "tsv": "decima_systematic_train_20k_reference.tsv",
        "fasta": "decima_systematic_train_20k_reference.fa",
        "metadata": "decima_systematic_train_20k_reference_metadata.csv",
    },
    "zebrafish_cre_catalog": {
        "description": "Natural CRE catalog: ~5000 promoter + distal-enhancer (intergenic) "
                       "200bp windows from Zebrahub-Multiome peaks (peak-center, GRCz11, distal-enriched)",
        "organism": "zebrafish",
        "tsv": "zebrafish_cre_catalog_reference.tsv",
        "fasta": "zebrafish_cre_catalog_reference.fa",
        "metadata": "zebrafish_cre_catalog_reference_metadata.csv",
    },
}


# ---------------------------------------------------------------------------
# Species guard
#
# A benchmark run scored human designs against these zebrafish references and
# reported the result as a valid measurement, labelled reference_available:
# true, simulated_reference: false. This is a DIFFERENT mechanism from the
# fail-closed asset probe: a present zebrafish TSV passes that probe.
#
# The guard lives here, at the reference layer, so both consumers inherit one
# enforcement point: sdk/tools/polygraph_tools.polygraph_score and
# polygraph/scoring.quick_ood_score. Those two are ONE estimator, not two
# axes -- polygraph_score returns 1 - ood_percentile/100 from the same k-mer
# KNN engine -- so their agreement is not corroboration.
# ---------------------------------------------------------------------------

# The organism vocabulary the two tool schemas advertise.
SUPPORTED_ORGANISMS: Tuple[str, ...] = ("zebrafish", "human", "mouse")

# Spelling -> the canonical token stored in REFERENCE_SETS["organism"].
# Keys are compared after strip(), lower(), and "-"/"_" -> " ".
_ORGANISM_ALIASES: Dict[str, str] = {
    "zebrafish": "zebrafish",
    "zebra fish": "zebrafish",
    "danio": "zebrafish",
    "danio rerio": "zebrafish",
    "danio rerio (zebrafish)": "zebrafish",
    "grcz11": "zebrafish",
    "grcz11 zebrafish": "zebrafish",
    "human": "human",
    "homo sapiens": "human",
    "hg38": "human",
    "grch38": "human",
    "mouse": "mouse",
    "mus musculus": "mouse",
    "mm10": "mouse",
    "grcm38": "mouse",
    "grcm39": "mouse",
}


def normalize_organism(organism: Optional[str]) -> Optional[str]:
    """Canonicalise an organism name.

    None and the empty string stay None, which means "the caller did not
    declare an organism". An unrecognised name is returned lower-cased rather
    than mapped to None, so it compares unequal to every REFERENCE_SETS
    organism and cannot pass the guard by accident. Use ``is_known_organism``
    to tell an unrecognised spelling apart from a recognised species with no
    asset.
    """
    if organism is None:
        return None
    key = organism.strip().lower().replace("-", " ").replace("_", " ")
    key = " ".join(key.split())
    if not key:
        return None
    return _ORGANISM_ALIASES.get(key, key)


def is_known_organism(canonical: Optional[str]) -> bool:
    """True if ``canonical`` is a token this repo's vocabulary recognises."""
    return canonical in set(_ORGANISM_ALIASES.values())


def get_reference_organism(reference_set: str) -> Optional[str]:
    """Organism a named reference set was built from.

    Returns None for a custom TSV path, where the organism is unknown. Every
    entry in REFERENCE_SETS is "zebrafish"; there is no human or mouse asset.
    """
    entry = REFERENCE_SETS.get(reference_set)
    if entry is None:
        return None
    return entry.get("organism")


def check_reference_organism(
    reference_set: str,
    organism: Optional[str] = None,
) -> Dict[str, Any]:
    """Compare a design's organism against a reference set's organism.

    This is the one enforcement point for the species guard. Both
    ``polygraph_score`` and ``quick_ood_score`` call it and copy the result
    into their own payloads.

    Args:
        reference_set: A REFERENCE_SETS key, or a path to a custom TSV.
        organism: The organism the SEQUENCES were designed for — the genome
            the design is intended for, not the reference set's species.

    Returns:
        Dict with ``reference_organism``, ``requested_organism`` and
        ``organism_verified``, plus at most one of:

        * ``error`` + ``unavailable_reason`` — the caller must refuse to
          score. ``unavailable_reason`` is ``"species_mismatch"`` when the
          organism is recognised but has no asset, and
          ``"unrecognised_organism"`` when the spelling is not in the
          vocabulary. The two carry different messages on purpose: an
          unrecognised spelling is a caller error, not evidence that a species
          has no reference.
        * ``caveat`` — scoring may proceed, but the number was not
          species-checked (organism undeclared, or a custom TSV whose organism
          is unknown).
    """
    reference_organism = get_reference_organism(reference_set)
    requested_organism = normalize_organism(organism)

    result: Dict[str, Any] = {
        "reference_organism": reference_organism,
        "requested_organism": requested_organism,
        "organism_verified": bool(
            requested_organism is not None
            and requested_organism == reference_organism
        ),
    }
    if result["organism_verified"]:
        return result

    accepted = ", ".join(SUPPORTED_ORGANISMS)

    if requested_organism is not None and not is_known_organism(requested_organism):
        result["unavailable_reason"] = "unrecognised_organism"
        result["error"] = (
            f"Unrecognised organism {organism!r}. Accepted: {accepted} "
            f"(aliases include 'Danio rerio', 'GRCz11', 'Homo sapiens', "
            f"'hg38', 'Mus musculus', 'mm10'). No species check was run, so "
            f"no score is returned. Re-call with one of the accepted names."
        )
        return result

    if requested_organism is not None and reference_organism is not None:
        result["unavailable_reason"] = "species_mismatch"
        result["error"] = (
            f"No {requested_organism} naturalness reference exists in this "
            f"repo. Every reference set is {reference_organism}, including "
            f"'{reference_set}', so there is no other set to switch to. "
            f"Scoring {requested_organism} sequences against it measures "
            f"cross-species k-mer composition, not naturalness. Both "
            f"naturalness checks (polygraph_score and quick_ood_score) are "
            f"unavailable for a {requested_organism} design; report that as "
            f"a known coverage gap, not as a tool failure, and do not "
            f"substitute a different reference set."
        )
        return result

    ref_label = reference_organism or "custom-reference"
    if requested_organism is None:
        result["caveat"] = (
            f"organism was not declared, so the species was not checked. "
            f"These values measure distance to a {ref_label} reference set "
            f"and are a naturalness measurement only for a {ref_label} "
            f"design. Pass organism= to have the species checked."
        )
    else:
        result["caveat"] = (
            f"reference set '{reference_set}' is a custom TSV with no "
            f"recorded organism, so a {requested_organism} design could not "
            f"be species-checked."
        )
    return result


def get_reference_dir() -> Path:
    """Get the reference data directory.

    Resolves through ``agenticcre.data.paths``, which reads
    ``$AGENTICCRE_REPO_ROOT``, then the source checkout that owns this package,
    then the resources bundled into the installed package. The
    working-directory lookup stays for a locally staged reference set.
    """
    resolved = paths.repo_path("data", "references")
    if resolved.is_dir():
        return resolved

    cwd_data = Path.cwd() / "data" / "references"
    if cwd_data.is_dir():
        return cwd_data

    raise FileNotFoundError(
        f"Reference data directory not found at {resolved} or ./data/references/. "
        + _MISSING_HINT
    )


def load_reference_sequences(
    reference_set: str = "zebrafish_atac",
    max_sequences: Optional[int] = None,
) -> pd.DataFrame:
    """
    Load reference sequences as a Polygraph-compatible DataFrame.

    Args:
        reference_set: Name of reference set (key in REFERENCE_SETS)
        max_sequences: Optional limit on number of sequences to load

    Returns:
        DataFrame with columns ['Sequence', 'Group'] where Group='reference'
    """
    if reference_set not in REFERENCE_SETS:
        # Treat as a direct path to TSV
        tsv_path = Path(reference_set)
        if not tsv_path.exists():
            available = ", ".join(REFERENCE_SETS.keys())
            raise ValueError(
                f"Unknown reference set: {reference_set}. "
                f"Available: {available}. Or provide a path to a TSV file."
            )
    else:
        ref_dir = get_reference_dir()
        tsv_path = ref_dir / REFERENCE_SETS[reference_set]["tsv"]

    if not tsv_path.exists():
        raise FileNotFoundError(f"Reference file not found: {tsv_path}. " + _MISSING_HINT)

    df = pd.read_csv(tsv_path, sep="\t", header=None, names=["Sequence", "Group"])

    if max_sequences and len(df) > max_sequences:
        df = df.sample(n=max_sequences, random_state=42).reset_index(drop=True)

    return df


def load_reference_metadata(reference_set: str = "zebrafish_atac") -> pd.DataFrame:
    """Load metadata for a reference set (peak coordinates, etc.)."""
    if reference_set not in REFERENCE_SETS:
        raise ValueError(f"Unknown reference set: {reference_set}")

    ref_dir = get_reference_dir()
    meta_path = ref_dir / REFERENCE_SETS[reference_set]["metadata"]

    if not meta_path.exists():
        raise FileNotFoundError(f"Metadata not found: {meta_path}. " + _MISSING_HINT)

    return pd.read_csv(meta_path)


def make_combined_dataframe(
    designed_sequences: List[str],
    reference_set: str = "zebrafish_atac",
    designed_group: str = "designed",
    sequence_labels: Optional[List[str]] = None,
    max_reference: int = 5000,
) -> pd.DataFrame:
    """
    Create a combined DataFrame of designed + reference sequences for Polygraph.

    Args:
        designed_sequences: List of designed DNA sequences
        reference_set: Reference set name or path
        designed_group: Group label for designed sequences
        sequence_labels: Optional labels for designed sequences (e.g., seed names)
        max_reference: Max reference sequences to include

    Returns:
        DataFrame with columns ['Sequence', 'Group'] ready for Polygraph
    """
    ref_df = load_reference_sequences(reference_set, max_sequences=max_reference)

    designed_df = pd.DataFrame({
        "Sequence": designed_sequences,
        "Group": [designed_group] * len(designed_sequences),
    })

    # If labels provided, use them as sub-groups
    if sequence_labels:
        designed_df["Label"] = sequence_labels

    combined = pd.concat([ref_df, designed_df], ignore_index=True)
    return combined
