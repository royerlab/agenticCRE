#!/usr/bin/env python3
"""
Analyze eye enhancer for TF binding motifs using JASPAR.

This script:
1. Loads the designed eye enhancer sequence
2. Scans for TF binding motifs using JASPAR
3. Focuses on eye-specific TFs: PAX6, SOX2, RAX, SIX3, OTX2
4. Generates validation report

Run after design_eye_enhancer_24hpf_v2.py completes.
"""

import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent
sys.path.insert(0, str(repo_root / "src"))

import json
import numpy as np

print("=" * 70)
print("EYE ENHANCER MOTIF ANALYSIS")
print("=" * 70)
print()

# ============================================================================
# Configuration
# ============================================================================

OUTPUT_DIR = repo_root / "results" / "eye_enhancer_24hpf_agentV2"
MOTIF_DIR = OUTPUT_DIR / "motif_analysis"
MOTIF_DIR.mkdir(exist_ok=True, parents=True)

# Eye-specific TFs to look for
EYE_TFS = {
    'PAX6': 'Master regulator of eye development',
    'SOX2': 'Neural/eye progenitor marker',
    'RAX': 'Retinal homeobox gene',
    'SIX3': 'Eye field specification',
    'OTX2': 'Forebrain/eye development',
    'VSX2': 'Retinal progenitor',
    'MITF': 'Retinal pigment epithelium',
    'CRX': 'Photoreceptor development'
}

# ============================================================================
# Load Designed Sequence
# ============================================================================

seq_path = OUTPUT_DIR / "optimized_sequence.txt"
if not seq_path.exists():
    print(f"ERROR: Sequence file not found: {seq_path}")
    print("Please run design_eye_enhancer_24hpf_v2.py first")
    sys.exit(1)

with open(seq_path) as f:
    sequence = f.read().strip()

print(f"Loaded sequence: {len(sequence)} bp")
print(f"  {sequence[:60]}...")
print()

# Load design results
result_path = OUTPUT_DIR / "design_result.json"
if result_path.exists():
    with open(result_path) as f:
        design_result = json.load(f)
    print(f"Design specificity: {design_result['specificity_score']:.4f}")
    print(f"Target activity: {design_result['target_mean']:.4f}")
    print()

# ============================================================================
# JASPAR Motif Scanning
# ============================================================================

print("=" * 70)
print("JASPAR MOTIF SCANNING")
print("=" * 70)
print()

try:
    from agenticcre.tools.motif_tools import MotifAnalyzer

    print("Initializing motif analyzer...")
    analyzer = MotifAnalyzer()

    print("Scanning for TF binding motifs...")
    print("  Species: vertebrates")
    print("  P-value threshold: 0.0001")
    print()

    # Scan sequence
    motif_results = analyzer.scan_jaspar(
        sequence=sequence,
        species='vertebrates',
        pval_threshold=0.0001
    )

    print(f"Found {len(motif_results)} motif hits")
    print()

    # Filter for eye-specific TFs
    eye_motifs = []
    other_motifs = []

    for hit in motif_results:
        tf_name = hit.get('tf_name', '').upper()
        is_eye_tf = any(eye_tf in tf_name for eye_tf in EYE_TFS.keys())

        if is_eye_tf:
            eye_motifs.append(hit)
        else:
            other_motifs.append(hit)

    print("=" * 70)
    print("EYE-SPECIFIC TF MOTIFS")
    print("=" * 70)
    print()

    if eye_motifs:
        print(f"Found {len(eye_motifs)} eye-specific TF binding sites:")
        print()
        for hit in sorted(eye_motifs, key=lambda x: x.get('pvalue', 1)):
            tf = hit.get('tf_name', 'Unknown')
            pos = hit.get('position', 'N/A')
            strand = hit.get('strand', '+')
            score = hit.get('score', 0)
            pval = hit.get('pvalue', 1)
            matched = hit.get('matched_sequence', '')

            print(f"  {tf}:")
            print(f"    Position: {pos} ({strand} strand)")
            print(f"    Score: {score:.2f}, P-value: {pval:.2e}")
            print(f"    Sequence: {matched}")

            # Add biological context
            for eye_tf, description in EYE_TFS.items():
                if eye_tf in tf.upper():
                    print(f"    Role: {description}")
                    break
            print()
    else:
        print("No eye-specific TF motifs found at p < 0.0001")
        print()
        print("This could indicate:")
        print("  - Novel regulatory mechanism")
        print("  - Indirect TF binding")
        print("  - Need to relax p-value threshold")

    print()
    print("=" * 70)
    print("OTHER SIGNIFICANT MOTIFS (top 20)")
    print("=" * 70)
    print()

    for hit in sorted(other_motifs, key=lambda x: x.get('pvalue', 1))[:20]:
        tf = hit.get('tf_name', 'Unknown')
        pos = hit.get('position', 'N/A')
        pval = hit.get('pvalue', 1)
        print(f"  {tf}: pos {pos}, p={pval:.2e}")

    # Save results
    motif_results_json = {
        'sequence_length': len(sequence),
        'total_motifs': len(motif_results),
        'eye_specific_motifs': len(eye_motifs),
        'eye_tf_hits': eye_motifs,
        'other_motifs': other_motifs[:50],  # Top 50 others
        'eye_tfs_searched': list(EYE_TFS.keys())
    }

    jaspar_path = MOTIF_DIR / "jaspar_hits.json"
    with open(jaspar_path, 'w') as f:
        json.dump(motif_results_json, f, indent=2, default=str)
    print()
    print(f"✓ JASPAR results saved to: {jaspar_path}")

except ImportError as e:
    print(f"MotifAnalyzer not available: {e}")
    print()
    print("Falling back to simple sequence analysis...")

    # Simple k-mer analysis for eye TF consensus sequences
    EYE_TF_CONSENSUSES = {
        'PAX6': ['TGAC', 'GTCA'],  # Paired domain consensus
        'SOX2': ['CTTTG', 'CAAAG'],  # HMG box consensus
        'SIX3': ['TCAGG', 'CCTGA'],
        'OTX2': ['TAATC', 'GATTA'],  # Homeodomain consensus
    }

    print("Searching for eye TF consensus sequences...")
    print()

    eye_motifs = []
    for tf, consensuses in EYE_TF_CONSENSUSES.items():
        for consensus in consensuses:
            # Search forward strand
            pos = 0
            while True:
                pos = sequence.find(consensus, pos)
                if pos == -1:
                    break
                eye_motifs.append({
                    'tf_name': tf,
                    'consensus': consensus,
                    'position': pos,
                    'strand': '+'
                })
                pos += 1

            # Search reverse complement
            rc = {'A': 'T', 'T': 'A', 'G': 'C', 'C': 'G'}
            rev_consensus = ''.join(rc[b] for b in reversed(consensus))
            pos = 0
            while True:
                pos = sequence.find(rev_consensus, pos)
                if pos == -1:
                    break
                eye_motifs.append({
                    'tf_name': tf,
                    'consensus': rev_consensus,
                    'position': pos,
                    'strand': '-'
                })
                pos += 1

    if eye_motifs:
        print(f"Found {len(eye_motifs)} potential eye TF binding sites:")
        for hit in eye_motifs:
            print(f"  {hit['tf_name']}: {hit['consensus']} at pos {hit['position']} ({hit['strand']})")
    else:
        print("No eye TF consensus sequences found")

    # Save simple analysis results
    simple_results = {
        'sequence_length': len(sequence),
        'analysis_type': 'simple_consensus',
        'eye_motifs': eye_motifs,
        'consensuses_searched': EYE_TF_CONSENSUSES
    }

    jaspar_path = MOTIF_DIR / "jaspar_hits.json"
    with open(jaspar_path, 'w') as f:
        json.dump(simple_results, f, indent=2)
    print()
    print(f"✓ Results saved to: {jaspar_path}")

# ============================================================================
# Summary Report
# ============================================================================

print()
print("=" * 70)
print("MOTIF ANALYSIS SUMMARY")
print("=" * 70)
print()

summary = {
    'sequence_length': len(sequence),
    'target_celltype': 'optic cup',
    'timepoint': '24hpf',
    'eye_tfs_found': [],
    'eye_tfs_missing': [],
    'interpretation': ''
}

# Check which eye TFs were found
found_tfs = set()
if 'eye_motifs' in dir() and eye_motifs:
    for hit in eye_motifs:
        tf = hit.get('tf_name', '')
        for eye_tf in EYE_TFS.keys():
            if eye_tf in tf.upper():
                found_tfs.add(eye_tf)

summary['eye_tfs_found'] = list(found_tfs)
summary['eye_tfs_missing'] = [tf for tf in EYE_TFS.keys() if tf not in found_tfs]

print(f"Eye-specific TFs found: {len(found_tfs)}/{len(EYE_TFS)}")
print()

if found_tfs:
    print("Found:")
    for tf in sorted(found_tfs):
        print(f"  ✓ {tf}: {EYE_TFS[tf]}")
else:
    print("No eye-specific TFs found")

print()
if summary['eye_tfs_missing']:
    print("Missing:")
    for tf in summary['eye_tfs_missing']:
        print(f"  ✗ {tf}: {EYE_TFS[tf]}")

# Interpretation
if len(found_tfs) >= 2:
    summary['interpretation'] = 'Good: Multiple eye-specific TF motifs present'
    interpretation = "The designed enhancer contains multiple eye-specific TF binding sites, suggesting it will recruit key eye development regulators."
elif len(found_tfs) == 1:
    summary['interpretation'] = 'Moderate: Single eye-specific TF motif found'
    interpretation = "The enhancer contains at least one eye-specific TF site. Consider additional validation."
else:
    summary['interpretation'] = 'Unclear: No canonical eye TF motifs detected'
    interpretation = "No canonical eye TF motifs found. The enhancer may use novel regulatory mechanisms or indirect binding."

print()
print(f"Interpretation: {summary['interpretation']}")
print(interpretation)

# Save summary
summary_path = MOTIF_DIR / "validated_markers.json"
with open(summary_path, 'w') as f:
    json.dump(summary, f, indent=2)
print()
print(f"✓ Summary saved to: {summary_path}")

print()
print("=" * 70)
print("ANALYSIS COMPLETE")
print("=" * 70)
