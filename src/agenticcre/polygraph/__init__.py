"""
Polygraph OOD analysis module for designed CRE sequences.

Wraps Genentech's Polygraph package to quantify how similar/dissimilar
designed DNA sequences are from endogenous regulatory sequences.

Quick usage:
    from agenticcre.polygraph import quick_ood_score, batch_ood_analysis

    # Per-sequence fast score (CPU, k-mer only)
    # default reference_set is "decima_fullwindow" (oracle in-distribution
    # check against DanioDecima training windows)
    scores = quick_ood_score(["ATCG..." * 50])

    # Comprehensive batch analysis with visualizations
    report = batch_ood_analysis(
        designed_sequences=["ATCG...", "GCTA...", ...],
        reference_set="decima_fullwindow",
        output_dir="results/polygraph/",
    )
"""

from agenticcre.polygraph.scoring import quick_ood_score
from agenticcre.polygraph.analysis import batch_ood_analysis
from agenticcre.polygraph.reference import load_reference_sequences, REFERENCE_SETS

__all__ = [
    "quick_ood_score",
    "batch_ood_analysis",
    "load_reference_sequences",
    "REFERENCE_SETS",
]
