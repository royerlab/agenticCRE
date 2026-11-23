"""
Reference sequence management for Polygraph OOD analysis.

Handles loading precomputed reference sequence sets and their metadata. The sets
are tracked in the repository under data/references/. The builder that made them
is archived at _archive/scripts-2026-05/polygraph/build_reference_set.py.
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple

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

# Available reference sets and their files
REFERENCE_SETS: Dict[str, Dict[str, str]] = {
    "zebrafish_atac": {
        "description": "4998 sequences from zebrahub ATAC peaks (central 200bp, GRCz11)",
        "tsv": "zebrafish_atac_reference.tsv",
        "fasta": "zebrafish_atac_reference.fa",
        "metadata": "zebrafish_atac_reference_metadata.csv",
    },
    "decima_train": {
        "description": "18352 TSS-proximal 200bp sequences from DanioDecima training split",
        "tsv": "decima_train_tss_reference.tsv",
        "fasta": "decima_train_tss_reference.fa",
        "metadata": "decima_train_tss_reference_metadata.csv",
    },
    "decima_fullwindow": {
        "description": "19931 random 200bp from full 524kb DanioDecima training windows (GC=0.366)",
        "tsv": "decima_fullwindow_train_20k_reference.tsv",
        "fasta": "decima_fullwindow_train_20k_reference.fa",
        "metadata": "decima_fullwindow_train_20k_reference_metadata.csv",
    },
    "decima_systematic": {
        "description": "20000 systematic non-overlapping 200bp tiles from 524kb training windows (reservoir-sampled from 48M tiles, GC=0.366)",
        "tsv": "decima_systematic_train_20k_reference.tsv",
        "fasta": "decima_systematic_train_20k_reference.fa",
        "metadata": "decima_systematic_train_20k_reference_metadata.csv",
    },
    "zebrafish_cre_catalog": {
        "description": "Natural CRE catalog: ~5000 promoter + distal-enhancer (intergenic) "
                       "200bp windows from Zebrahub-Multiome peaks (peak-center, GRCz11, distal-enriched)",
        "tsv": "zebrafish_cre_catalog_reference.tsv",
        "fasta": "zebrafish_cre_catalog_reference.fa",
        "metadata": "zebrafish_cre_catalog_reference_metadata.csv",
    },
}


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
