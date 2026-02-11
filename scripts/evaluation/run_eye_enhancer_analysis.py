#!/usr/bin/env python3
"""
Eye Enhancer V5 Motif Analysis Example.

This script runs the full motif enrichment pipeline on the eye_enhancer_24hpf_SDK_v5
designed sequence to validate the evaluation framework.

Expected eye-specific TFs: PAX6, SIX3, RX, VSX2, OTX2, LHX2, SOX2

Author: Yang-Joon Kim
Date: February 2026
"""

import os
import sys
import tempfile
from pathlib import Path

# Set up genomepy cache BEFORE any imports
_temp_dir = tempfile.gettempdir()
_cache_id = f"genomepy_cache_{os.getpid()}"
os.environ['GENOMEPY_CACHE_DIR'] = os.path.join(_temp_dir, _cache_id)
os.environ['GENOMEPY_CONFIG_DIR'] = os.path.join(_temp_dir, f"{_cache_id}_config")
if 'XDG_CACHE_HOME' in os.environ:
    del os.environ['XDG_CACHE_HOME']

# Add project paths
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "utils"))
sys.path.insert(0, str(Path(__file__).parent))

import warnings
warnings.filterwarnings('ignore')

# Expected eye markers for validation
EXPECTED_EYE_MARKERS = [
    "pax6", "pax6a", "pax6b",
    "six3", "six3a", "six3b", "six6",
    "rx", "rx1", "rx2", "rx3", "rax",
    "vsx2", "vsx1",
    "otx2", "otx2b",
    "lhx2", "lhx2b",
    "sox2", "sox3",
    "crx",
    "mab21l1", "mab21l2"
]


def run_eye_enhancer_analysis():
    """Run complete analysis on eye enhancer V5 sequence."""

    print("\n" + "="*80)
    print("EYE ENHANCER V5 MOTIF ENRICHMENT ANALYSIS")
    print("="*80)

    # Input data
    sequence_path = repo_root / "results/eye_enhancer_24hpf_SDK_v5/optimized_sequence.txt"
    output_dir = repo_root / "results/eye_enhancer_24hpf_SDK_v5/motif_analysis"

    # Load sequence
    if not sequence_path.exists():
        print(f"ERROR: Sequence file not found: {sequence_path}")
        return

    with open(sequence_path) as f:
        sequence = f.read().strip()

    print(f"\nSequence: {sequence[:50]}...{sequence[-20:]}")
    print(f"Length: {len(sequence)}bp")
    print(f"Target celltype: optic_cup at 24hpf")
    print(f"Expected TFs: PAX6, SIX3, RX, VSX2, OTX2, LHX2, SOX2")

    # Create output directory
    output_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: Full motif scan
    print("\n" + "-"*80)
    print("STEP 1: MOTIF SCANNING")
    print("-"*80)

    from evaluate_sequence import scan_for_motifs, evaluate_sequence

    motifs_df = scan_for_motifs(
        sequence=sequence,
        ism_scores=None,
        pval_threshold=0.0001,
        return_top_n=100
    )

    print(f"\nFound {len(motifs_df)} motifs")
    if len(motifs_df) > 0:
        print("\nTop 10 motifs by score:")
        for idx, row in motifs_df.head(10).iterrows():
            print(f"  {row['motif_name']:20s} score={row['score']:.1f} "
                  f"p={row['pvalue']:.2e} pos={row['start']}-{row['end']}")

    # Step 2: Literature validation
    print("\n" + "-"*80)
    print("STEP 2: LITERATURE VALIDATION")
    print("-"*80)

    from literature_validation import validate_motifs_with_literature, get_extended_markers

    # Get known markers
    markers_info = get_extended_markers("optic_cup", "zebrafish")
    print(f"\nKnown markers for optic_cup: {len(markers_info.get('markers', []))}")
    if markers_info.get('markers'):
        print(f"  {', '.join(markers_info['markers'][:10])}...")

    # Validate motifs
    validated_df, summary = validate_motifs_with_literature(
        motifs_df,
        target_celltype="optic_cup",
        species="zebrafish",
        use_fishenrichr=False  # Skip FishEnrichR for faster analysis
    )

    print(f"\nValidation Summary:")
    print(f"  Total motifs: {summary.n_total_motifs}")
    print(f"  Known markers: {summary.n_known_markers}")
    print(f"  Expected family: {summary.n_expected_family}")
    print(f"  Unexpected: {summary.n_unexpected}")
    print(f"  Validation rate: {summary.validation_rate:.1%}")
    print(f"  Celltype match: {summary.celltype_match_score:.1%}")
    print(f"\n  {summary.interpretation}")

    # Check for specific eye markers
    print("\n" + "-"*80)
    print("STEP 3: EYE-SPECIFIC MARKER CHECK")
    print("-"*80)

    found_motifs = set(m.lower() for m in motifs_df['motif_name'].unique())
    found_eye_markers = []
    missing_eye_markers = []

    for marker in EXPECTED_EYE_MARKERS:
        marker_lower = marker.lower()
        found = False
        for motif in found_motifs:
            if marker_lower in motif or motif in marker_lower:
                found_eye_markers.append(marker)
                found = True
                break
        if not found and marker not in found_eye_markers:
            missing_eye_markers.append(marker)

    print(f"\nFound eye-specific markers ({len(set(found_eye_markers))}):")
    if found_eye_markers:
        print(f"  {', '.join(sorted(set(found_eye_markers)))}")
    else:
        print("  NONE")

    print(f"\nMissing eye-specific markers ({len(set(missing_eye_markers))}):")
    if missing_eye_markers:
        # Group similar markers
        unique_missing = []
        for m in missing_eye_markers:
            base = m.rstrip('ab123')
            if base not in unique_missing:
                unique_missing.append(m)
        print(f"  {', '.join(unique_missing[:10])}")

    # Step 4: Sanity checks
    print("\n" + "-"*80)
    print("STEP 4: SANITY CHECKS")
    print("-"*80)

    from sanity_checks import run_all_sanity_checks, print_sanity_report

    sanity_report = run_all_sanity_checks(
        sequence=sequence,
        target_celltype="optic_cup",
        motifs_df=validated_df,
        species="zebrafish",
        design_id="eye_enhancer_v5"
    )

    print_sanity_report(sanity_report)

    # Step 5: Full evaluation pipeline
    print("\n" + "-"*80)
    print("STEP 5: FULL EVALUATION PIPELINE")
    print("-"*80)

    results = evaluate_sequence(
        sequence=sequence,
        ism_scores=None,
        celltype="optic_cup",
        timepoint="24hpf",
        output_dir=output_dir,
        motif_pval_threshold=0.0001,
        motif_top_n=50,
        generate_plots=True
    )

    # Save validated motifs
    validated_csv = output_dir / "validated_motifs.csv"
    validated_df.to_csv(validated_csv, index=False)
    print(f"\nSaved validated motifs: {validated_csv}")

    # Summary
    print("\n" + "="*80)
    print("ANALYSIS COMPLETE")
    print("="*80)
    print(f"Output directory: {output_dir}")
    print(f"Total motifs found: {len(motifs_df)}")
    print(f"Known eye markers: {len(set(found_eye_markers))}")
    print(f"Celltype relevance: {summary.celltype_match_score:.1%}")
    print(f"Evaluation score: {results['score']['total_score']:.1f}/100")
    print(f"\nInterpretation: {results['score']['interpretation']}")

    # Validation criteria checklist
    print("\n" + "-"*80)
    print("VALIDATION CRITERIA")
    print("-"*80)

    criteria = [
        ("Eye-specific TFs found (PAX6, SIX3, RX, etc.)", len(set(found_eye_markers)) >= 2),
        ("Celltype relevance > 0.5", summary.celltype_match_score > 0.5),
        ("More than 2 motifs found", len(motifs_df) > 2),
        ("Evaluation score > 25", results['score']['total_score'] > 25),
    ]

    for criterion, passed in criteria:
        status = "PASS" if passed else "FAIL"
        icon = "[OK]" if passed else "[!!]"
        print(f"{icon} {criterion}: {status}")

    all_passed = all(passed for _, passed in criteria)
    print(f"\nOverall: {'PASSED' if all_passed else 'NEEDS ATTENTION'}")

    return {
        'motifs_df': motifs_df,
        'validated_df': validated_df,
        'summary': summary,
        'sanity_report': sanity_report,
        'evaluation_results': results,
        'found_eye_markers': found_eye_markers,
        'missing_eye_markers': missing_eye_markers
    }


if __name__ == '__main__':
    results = run_eye_enhancer_analysis()
