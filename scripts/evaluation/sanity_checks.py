#!/usr/bin/env python3
"""
Sanity Checks for Agent-Designed CRE Sequences

This module provides quick validation checks to verify agent outputs look reasonable
before deeper analysis. Checks include sequence validity, synthesis complexity,
improvement magnitude, off-target suppression, and marker presence validation.

Usage:
    # As a module
    from evaluation.sanity_checks import run_all_sanity_checks

    results = run_all_sanity_checks(design_result)
    for check in results:
        print(f"{check.check_name}: {'PASS' if check.passed else 'FAIL'}")

    # As a CLI
    python scripts/evaluation/sanity_checks.py --design results/design.json

Author: Yang-Joon Kim
Date: February 2026
"""

import sys
from pathlib import Path
import argparse
import json
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

# Add src to path for importing KNOWN_MARKERS
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

# Import KNOWN_MARKERS from motif_validate_tools
try:
    from agenticcre.sdk.tools.motif_validate_tools import KNOWN_MARKERS
except ImportError:
    # Fallback if import fails - define a minimal version
    KNOWN_MARKERS = {
        "zebrafish": {
            "myotome": {
                "markers": ["myod1", "myog", "myf5", "myf6", "mef2a", "mef2c", "mef2d"],
                "tf_families": ["bHLH", "MADS-box"],
            },
            "neural_crest": {
                "markers": ["sox10", "sox9a", "sox9b", "foxd3", "snai1a", "snai1b"],
                "tf_families": ["SOX", "Fox", "Zinc finger"],
            },
            "heart": {
                "markers": ["nkx2.5", "gata4", "gata5", "gata6", "tbx5a", "tbx5b"],
                "tf_families": ["Homeodomain", "GATA", "T-box"],
            },
            "eye": {
                "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3", "six3a"],
                "tf_families": ["Homeodomain", "SOX", "Six"],
            },
            "optic_cup": {
                "markers": ["pax6a", "pax6b", "sox2", "rax", "rx1", "rx2", "rx3", "six3a", "six3b"],
                "tf_families": ["Homeodomain", "SOX", "Six", "LIM"],
            },
        },
        "human": {
            "muscle": {
                "markers": ["MYOD1", "MYOG", "MYF5", "MYF6", "MEF2A", "MEF2C", "MEF2D"],
                "tf_families": ["bHLH", "MADS-box"],
            },
        },
    }

# ==============================================================================
# Data Classes
# ==============================================================================

@dataclass
class SanityCheckResult:
    """Result of a single sanity check."""
    check_name: str
    passed: bool
    message: str
    severity: str  # "warning", "error", "info"
    details: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        """Validate severity."""
        valid_severities = {"warning", "error", "info"}
        if self.severity not in valid_severities:
            raise ValueError(f"severity must be one of {valid_severities}, got '{self.severity}'")


# ==============================================================================
# Sequence Validity Checks
# ==============================================================================

def check_sequence_validity(sequence: str) -> SanityCheckResult:
    """
    Check if sequence is valid for CRE design.

    Validates:
    - Length: 100-2000bp
    - Valid bases: Only ATCGN allowed
    - GC content: 30-70%

    Parameters
    ----------
    sequence : str
        DNA sequence to validate

    Returns
    -------
    SanityCheckResult
        Result with pass/fail status and details
    """
    details = {}
    issues = []

    # Normalize sequence
    sequence = sequence.upper().strip()
    details["sequence_length"] = len(sequence)

    # Check length (100-2000bp)
    if len(sequence) < 100:
        issues.append(f"Sequence too short ({len(sequence)}bp < 100bp)")
    elif len(sequence) > 2000:
        issues.append(f"Sequence too long ({len(sequence)}bp > 2000bp)")

    # Check valid bases (ATCGN only)
    valid_bases = set("ATCGN")
    invalid_bases = set(sequence) - valid_bases
    if invalid_bases:
        issues.append(f"Invalid bases found: {invalid_bases}")
        details["invalid_bases"] = list(invalid_bases)

    # Calculate GC content (excluding N)
    sequence_no_n = sequence.replace("N", "")
    if len(sequence_no_n) > 0:
        gc_count = sequence_no_n.count("G") + sequence_no_n.count("C")
        gc_content = gc_count / len(sequence_no_n)
        details["gc_content"] = round(gc_content * 100, 2)

        if gc_content < 0.30:
            issues.append(f"GC content too low ({gc_content*100:.1f}% < 30%)")
        elif gc_content > 0.70:
            issues.append(f"GC content too high ({gc_content*100:.1f}% > 70%)")
    else:
        details["gc_content"] = None
        issues.append("Cannot calculate GC content (sequence is all N)")

    # Calculate N content
    n_count = sequence.count("N")
    if n_count > 0:
        n_content = n_count / len(sequence)
        details["n_content"] = round(n_content * 100, 2)
        if n_content > 0.1:  # More than 10% N
            issues.append(f"High N content ({n_content*100:.1f}% > 10%)")

    # Determine result
    passed = len(issues) == 0
    if passed:
        message = f"Sequence valid: {len(sequence)}bp, {details.get('gc_content', 0):.1f}% GC"
        severity = "info"
    else:
        message = "; ".join(issues)
        severity = "error"

    return SanityCheckResult(
        check_name="sequence_validity",
        passed=passed,
        message=message,
        severity=severity,
        details=details
    )


# ==============================================================================
# Synthesis Complexity Check
# ==============================================================================

def check_synthesis_complexity(sequence: str) -> SanityCheckResult:
    """
    Check if sequence has features that make synthesis difficult.

    Validates:
    - No homopolymers >10bp (e.g., AAAAAAAAAA)
    - GC content in reasonable range for synthesis (25-75%)
    - No extreme local GC windows

    Parameters
    ----------
    sequence : str
        DNA sequence to check

    Returns
    -------
    SanityCheckResult
        Result with pass/fail status and details
    """
    details = {}
    issues = []

    # Normalize sequence
    sequence = sequence.upper().strip()

    # Check for homopolymers >10bp
    homopolymer_pattern = r'(A{11,}|T{11,}|G{11,}|C{11,})'
    homopolymers = re.findall(homopolymer_pattern, sequence)

    if homopolymers:
        details["homopolymers_found"] = len(homopolymers)
        details["longest_homopolymer"] = max(len(h) for h in homopolymers)
        details["homopolymer_sequences"] = homopolymers[:5]  # Show first 5
        issues.append(f"Found {len(homopolymers)} homopolymer(s) >10bp "
                     f"(longest: {details['longest_homopolymer']}bp)")
    else:
        details["homopolymers_found"] = 0

    # Check GC content for synthesis (slightly wider range than biology)
    sequence_no_n = sequence.replace("N", "")
    if len(sequence_no_n) > 0:
        gc_count = sequence_no_n.count("G") + sequence_no_n.count("C")
        gc_content = gc_count / len(sequence_no_n)
        details["gc_content"] = round(gc_content * 100, 2)

        if gc_content < 0.25:
            issues.append(f"GC content may be too low for synthesis ({gc_content*100:.1f}% < 25%)")
        elif gc_content > 0.75:
            issues.append(f"GC content may be too high for synthesis ({gc_content*100:.1f}% > 75%)")

    # Check for extreme local GC windows (50bp windows)
    window_size = 50
    extreme_gc_windows = []

    if len(sequence_no_n) >= window_size:
        for i in range(len(sequence_no_n) - window_size + 1):
            window = sequence_no_n[i:i + window_size]
            window_gc = (window.count("G") + window.count("C")) / window_size
            if window_gc < 0.15 or window_gc > 0.85:
                extreme_gc_windows.append({
                    "position": i,
                    "gc_content": round(window_gc * 100, 1)
                })

    if extreme_gc_windows:
        details["extreme_gc_windows"] = len(extreme_gc_windows)
        issues.append(f"Found {len(extreme_gc_windows)} extreme GC windows (50bp)")

    # Check for repeated sequences (potential synthesis issues)
    repeat_pattern = r'(.{6,})\1{2,}'  # 6+ bp repeated 3+ times
    repeats = re.findall(repeat_pattern, sequence)
    if repeats:
        details["tandem_repeats"] = len(repeats)
        issues.append(f"Found {len(repeats)} tandem repeat(s) (6+ bp, 3+ copies)")

    # Determine result
    passed = len(issues) == 0
    if passed:
        message = "Sequence suitable for synthesis"
        severity = "info"
    else:
        message = "; ".join(issues)
        # Homopolymers are errors, other issues are warnings
        severity = "error" if homopolymers else "warning"

    return SanityCheckResult(
        check_name="synthesis_complexity",
        passed=passed,
        message=message,
        severity=severity,
        details=details
    )


# ==============================================================================
# Improvement Magnitude Check
# ==============================================================================

def check_improvement_magnitude(initial: float, final: float) -> SanityCheckResult:
    """
    Check if improvement magnitude is within reasonable bounds.

    Validates:
    - Improvement >1.5x (should show clear improvement)
    - Improvement <10x (>10x is likely an artifact)

    Parameters
    ----------
    initial : float
        Initial activity/expression value
    final : float
        Final (optimized) activity/expression value

    Returns
    -------
    SanityCheckResult
        Result with pass/fail status and details
    """
    details = {
        "initial_value": initial,
        "final_value": final
    }
    issues = []

    # Handle edge cases
    if initial <= 0:
        return SanityCheckResult(
            check_name="improvement_magnitude",
            passed=False,
            message="Initial value must be positive",
            severity="error",
            details=details
        )

    # Calculate improvement ratio
    improvement_ratio = final / initial
    details["improvement_ratio"] = round(improvement_ratio, 3)
    details["fold_change"] = round(improvement_ratio, 2)

    # Check bounds
    if improvement_ratio < 1.0:
        issues.append(f"Activity decreased ({improvement_ratio:.2f}x < 1.0x)")
    elif improvement_ratio < 1.5:
        issues.append(f"Improvement marginal ({improvement_ratio:.2f}x < 1.5x)")
    elif improvement_ratio > 10.0:
        issues.append(f"Improvement suspiciously large ({improvement_ratio:.2f}x > 10x)")

    # Determine result
    passed = len(issues) == 0
    if passed:
        message = f"Improvement reasonable: {improvement_ratio:.2f}x ({initial:.3f} -> {final:.3f})"
        severity = "info"
    else:
        message = "; ".join(issues)
        # Decrease or >10x are errors, marginal is warning
        if improvement_ratio < 1.0 or improvement_ratio > 10.0:
            severity = "error"
        else:
            severity = "warning"

    return SanityCheckResult(
        check_name="improvement_magnitude",
        passed=passed,
        message=message,
        severity=severity,
        details=details
    )


# ==============================================================================
# Off-Target Suppression Check
# ==============================================================================

def check_off_target_suppression(
    activities: Dict[str, float],
    target: str
) -> SanityCheckResult:
    """
    Check if target cell type activity is sufficiently higher than off-targets.

    Validates:
    - Target activity >2x mean of off-target activities

    Parameters
    ----------
    activities : dict
        Dictionary mapping cell type names to activity values
    target : str
        Name of the target cell type

    Returns
    -------
    SanityCheckResult
        Result with pass/fail status and details
    """
    details = {}
    issues = []

    # Normalize target name for comparison
    target_normalized = target.lower().replace("_", " ").strip()

    # Find target in activities
    target_activity = None
    matched_target = None

    for celltype, activity in activities.items():
        celltype_normalized = celltype.lower().replace("_", " ").strip()
        if celltype_normalized == target_normalized or target_normalized in celltype_normalized:
            target_activity = activity
            matched_target = celltype
            break

    if target_activity is None:
        return SanityCheckResult(
            check_name="off_target_suppression",
            passed=False,
            message=f"Target cell type '{target}' not found in activities",
            severity="error",
            details={"available_celltypes": list(activities.keys())}
        )

    details["target_celltype"] = matched_target
    details["target_activity"] = target_activity

    # Calculate off-target statistics
    off_target_activities = []
    for celltype, activity in activities.items():
        celltype_normalized = celltype.lower().replace("_", " ").strip()
        if celltype_normalized != target_normalized and target_normalized not in celltype_normalized:
            off_target_activities.append(activity)

    if not off_target_activities:
        return SanityCheckResult(
            check_name="off_target_suppression",
            passed=True,
            message="No off-target cell types to compare",
            severity="info",
            details=details
        )

    mean_off_target = sum(off_target_activities) / len(off_target_activities)
    max_off_target = max(off_target_activities)

    details["mean_off_target"] = round(mean_off_target, 4)
    details["max_off_target"] = round(max_off_target, 4)
    details["n_off_targets"] = len(off_target_activities)

    # Calculate specificity ratio
    if mean_off_target > 0:
        specificity_ratio = target_activity / mean_off_target
        details["specificity_ratio"] = round(specificity_ratio, 3)

        if specificity_ratio < 2.0:
            issues.append(
                f"Target activity not sufficiently higher than off-targets "
                f"({specificity_ratio:.2f}x < 2.0x mean)"
            )
    else:
        details["specificity_ratio"] = float("inf")

    # Also check against max off-target
    if max_off_target > 0:
        max_ratio = target_activity / max_off_target
        details["target_vs_max_ratio"] = round(max_ratio, 3)

        if max_ratio < 1.0:
            issues.append(
                f"Target activity lower than max off-target "
                f"({target_activity:.3f} < {max_off_target:.3f})"
            )

    # Determine result
    passed = len(issues) == 0
    if passed:
        message = f"Good specificity: target {target_activity:.3f} vs mean off-target {mean_off_target:.3f} ({details.get('specificity_ratio', 0):.2f}x)"
        severity = "info"
    else:
        message = "; ".join(issues)
        severity = "warning"

    return SanityCheckResult(
        check_name="off_target_suppression",
        passed=passed,
        message=message,
        severity=severity,
        details=details
    )


# ==============================================================================
# Marker Presence Check
# ==============================================================================

def _normalize_tf_name(tf_name: str) -> str:
    """Normalize TF name for comparison."""
    return tf_name.lower().strip()


def _get_markers_for_celltype(
    target_celltype: str,
    species: str = "zebrafish"
) -> Optional[List[str]]:
    """
    Get known marker TFs for a cell type.

    Parameters
    ----------
    target_celltype : str
        Target cell type name
    species : str
        Species name (default: zebrafish)

    Returns
    -------
    list or None
        List of marker TF names, or None if cell type not found
    """
    if species not in KNOWN_MARKERS:
        return None

    species_markers = KNOWN_MARKERS[species]
    celltype_lower = target_celltype.lower().replace("_", " ").strip()

    # Try exact match first
    for ct, info in species_markers.items():
        ct_normalized = ct.lower().replace("_", " ")
        if ct_normalized == celltype_lower:
            return info.get("markers", [])

    # Try partial match
    for ct, info in species_markers.items():
        ct_normalized = ct.lower().replace("_", " ")
        if celltype_lower in ct_normalized or ct_normalized in celltype_lower:
            return info.get("markers", [])

    return None


def check_expected_markers_present(
    motifs: List[Dict],
    target_celltype: str,
    min_markers: int = 2,
    species: str = "zebrafish"
) -> SanityCheckResult:
    """
    Check if expected marker TFs are present in the motif analysis.

    Validates:
    - At least min_markers known TFs for target cell type are present

    Parameters
    ----------
    motifs : list of dict
        List of motif dictionaries, each with at least 'tf_name' key
    target_celltype : str
        Target cell type name
    min_markers : int
        Minimum number of expected markers (default: 2)
    species : str
        Species name (default: zebrafish)

    Returns
    -------
    SanityCheckResult
        Result with pass/fail status and details
    """
    details = {
        "target_celltype": target_celltype,
        "species": species,
        "min_markers_required": min_markers
    }

    # Get known markers
    known_markers = _get_markers_for_celltype(target_celltype, species)

    if known_markers is None:
        return SanityCheckResult(
            check_name="expected_markers_present",
            passed=True,  # Can't fail if we don't know markers
            message=f"No known markers database for '{target_celltype}' in {species}",
            severity="info",
            details=details
        )

    details["known_markers"] = known_markers

    # Extract TF names from motifs
    found_tfs = set()
    for motif in motifs:
        tf_name = motif.get("tf_name") or motif.get("motif_name") or ""
        found_tfs.add(_normalize_tf_name(tf_name))

    details["found_tfs"] = list(found_tfs)

    # Check for matches
    matched_markers = []
    for marker in known_markers:
        marker_normalized = _normalize_tf_name(marker)
        for tf in found_tfs:
            # Check for exact match or substring match
            if marker_normalized == tf or marker_normalized in tf or tf in marker_normalized:
                matched_markers.append(marker)
                break

    details["matched_markers"] = matched_markers
    details["n_matched"] = len(matched_markers)

    # Determine result
    passed = len(matched_markers) >= min_markers

    if passed:
        message = f"Found {len(matched_markers)}/{len(known_markers)} expected markers: {', '.join(matched_markers[:5])}"
        severity = "info"
    else:
        missing = [m for m in known_markers if m not in matched_markers]
        message = f"Only {len(matched_markers)} of {min_markers} required markers found. Missing: {', '.join(missing[:5])}"
        severity = "warning"

    return SanityCheckResult(
        check_name="expected_markers_present",
        passed=passed,
        message=message,
        severity=severity,
        details=details
    )


def check_unexpected_markers_absent(
    motifs: List[Dict],
    target_celltype: str,
    species: str = "zebrafish"
) -> SanityCheckResult:
    """
    Check that markers for conflicting cell types are not prominently present.

    Validates:
    - No strong presence of markers exclusive to other cell types

    Parameters
    ----------
    motifs : list of dict
        List of motif dictionaries, each with at least 'tf_name' key
    target_celltype : str
        Target cell type name
    species : str
        Species name (default: zebrafish)

    Returns
    -------
    SanityCheckResult
        Result with pass/fail status and details
    """
    details = {
        "target_celltype": target_celltype,
        "species": species
    }

    if species not in KNOWN_MARKERS:
        return SanityCheckResult(
            check_name="unexpected_markers_absent",
            passed=True,
            message=f"No markers database for species '{species}'",
            severity="info",
            details=details
        )

    species_markers = KNOWN_MARKERS[species]

    # Get markers for target cell type
    target_markers = _get_markers_for_celltype(target_celltype, species) or []
    target_markers_normalized = set(_normalize_tf_name(m) for m in target_markers)

    # Get markers exclusive to other cell types
    conflicting_markers = {}  # marker -> cell type
    target_normalized = target_celltype.lower().replace("_", " ").strip()

    for ct, info in species_markers.items():
        ct_normalized = ct.lower().replace("_", " ")
        # Skip target cell type and similar names
        if ct_normalized == target_normalized or target_normalized in ct_normalized:
            continue

        for marker in info.get("markers", []):
            marker_normalized = _normalize_tf_name(marker)
            # Only consider markers that are NOT also markers for target
            if marker_normalized not in target_markers_normalized:
                if marker_normalized not in conflicting_markers:
                    conflicting_markers[marker_normalized] = []
                conflicting_markers[marker_normalized].append(ct)

    details["n_potential_conflicts"] = len(conflicting_markers)

    # Extract TF names from motifs
    found_tfs = []
    for motif in motifs:
        tf_name = motif.get("tf_name") or motif.get("motif_name") or ""
        score = motif.get("score") or motif.get("ism_weight") or 0
        found_tfs.append({
            "tf_name": _normalize_tf_name(tf_name),
            "score": score
        })

    # Sort by score to focus on most significant motifs
    found_tfs.sort(key=lambda x: x.get("score", 0), reverse=True)

    # Check top motifs for conflicts
    conflicts_found = []
    for tf_info in found_tfs[:20]:  # Check top 20 motifs
        tf = tf_info["tf_name"]
        for conflict_marker, cell_types in conflicting_markers.items():
            if conflict_marker in tf or tf in conflict_marker:
                conflicts_found.append({
                    "tf": tf,
                    "marker_for": cell_types[:3],  # Limit to 3 cell types
                    "score": tf_info.get("score", 0)
                })
                break

    details["conflicts_found"] = conflicts_found
    details["n_conflicts"] = len(conflicts_found)

    # Determine result - allow some conflicts, flag if >3 strong ones
    passed = len(conflicts_found) <= 3

    if passed:
        if conflicts_found:
            message = f"Minor: {len(conflicts_found)} motifs match other cell types"
            severity = "info"
        else:
            message = "No conflicting cell-type markers found"
            severity = "info"
    else:
        conflict_summary = ", ".join(
            f"{c['tf']} ({', '.join(c['marker_for'][:2])})"
            for c in conflicts_found[:3]
        )
        message = f"Found {len(conflicts_found)} potential conflicting markers: {conflict_summary}"
        severity = "warning"

    return SanityCheckResult(
        check_name="unexpected_markers_absent",
        passed=passed,
        message=message,
        severity=severity,
        details=details
    )


# ==============================================================================
# Main Runner Function
# ==============================================================================

def run_all_sanity_checks(result: Dict) -> List[SanityCheckResult]:
    """
    Run all sanity checks on a design result.

    Parameters
    ----------
    result : dict
        Design result dictionary containing:
        - sequence: str, the designed DNA sequence
        - initial_activity: float (optional)
        - final_activity: float (optional)
        - activities: dict mapping cell types to activities (optional)
        - target_celltype: str (optional)
        - motifs: list of motif dicts (optional)

    Returns
    -------
    list of SanityCheckResult
        Results from all applicable checks
    """
    checks = []

    # 1. Sequence validity check
    sequence = result.get("sequence") or result.get("optimized_sequence") or ""
    if sequence:
        checks.append(check_sequence_validity(sequence))
        checks.append(check_synthesis_complexity(sequence))

    # 2. Improvement magnitude check
    initial = result.get("initial_activity") or result.get("initial_score")
    final = result.get("final_activity") or result.get("final_score")
    if initial is not None and final is not None:
        checks.append(check_improvement_magnitude(float(initial), float(final)))

    # 3. Off-target suppression check
    activities = result.get("activities") or result.get("celltype_activities") or {}
    target = result.get("target_celltype") or result.get("target") or ""
    if activities and target:
        checks.append(check_off_target_suppression(activities, target))

    # 4. Marker checks
    motifs = result.get("motifs") or result.get("motifs_df") or []
    # Handle pandas DataFrame
    if hasattr(motifs, "to_dict"):
        motifs = motifs.to_dict("records")

    if motifs and target:
        species = result.get("species", "zebrafish")
        checks.append(check_expected_markers_present(motifs, target, species=species))
        checks.append(check_unexpected_markers_absent(motifs, target, species=species))

    return checks


def summarize_checks(checks: List[SanityCheckResult]) -> Dict[str, Any]:
    """
    Summarize sanity check results.

    Parameters
    ----------
    checks : list of SanityCheckResult
        List of check results

    Returns
    -------
    dict
        Summary with:
        - total: int
        - passed: int
        - failed: int
        - errors: int
        - warnings: int
        - all_passed: bool
    """
    total = len(checks)
    passed = sum(1 for c in checks if c.passed)
    failed = total - passed
    errors = sum(1 for c in checks if not c.passed and c.severity == "error")
    warnings = sum(1 for c in checks if not c.passed and c.severity == "warning")

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "warnings": warnings,
        "all_passed": passed == total
    }


# ==============================================================================
# CLI Interface
# ==============================================================================

def main():
    """CLI for sanity checks."""
    parser = argparse.ArgumentParser(
        description="Run sanity checks on agent-designed CRE sequences",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Check a design result JSON file
  python scripts/evaluation/sanity_checks.py --design results/design.json

  # Check with verbose output
  python scripts/evaluation/sanity_checks.py --design results/design.json -v

  # Output results as JSON
  python scripts/evaluation/sanity_checks.py --design results/design.json --json
        """
    )

    parser.add_argument(
        "--design",
        type=str,
        required=True,
        help="Path to design result JSON file"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Show detailed output including check details"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output results as JSON"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with error code if any check fails"
    )

    args = parser.parse_args()

    # Load design result
    design_path = Path(args.design)
    if not design_path.exists():
        print(f"Error: Design file not found: {design_path}", file=sys.stderr)
        sys.exit(1)

    try:
        with open(design_path) as f:
            result = json.load(f)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in {design_path}: {e}", file=sys.stderr)
        sys.exit(1)

    # Run checks
    checks = run_all_sanity_checks(result)

    # Output results
    if args.json:
        output = {
            "file": str(design_path),
            "summary": summarize_checks(checks),
            "checks": [
                {
                    "check_name": c.check_name,
                    "passed": c.passed,
                    "message": c.message,
                    "severity": c.severity,
                    "details": c.details
                }
                for c in checks
            ]
        }
        print(json.dumps(output, indent=2))
    else:
        # Human-readable output
        print("=" * 70)
        print("SANITY CHECK RESULTS")
        print("=" * 70)
        print(f"File: {design_path}")
        print()

        for check in checks:
            status = "PASS" if check.passed else "FAIL"
            severity_indicator = {
                "error": "[ERROR]",
                "warning": "[WARN]",
                "info": ""
            }.get(check.severity, "")

            print(f"{status:5} {check.check_name}")
            print(f"      {severity_indicator} {check.message}")

            if args.verbose and check.details:
                for key, value in check.details.items():
                    if isinstance(value, (list, dict)) and len(str(value)) > 50:
                        print(f"        {key}: ({type(value).__name__} with {len(value)} items)")
                    else:
                        print(f"        {key}: {value}")
            print()

        # Summary
        summary = summarize_checks(checks)
        print("-" * 70)
        print(f"SUMMARY: {summary['passed']}/{summary['total']} checks passed")
        if summary["errors"] > 0:
            print(f"         {summary['errors']} error(s)")
        if summary["warnings"] > 0:
            print(f"         {summary['warnings']} warning(s)")
        print("=" * 70)

    # Exit code
    if args.strict:
        summary = summarize_checks(checks)
        if not summary["all_passed"]:
            sys.exit(1)


if __name__ == "__main__":
    main()
