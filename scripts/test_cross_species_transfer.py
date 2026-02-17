#!/usr/bin/env python3
"""
Cross-Species Regulatory Grammar Transfer Test.

This script tests whether regulatory elements designed for human cell types
(using CODA/Malinois) transfer to corresponding zebrafish cell types
(validated with Decima).

Hypothesis:
- Conserved TF binding motifs (e.g., HNF4A for liver, neuronal bHLH) should
  show cross-species activity
- Species-specific regulatory elements will not transfer

Cell Type Mappings:
    CODA (Human)    ->  Decima (Zebrafish)
    HepG2 (Liver)   ->  hepatocyte, liver
    SKNSH (Neural)  ->  neural, neuron, neural_crest

Usage:
    # Run full test (requires GPU)
    python scripts/test_cross_species_transfer.py

    # Quick test with fewer iterations
    python scripts/test_cross_species_transfer.py --quick

    # Test specific cell type
    python scripts/test_cross_species_transfer.py --celltype HepG2

Output:
    - CSV files with cross-species validation results
    - Summary statistics comparing human vs zebrafish predictions
    - Motif analysis of conserved elements
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np


def setup_environment():
    """Ensure environment is properly configured."""
    # Add project root to path
    project_root = Path(__file__).parent.parent
    if str(project_root / "src") not in sys.path:
        sys.path.insert(0, str(project_root / "src"))


def load_tools():
    """Import tools after environment setup."""
    from agenticcre.sdk.tools.coda_tools import (
        coda_predict,
        coda_optimize,
        coda_list_celltypes,
    )
    from agenticcre.sdk.tools.decima_tools import (
        decima_predict,
        decima_filter_tasks,
        decima_list_celltypes,
    )

    return {
        'coda_predict': coda_predict,
        'coda_optimize': coda_optimize,
        'coda_list_celltypes': coda_list_celltypes,
        'decima_predict': decima_predict,
        'decima_filter_tasks': decima_filter_tasks,
        'decima_list_celltypes': decima_list_celltypes,
    }


# Cell type mappings between CODA (human) and Decima (zebrafish)
CELL_TYPE_MAPPINGS = {
    "HepG2": {
        "human_description": "Human hepatocellular carcinoma (liver)",
        "zebrafish_celltypes": ["hepatocyte", "liver", "hepatoblast"],
        "zebrafish_timepoints": ["2dpf", "5dpf", "10dpf"],
        "expected_tfs": ["HNF4A", "HNF1B", "FOXA2", "CEBPA"],  # Liver TFs
    },
    "SKNSH": {
        "human_description": "Human neuroblastoma (neural)",
        "zebrafish_celltypes": ["neural", "neuron", "neural_crest", "neuroblast"],
        "zebrafish_timepoints": ["2dpf", "5dpf", "10dpf"],
        "expected_tfs": ["NEUROD1", "ASCL1", "SOX2", "POU3F2"],  # Neural TFs
    },
    "K562": {
        "human_description": "Human erythroleukemia (blood/myeloid)",
        "zebrafish_celltypes": ["erythrocyte", "hematopoietic", "blood"],
        "zebrafish_timepoints": ["16hpf", "24hpf", "2dpf"],
        "expected_tfs": ["GATA1", "TAL1", "KLF1", "NFE2"],  # Blood TFs
    },
}


def design_cell_specific_sequence(
    tools: Dict,
    target_celltype: str,
    n_steps: int = 100,
    verbose: bool = True
) -> Dict:
    """
    Design a sequence specific to target human cell type using CODA.

    Args:
        tools: Dict of tool functions
        target_celltype: Target cell type ('K562', 'HepG2', or 'SKNSH')
        n_steps: Number of optimization steps
        verbose: Print progress

    Returns:
        Dict with designed sequence and CODA predictions
    """
    if verbose:
        print(f"\n{'='*60}")
        print(f"DESIGNING {target_celltype}-SPECIFIC SEQUENCE")
        print(f"{'='*60}")

    # Optimize for target cell type
    result = tools['coda_optimize'](
        target_celltype=target_celltype,
        n_steps=n_steps,
        verbose=verbose
    )

    # Get final predictions
    sequence = result['best_sequence']
    predictions = tools['coda_predict'](sequence)

    if verbose:
        print(f"\nFinal CODA predictions:")
        for ct in ['K562', 'HepG2', 'SKNSH']:
            marker = "***" if ct == target_celltype else ""
            print(f"  {ct}: {predictions[ct]:.3f} {marker}")
        print(f"  Specificity gap: {result['specificity_gap']:.3f}")

    return {
        'sequence': sequence,
        'target_celltype': target_celltype,
        'coda_predictions': predictions,
        'optimization_result': result,
    }


def validate_in_zebrafish(
    tools: Dict,
    sequence: str,
    human_celltype: str,
    verbose: bool = True
) -> Dict:
    """
    Validate a CODA-designed sequence using Decima (zebrafish).

    Args:
        tools: Dict of tool functions
        sequence: DNA sequence to validate (200bp)
        human_celltype: Original target human cell type
        verbose: Print progress

    Returns:
        Dict with zebrafish validation results
    """
    mapping = CELL_TYPE_MAPPINGS[human_celltype]

    if verbose:
        print(f"\n{'='*60}")
        print(f"VALIDATING IN ZEBRAFISH (DECIMA)")
        print(f"{'='*60}")
        print(f"Human target: {human_celltype}")
        print(f"Expected zebrafish types: {mapping['zebrafish_celltypes']}")

    # Get Decima predictions
    decima_result = tools['decima_predict'](sequence)

    if verbose:
        print(f"\nDecima predictions (summary):")
        print(f"  Mean: {decima_result['mean']:.3f}")
        print(f"  Max: {decima_result['max']:.3f}")
        print(f"  Min: {decima_result['min']:.3f}")

    # Check activity in corresponding zebrafish cell types
    validation_results = []

    for zf_celltype in mapping['zebrafish_celltypes']:
        for timepoint in mapping['zebrafish_timepoints']:
            try:
                filter_result = tools['decima_filter_tasks'](
                    target_celltype=zf_celltype,
                    timepoint=timepoint
                )

                if filter_result['target_count'] > 0:
                    # Get full predictions for analysis
                    full_pred = tools['decima_predict'](sequence, return_full=True)

                    if 'predictions' in full_pred:
                        target_indices = filter_result['target_indices']
                        bg_indices = filter_result['background_indices']

                        target_activity = np.mean([
                            full_pred['predictions'][i] for i in target_indices
                            if i < len(full_pred['predictions'])
                        ])
                        bg_activity = np.mean([
                            full_pred['predictions'][i] for i in bg_indices[:50]  # Sample
                            if i < len(full_pred['predictions'])
                        ])

                        specificity = target_activity - bg_activity

                        validation_results.append({
                            'zebrafish_celltype': zf_celltype,
                            'timepoint': timepoint,
                            'target_count': filter_result['target_count'],
                            'target_activity': target_activity,
                            'background_activity': bg_activity,
                            'specificity': specificity,
                        })

                        if verbose:
                            print(f"\n  {zf_celltype} @ {timepoint}:")
                            print(f"    Target activity: {target_activity:.3f}")
                            print(f"    Background activity: {bg_activity:.3f}")
                            print(f"    Specificity: {specificity:.3f}")

            except Exception as e:
                if verbose:
                    print(f"  Skipping {zf_celltype}@{timepoint}: {e}")

    return {
        'human_celltype': human_celltype,
        'decima_summary': decima_result,
        'zebrafish_validations': validation_results,
    }


def run_cross_species_test(
    target_celltype: str = "HepG2",
    n_optimization_steps: int = 100,
    output_dir: Optional[str] = None,
    verbose: bool = True
) -> Dict:
    """
    Run complete cross-species transfer test.

    Args:
        target_celltype: Human cell type to design for
        n_optimization_steps: Number of optimization steps
        output_dir: Directory to save results (optional)
        verbose: Print progress

    Returns:
        Dict with complete test results
    """
    setup_environment()
    tools = load_tools()

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    if verbose:
        print("\n" + "="*70)
        print("CROSS-SPECIES REGULATORY GRAMMAR TRANSFER TEST")
        print("="*70)
        print(f"Target: {target_celltype} (human) -> zebrafish")
        print(f"Optimization steps: {n_optimization_steps}")
        print(f"Timestamp: {timestamp}")

    # Phase 1: Design with CODA
    design_result = design_cell_specific_sequence(
        tools=tools,
        target_celltype=target_celltype,
        n_steps=n_optimization_steps,
        verbose=verbose
    )

    # Phase 2: Validate with Decima
    validation_result = validate_in_zebrafish(
        tools=tools,
        sequence=design_result['sequence'],
        human_celltype=target_celltype,
        verbose=verbose
    )

    # Compile results
    results = {
        'timestamp': timestamp,
        'target_celltype': target_celltype,
        'sequence': design_result['sequence'],
        'coda_predictions': design_result['coda_predictions'],
        'coda_specificity_gap': design_result['optimization_result']['specificity_gap'],
        'zebrafish_validations': validation_result['zebrafish_validations'],
        'decima_summary': validation_result['decima_summary'],
    }

    # Calculate transfer score
    if validation_result['zebrafish_validations']:
        best_zf = max(
            validation_result['zebrafish_validations'],
            key=lambda x: x['specificity']
        )
        results['best_zebrafish_match'] = best_zf
        results['transfer_successful'] = best_zf['specificity'] > 0

        if verbose:
            print(f"\n{'='*60}")
            print("TRANSFER ASSESSMENT")
            print(f"{'='*60}")
            print(f"Best zebrafish match: {best_zf['zebrafish_celltype']} @ {best_zf['timepoint']}")
            print(f"Zebrafish specificity: {best_zf['specificity']:.3f}")
            print(f"CODA specificity: {results['coda_specificity_gap']:.3f}")
            print(f"Transfer ratio: {best_zf['specificity'] / results['coda_specificity_gap']:.2f}")
            print(f"Transfer successful: {results['transfer_successful']}")

    # Save results if output_dir specified
    if output_dir:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Save JSON results
        json_path = output_path / f"cross_species_{target_celltype}_{timestamp}.json"
        with open(json_path, 'w') as f:
            # Convert numpy types for JSON serialization
            json_results = {
                k: (float(v) if isinstance(v, (np.floating, np.integer)) else v)
                for k, v in results.items()
            }
            json.dump(json_results, f, indent=2, default=str)
        print(f"\nResults saved to: {json_path}")

        # Save validation DataFrame
        if validation_result['zebrafish_validations']:
            df = pd.DataFrame(validation_result['zebrafish_validations'])
            csv_path = output_path / f"zebrafish_validation_{target_celltype}_{timestamp}.csv"
            df.to_csv(csv_path, index=False)
            print(f"Validation data saved to: {csv_path}")

    return results


def run_all_celltypes(
    n_optimization_steps: int = 100,
    output_dir: str = "cross_species_results",
    verbose: bool = True
) -> Dict:
    """
    Run cross-species test for all cell types.

    Args:
        n_optimization_steps: Steps per optimization
        output_dir: Output directory
        verbose: Print progress

    Returns:
        Dict mapping cell types to their results
    """
    all_results = {}

    for celltype in CELL_TYPE_MAPPINGS.keys():
        print(f"\n\n{'#'*70}")
        print(f"TESTING: {celltype}")
        print(f"{'#'*70}")

        try:
            results = run_cross_species_test(
                target_celltype=celltype,
                n_optimization_steps=n_optimization_steps,
                output_dir=output_dir,
                verbose=verbose
            )
            all_results[celltype] = results
        except Exception as e:
            print(f"Error testing {celltype}: {e}")
            all_results[celltype] = {"error": str(e)}

    # Print summary
    print(f"\n\n{'='*70}")
    print("CROSS-SPECIES TRANSFER SUMMARY")
    print(f"{'='*70}")

    for celltype, result in all_results.items():
        if "error" in result:
            print(f"{celltype}: ERROR - {result['error']}")
        elif "transfer_successful" in result:
            status = "SUCCESS" if result['transfer_successful'] else "FAILED"
            print(f"{celltype}: {status}")
            if "best_zebrafish_match" in result:
                match = result["best_zebrafish_match"]
                print(f"  -> Best match: {match['zebrafish_celltype']} @ {match['timepoint']}")
                print(f"  -> Specificity: {match['specificity']:.3f}")
        else:
            print(f"{celltype}: No validation data")

    return all_results


def main():
    """Command-line interface."""
    parser = argparse.ArgumentParser(
        description="Test cross-species regulatory grammar transfer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Test HepG2 -> zebrafish liver transfer
    python test_cross_species_transfer.py --celltype HepG2

    # Quick test with fewer iterations
    python test_cross_species_transfer.py --celltype SKNSH --quick

    # Test all cell types
    python test_cross_species_transfer.py --all

    # Save results to specific directory
    python test_cross_species_transfer.py --output results/cross_species
        """
    )

    parser.add_argument(
        "--celltype",
        choices=["K562", "HepG2", "SKNSH"],
        default="HepG2",
        help="Target human cell type (default: HepG2)"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Test all cell types"
    )
    parser.add_argument(
        "--steps", "-n",
        type=int,
        default=100,
        help="Number of optimization steps (default: 100)"
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Quick mode: use 20 optimization steps"
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="cross_species_results",
        help="Output directory for results"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="Reduce output verbosity"
    )

    args = parser.parse_args()

    n_steps = 20 if args.quick else args.steps
    verbose = not args.quiet

    if args.all:
        results = run_all_celltypes(
            n_optimization_steps=n_steps,
            output_dir=args.output,
            verbose=verbose
        )
    else:
        results = run_cross_species_test(
            target_celltype=args.celltype,
            n_optimization_steps=n_steps,
            output_dir=args.output,
            verbose=verbose
        )

    print("\nDone!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
