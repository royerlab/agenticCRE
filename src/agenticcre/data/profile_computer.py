"""
Profile Computer Module

Compute cell-type regulatory profiles from single-cell atlases.
Supports expression profiles (scRNA-seq) and accessibility profiles (scATAC-seq).

Example Usage:
    >>> from agenticcre.data.profile_computer import compute_expression_profiles
    >>> profiles = compute_expression_profiles(adata, groupby='celltype')
    >>> print(profiles.shape)  # (n_celltypes, n_genes)
"""

from typing import Dict, List, Optional, Tuple, Union

import anndata as ad
import numpy as np
import pandas as pd
from scipy import sparse, stats


def compute_expression_profiles(
    adata: ad.AnnData,
    groupby: str = "celltype",
    layer: Optional[str] = None,
    method: str = "mean",
    min_cells: int = 10,
    log_transform: bool = False,
) -> pd.DataFrame:
    """
    Compute cell-type expression profiles (pseudobulk).

    Args:
        adata: AnnData object with single-cell data
        groupby: Column in adata.obs to group by (e.g., 'celltype', 'stage')
        layer: Which layer to use (None for .X, or name of layer in .layers)
        method: Aggregation method ('mean', 'median', 'sum')
        min_cells: Minimum cells required per group
        log_transform: If True, log1p transform before aggregation

    Returns:
        DataFrame with shape (n_groups, n_genes)
        Index: cell type names
        Columns: gene names

    Example:
        >>> profiles = compute_expression_profiles(adata, groupby='celltype')
        >>> muscle_profile = profiles.loc['muscle']
        >>> top_genes = muscle_profile.nlargest(20)
    """
    if groupby not in adata.obs.columns:
        raise ValueError(f"Column '{groupby}' not found in adata.obs")

    # Get expression matrix
    if layer is None:
        X = adata.X
    else:
        if layer not in adata.layers:
            raise ValueError(f"Layer '{layer}' not found in adata.layers")
        X = adata.layers[layer]

    # Convert to dense if sparse (for easier computation)
    if sparse.issparse(X):
        X = X.toarray()

    # Log transform if requested
    if log_transform:
        X = np.log1p(X)

    # Get groups
    groups = adata.obs[groupby]
    unique_groups = groups.unique()

    # Filter groups with too few cells
    group_counts = groups.value_counts()
    valid_groups = group_counts[group_counts >= min_cells].index
    n_filtered = len(unique_groups) - len(valid_groups)

    if n_filtered > 0:
        print(f"⚠ Filtered {n_filtered} groups with < {min_cells} cells")

    # Compute profiles
    profiles = []
    group_names = []

    for group in valid_groups:
        mask = groups == group
        X_group = X[mask, :]

        if method == "mean":
            profile = X_group.mean(axis=0)
        elif method == "median":
            profile = np.median(X_group, axis=0)
        elif method == "sum":
            profile = X_group.sum(axis=0)
        else:
            raise ValueError(f"Unknown method: {method}")

        profiles.append(profile)
        group_names.append(group)

    # Create DataFrame
    profiles_df = pd.DataFrame(
        np.array(profiles), index=group_names, columns=adata.var_names
    )

    print(
        f"✓ Computed {method} expression profiles: "
        f"{len(group_names)} groups × {adata.n_vars} genes"
    )

    return profiles_df


def compute_temporal_profiles(
    adata: ad.AnnData,
    celltype: str,
    celltype_col: str = "celltype",
    stage_col: str = "stage",
    layer: Optional[str] = None,
    method: str = "mean",
) -> pd.DataFrame:
    """
    Compute temporal expression profiles for a specific cell type.

    Args:
        adata: AnnData object
        celltype: Cell type to compute profiles for
        celltype_col: Column containing cell type annotations
        stage_col: Column containing stage annotations
        layer: Which layer to use (None for .X)
        method: Aggregation method ('mean', 'median')

    Returns:
        DataFrame with shape (n_stages, n_genes)
        Index: stage names (sorted chronologically if possible)
        Columns: gene names

    Example:
        >>> muscle_temporal = compute_temporal_profiles(adata, 'muscle')
        >>> # Plot gene expression across time
        >>> import matplotlib.pyplot as plt
        >>> plt.plot(muscle_temporal['myod1'])
    """
    # Filter to cell type
    mask = adata.obs[celltype_col] == celltype
    adata_ct = adata[mask].copy()

    if adata_ct.n_obs == 0:
        raise ValueError(f"No cells found for cell type: {celltype}")

    # Compute profiles for each stage
    profiles = compute_expression_profiles(
        adata_ct, groupby=stage_col, layer=layer, method=method
    )

    print(f"✓ Computed temporal profiles for '{celltype}': {len(profiles)} stages")

    return profiles


def compute_pairwise_profiles(
    adata: ad.AnnData,
    groupby: str = "celltype",
    stage: Optional[str] = None,
    stage_col: str = "stage",
    **kwargs,
) -> pd.DataFrame:
    """
    Compute cell-type profiles at a specific developmental stage.

    Args:
        adata: AnnData object
        groupby: Column to group by (e.g., 'celltype')
        stage: Specific stage to filter (None for all stages)
        stage_col: Column containing stage annotations
        **kwargs: Additional arguments passed to compute_expression_profiles

    Returns:
        DataFrame with expression profiles

    Example:
        >>> # Get cell-type profiles at 10-12hpf stage
        >>> profiles = compute_pairwise_profiles(adata, stage='10-12hpf')
    """
    if stage is not None:
        if stage_col not in adata.obs.columns:
            raise ValueError(f"Stage column '{stage_col}' not found")

        mask = adata.obs[stage_col] == stage
        adata_stage = adata[mask].copy()

        if adata_stage.n_obs == 0:
            raise ValueError(f"No cells found for stage: {stage}")

        print(f"Filtering to stage '{stage}': {adata_stage.n_obs} cells")
        return compute_expression_profiles(adata_stage, groupby=groupby, **kwargs)
    else:
        return compute_expression_profiles(adata, groupby=groupby, **kwargs)


def compute_differential_genes(
    adata: ad.AnnData,
    target_celltype: str,
    background_celltypes: Optional[List[str]] = None,
    celltype_col: str = "celltype",
    method: str = "wilcoxon",
    n_top_genes: int = 100,
    min_fold_change: float = 1.5,
) -> pd.DataFrame:
    """
    Identify genes differentially expressed in target cell type.

    Args:
        adata: AnnData object
        target_celltype: Cell type to find markers for
        background_celltypes: Cell types to compare against (None for all others)
        celltype_col: Column containing cell type annotations
        method: Statistical test ('wilcoxon', 't-test', 'logreg')
        n_top_genes: Number of top genes to return
        min_fold_change: Minimum fold change threshold

    Returns:
        DataFrame with differential genes and statistics
        Columns: gene, log_fold_change, pval, pval_adj

    Example:
        >>> muscle_markers = compute_differential_genes(adata, 'muscle', n_top_genes=50)
        >>> print(muscle_markers.head())

    Note:
        For robust differential expression, consider using scanpy.tl.rank_genes_groups
        or specialized tools like pyDESeq2, MAST
    """
    try:
        import scanpy as sc
    except ImportError:
        raise ImportError("scanpy required for DE analysis. Install with: pip install scanpy")

    # Filter to relevant cell types
    if background_celltypes is not None:
        mask = adata.obs[celltype_col].isin([target_celltype] + background_celltypes)
        adata_subset = adata[mask].copy()
    else:
        adata_subset = adata.copy()

    # Run differential expression
    sc.tl.rank_genes_groups(
        adata_subset,
        groupby=celltype_col,
        groups=[target_celltype],
        reference="rest",
        method=method,
        n_genes=n_top_genes,
    )

    # Extract results
    de_results = sc.get.rank_genes_groups_df(adata_subset, group=target_celltype)

    # Filter by fold change
    de_results = de_results[de_results["logfoldchanges"] >= np.log2(min_fold_change)]

    print(
        f"✓ Found {len(de_results)} differential genes for '{target_celltype}' "
        f"(fold change ≥ {min_fold_change})"
    )

    return de_results


def compute_profile_statistics(
    profiles: pd.DataFrame,
) -> Dict[str, pd.Series]:
    """
    Compute statistics for expression profiles.

    Args:
        profiles: DataFrame with expression profiles (groups × genes)

    Returns:
        Dictionary with statistics:
        - 'mean': Mean expression per gene across all groups
        - 'std': Standard deviation per gene
        - 'cv': Coefficient of variation (std/mean)
        - 'dispersion': Variance-to-mean ratio

    Example:
        >>> stats = compute_profile_statistics(profiles)
        >>> highly_variable = stats['cv'].nlargest(100)
    """
    stats_dict = {}

    # Basic statistics
    stats_dict["mean"] = profiles.mean(axis=0)
    stats_dict["std"] = profiles.std(axis=0)

    # Coefficient of variation (normalized variability)
    with np.errstate(divide="ignore", invalid="ignore"):
        stats_dict["cv"] = stats_dict["std"] / stats_dict["mean"]
        stats_dict["cv"].replace([np.inf, -np.inf], np.nan, inplace=True)

    # Dispersion (variance-to-mean ratio)
    variance = profiles.var(axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        stats_dict["dispersion"] = variance / stats_dict["mean"]
        stats_dict["dispersion"].replace([np.inf, -np.inf], np.nan, inplace=True)

    return stats_dict


def normalize_profiles(
    profiles: pd.DataFrame,
    method: str = "zscore",
) -> pd.DataFrame:
    """
    Normalize expression profiles across genes or groups.

    Args:
        profiles: DataFrame with expression profiles (groups × genes)
        method: Normalization method:
            - 'zscore': Z-score normalization (mean=0, std=1) per gene
            - 'minmax': Min-max scaling [0, 1] per gene
            - 'log1p': Log1p transform
            - 'quantile': Quantile normalization across genes

    Returns:
        Normalized profiles DataFrame

    Example:
        >>> profiles_norm = normalize_profiles(profiles, method='zscore')
    """
    if method == "zscore":
        # Z-score per gene (across cell types)
        normalized = profiles.apply(lambda x: (x - x.mean()) / x.std(), axis=0)

    elif method == "minmax":
        # Min-max per gene [0, 1]
        normalized = profiles.apply(
            lambda x: (x - x.min()) / (x.max() - x.min()), axis=0
        )

    elif method == "log1p":
        # Log1p transform
        normalized = np.log1p(profiles)

    elif method == "quantile":
        # Quantile normalization
        rank_mean = profiles.stack().groupby(
            profiles.rank(method="first").stack().astype(int)
        ).mean()
        normalized = profiles.rank(method="min").stack().astype(int).map(rank_mean).unstack()

    else:
        raise ValueError(f"Unknown normalization method: {method}")

    print(f"✓ Normalized profiles using '{method}' method")

    return normalized


def save_profiles(
    profiles: pd.DataFrame,
    path: str,
    format: str = "csv",
) -> None:
    """
    Save profiles to file.

    Args:
        profiles: DataFrame with expression profiles
        path: Output file path
        format: File format ('csv', 'tsv', 'parquet', 'h5')

    Example:
        >>> save_profiles(profiles, 'data/profiles/celltype_profiles.csv')
    """
    from pathlib import Path

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if format == "csv":
        profiles.to_csv(path)
    elif format == "tsv":
        profiles.to_csv(path, sep="\t")
    elif format == "parquet":
        profiles.to_parquet(path)
    elif format == "h5":
        profiles.to_hdf(path, key="profiles", mode="w")
    else:
        raise ValueError(f"Unknown format: {format}")

    print(f"✓ Saved profiles to {path}")


def load_profiles(
    path: str,
    format: str = "csv",
) -> pd.DataFrame:
    """
    Load profiles from file.

    Args:
        path: Input file path
        format: File format ('csv', 'tsv', 'parquet', 'h5')

    Returns:
        DataFrame with expression profiles

    Example:
        >>> profiles = load_profiles('data/profiles/celltype_profiles.csv')
    """
    from pathlib import Path

    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Profile file not found: {path}")

    if format == "csv":
        profiles = pd.read_csv(path, index_col=0)
    elif format == "tsv":
        profiles = pd.read_csv(path, sep="\t", index_col=0)
    elif format == "parquet":
        profiles = pd.read_parquet(path)
    elif format == "h5":
        profiles = pd.read_hdf(path, key="profiles")
    else:
        raise ValueError(f"Unknown format: {format}")

    print(f"✓ Loaded profiles from {path}: {profiles.shape}")

    return profiles


def compute_accessibility_profiles(
    adata: ad.AnnData,
    groupby: str = "celltype",
    method: str = "mean",
    min_cells: int = 10,
) -> pd.DataFrame:
    """
    Compute cell-type accessibility profiles from scATAC-seq data.

    Args:
        adata: AnnData object with scATAC-seq peak counts
        groupby: Column in adata.obs to group by
        method: Aggregation method ('mean', 'median', 'sum')
        min_cells: Minimum cells required per group

    Returns:
        DataFrame with shape (n_groups, n_peaks)
        Index: cell type names
        Columns: peak names

    Example:
        >>> atac_profiles = compute_accessibility_profiles(atac_adata)
        >>> muscle_peaks = atac_profiles.loc['muscle']

    Note:
        This is similar to compute_expression_profiles but specialized for ATAC-seq.
        Peak accessibility is typically binary or count-based.
    """
    # Use the same logic as expression profiles
    profiles = compute_expression_profiles(
        adata, groupby=groupby, method=method, min_cells=min_cells, log_transform=False
    )

    print(f"✓ Computed accessibility profiles: {profiles.shape}")

    return profiles


def validate_profiles(
    profiles: pd.DataFrame,
    expected_patterns: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, bool]:
    """
    Validate that profiles have expected biological patterns.

    Args:
        profiles: DataFrame with expression profiles (groups × genes)
        expected_patterns: Dictionary mapping cell types to expected marker genes
            Example: {'muscle': ['myod1', 'myog'], 'neuron': ['elavl3', 'elavl4']}

    Returns:
        Dictionary with validation results

    Example:
        >>> patterns = {'muscle': ['myod1', 'myog']}
        >>> results = validate_profiles(profiles, expected_patterns=patterns)
        >>> if results['muscle_markers_high']:
        ...     print("Muscle markers are highly expressed in muscle cells ✓")
    """
    results = {}

    # Check for NaN values
    results["no_nan"] = not profiles.isnull().any().any()
    if not results["no_nan"]:
        print("⚠ Warning: Profiles contain NaN values")

    # Check for negative values (shouldn't happen with counts)
    results["no_negative"] = (profiles >= 0).all().all()
    if not results["no_negative"]:
        print("⚠ Warning: Profiles contain negative values")

    # Check expected patterns if provided
    if expected_patterns:
        for celltype, markers in expected_patterns.items():
            if celltype not in profiles.index:
                results[f"{celltype}_present"] = False
                print(f"⚠ Warning: Cell type '{celltype}' not found in profiles")
                continue

            results[f"{celltype}_present"] = True

            # Check if markers are in profiles
            available_markers = [m for m in markers if m in profiles.columns]
            if len(available_markers) == 0:
                results[f"{celltype}_markers_found"] = False
                print(f"⚠ Warning: No markers found for '{celltype}'")
                continue

            results[f"{celltype}_markers_found"] = True

            # Check if markers are highly expressed in target cell type
            celltype_expr = profiles.loc[celltype, available_markers]
            other_celltypes = [ct for ct in profiles.index if ct != celltype]
            other_expr = profiles.loc[other_celltypes, available_markers].mean(axis=0)

            # Markers should be higher in target cell type
            fold_changes = celltype_expr / (other_expr + 1e-6)
            results[f"{celltype}_markers_high"] = (fold_changes > 1.5).mean() > 0.5

            if results[f"{celltype}_markers_high"]:
                print(f"✓ {celltype} markers are enriched")
            else:
                print(f"⚠ Warning: {celltype} markers not enriched")

    return results
