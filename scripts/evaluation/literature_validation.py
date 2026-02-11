#!/usr/bin/env python3
"""
Literature Validation Module for CRE Evaluation Pipeline.

This module provides functions to validate detected TF motifs against:
1. Known cell-type marker databases (ZFIN, literature)
2. FishEnrichR pathway enrichment
3. Cross-species conservation data

Author: Yang-Joon Kim
Date: February 2026
"""

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field

import pandas as pd
import numpy as np

# Add project paths
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "utils"))


@dataclass
class ValidationResult:
    """Result of motif validation against literature."""
    tf_name: str
    is_known_marker: bool
    relevance_score: float  # 0-1
    marker_for_celltypes: List[str] = field(default_factory=list)
    pathways: List[str] = field(default_factory=list)
    pathway_categories: List[str] = field(default_factory=list)
    evidence_source: str = ""
    confidence: str = "low"  # low, medium, high


@dataclass
class LiteratureValidationSummary:
    """Summary of literature validation for a sequence."""
    n_total_motifs: int
    n_known_markers: int
    n_expected_family: int
    n_unexpected: int
    validation_rate: float
    mean_relevance_score: float
    missing_expected_markers: List[str]
    top_pathways: List[Tuple[str, int]]
    celltype_match_score: float
    interpretation: str


def validate_motifs_with_literature(
    motifs_df: pd.DataFrame,
    target_celltype: str,
    species: str = "zebrafish",
    use_fishenrichr: bool = True,
    strict_matching: bool = False
) -> Tuple[pd.DataFrame, LiteratureValidationSummary]:
    """
    Cross-reference detected TFs with literature and pathway databases.

    Parameters
    ----------
    motifs_df : pd.DataFrame
        Motifs from scan_for_motifs() with columns:
        - motif_name: TF name
        - start, end: Position in sequence
        - score, pvalue: Match statistics
    target_celltype : str
        Target cell type (e.g., 'optic_cup', 'myotome')
    species : str
        Species name (default: 'zebrafish')
    use_fishenrichr : bool
        Use FishEnrichR for pathway enrichment (default: True)
    strict_matching : bool
        If True, require exact TF name match; if False, allow fuzzy matching

    Returns
    -------
    Tuple[pd.DataFrame, LiteratureValidationSummary]
        - Annotated motifs dataframe with validation columns
        - Summary statistics of the validation
    """
    if len(motifs_df) == 0:
        return motifs_df, LiteratureValidationSummary(
            n_total_motifs=0, n_known_markers=0, n_expected_family=0,
            n_unexpected=0, validation_rate=0.0, mean_relevance_score=0.0,
            missing_expected_markers=[], top_pathways=[],
            celltype_match_score=0.0, interpretation="No motifs to validate"
        )

    # Get known markers for the celltype
    markers_info = get_extended_markers(target_celltype, species)

    # Initialize validation columns
    motifs_df = motifs_df.copy()
    motifs_df['is_known_marker'] = False
    motifs_df['relevance_score'] = 0.0
    motifs_df['marker_celltypes'] = ''
    motifs_df['validation_confidence'] = 'low'
    motifs_df['pathways'] = ''
    motifs_df['pathway_categories'] = ''

    known_markers = set(m.lower() for m in markers_info.get('markers', []))
    expected_families = set(markers_info.get('tf_families', []))
    found_markers = set()

    # Validate each motif
    for idx, row in motifs_df.iterrows():
        motif_name = row['motif_name']
        motif_lower = motif_name.lower()

        # Check for known marker match
        is_marker = False
        matched_marker = None

        for marker in known_markers:
            if strict_matching:
                is_marker = (motif_lower == marker)
            else:
                is_marker = (marker in motif_lower or motif_lower in marker)

            if is_marker:
                matched_marker = marker
                break

        # Set validation results
        if is_marker:
            motifs_df.at[idx, 'is_known_marker'] = True
            motifs_df.at[idx, 'relevance_score'] = 1.0
            motifs_df.at[idx, 'marker_celltypes'] = target_celltype
            motifs_df.at[idx, 'validation_confidence'] = 'high'
            found_markers.add(matched_marker)
        elif _get_tf_family(motif_name) in expected_families:
            motifs_df.at[idx, 'relevance_score'] = 0.5
            motifs_df.at[idx, 'validation_confidence'] = 'medium'
        else:
            motifs_df.at[idx, 'relevance_score'] = 0.1
            motifs_df.at[idx, 'validation_confidence'] = 'low'

    # FishEnrichR pathway enrichment
    if use_fishenrichr:
        motifs_df = _add_fishenrichr_pathways(motifs_df)

    # Calculate summary statistics
    n_known = motifs_df['is_known_marker'].sum()
    n_expected_fam = ((motifs_df['relevance_score'] == 0.5) & ~motifs_df['is_known_marker']).sum()
    n_unexpected = len(motifs_df) - n_known - n_expected_fam

    missing_markers = [m for m in markers_info.get('markers', [])
                       if m.lower() not in found_markers]

    # Pathway summary
    all_pathways = []
    for pathways in motifs_df['pathways']:
        if pathways:
            all_pathways.extend(pathways.split('; '))

    pathway_counts = {}
    for p in all_pathways:
        pathway_counts[p] = pathway_counts.get(p, 0) + 1
    top_pathways = sorted(pathway_counts.items(), key=lambda x: x[1], reverse=True)[:10]

    # Celltype match score (0-1 based on marker coverage)
    if markers_info.get('markers'):
        celltype_match = len(found_markers) / len(markers_info['markers'])
    else:
        celltype_match = 0.0

    # Generate interpretation
    interpretation = _generate_interpretation(
        n_known, n_expected_fam, n_unexpected, celltype_match,
        target_celltype, missing_markers[:5]
    )

    summary = LiteratureValidationSummary(
        n_total_motifs=len(motifs_df),
        n_known_markers=int(n_known),
        n_expected_family=int(n_expected_fam),
        n_unexpected=int(n_unexpected),
        validation_rate=n_known / len(motifs_df) if len(motifs_df) > 0 else 0.0,
        mean_relevance_score=float(motifs_df['relevance_score'].mean()),
        missing_expected_markers=missing_markers,
        top_pathways=top_pathways,
        celltype_match_score=celltype_match,
        interpretation=interpretation
    )

    return motifs_df, summary


def get_extended_markers(
    celltype: str,
    species: str = "zebrafish"
) -> Dict[str, Any]:
    """
    Get extended known markers for a cell type from multiple sources.

    This function combines:
    1. Curated KNOWN_MARKERS database
    2. Extended markers from literature
    3. Cross-species ortholog mapping (future)

    Parameters
    ----------
    celltype : str
        Cell type name
    species : str
        Species name

    Returns
    -------
    Dict with markers, tf_families, evidence, and n_markers
    """
    # Try importing from SDK tools first
    try:
        from agenticcre.sdk.tools.motif_validate_tools import KNOWN_MARKERS
    except ImportError:
        KNOWN_MARKERS = {}

    # Extended markers database (supplements SDK)
    EXTENDED_MARKERS = {
        "zebrafish": {
            # Somitic mesoderm
            "somite": {
                "markers": ["tbx6", "msgn1", "mesp", "ripply1", "ripply2", "her1", "her7",
                           "myod1", "myog", "myf5", "pax3a", "pax7a", "mef2a", "mef2c"],
                "tf_families": ["T-box", "bHLH", "Homeodomain", "MADS-box"],
                "evidence": "ZFIN expression, Pourquie lab publications"
            },
            "presomitic_mesoderm": {
                "markers": ["msgn1", "tbx6", "tbxta", "her1", "her7", "deltaC", "deltaD"],
                "tf_families": ["T-box", "bHLH"],
                "evidence": "ZFIN, Oates lab publications"
            },
            "tailbud": {
                "markers": ["tbxta", "cdx4", "wnt8a", "fgf8a", "noto"],
                "tf_families": ["T-box", "Homeodomain"],
                "evidence": "ZFIN expression patterns"
            },

            # Brain regions
            "hindbrain": {
                "markers": ["hoxa2b", "hoxb1a", "hoxb2a", "hoxb3a", "hoxb4a", "krox20",
                           "mafba", "valentino", "pax2a"],
                "tf_families": ["Homeodomain", "Zinc finger", "bZIP"],
                "evidence": "ZFIN, Moens lab publications"
            },
            "forebrain": {
                "markers": ["foxg1a", "emx1", "emx2", "dlx2a", "dlx5a", "nkx2.1a", "shha",
                           "six3a", "six3b", "rx3"],
                "tf_families": ["Fox", "Homeodomain"],
                "evidence": "ZFIN expression patterns"
            },
            "midbrain": {
                "markers": ["pax2a", "en2a", "en2b", "wnt1", "fgf8a", "otx2"],
                "tf_families": ["Homeodomain"],
                "evidence": "ZFIN, Wilson lab publications"
            },

            # Liver and pancreas
            "liver_progenitor": {
                "markers": ["hhex", "prox1a", "foxa1", "foxa2", "foxa3", "gata6", "nr1h5"],
                "tf_families": ["Homeodomain", "Fox", "GATA", "Nuclear receptor"],
                "evidence": "ZFIN, Stainier lab publications"
            },
            "pancreas_progenitor": {
                "markers": ["pdx1", "nkx6.1", "ptf1a", "insm1a", "pax6b", "neurod1"],
                "tf_families": ["Homeodomain", "bHLH"],
                "evidence": "ZFIN, Driever lab publications"
            },

            # Skin cells
            "ionocyte": {
                "markers": ["foxi3a", "foxi3b", "gcm2", "atp6v1aa"],
                "tf_families": ["Fox"],
                "evidence": "ZFIN, Bhattacharya lab publications"
            },
            "keratinocyte": {
                "markers": ["tp63", "krt4", "krt5", "krt18", "dlx3b", "gata3"],
                "tf_families": ["p53", "Homeodomain", "GATA"],
                "evidence": "ZFIN expression patterns"
            },

            # Pharyngeal development
            "pharyngeal_arch": {
                "markers": ["dlx2a", "dlx3b", "dlx5a", "hand2", "msx1a", "msx2a",
                           "tfap2a", "sox9a", "sox9b", "barx1"],
                "tf_families": ["Homeodomain", "bHLH", "SOX", "AP-2"],
                "evidence": "ZFIN, Kimmel/Nusslein-Volhard lab publications"
            },

            # Eye - consolidated from multiple sources
            "optic_cup": {
                "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3",
                           "six3a", "six3b", "six6a", "six6b", "otx2", "otx2b",
                           "vsx2", "vsx1", "lhx2b", "lhx9", "mab21l1", "mab21l2",
                           "mitfa", "tfec", "crx", "nr2e3", "nrl"],
                "tf_families": ["Homeodomain", "SOX", "Six", "LIM", "bHLH", "Nuclear receptor"],
                "evidence": "ZFIN expression patterns, eye development literature"
            },
            "optic cup": {
                "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3",
                           "six3a", "six3b", "six6a", "six6b", "otx2", "otx2b",
                           "vsx2", "vsx1", "lhx2b", "lhx9", "mab21l1", "mab21l2"],
                "tf_families": ["Homeodomain", "SOX", "Six", "LIM"],
                "evidence": "ZFIN expression patterns, eye development literature"
            },
            "retina": {
                "markers": ["vsx2", "vsx1", "rx1", "rx2", "rx3", "six3a", "six6a",
                           "pax6a", "pax6b", "crx", "otx2", "nr2e3", "nrl",
                           "atoh7", "neurod1", "neurod4"],
                "tf_families": ["Homeodomain", "Six", "bHLH", "Nuclear receptor"],
                "evidence": "ZFIN expression patterns"
            },
            "eye": {
                "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3",
                           "six3a", "six3b", "six6a", "otx2", "vsx2", "lhx2b",
                           "crx", "nr2e3", "nrl", "mitfa"],
                "tf_families": ["Homeodomain", "SOX", "Six", "Nuclear receptor", "bHLH"],
                "evidence": "ZFIN expression patterns"
            },
        }
    }

    # Merge databases
    celltype_lower = celltype.lower().replace("-", "_")

    # Check extended database first (more comprehensive)
    if species in EXTENDED_MARKERS:
        for ct, info in EXTENDED_MARKERS[species].items():
            ct_normalized = ct.lower().replace("-", "_").replace(" ", "_")
            if celltype_lower in ct_normalized or ct_normalized in celltype_lower:
                return {
                    "celltype": ct,
                    "species": species,
                    "markers": info["markers"],
                    "tf_families": info["tf_families"],
                    "evidence": info["evidence"],
                    "n_markers": len(info["markers"])
                }

    # Fall back to SDK KNOWN_MARKERS
    if species in KNOWN_MARKERS:
        for ct, info in KNOWN_MARKERS[species].items():
            ct_normalized = ct.lower().replace("-", "_").replace(" ", "_")
            if celltype_lower in ct_normalized or ct_normalized in celltype_lower:
                return {
                    "celltype": ct,
                    "species": species,
                    "markers": info.get("markers", []),
                    "tf_families": info.get("tf_families", []),
                    "evidence": info.get("evidence", ""),
                    "n_markers": len(info.get("markers", []))
                }

    # Not found
    return {
        "error": f"Celltype '{celltype}' not found for {species}",
        "markers": [],
        "tf_families": [],
        "n_markers": 0
    }


def _get_tf_family(tf_name: str) -> str:
    """Infer TF family from name."""
    tf_lower = tf_name.lower()

    family_patterns = {
        "bHLH": ["myod", "myog", "twist", "hand", "neurod", "ascl", "atoh", "tcf", "myc"],
        "Homeodomain": ["hox", "pax", "otx", "dlx", "lhx", "msx", "nkx", "emx", "pbx",
                       "vsx", "rx", "six", "prox", "pdx"],
        "Zinc finger": ["sp1", "klf", "egr", "zic", "gfi", "snai", "zeb", "gli", "krox"],
        "bZIP": ["jun", "fos", "atf", "creb", "cebp", "maf", "nrf", "bach"],
        "Nuclear receptor": ["rxr", "rar", "nr", "ppar", "thr", "vdr", "er"],
        "MADS-box": ["mef2", "srf"],
        "ETS": ["ets", "elk", "gabp", "fli", "erg", "spi"],
        "Fox": ["fox", "foxa", "foxo", "foxp", "foxd", "foxg", "foxi"],
        "SOX": ["sox", "sry"],
        "Runt": ["runx"],
        "T-box": ["tbx", "brachyury", "ta", "ntl"],
        "GATA": ["gata"],
        "Six": ["six"],
        "LIM": ["lhx", "lmo", "isl"],
        "AP-2": ["tfap2", "ap2"],
        "p53": ["tp53", "tp63", "tp73"],
    }

    for family, patterns in family_patterns.items():
        if any(p in tf_lower for p in patterns):
            return family

    return "Unknown"


def _add_fishenrichr_pathways(motifs_df: pd.DataFrame) -> pd.DataFrame:
    """Add FishEnrichR pathway annotations to motifs."""
    tf_names = motifs_df['motif_name'].unique().tolist()

    if not tf_names:
        return motifs_df

    try:
        from FishEnrichR import FishEnrichR

        enrichr = FishEnrichR()
        result = enrichr.analyze_genes(tf_names, description="TF validation")

        user_list_id = result.get('userListId')
        if not user_list_id:
            return motifs_df

        # Query GO biological process
        try:
            enrichment = enrichr.get_enrichment(
                user_list_id,
                'Zebrafish_GO_Biological_Process_2018'
            )

            # Map pathways to TFs
            tf_pathways = {}
            tf_categories = {}

            if 'Zebrafish_GO_Biological_Process_2018' in enrichment:
                for entry in enrichment['Zebrafish_GO_Biological_Process_2018'][:30]:
                    pathway_name = entry[1] if len(entry) > 1 else str(entry)
                    pvalue = entry[2] if len(entry) > 2 else 1.0
                    genes = entry[5] if len(entry) > 5 else []

                    if pvalue < 0.05:
                        for gene in genes:
                            gene_lower = gene.lower()
                            if gene_lower not in tf_pathways:
                                tf_pathways[gene_lower] = []
                            tf_pathways[gene_lower].append(pathway_name)

                            # Categorize
                            category = _categorize_pathway(pathway_name)
                            if gene_lower not in tf_categories:
                                tf_categories[gene_lower] = set()
                            tf_categories[gene_lower].add(category)

            # Annotate motifs
            for idx, row in motifs_df.iterrows():
                motif_lower = row['motif_name'].lower()
                if motif_lower in tf_pathways:
                    motifs_df.at[idx, 'pathways'] = '; '.join(tf_pathways[motif_lower][:5])
                    motifs_df.at[idx, 'pathway_categories'] = ', '.join(tf_categories.get(motif_lower, []))

        except Exception:
            pass

    except (ImportError, Exception):
        pass

    return motifs_df


def _categorize_pathway(pathway_name: str) -> str:
    """Categorize pathway into broad categories."""
    pathway_lower = pathway_name.lower()

    categories = {
        'Development': ['development', 'morphogenesis', 'differentiation', 'embryo',
                       'organogenesis', 'patterning', 'cell fate', 'neurogenesis'],
        'Signaling': ['signaling', 'pathway', 'receptor', 'kinase', 'transduction',
                     'wnt', 'notch', 'hedgehog', 'bmp', 'fgf'],
        'Transcription': ['transcription', 'gene expression', 'chromatin', 'dna binding'],
        'Eye/Vision': ['eye', 'retina', 'lens', 'optic', 'visual', 'photoreceptor'],
        'Neural': ['neural', 'neuron', 'brain', 'nervous'],
        'Muscle': ['muscle', 'myogenesis', 'sarcomere', 'cardiac'],
    }

    for category, keywords in categories.items():
        if any(kw in pathway_lower for kw in keywords):
            return category

    return 'Other'


def _generate_interpretation(
    n_known: int,
    n_expected_fam: int,
    n_unexpected: int,
    celltype_match: float,
    target_celltype: str,
    missing_markers: List[str]
) -> str:
    """Generate human-readable interpretation of validation results."""
    total = n_known + n_expected_fam + n_unexpected

    if total == 0:
        return "No motifs to validate."

    validation_rate = n_known / total

    if validation_rate >= 0.5:
        quality = "Strong"
        detail = f"Excellent match to {target_celltype} markers"
    elif validation_rate >= 0.25:
        quality = "Moderate"
        detail = f"Reasonable match with some expected TFs"
    elif n_expected_fam > n_unexpected:
        quality = "Partial"
        detail = "TF families are relevant but specific markers not found"
    else:
        quality = "Weak"
        detail = "Few known markers detected"

    interpretation = f"{quality} validation ({n_known}/{total} known markers). {detail}."

    if missing_markers and validation_rate < 0.5:
        interpretation += f" Missing expected: {', '.join(missing_markers[:3])}"
        if len(missing_markers) > 3:
            interpretation += f" (+{len(missing_markers)-3} more)"

    return interpretation


# =============================================================================
# CLI Interface
# =============================================================================

def main():
    """CLI for literature validation."""
    import argparse

    parser = argparse.ArgumentParser(description='Validate TF motifs against literature')
    parser.add_argument('--motifs_csv', type=str, required=True,
                       help='Path to motifs CSV from evaluate_sequence.py')
    parser.add_argument('--celltype', type=str, required=True,
                       help='Target cell type')
    parser.add_argument('--species', type=str, default='zebrafish',
                       help='Species name')
    parser.add_argument('--output', type=str,
                       help='Output CSV path for validated motifs')
    parser.add_argument('--no_fishenrichr', action='store_true',
                       help='Skip FishEnrichR pathway enrichment')

    args = parser.parse_args()

    # Load motifs
    motifs_df = pd.read_csv(args.motifs_csv)

    print(f"\nValidating {len(motifs_df)} motifs for {args.celltype}...")

    # Run validation
    validated_df, summary = validate_motifs_with_literature(
        motifs_df,
        target_celltype=args.celltype,
        species=args.species,
        use_fishenrichr=not args.no_fishenrichr
    )

    # Print summary
    print("\n" + "="*70)
    print("LITERATURE VALIDATION SUMMARY")
    print("="*70)
    print(f"  Total motifs: {summary.n_total_motifs}")
    print(f"  Known markers: {summary.n_known_markers}")
    print(f"  Expected family: {summary.n_expected_family}")
    print(f"  Unexpected: {summary.n_unexpected}")
    print(f"  Validation rate: {summary.validation_rate:.1%}")
    print(f"  Celltype match: {summary.celltype_match_score:.1%}")
    print(f"\n  {summary.interpretation}")

    if summary.missing_expected_markers:
        print(f"\n  Missing expected markers: {', '.join(summary.missing_expected_markers[:10])}")

    if summary.top_pathways:
        print(f"\n  Top pathways:")
        for pathway, count in summary.top_pathways[:5]:
            print(f"    - {pathway}: {count}")

    print("="*70 + "\n")

    # Save output
    if args.output:
        validated_df.to_csv(args.output, index=False)
        print(f"Saved validated motifs to: {args.output}")


if __name__ == '__main__':
    main()
