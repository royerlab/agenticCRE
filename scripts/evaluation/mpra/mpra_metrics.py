#!/usr/bin/env python3
"""
MPRA Evaluation Metrics for Benchmarking Sequence-to-Activity Models.

This module provides model-agnostic metrics for evaluating predictions against
the Gosai et al. Nature 2024 MPRA dataset. The metrics follow the evaluation
protocol established in the original paper.

Metrics Implemented:
    1. Correlation metrics: Pearson's r, Spearman's rho
    2. Specificity metrics: MinGap, MaxGap for cell-type specificity
    3. Classification metrics: AUROC for high-activity detection

Reference:
    Gosai, S.J., Castro, R.I., Fuentes, N. et al.
    "Machine-guided design of cell-type-targeting cis-regulatory elements."
    Nature 634, 1211-1220 (2024).

    Paper reports on test set (chr7, chr13):
    - Pearson's r = 0.88-0.89
    - Spearman's rho = 0.81-0.83

Usage:
    from mpra_metrics import compute_all_metrics, MPRAMetrics

    # Compute all metrics
    metrics = compute_all_metrics(
        predicted=predictions,  # shape: (n_sequences, 3) or (n_sequences,)
        measured=measurements,  # shape: (n_sequences, 3) or (n_sequences,)
        cell_types=["K562", "HepG2", "SKNSH"]
    )

    # Access individual metrics
    print(f"Pearson r (K562): {metrics.pearson_r['K562']:.3f}")
    print(f"MinGap: {metrics.min_gap:.3f}")
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
from scipy import stats

# Type aliases for clarity
ArrayLike = Union[np.ndarray, List[float]]


# =============================================================================
# Data Classes
# =============================================================================


@dataclass
class MPRAMetrics:
    """
    Container for MPRA evaluation metrics.

    This dataclass stores all computed metrics for a model's predictions
    against MPRA measurements. It supports both single-cell-type and
    multi-cell-type evaluations.

    Attributes
    ----------
    pearson_r : Dict[str, float]
        Pearson correlation coefficient per cell type.
        Keys are cell type names (e.g., "K562", "HepG2", "SKNSH").
    spearman_rho : Dict[str, float]
        Spearman rank correlation coefficient per cell type.
    pearson_pvalue : Dict[str, float]
        P-value for Pearson correlation test per cell type.
    spearman_pvalue : Dict[str, float]
        P-value for Spearman correlation test per cell type.
    min_gap : float
        MinGap specificity metric: minimum gap between target and off-target
        cell type predictions. Higher values indicate better specificity.
    max_gap : float
        MaxGap specificity metric: maximum gap between target and off-target
        cell type predictions. Useful for identifying strong specificity.
    auroc_high_activity : Dict[str, float]
        Area under ROC curve for classifying high-activity sequences
        (top 10% by measured activity) per cell type.
    n_samples : int
        Number of samples used for metric computation.
    cell_types : List[str]
        List of cell types evaluated.

    Examples
    --------
    >>> metrics = MPRAMetrics(
    ...     pearson_r={"K562": 0.88, "HepG2": 0.87, "SKNSH": 0.89},
    ...     spearman_rho={"K562": 0.82, "HepG2": 0.81, "SKNSH": 0.83},
    ...     min_gap=0.5,
    ...     max_gap=2.1,
    ...     n_samples=62582,
    ...     cell_types=["K562", "HepG2", "SKNSH"]
    ... )
    >>> print(metrics.summary())
    """

    pearson_r: Dict[str, float] = field(default_factory=dict)
    spearman_rho: Dict[str, float] = field(default_factory=dict)
    pearson_pvalue: Dict[str, float] = field(default_factory=dict)
    spearman_pvalue: Dict[str, float] = field(default_factory=dict)
    min_gap: float = 0.0
    max_gap: float = 0.0
    auroc_high_activity: Dict[str, float] = field(default_factory=dict)
    n_samples: int = 0
    cell_types: List[str] = field(default_factory=list)

    def summary(self) -> str:
        """
        Generate a human-readable summary of the metrics.

        Returns
        -------
        str
            Formatted summary string.
        """
        lines = [
            "=" * 60,
            "MPRA EVALUATION METRICS SUMMARY",
            "=" * 60,
            f"Number of samples: {self.n_samples:,}",
            f"Cell types: {', '.join(self.cell_types)}",
            "",
            "CORRELATION METRICS",
            "-" * 40,
        ]

        for ct in self.cell_types:
            r = self.pearson_r.get(ct, float("nan"))
            rho = self.spearman_rho.get(ct, float("nan"))
            lines.append(f"  {ct}:")
            lines.append(f"    Pearson r:    {r:.4f}")
            lines.append(f"    Spearman rho: {rho:.4f}")

        # Mean correlations
        if self.pearson_r:
            mean_r = np.mean(list(self.pearson_r.values()))
            mean_rho = np.mean(list(self.spearman_rho.values()))
            lines.append("")
            lines.append(f"  Mean Pearson r:    {mean_r:.4f}")
            lines.append(f"  Mean Spearman rho: {mean_rho:.4f}")

        lines.extend([
            "",
            "SPECIFICITY METRICS",
            "-" * 40,
            f"  MinGap: {self.min_gap:.4f}",
            f"  MaxGap: {self.max_gap:.4f}",
        ])

        if self.auroc_high_activity:
            lines.extend([
                "",
                "CLASSIFICATION METRICS (High Activity AUROC)",
                "-" * 40,
            ])
            for ct in self.cell_types:
                auroc = self.auroc_high_activity.get(ct, float("nan"))
                lines.append(f"  {ct}: {auroc:.4f}")

        lines.append("=" * 60)
        return "\n".join(lines)

    def to_dict(self) -> Dict:
        """
        Convert metrics to a flat dictionary for serialization.

        Returns
        -------
        dict
            Flat dictionary with all metrics.
        """
        result = {
            "n_samples": self.n_samples,
            "cell_types": self.cell_types,
            "min_gap": self.min_gap,
            "max_gap": self.max_gap,
        }

        for ct in self.cell_types:
            result[f"pearson_r_{ct}"] = self.pearson_r.get(ct, float("nan"))
            result[f"spearman_rho_{ct}"] = self.spearman_rho.get(ct, float("nan"))
            result[f"pearson_pvalue_{ct}"] = self.pearson_pvalue.get(ct, float("nan"))
            result[f"spearman_pvalue_{ct}"] = self.spearman_pvalue.get(ct, float("nan"))
            result[f"auroc_high_{ct}"] = self.auroc_high_activity.get(ct, float("nan"))

        # Add mean metrics
        if self.pearson_r:
            result["pearson_r_mean"] = np.mean(list(self.pearson_r.values()))
            result["spearman_rho_mean"] = np.mean(list(self.spearman_rho.values()))

        return result


# =============================================================================
# Correlation Metrics
# =============================================================================


def compute_correlation_metrics(
    predicted: ArrayLike,
    measured: ArrayLike,
    cell_types: Optional[List[str]] = None,
) -> Tuple[Dict[str, float], Dict[str, float], Dict[str, float], Dict[str, float]]:
    """
    Compute Pearson and Spearman correlation between predicted and measured activity.

    Parameters
    ----------
    predicted : array-like
        Model predictions. Shape: (n_samples,) for single cell type, or
        (n_samples, n_cell_types) for multiple cell types.
    measured : array-like
        Measured MPRA activity values. Must have same shape as predicted.
    cell_types : list of str, optional
        Names of cell types. Required if inputs are 2D. If None and inputs
        are 1D, uses ["activity"] as default.

    Returns
    -------
    pearson_r : dict
        Pearson correlation coefficient per cell type.
    spearman_rho : dict
        Spearman correlation coefficient per cell type.
    pearson_pvalue : dict
        P-value for Pearson correlation per cell type.
    spearman_pvalue : dict
        P-value for Spearman correlation per cell type.

    Raises
    ------
    ValueError
        If predicted and measured have different shapes, or if cell_types
        length doesn't match the number of columns.

    Examples
    --------
    >>> # Single cell type
    >>> r, rho, p_r, p_rho = compute_correlation_metrics(
    ...     predicted=model_preds,
    ...     measured=mpra_activity
    ... )
    >>> print(f"Pearson r: {r['activity']:.3f}")

    >>> # Multiple cell types
    >>> r, rho, _, _ = compute_correlation_metrics(
    ...     predicted=preds,  # shape (n, 3)
    ...     measured=activity,  # shape (n, 3)
    ...     cell_types=["K562", "HepG2", "SKNSH"]
    ... )
    >>> for ct in ["K562", "HepG2", "SKNSH"]:
    ...     print(f"{ct}: r={r[ct]:.3f}, rho={rho[ct]:.3f}")
    """
    predicted = np.asarray(predicted)
    measured = np.asarray(measured)

    if predicted.shape != measured.shape:
        raise ValueError(
            f"Shape mismatch: predicted {predicted.shape} vs measured {measured.shape}"
        )

    # Handle 1D case
    if predicted.ndim == 1:
        predicted = predicted.reshape(-1, 1)
        measured = measured.reshape(-1, 1)
        if cell_types is None:
            cell_types = ["activity"]

    # Handle 2D case
    if cell_types is None:
        cell_types = [f"type_{i}" for i in range(predicted.shape[1])]

    if len(cell_types) != predicted.shape[1]:
        raise ValueError(
            f"cell_types length ({len(cell_types)}) doesn't match "
            f"number of columns ({predicted.shape[1]})"
        )

    pearson_r = {}
    spearman_rho = {}
    pearson_pvalue = {}
    spearman_pvalue = {}

    for i, ct in enumerate(cell_types):
        pred_col = predicted[:, i]
        meas_col = measured[:, i]

        # Remove NaN values
        valid_mask = ~(np.isnan(pred_col) | np.isnan(meas_col))
        pred_valid = pred_col[valid_mask]
        meas_valid = meas_col[valid_mask]

        if len(pred_valid) < 3:
            # Not enough data for correlation
            pearson_r[ct] = float("nan")
            spearman_rho[ct] = float("nan")
            pearson_pvalue[ct] = float("nan")
            spearman_pvalue[ct] = float("nan")
            continue

        # Pearson correlation
        r, p_r = stats.pearsonr(pred_valid, meas_valid)
        pearson_r[ct] = float(r)
        pearson_pvalue[ct] = float(p_r)

        # Spearman correlation
        rho, p_rho = stats.spearmanr(pred_valid, meas_valid)
        spearman_rho[ct] = float(rho)
        spearman_pvalue[ct] = float(p_rho)

    return pearson_r, spearman_rho, pearson_pvalue, spearman_pvalue


# =============================================================================
# Specificity Metrics
# =============================================================================


def compute_specificity_metrics(
    predicted: ArrayLike,
    target_cell_type_idx: Optional[int] = None,
    cell_types: Optional[List[str]] = None,
) -> Tuple[float, float, Dict[str, float]]:
    """
    Compute MinGap and MaxGap specificity metrics.

    These metrics quantify how well a model's predictions differentiate
    between cell types. MinGap measures the minimum difference between
    target and off-target predictions, while MaxGap measures the maximum.

    For sequences designed to be specific to a target cell type:
    - Higher MinGap indicates that even the most challenging sequences
      show some specificity
    - Higher MaxGap indicates strong specificity is achievable

    Parameters
    ----------
    predicted : array-like
        Model predictions with shape (n_samples, n_cell_types).
        Values should be activity predictions (higher = more active).
    target_cell_type_idx : int, optional
        Index of the target cell type. If None, computes pairwise gaps
        between all cell types.
    cell_types : list of str, optional
        Names of cell types for reporting.

    Returns
    -------
    min_gap : float
        Minimum gap across all samples. For targeted sequences, this is
        min(target_pred - max(off_target_preds)) across samples.
    max_gap : float
        Maximum gap across all samples.
    per_sample_gaps : dict
        Dictionary with "gaps" array and "mean_gap" float.

    Notes
    -----
    Gap calculation:
        gap = predicted[target] - max(predicted[off_targets])

    A positive gap means the target cell type has higher predicted activity
    than all off-target cell types for that sequence.

    Examples
    --------
    >>> # Compute specificity for K562-targeted sequences (idx=0)
    >>> min_gap, max_gap, gaps = compute_specificity_metrics(
    ...     predicted=preds,  # shape (n, 3) for K562, HepG2, SKNSH
    ...     target_cell_type_idx=0
    ... )
    >>> print(f"MinGap: {min_gap:.3f}, MaxGap: {max_gap:.3f}")

    >>> # Compute all pairwise gaps
    >>> min_gap, max_gap, gaps = compute_specificity_metrics(predicted=preds)
    """
    predicted = np.asarray(predicted)

    if predicted.ndim == 1:
        # Single cell type - no specificity possible
        return 0.0, 0.0, {"gaps": np.zeros(len(predicted)), "mean_gap": 0.0}

    n_samples, n_types = predicted.shape

    if n_types < 2:
        return 0.0, 0.0, {"gaps": np.zeros(n_samples), "mean_gap": 0.0}

    if cell_types is None:
        cell_types = [f"type_{i}" for i in range(n_types)]

    if target_cell_type_idx is not None:
        # Compute gap relative to a specific target cell type
        if target_cell_type_idx < 0 or target_cell_type_idx >= n_types:
            raise ValueError(
                f"target_cell_type_idx {target_cell_type_idx} out of range [0, {n_types})"
            )

        # Target predictions
        target_preds = predicted[:, target_cell_type_idx]

        # Off-target predictions (max of other cell types)
        off_target_mask = np.ones(n_types, dtype=bool)
        off_target_mask[target_cell_type_idx] = False
        off_target_preds = predicted[:, off_target_mask]
        max_off_target = np.max(off_target_preds, axis=1)

        # Gap = target - max(off-targets)
        gaps = target_preds - max_off_target

    else:
        # Compute pairwise gaps for all cell types
        # For each sample, gap = max(predictions) - second_max(predictions)
        sorted_preds = np.sort(predicted, axis=1)
        gaps = sorted_preds[:, -1] - sorted_preds[:, -2]  # max - second_max

    # Handle NaN values
    valid_gaps = gaps[~np.isnan(gaps)]

    if len(valid_gaps) == 0:
        return float("nan"), float("nan"), {"gaps": gaps, "mean_gap": float("nan")}

    min_gap = float(np.min(valid_gaps))
    max_gap = float(np.max(valid_gaps))
    mean_gap = float(np.mean(valid_gaps))

    return min_gap, max_gap, {"gaps": gaps, "mean_gap": mean_gap}


# =============================================================================
# Classification Metrics
# =============================================================================


def compute_auroc_high_activity(
    predicted: ArrayLike,
    measured: ArrayLike,
    cell_types: Optional[List[str]] = None,
    percentile_threshold: float = 90.0,
) -> Dict[str, float]:
    """
    Compute AUROC for classifying high-activity sequences.

    This metric evaluates how well model predictions can identify sequences
    with high measured activity (e.g., top 10% by measured value).

    Parameters
    ----------
    predicted : array-like
        Model predictions. Shape: (n_samples,) or (n_samples, n_cell_types).
    measured : array-like
        Measured MPRA activity. Same shape as predicted.
    cell_types : list of str, optional
        Names of cell types.
    percentile_threshold : float, default 90.0
        Percentile threshold for defining "high activity" sequences.
        Default of 90 means top 10% are considered high activity.

    Returns
    -------
    dict
        AUROC values per cell type.

    Examples
    --------
    >>> auroc = compute_auroc_high_activity(
    ...     predicted=preds,
    ...     measured=activity,
    ...     cell_types=["K562", "HepG2", "SKNSH"],
    ...     percentile_threshold=90  # Top 10%
    ... )
    >>> print(f"K562 AUROC: {auroc['K562']:.3f}")
    """
    try:
        from sklearn.metrics import roc_auc_score
    except ImportError:
        # Return NaN if sklearn not available
        if cell_types is None:
            return {"activity": float("nan")}
        return {ct: float("nan") for ct in cell_types}

    predicted = np.asarray(predicted)
    measured = np.asarray(measured)

    if predicted.shape != measured.shape:
        raise ValueError(
            f"Shape mismatch: predicted {predicted.shape} vs measured {measured.shape}"
        )

    # Handle 1D case
    if predicted.ndim == 1:
        predicted = predicted.reshape(-1, 1)
        measured = measured.reshape(-1, 1)
        if cell_types is None:
            cell_types = ["activity"]

    if cell_types is None:
        cell_types = [f"type_{i}" for i in range(predicted.shape[1])]

    auroc_dict = {}

    for i, ct in enumerate(cell_types):
        pred_col = predicted[:, i]
        meas_col = measured[:, i]

        # Remove NaN values
        valid_mask = ~(np.isnan(pred_col) | np.isnan(meas_col))
        pred_valid = pred_col[valid_mask]
        meas_valid = meas_col[valid_mask]

        if len(pred_valid) < 10:
            auroc_dict[ct] = float("nan")
            continue

        # Define high-activity threshold
        threshold = np.percentile(meas_valid, percentile_threshold)

        # Binary labels: 1 if high activity, 0 otherwise
        labels = (meas_valid >= threshold).astype(int)

        # Check for class imbalance (need both classes)
        if len(np.unique(labels)) < 2:
            auroc_dict[ct] = float("nan")
            continue

        try:
            auroc = roc_auc_score(labels, pred_valid)
            auroc_dict[ct] = float(auroc)
        except Exception:
            auroc_dict[ct] = float("nan")

    return auroc_dict


# =============================================================================
# Combined Metrics Function
# =============================================================================


def compute_all_metrics(
    predicted: ArrayLike,
    measured: ArrayLike,
    cell_types: Optional[List[str]] = None,
    target_cell_type_idx: Optional[int] = None,
    high_activity_percentile: float = 90.0,
) -> MPRAMetrics:
    """
    Compute all MPRA evaluation metrics.

    This is the main entry point for evaluating model predictions against
    MPRA measurements. It computes correlation, specificity, and classification
    metrics.

    Parameters
    ----------
    predicted : array-like
        Model predictions. Shape: (n_samples,) for single cell type, or
        (n_samples, n_cell_types) for multiple cell types.
    measured : array-like
        Measured MPRA activity values. Must have same shape as predicted.
    cell_types : list of str, optional
        Names of cell types. If None, auto-generated names are used.
    target_cell_type_idx : int, optional
        Index of target cell type for specificity metrics. If None,
        computes pairwise specificity.
    high_activity_percentile : float, default 90.0
        Percentile threshold for high-activity classification.

    Returns
    -------
    MPRAMetrics
        Dataclass containing all computed metrics.

    Examples
    --------
    >>> # Evaluate model on test set
    >>> metrics = compute_all_metrics(
    ...     predicted=model.predict(test_sequences),
    ...     measured=test_activity,
    ...     cell_types=["K562", "HepG2", "SKNSH"]
    ... )
    >>> print(metrics.summary())

    >>> # Export to dictionary for logging
    >>> metrics_dict = metrics.to_dict()
    >>> import json
    >>> with open("metrics.json", "w") as f:
    ...     json.dump(metrics_dict, f, indent=2)
    """
    predicted = np.asarray(predicted)
    measured = np.asarray(measured)

    # Ensure consistent shapes
    if predicted.ndim == 1:
        predicted = predicted.reshape(-1, 1)
        measured = measured.reshape(-1, 1)

    if cell_types is None:
        n_types = predicted.shape[1]
        if n_types == 3:
            cell_types = ["K562", "HepG2", "SKNSH"]  # Default for Gosai data
        else:
            cell_types = [f"type_{i}" for i in range(n_types)]

    n_samples = len(predicted)

    # Compute correlation metrics
    pearson_r, spearman_rho, pearson_pval, spearman_pval = compute_correlation_metrics(
        predicted, measured, cell_types
    )

    # Compute specificity metrics
    min_gap, max_gap, _ = compute_specificity_metrics(
        predicted, target_cell_type_idx, cell_types
    )

    # Compute classification metrics
    auroc_high = compute_auroc_high_activity(
        predicted, measured, cell_types, high_activity_percentile
    )

    return MPRAMetrics(
        pearson_r=pearson_r,
        spearman_rho=spearman_rho,
        pearson_pvalue=pearson_pval,
        spearman_pvalue=spearman_pval,
        min_gap=min_gap,
        max_gap=max_gap,
        auroc_high_activity=auroc_high,
        n_samples=n_samples,
        cell_types=cell_types,
    )


# =============================================================================
# Command-Line Interface
# =============================================================================


def main():
    """Demo of MPRA metrics computation."""
    print("=" * 60)
    print("MPRA METRICS DEMO")
    print("=" * 60)

    # Generate synthetic data for demonstration
    np.random.seed(42)
    n_samples = 1000
    n_cell_types = 3
    cell_types = ["K562", "HepG2", "SKNSH"]

    # Simulated measured activity
    measured = np.random.randn(n_samples, n_cell_types)

    # Simulated predictions (correlated with measured + noise)
    noise_level = 0.3
    predicted = measured + np.random.randn(n_samples, n_cell_types) * noise_level

    print(f"\nSynthetic data: {n_samples} samples, {n_cell_types} cell types")
    print(f"Noise level: {noise_level}")
    print()

    # Compute all metrics
    metrics = compute_all_metrics(
        predicted=predicted,
        measured=measured,
        cell_types=cell_types,
    )

    # Print summary
    print(metrics.summary())

    # Also show dict format
    print("\nMetrics as dictionary (for JSON export):")
    metrics_dict = metrics.to_dict()
    for key, value in metrics_dict.items():
        if isinstance(value, float):
            print(f"  {key}: {value:.4f}")
        else:
            print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
