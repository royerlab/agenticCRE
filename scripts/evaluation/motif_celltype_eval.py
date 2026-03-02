#!/usr/bin/env python3
# =============================================================================
# CRITICAL: Set genomepy cache BEFORE any other imports
# =============================================================================
import os
import sys
import tempfile

_temp_dir = tempfile.gettempdir()
_cache_id = f"genomepy_cache_{os.getpid()}"
os.environ['GENOMEPY_CACHE_DIR'] = os.path.join(_temp_dir, _cache_id)
os.environ['GENOMEPY_CONFIG_DIR'] = os.path.join(_temp_dir, f"{_cache_id}_config")
if 'XDG_CACHE_HOME' in os.environ:
    del os.environ['XDG_CACHE_HOME']

# =============================================================================
"""
Simplified Motif-to-Celltype Evaluation Pipeline.

Core workflow: Motif Scan → TF Family → Celltype Relevance

This module provides a streamlined evaluation for CRE designs:
1. Scan sequence for TF binding motifs
2. Identify TF families present
3. Cross-reference with known celltype markers
4. Report relevance scores

Author: Yang-Joon Kim
Date: February 2026
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# Add project paths
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))


# =============================================================================
# TF Family Definitions
# =============================================================================

TF_FAMILIES = {
    "Homeodomain": {
        "members": ["pax6", "pax2", "six3", "six6", "rx", "rax", "vsx2", "vsx1",
                   "otx2", "lhx2", "dlx", "emx", "nkx", "hox", "pbx", "meis"],
        "celltypes": ["optic_cup", "eye", "retina", "neural_tube", "forebrain", "hindbrain"]
    },
    "SOX": {
        "members": ["sox2", "sox3", "sox9", "sox10", "sox17"],
        "celltypes": ["optic_cup", "eye", "neural_crest", "neural_tube", "endoderm"]
    },
    "bHLH": {
        "members": ["myod", "myog", "myf5", "myf6", "neurod", "neurog", "ascl",
                   "atoh", "twist", "hand"],
        "celltypes": ["myotome", "neural_tube", "neural_crest", "heart"]
    },
    "MADS-box": {
        "members": ["mef2a", "mef2c", "mef2d", "srf"],
        "celltypes": ["myotome", "heart"]
    },
    "GATA": {
        "members": ["gata1", "gata2", "gata3", "gata4", "gata5", "gata6"],
        "celltypes": ["blood_progenitors", "heart", "endoderm"]
    },
    "Fox": {
        "members": ["foxa1", "foxa2", "foxa3", "foxd3", "foxg1", "foxo"],
        "celltypes": ["endoderm", "neural_crest", "forebrain", "liver_progenitor"]
    },
    "T-box": {
        "members": ["tbx", "tbxta", "tbx5", "tbx6", "ta", "ntl"],
        "celltypes": ["notochord", "heart", "somite"]
    },
    "ETS": {
        "members": ["ets", "fli", "erg", "spi1"],
        "celltypes": ["blood_progenitors", "endothelium"]
    },
    "Nuclear_receptor": {
        "members": ["nr2e3", "nrl", "rxr", "rar", "ppar"],
        "celltypes": ["retina", "eye"]
    },
    "Six": {
        "members": ["six3", "six6", "six1", "six2"],
        "celltypes": ["optic_cup", "eye", "lens_placode"]
    },
    "LIM": {
        "members": ["lhx2", "lhx9", "lmo", "isl"],
        "celltypes": ["optic_cup", "eye", "neural_tube"]
    }
}

# Known markers by celltype (for validation)
CELLTYPE_MARKERS = {
    "optic_cup": {
        "expected_families": ["Homeodomain", "SOX", "Six", "LIM", "Nuclear_receptor"],
        "key_tfs": ["pax6", "sox2", "six3", "rx", "vsx2", "otx2", "lhx2"]
    },
    "eye": {
        "expected_families": ["Homeodomain", "SOX", "Six", "LIM", "Nuclear_receptor"],
        "key_tfs": ["pax6", "sox2", "six3", "rx", "vsx2", "otx2", "crx", "nr2e3"]
    },
    "retina": {
        "expected_families": ["Homeodomain", "Six", "Nuclear_receptor", "bHLH"],
        "key_tfs": ["vsx2", "rx", "crx", "otx2", "nr2e3", "nrl", "atoh7"]
    },
    "myotome": {
        "expected_families": ["bHLH", "MADS-box"],
        "key_tfs": ["myod1", "myog", "myf5", "mef2a", "mef2c"]
    },
    "neural_crest": {
        "expected_families": ["SOX", "Fox", "bHLH"],
        "key_tfs": ["sox10", "sox9", "foxd3", "twist1", "snai1"]
    },
    "heart": {
        "expected_families": ["Homeodomain", "GATA", "T-box", "MADS-box", "bHLH"],
        "key_tfs": ["nkx2.5", "gata4", "tbx5", "mef2c", "hand2"]
    },
    "blood_progenitors": {
        "expected_families": ["GATA", "bHLH", "ETS"],
        "key_tfs": ["gata1", "gata2", "tal1", "runx1", "spi1"]
    },
    "neural_tube": {
        "expected_families": ["Homeodomain", "SOX", "bHLH"],
        "key_tfs": ["pax6", "sox2", "sox3", "neurog1", "olig2"]
    },
    "notochord": {
        "expected_families": ["T-box", "Fox"],
        "key_tfs": ["tbxta", "noto", "foxa2", "shha"]
    },
    "endoderm": {
        "expected_families": ["SOX", "Fox", "GATA"],
        "key_tfs": ["sox17", "foxa1", "foxa2", "gata5", "gata6"]
    }
}


@dataclass
class MotifEvalResult:
    """Result of motif-to-celltype evaluation."""
    sequence_length: int
    n_motifs: int
    tf_families_found: Dict[str, int]  # family -> count
    celltype_relevance: Dict[str, float]  # celltype -> relevance score
    target_celltype: str
    target_relevance: float
    expected_families_found: List[str]
    expected_families_missing: List[str]
    interpretation: str
    motifs_df: Optional[pd.DataFrame] = None


# =============================================================================
# Core Functions
# =============================================================================

def scan_motifs(
    sequence: str,
    pval_threshold: float = 0.0001,
    top_n: int = 50
) -> pd.DataFrame:
    """
    Scan sequence for TF binding motifs.

    Parameters
    ----------
    sequence : str
        DNA sequence to scan
    pval_threshold : float
        P-value threshold for motif significance
    top_n : int
        Maximum number of motifs to return

    Returns
    -------
    pd.DataFrame
        Motif hits with columns: motif_name, start, end, score, pvalue
    """
    sequence = sequence.upper().strip()

    # Remove any FASTA header if present
    if sequence.startswith('>'):
        lines = sequence.split('\n')
        sequence = ''.join(line for line in lines if not line.startswith('>'))

    try:
        from grelu.interpret.motifs import scan_sequences
        import grelu

        # Use default grelu motif database
        grelu_path = os.path.dirname(grelu.__file__)
        motif_db = os.path.join(grelu_path, 'resources', 'meme',
                               'jvierstra_consensus_pwms.meme')

        hits_df = scan_sequences(
            seqs=[sequence],
            motifs=motif_db,
            pthresh=pval_threshold,
            rc=True
        )

        if hits_df is None or len(hits_df) == 0:
            return pd.DataFrame(columns=['motif_name', 'start', 'end', 'score', 'pvalue'])

        # Process results
        results = []
        for _, hit in hits_df.iterrows():
            motif_full = hit.get('motif', '')
            if motif_full:
                motif_parts = motif_full.split(':')
                motif_name = motif_parts[-1] if motif_parts else motif_full
            else:
                motif_name = 'Unknown'

            results.append({
                'motif_name': motif_name,
                'start': int(hit.get('start', 0)),
                'end': int(hit.get('end', 0)),
                'strand': hit.get('strand', '+'),
                'score': float(hit.get('score', 0)),
                'pvalue': float(hit.get('pval', 1.0))
            })

        df = pd.DataFrame(results)
        df = df.sort_values('score', ascending=False).head(top_n)
        return df

    except Exception as e:
        import traceback
        print(f"Warning: Motif scanning failed: {e}")
        traceback.print_exc()
        return pd.DataFrame(columns=['motif_name', 'start', 'end', 'score', 'pvalue'])


def identify_tf_families(motifs_df: pd.DataFrame) -> Dict[str, int]:
    """
    Count TF families from motif scan results.

    Parameters
    ----------
    motifs_df : pd.DataFrame
        Motifs with 'motif_name' column

    Returns
    -------
    Dict[str, int]
        Family name -> count of motifs
    """
    if len(motifs_df) == 0:
        return {}

    family_counts = {}
    for motif_name in motifs_df['motif_name']:
        # The motif name IS the family name in jvierstra database
        family = motif_name.replace('_', ' ')
        family_counts[family] = family_counts.get(family, 0) + 1

    return dict(sorted(family_counts.items(), key=lambda x: x[1], reverse=True))


def calculate_celltype_relevance(
    tf_families: Dict[str, int],
    target_celltype: str
) -> Tuple[float, List[str], List[str]]:
    """
    Calculate relevance score for target celltype based on TF families found.

    Parameters
    ----------
    tf_families : Dict[str, int]
        TF families found and their counts
    target_celltype : str
        Target celltype to evaluate

    Returns
    -------
    Tuple[float, List[str], List[str]]
        - Relevance score (0-1)
        - Expected families that were found
        - Expected families that are missing
    """
    target_lower = target_celltype.lower().replace(" ", "_")

    if target_lower not in CELLTYPE_MARKERS:
        return 0.0, [], []

    expected = set(CELLTYPE_MARKERS[target_lower]["expected_families"])
    found_families = set(tf_families.keys())

    # Map generic names to our family names
    family_mapping = {
        "Homeodomain": "Homeodomain",
        "Sox": "SOX",
        "SOX": "SOX",
        "bHLH": "bHLH",
        "MADS-box": "MADS-box",
        "MADS box": "MADS-box",
        "GATA": "GATA",
        "Fox": "Fox",
        "FOX": "Fox",
        "T-box": "T-box",
        "ETS": "ETS",
        "C2H2 ZF": None,  # Generic zinc finger, not specific
        "C2H2_ZF": None,
        "CBF NF-Y": None,  # CCAAT-binding, not celltype-specific
        "CBF_NF-Y": None,
        "HSF": None,  # Heat shock factor
        "CSD": None,  # Cold shock domain
    }

    # Normalize found families
    normalized_found = set()
    for fam in found_families:
        mapped = family_mapping.get(fam, fam)
        if mapped:
            normalized_found.add(mapped)

    # Calculate overlap
    found_expected = expected & normalized_found
    missing_expected = expected - normalized_found

    # Relevance = fraction of expected families found
    if len(expected) == 0:
        relevance = 0.0
    else:
        relevance = len(found_expected) / len(expected)

    return relevance, list(found_expected), list(missing_expected)


def evaluate_sequence(
    sequence: str,
    target_celltype: str,
    pval_threshold: float = 0.0001
) -> MotifEvalResult:
    """
    Complete motif-to-celltype evaluation pipeline.

    Parameters
    ----------
    sequence : str
        DNA sequence to evaluate
    target_celltype : str
        Target celltype (e.g., 'optic_cup', 'myotome')
    pval_threshold : float
        P-value threshold for motif scanning

    Returns
    -------
    MotifEvalResult
        Complete evaluation results
    """
    # Step 1: Scan for motifs
    motifs_df = scan_motifs(sequence, pval_threshold=pval_threshold)

    # Step 2: Identify TF families
    tf_families = identify_tf_families(motifs_df)

    # Step 3: Calculate celltype relevance
    relevance, found_expected, missing_expected = calculate_celltype_relevance(
        tf_families, target_celltype
    )

    # Step 4: Calculate relevance for all celltypes (for comparison)
    all_relevance = {}
    for ct in CELLTYPE_MARKERS.keys():
        ct_rel, _, _ = calculate_celltype_relevance(tf_families, ct)
        all_relevance[ct] = ct_rel

    # Step 5: Generate interpretation
    interpretation = _generate_interpretation(
        target_celltype, relevance, found_expected, missing_expected, tf_families
    )

    return MotifEvalResult(
        sequence_length=len(sequence),
        n_motifs=len(motifs_df),
        tf_families_found=tf_families,
        celltype_relevance=all_relevance,
        target_celltype=target_celltype,
        target_relevance=relevance,
        expected_families_found=found_expected,
        expected_families_missing=missing_expected,
        interpretation=interpretation,
        motifs_df=motifs_df
    )


def _generate_interpretation(
    target_celltype: str,
    relevance: float,
    found_expected: List[str],
    missing_expected: List[str],
    tf_families: Dict[str, int]
) -> str:
    """Generate human-readable interpretation."""
    if relevance >= 0.6:
        quality = "Strong"
    elif relevance >= 0.4:
        quality = "Moderate"
    elif relevance >= 0.2:
        quality = "Weak"
    else:
        quality = "Poor"

    parts = [f"{quality} match to {target_celltype} ({relevance:.0%} of expected TF families)."]

    if found_expected:
        parts.append(f"Found: {', '.join(found_expected)}.")

    if missing_expected and relevance < 0.6:
        parts.append(f"Missing: {', '.join(missing_expected[:3])}.")

    return " ".join(parts)


def print_eval_report(result: MotifEvalResult):
    """Pretty-print evaluation results."""
    print("\n" + "="*70)
    print("MOTIF-TO-CELLTYPE EVALUATION")
    print("="*70)
    print(f"Sequence length: {result.sequence_length}bp")
    print(f"Total motifs: {result.n_motifs}")
    print(f"Target celltype: {result.target_celltype}")
    print("-"*70)

    print("\nTF Families Found:")
    for family, count in result.tf_families_found.items():
        print(f"  {family}: {count}")

    print(f"\nTarget Relevance: {result.target_relevance:.0%}")
    print(f"  Expected families found: {', '.join(result.expected_families_found) or 'None'}")
    print(f"  Expected families missing: {', '.join(result.expected_families_missing) or 'None'}")

    print("\nCelltype Relevance Scores:")
    sorted_relevance = sorted(result.celltype_relevance.items(),
                             key=lambda x: x[1], reverse=True)
    for ct, rel in sorted_relevance[:5]:
        marker = " <-- target" if ct == result.target_celltype else ""
        print(f"  {ct}: {rel:.0%}{marker}")

    print("-"*70)
    print(f"Interpretation: {result.interpretation}")
    print("="*70 + "\n")


# =============================================================================
# CLI
# =============================================================================

def main():
    """CLI for motif-celltype evaluation."""
    import argparse

    parser = argparse.ArgumentParser(description='Evaluate CRE design: Motif → TF Family → Celltype')
    parser.add_argument('--sequence', type=str, required=True,
                       help='DNA sequence or path to sequence file')
    parser.add_argument('--celltype', type=str, required=True,
                       help='Target celltype')
    parser.add_argument('--pval', type=float, default=0.0001,
                       help='P-value threshold for motif scanning')
    parser.add_argument('--output', type=str,
                       help='Output CSV path for motifs')

    args = parser.parse_args()

    # Load sequence
    if Path(args.sequence).exists():
        with open(args.sequence) as f:
            sequence = f.read().strip()
    else:
        sequence = args.sequence

    # Run evaluation
    result = evaluate_sequence(
        sequence=sequence,
        target_celltype=args.celltype,
        pval_threshold=args.pval
    )

    print_eval_report(result)

    # Save motifs if requested
    if args.output and result.motifs_df is not None:
        result.motifs_df.to_csv(args.output, index=False)
        print(f"Saved motifs to: {args.output}")


if __name__ == '__main__':
    main()
