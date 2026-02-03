#!/usr/bin/env python3
"""
Eye-Specific Enhancer Design V2 - Optic Cup at 24hpf

This script implements the full workflow for designing an eye-specific enhancer
using similarity-weighted ISM optimization.

Workflow:
1. Verify Cell Type Availability
2. Run ISM Optimization with Similarity-Weighted Loss
3. Motif Analysis (JASPAR Scan)
4. Validate Eye-Specific Markers
5. Naturalness Scoring
6. Generate Final Report

Target: optic cup at 24hpf (task index 132, 929 cells)
Baseline to beat: specificity 1.633 (from V1 simple ISM)

Usage:
    python scripts/design_eye_enhancer_v2.py

Or via SLURM:
    sbatch scripts/slurm_design_eye_enhancer_v2.sh
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# Set unique genomepy cache directory for this run
RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
CACHE_DIR = Path(os.environ.get("GENOMEPY_CACHE", f"/hpc/mydata/yang-joon.kim/cache/genomepy/{RUN_ID}"))
CACHE_DIR.mkdir(parents=True, exist_ok=True)
os.environ["GENOMEPY_DATA"] = str(CACHE_DIR)

OUTPUT_DIR = PROJECT_ROOT / "results" / "eye_enhancer_24hpf_agentV2"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# =============================================================================
# Step 1: Verify Cell Type Availability
# =============================================================================

def step1_verify_celltype():
    """Verify optic cup cell type is available at 24hpf."""
    print("\n" + "="*60)
    print("STEP 1: Verify Cell Type Availability")
    print("="*60)

    from agenticcre.sdk.tools.decima_tools import decima_list_celltypes, decima_filter_tasks

    # List all cell types at 24hpf
    celltypes = decima_list_celltypes(timepoint="24hpf")
    print(f"Found {celltypes['count']} cell types at 24hpf")

    # Check if optic cup is present
    if "optic cup" in celltypes["celltypes"]:
        print("✓ 'optic cup' cell type confirmed")
    else:
        # Find closest match
        eye_types = [ct for ct in celltypes["celltypes"] if "eye" in ct.lower() or "optic" in ct.lower() or "lens" in ct.lower()]
        print(f"Eye-related cell types at 24hpf: {eye_types}")

    # Get task indices
    tasks = decima_filter_tasks(target_celltype="optic cup", timepoint="24hpf")
    print(f"Target tasks: {tasks['target_count']}")
    print(f"Background tasks: {tasks['background_count']}")

    return tasks


# =============================================================================
# Step 2: Run Similarity-Weighted ISM Optimization
# =============================================================================

def step2_similarity_optimize():
    """Run ISM optimization with similarity-weighted loss."""
    print("\n" + "="*60)
    print("STEP 2: Similarity-Weighted ISM Optimization")
    print("="*60)

    from agenticcre.sdk.tools.similarity_optimize_tools import similarity_optimize

    # Optimization parameters (from the plan)
    params = {
        "target_celltype": "optic cup",
        "timepoint": "24hpf",
        "element_length": 200,
        "max_iterations": 50,  # User confirmed
        "similarity_power": 2.0,  # User confirmed
        "lambda_offtarget": 1.0,
        "cargo_seq": "EBFP",  # Reporter gene
        "early_stopping_patience": 10,
        "min_improvement": 0.001,
        "verbose": True,
        "output_csv": str(OUTPUT_DIR / "optimization_history.csv"),
    }

    print(f"Parameters:")
    for k, v in params.items():
        print(f"  {k}: {v}")

    print("\nStarting optimization...")
    result = similarity_optimize(**params)

    if "error" in result:
        print(f"ERROR: {result['error']}")
        return None

    print(f"\nOptimization Results:")
    print(f"  Best sequence: {result['best_sequence'][:50]}...")
    print(f"  Final score: {result['best_score']:.4f}")
    print(f"  Start score: {result['start_score']:.4f}")
    print(f"  Improvement: {result['improvement']:.4f}")
    print(f"  Iterations: {result['num_iterations']}")
    print(f"  Target mean: {result['target_mean']:.4f}")
    print(f"  Background mean: {result['background_mean']:.4f}")
    print(f"  Weighted background mean: {result['weighted_background_mean']:.4f}")
    print(f"  Converged early: {result['converged']}")

    # Save optimized sequence
    seq_path = OUTPUT_DIR / "optimized_sequence.txt"
    with open(seq_path, "w") as f:
        f.write(result["best_sequence"])
    print(f"\nSaved optimized sequence to: {seq_path}")

    return result


# =============================================================================
# Step 3: JASPAR Motif Analysis
# =============================================================================

def step3_jaspar_scan(sequence: str):
    """Scan for TF binding motifs using JASPAR."""
    print("\n" + "="*60)
    print("STEP 3: JASPAR Motif Analysis")
    print("="*60)

    from agenticcre.sdk.tools.jaspar_tools import jaspar_scan, summarize_motif_hits

    result = jaspar_scan(
        sequence=sequence,
        pval_threshold=0.0001,
        top_n=50,
    )

    if "error" in result:
        print(f"ERROR: {result['error']}")
        return None

    print(f"Found {result['n_motifs']} motif hits from {result['unique_tfs']} unique TFs")

    # Look for eye-specific TFs
    eye_tfs = ["PAX6", "SOX2", "RAX", "SIX3", "OTX2", "LHX2", "VSX2", "MITF"]
    found_eye_tfs = []

    for motif in result["motifs"]:
        tf_upper = motif["tf_name"].upper()
        for eye_tf in eye_tfs:
            if eye_tf in tf_upper:
                found_eye_tfs.append(motif)
                print(f"  ✓ {motif['tf_name']}: score={motif['score']:.2f}, p={motif['pvalue']:.2e}")

    if not found_eye_tfs:
        print("  No canonical eye TFs found in top hits")

    # Get summary
    summary = summarize_motif_hits(result["motifs"])
    print(f"\nTop TF families:")
    for family, count in sorted(summary["family_distribution"].items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"  {family}: {count} hits")

    # Save results
    motif_path = OUTPUT_DIR / "motif_analysis"
    motif_path.mkdir(exist_ok=True)

    with open(motif_path / "jaspar_hits.json", "w") as f:
        json.dump(result, f, indent=2)

    with open(motif_path / "jaspar_summary.json", "w") as f:
        json.dump(summary, f, indent=2)

    print(f"\nSaved motif analysis to: {motif_path}")

    return result


# =============================================================================
# Step 4: Validate Eye-Specific Markers
# =============================================================================

def step4_validate_markers(motifs: list):
    """Cross-reference motifs with known eye markers."""
    print("\n" + "="*60)
    print("STEP 4: Validate Eye-Specific Markers")
    print("="*60)

    from agenticcre.sdk.tools.motif_validate_tools import validate_motifs

    if not motifs:
        print("No motifs to validate")
        return None

    result = validate_motifs(
        motifs=motifs,
        target_celltype="optic cup",
        species="zebrafish",
    )

    if "error" in result:
        print(f"ERROR: {result['error']}")
        return result

    print(f"Validation Results:")
    print(f"  Total motifs validated: {result.get('n_validated', 0)}")
    print(f"  Known eye markers found: {result.get('n_eye_markers', 0)}")

    if result.get("validated_markers"):
        print("\nValidated Eye Markers:")
        for marker in result["validated_markers"]:
            print(f"  ✓ {marker['tf_name']}: {marker.get('evidence', 'N/A')}")

    # Save results
    motif_path = OUTPUT_DIR / "motif_analysis"
    with open(motif_path / "validated_markers.json", "w") as f:
        json.dump(result, f, indent=2)

    return result


# =============================================================================
# Step 5: Polygraph Naturalness Scoring
# =============================================================================

def step5_polygraph_score(sequence: str):
    """Score sequence naturalness using k-mer embeddings."""
    print("\n" + "="*60)
    print("STEP 5: Polygraph Naturalness Scoring")
    print("="*60)

    from agenticcre.sdk.tools.polygraph_tools import polygraph_score

    result = polygraph_score(sequences=[sequence])

    if "error" in result:
        print(f"Note: {result['error']}")
        print("(Polygraph scoring requires reference embeddings)")
        return result

    print(f"Naturalness Score: {result.get('scores', ['N/A'])[0]}")
    print(f"Interpretation: {result.get('interpretation', 'N/A')}")

    # Save results
    with open(OUTPUT_DIR / "naturalness_score.json", "w") as f:
        json.dump(result, f, indent=2)

    return result


# =============================================================================
# Step 6: Generate Final Report
# =============================================================================

def step6_generate_report(
    tasks,
    optimize_result,
    jaspar_result,
    validation_result,
    naturalness_result
):
    """Generate final summary report."""
    print("\n" + "="*60)
    print("STEP 6: Final Report")
    print("="*60)

    # Compare to V1 baseline
    v1_specificity = 1.633
    v2_specificity = optimize_result.get("best_score", 0) if optimize_result else 0

    # Build report
    report = {
        "experiment": "Eye-Specific Enhancer Design V2",
        "target": "optic cup",
        "timepoint": "24hpf",
        "date": datetime.now().isoformat(),
        "optimization": {
            "method": "Similarity-Weighted ISM",
            "similarity_power": optimize_result.get("similarity_power", 2.0) if optimize_result else 2.0,
            "lambda_offtarget": optimize_result.get("lambda_offtarget", 1.0) if optimize_result else 1.0,
            "max_iterations": 50,
        },
        "results": {
            "best_sequence": optimize_result.get("best_sequence", "") if optimize_result else "",
            "v2_specificity": v2_specificity,
            "v1_baseline": v1_specificity,
            "improvement_vs_v1": v2_specificity - v1_specificity,
            "target_mean": optimize_result.get("target_mean", 0) if optimize_result else 0,
            "background_mean": optimize_result.get("background_mean", 0) if optimize_result else 0,
            "weighted_background_mean": optimize_result.get("weighted_background_mean", 0) if optimize_result else 0,
            "num_iterations": optimize_result.get("num_iterations", 0) if optimize_result else 0,
            "converged_early": optimize_result.get("converged", False) if optimize_result else False,
        },
        "motif_analysis": {
            "n_motifs": jaspar_result.get("n_motifs", 0) if jaspar_result else 0,
            "unique_tfs": jaspar_result.get("unique_tfs", 0) if jaspar_result else 0,
            "eye_markers_found": validation_result.get("n_eye_markers", 0) if validation_result else 0,
        },
        "success_criteria": {
            "specificity_gt_1.633": v2_specificity > v1_specificity,
            "target_activity_gt_3.5": (optimize_result.get("target_mean", 0) > 3.5) if optimize_result else False,
        }
    }

    # Print summary
    print(f"\n{'='*40}")
    print(f"SUMMARY")
    print(f"{'='*40}")
    print(f"Target: optic cup at 24hpf")
    print(f"Method: Similarity-Weighted ISM (power=2.0, lambda=1.0)")
    print(f"\nV2 Specificity: {v2_specificity:.4f}")
    print(f"V1 Baseline:    {v1_specificity:.4f}")
    print(f"Improvement:    {v2_specificity - v1_specificity:.4f} {'✓' if v2_specificity > v1_specificity else '✗'}")
    print(f"\nTarget Activity:  {report['results']['target_mean']:.4f} {'✓' if report['success_criteria']['target_activity_gt_3.5'] else '✗'}")
    print(f"Background Mean:  {report['results']['background_mean']:.4f}")
    print(f"Weighted BG:      {report['results']['weighted_background_mean']:.4f}")

    # Save report JSON
    with open(OUTPUT_DIR / "DESIGN_REPORT.json", "w") as f:
        json.dump(report, f, indent=2)

    # Save report markdown
    md_report = f"""# Eye-Specific Enhancer Design V2 Report

**Target:** optic cup at 24hpf
**Date:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Method:** Similarity-Weighted ISM (power=2.0, lambda=1.0)

## Summary

| Metric | V2 (Similarity-Weighted) | V1 (Simple ISM) | Change |
|--------|--------------------------|-----------------|--------|
| Specificity | {v2_specificity:.4f} | {v1_specificity:.4f} | {'+' if v2_specificity > v1_specificity else ''}{v2_specificity - v1_specificity:.4f} |
| Target Activity | {report['results']['target_mean']:.4f} | 3.888 | - |
| Background Mean | {report['results']['background_mean']:.4f} | 2.255 | - |

## Optimized Sequence (200bp)

```
{report['results']['best_sequence']}
```

## Optimization Details

- **Iterations:** {report['results']['num_iterations']}
- **Converged Early:** {report['results']['converged_early']}
- **Weighted Background Mean:** {report['results']['weighted_background_mean']:.4f}

## Motif Analysis

- **Total Motifs:** {report['motif_analysis']['n_motifs']}
- **Unique TFs:** {report['motif_analysis']['unique_tfs']}
- **Eye Markers Found:** {report['motif_analysis']['eye_markers_found']}

## Success Criteria

| Criterion | Target | Result | Status |
|-----------|--------|--------|--------|
| Specificity > 1.633 | {v1_specificity:.3f} | {v2_specificity:.4f} | {'✓ PASS' if report['success_criteria']['specificity_gt_1.633'] else '✗ FAIL'} |
| Target Activity > 3.5 | 3.5 | {report['results']['target_mean']:.4f} | {'✓ PASS' if report['success_criteria']['target_activity_gt_3.5'] else '✗ FAIL'} |

## Files

- `optimized_sequence.txt` - Final 200bp enhancer sequence
- `optimization_history.csv` - Per-iteration optimization data
- `motif_analysis/jaspar_hits.json` - JASPAR motif scan results
- `motif_analysis/validated_markers.json` - Eye marker validation
- `naturalness_score.json` - Polygraph naturalness analysis

---
*Generated by AgenticCRE Eye Enhancer Design V2*
"""

    with open(OUTPUT_DIR / "SUMMARY_REPORT.md", "w") as f:
        f.write(md_report)

    print(f"\nReports saved to: {OUTPUT_DIR}")
    print(f"  - DESIGN_REPORT.json")
    print(f"  - SUMMARY_REPORT.md")

    return report


# =============================================================================
# Main Execution
# =============================================================================

def main():
    """Run the full eye enhancer design workflow."""
    print("="*60)
    print("EYE-SPECIFIC ENHANCER DESIGN V2")
    print("Target: optic cup at 24hpf")
    print("Method: Similarity-Weighted ISM")
    print(f"Output: {OUTPUT_DIR}")
    print("="*60)

    # Step 1: Verify cell type
    tasks = step1_verify_celltype()

    # Step 2: Run optimization (this is the main GPU step)
    optimize_result = step2_similarity_optimize()

    if optimize_result is None or "error" in optimize_result:
        print("\n✗ Optimization failed. Cannot proceed with downstream analysis.")
        return

    # Step 3: Motif analysis
    jaspar_result = step3_jaspar_scan(optimize_result["best_sequence"])

    # Step 4: Validate markers
    validation_result = step4_validate_markers(
        jaspar_result["motifs"] if jaspar_result else []
    )

    # Step 5: Naturalness scoring
    naturalness_result = step5_polygraph_score(optimize_result["best_sequence"])

    # Step 6: Generate report
    report = step6_generate_report(
        tasks,
        optimize_result,
        jaspar_result,
        validation_result,
        naturalness_result
    )

    print("\n" + "="*60)
    print("WORKFLOW COMPLETE")
    print("="*60)

    return report


if __name__ == "__main__":
    main()
