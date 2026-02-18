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

Cell Type Mappings (CORRECTED):
    CODA (Human)    ->  Decima (Zebrafish)
    HepG2 (Liver)   ->  liver (NOT hepatocyte - doesn't exist in Decima)
    SKNSH (Neural)  ->  neuron, neural crest, neuroblast

Usage:
    # Run full test (requires GPU)
    python scripts/test_cross_species_transfer.py

    # Quick test with fewer iterations
    python scripts/test_cross_species_transfer.py --quick

    # Test specific cell type
    python scripts/test_cross_species_transfer.py --celltype HepG2

    # Specify number of optimization steps
    python scripts/test_cross_species_transfer.py --celltype SKNSH --steps 100

Output:
    - CSV files with cross-species validation results
    - Summary statistics comparing human vs zebrafish predictions
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


def setup_environment():
    """Ensure environment is properly configured."""
    # Add project root to path for both repos
    script_dir = Path(__file__).parent
    project_root = script_dir.parent

    # This script lives in agenticCRE, but imports from agenticCRE-CODA-model
    # Try both locations
    possible_src_paths = [
        project_root / "src",  # agenticCRE/src
        Path("/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-CODA-model/src"),
    ]

    for src_path in possible_src_paths:
        if src_path.exists() and str(src_path) not in sys.path:
            sys.path.insert(0, str(src_path))


def load_tools() -> Dict[str, Any]:
    """Import tools after environment setup."""
    try:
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
    except ImportError as e:
        print(f"Error importing tools: {e}")
        print("\nMake sure you have:")
        print("  1. Activated the correct conda environment (gReLu)")
        print("  2. Set up paths to agenticCRE-CODA-model/src")
        sys.exit(1)

    return {
        'coda_predict': coda_predict,
        'coda_optimize': coda_optimize,
        'coda_list_celltypes': coda_list_celltypes,
        'decima_predict': decima_predict,
        'decima_filter_tasks': decima_filter_tasks,
        'decima_list_celltypes': decima_list_celltypes,
    }


# =============================================================================
# CORRECTED CELL TYPE MAPPINGS
# =============================================================================
# IMPORTANT: These mappings are validated against actual Decima task definitions.
# Previous versions used incorrect cell types like "hepatocyte" which don't exist.

CELL_TYPE_MAPPINGS = {
    "HepG2": {
        "human_description": "Human hepatocellular carcinoma (liver)",
        # CORRECTED: Use "liver" not "hepatocyte" (hepatocyte doesn't exist in Decima)
        "zebrafish_celltypes": ["liver"],
        # Available timepoints for liver in Decima
        "zebrafish_timepoints": ["2dpf", "3dpf", "5dpf", "10dpf"],
        "expected_tfs": ["HNF4A", "HNF1B", "FOXA2", "CEBPA"],  # Conserved liver TFs
    },
    "SKNSH": {
        "human_description": "Human neuroblastoma (neural)",
        # CORRECTED: Use actual neural cell types from Decima
        "zebrafish_celltypes": ["neuron", "neural crest", "neuroblast"],
        # Timepoints where these cell types exist
        "zebrafish_timepoints": ["24hpf", "2dpf", "3dpf", "5dpf"],
        "expected_tfs": ["NEUROD1", "ASCL1", "SOX2", "POU3F2"],  # Neural TFs
    },
    "K562": {
        "human_description": "Human erythroleukemia (blood/myeloid)",
        # Blood-related cell types in Decima
        "zebrafish_celltypes": ["nucleate erythrocyte", "hematopoietic cell", "blood cell"],
        "zebrafish_timepoints": ["16hpf", "24hpf", "2dpf", "3dpf"],
        "expected_tfs": ["GATA1", "TAL1", "KLF1", "NFE2"],  # Blood TFs
    },
}


def design_cell_specific_sequence(
    tools: Dict[str, Any],
    target_celltype: str,
    n_steps: int = 100,
    verbose: bool = True
) -> Dict[str, Any]:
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
        print(f"PHASE 1: DESIGNING {target_celltype}-SPECIFIC SEQUENCE (CODA)")
        print(f"{'='*60}")

    # Optimize for target cell type
    try:
        result = tools['coda_optimize'](
            target_celltype=target_celltype,
            n_steps=n_steps,
            verbose=verbose
        )
    except Exception as e:
        print(f"Error during CODA optimization: {e}")
        raise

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
    tools: Dict[str, Any],
    sequence: str,
    human_celltype: str,
    verbose: bool = True
) -> Dict[str, Any]:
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
        print(f"PHASE 2: VALIDATING IN ZEBRAFISH (DECIMA)")
        print(f"{'='*60}")
        print(f"Human target: {human_celltype}")
        print(f"Expected zebrafish types: {mapping['zebrafish_celltypes']}")
        print(f"Testing timepoints: {mapping['zebrafish_timepoints']}")

    # Get Decima predictions (summary)
    decima_result = tools['decima_predict'](sequence)

    if verbose:
        print(f"\nDecima predictions (summary):")
        print(f"  Mean: {decima_result['mean']:.3f}")
        print(f"  Max: {decima_result['max']:.3f}")
        print(f"  Min: {decima_result['min']:.3f}")
        print(f"  Std: {decima_result['std']:.3f}")

    # Check activity in corresponding zebrafish cell types
    validation_results = []
    tested_combinations = 0
    successful_combinations = 0

    for zf_celltype in mapping['zebrafish_celltypes']:
        for timepoint in mapping['zebrafish_timepoints']:
            tested_combinations += 1
            try:
                filter_result = tools['decima_filter_tasks'](
                    target_celltype=zf_celltype,
                    timepoint=timepoint
                )

                if filter_result['target_count'] > 0:
                    successful_combinations += 1
                    # Get full predictions for analysis
                    full_pred = tools['decima_predict'](sequence, return_full=True)

                    if 'predictions' in full_pred:
                        target_indices = filter_result['target_indices']
                        bg_indices = filter_result['background_indices']

                        # Calculate activities
                        predictions_array = np.array(full_pred['predictions'])

                        # Filter to valid indices
                        valid_target = [i for i in target_indices if i < len(predictions_array)]
                        valid_bg = [i for i in bg_indices[:50] if i < len(predictions_array)]  # Sample bg

                        if valid_target and valid_bg:
                            target_activity = float(np.mean([predictions_array[i] for i in valid_target]))
                            bg_activity = float(np.mean([predictions_array[i] for i in valid_bg]))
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
                                print(f"    Target tasks: {filter_result['target_count']}")
                                print(f"    Target activity: {target_activity:.3f}")
                                print(f"    Background activity: {bg_activity:.3f}")
                                print(f"    Specificity: {specificity:.3f}")
                else:
                    if verbose:
                        print(f"  No tasks found for {zf_celltype} @ {timepoint}")

            except Exception as e:
                if verbose:
                    print(f"  Error testing {zf_celltype}@{timepoint}: {e}")

    if verbose:
        print(f"\n  Tested {tested_combinations} combinations, {successful_combinations} had matching tasks")

    return {
        'human_celltype': human_celltype,
        'decima_summary': decima_result,
        'zebrafish_validations': validation_results,
    }


def analyze_transfer(
    coda_result: Dict[str, Any],
    decima_result: Dict[str, Any],
    verbose: bool = True
) -> Dict[str, Any]:
    """
    Analyze cross-species transfer success.

    Args:
        coda_result: Results from CODA optimization
        decima_result: Results from Decima validation
        verbose: Print analysis

    Returns:
        Dict with transfer analysis
    """
    analysis = {
        'coda_specificity': coda_result['optimization_result']['specificity_gap'],
        'zebrafish_validations': decima_result['zebrafish_validations'],
        'transfer_successful': False,
        'best_zebrafish_match': None,
    }

    if decima_result['zebrafish_validations']:
        # Find best zebrafish match
        best_zf = max(
            decima_result['zebrafish_validations'],
            key=lambda x: x['specificity']
        )
        analysis['best_zebrafish_match'] = best_zf
        analysis['best_zebrafish_specificity'] = best_zf['specificity']

        # Transfer is successful if zebrafish shows positive specificity
        analysis['transfer_successful'] = best_zf['specificity'] > 0

        # Calculate transfer ratio
        if analysis['coda_specificity'] > 0:
            analysis['transfer_ratio'] = best_zf['specificity'] / analysis['coda_specificity']
        else:
            analysis['transfer_ratio'] = float('inf') if best_zf['specificity'] > 0 else 0

        if verbose:
            print(f"\n{'='*60}")
            print("TRANSFER ANALYSIS")
            print(f"{'='*60}")
            print(f"CODA specificity (human):       {analysis['coda_specificity']:.3f}")
            print(f"Decima specificity (zebrafish): {best_zf['specificity']:.3f}")
            if analysis['coda_specificity'] > 0:
                print(f"Transfer ratio:                 {analysis['transfer_ratio']:.2f}x")
            print()
            print(f"Best zebrafish match: {best_zf['zebrafish_celltype']} @ {best_zf['timepoint']}")
            print(f"  Target activity:      {best_zf['target_activity']:.3f}")
            print(f"  Background activity:  {best_zf['background_activity']:.3f}")
            print()

            if analysis['transfer_successful']:
                print("CONCLUSION: Cross-species transfer SUCCESSFUL")
                print("  The designed enhancer shows cell-type specificity in zebrafish.")
            else:
                print("CONCLUSION: Cross-species transfer FAILED")
                print("  The designed enhancer does not show specificity in zebrafish.")
    else:
        if verbose:
            print("\nNo zebrafish validation data available.")
            print("This could mean:")
            print("  - Cell types don't exist at tested timepoints")
            print("  - Decima model prediction failed")

    return analysis


def run_cross_species_test(
    target_celltype: str = "HepG2",
    n_optimization_steps: int = 100,
    output_dir: Optional[str] = None,
    verbose: bool = True
) -> Dict[str, Any]:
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

        mapping = CELL_TYPE_MAPPINGS[target_celltype]
        print(f"Target: {target_celltype} (human) -> zebrafish {mapping['zebrafish_celltypes']}")
        print(f"Optimization steps: {n_optimization_steps}")
        print(f"Timestamp: {timestamp}")
        print()
        print("Expected conserved TFs:", mapping['expected_tfs'])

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

    # Phase 3: Analyze transfer
    analysis = analyze_transfer(
        coda_result=design_result,
        decima_result=validation_result,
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
        'transfer_analysis': analysis,
        'transfer_successful': analysis['transfer_successful'],
    }

    if analysis['best_zebrafish_match']:
        results['best_zebrafish_match'] = analysis['best_zebrafish_match']

    # Save results if output_dir specified
    if output_dir:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Save JSON results
        json_path = output_path / f"cross_species_{target_celltype}_{timestamp}.json"
        with open(json_path, 'w') as f:
            # Convert numpy types for JSON serialization
            def convert_for_json(obj):
                if isinstance(obj, (np.floating, np.integer)):
                    return float(obj)
                elif isinstance(obj, np.ndarray):
                    return obj.tolist()
                elif isinstance(obj, dict):
                    return {k: convert_for_json(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [convert_for_json(v) for v in obj]
                return obj

            json.dump(convert_for_json(results), f, indent=2, default=str)
        print(f"\nResults saved to: {json_path}")

        # Save validation DataFrame
        if validation_result['zebrafish_validations']:
            df = pd.DataFrame(validation_result['zebrafish_validations'])
            csv_path = output_path / f"zebrafish_validation_{target_celltype}_{timestamp}.csv"
            df.to_csv(csv_path, index=False)
            print(f"Validation data saved to: {csv_path}")

        # Save sequence FASTA
        fasta_path = output_path / f"designed_sequence_{target_celltype}_{timestamp}.fasta"
        with open(fasta_path, 'w') as f:
            f.write(f">{target_celltype}_optimized_for_zebrafish\n")
            f.write(f"{design_result['sequence']}\n")
        print(f"Sequence saved to: {fasta_path}")

    return results


def run_all_celltypes(
    n_optimization_steps: int = 100,
    output_dir: str = "cross_species_results",
    verbose: bool = True
) -> Dict[str, Any]:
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
            import traceback
            traceback.print_exc()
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
        description="Test cross-species regulatory grammar transfer (CODA -> Decima)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Test HepG2 -> zebrafish liver transfer
    python test_cross_species_transfer.py --celltype HepG2

    # Quick test with fewer iterations
    python test_cross_species_transfer.py --celltype SKNSH --quick

    # Full test with 100 optimization steps
    python test_cross_species_transfer.py --celltype HepG2 --steps 100

    # Test all cell types
    python test_cross_species_transfer.py --all

    # Save results to specific directory
    python test_cross_species_transfer.py --output results/cross_species

Cell Type Mappings:
    HepG2 (human liver)  -> zebrafish liver @ 2dpf, 3dpf, 5dpf, 10dpf
    SKNSH (human neural) -> zebrafish neuron, neural crest @ 24hpf, 2dpf, 3dpf
    K562 (human blood)   -> zebrafish erythrocyte, blood @ 16hpf, 24hpf, 2dpf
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
        default=50,
        help="Number of optimization steps (default: 50)"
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
        help="Output directory for results (default: cross_species_results)"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="Reduce output verbosity"
    )

    args = parser.parse_args()

    n_steps = 20 if args.quick else args.steps
    verbose = not args.quiet

    print(f"Optimization steps: {n_steps}")
    print(f"Output directory: {args.output}")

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
