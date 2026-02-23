"""
MPRA Evaluation Infrastructure for AgenticCRE Benchmarking

This package provides tools for:
1. Fetching and preprocessing the Gosai et al. Nature 2024 MPRA dataset
2. Computing standard MPRA evaluation metrics (correlation, specificity)

Dataset Reference:
    Gosai, S.J., Castro, R.I., Fuentes, N. et al.
    "Machine-guided design of cell-type-targeting cis-regulatory elements."
    Nature 634, 1211-1220 (2024).
    DOI: https://doi.org/10.1038/s41586-024-08070-z

Data Sources:
    - Zenodo: https://zenodo.org/records/10698014
    - GitHub: https://github.com/sjgosai/boda2

Dataset Summary:
    - 776,474 sequences (200bp) measured in K562, HepG2, SK-N-SH cells
    - Test set (chr7, chr13): 62,582 elements
    - Validation set (chr9, chr21, chrX): reserved for model validation
"""

from .fetch_gosai_data import (
    download_gosai_data,
    preprocess_gosai_data,
    load_gosai_test_set,
    CELL_TYPES,
    ZENODO_RECORD_ID,
)

from .mpra_metrics import (
    MPRAMetrics,
    compute_correlation_metrics,
    compute_specificity_metrics,
    compute_all_metrics,
)

__all__ = [
    # Data fetching
    "download_gosai_data",
    "preprocess_gosai_data",
    "load_gosai_test_set",
    "CELL_TYPES",
    "ZENODO_RECORD_ID",
    # Metrics
    "MPRAMetrics",
    "compute_correlation_metrics",
    "compute_specificity_metrics",
    "compute_all_metrics",
]
