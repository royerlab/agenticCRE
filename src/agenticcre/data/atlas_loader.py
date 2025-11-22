"""
Atlas Loader Module

Functions for loading, validating, and filtering single-cell atlases.
Supports both scRNA-seq (AnnData) and scATAC-seq data.

Example Usage:
    >>> from agenticcre.data.atlas_loader import load_atlas, validate_atlas
    >>> adata = load_atlas('path/to/zebrahub.h5ad')
    >>> validate_atlas(adata, organism='zebrafish')
    >>> adata_filtered = filter_by_stage(adata, stage='10-12hpf')
"""

from pathlib import Path
from typing import Dict, List, Optional, Union

import anndata as ad
import numpy as np
import pandas as pd
from scipy import sparse


class AtlasValidationError(Exception):
    """Raised when atlas validation fails."""

    pass


def load_atlas(
    path: Union[str, Path],
    backed: bool = False,
    **kwargs,
) -> ad.AnnData:
    """
    Load single-cell atlas from H5AD file.

    Args:
        path: Path to .h5ad file
        backed: If True, load in backed mode for large files (slower but memory-efficient)
        **kwargs: Additional arguments passed to anndata.read_h5ad()

    Returns:
        AnnData object containing single-cell data

    Raises:
        FileNotFoundError: If path does not exist
        ValueError: If file is not valid H5AD format

    Example:
        >>> adata = load_atlas('/data/zebrahub.h5ad')
        >>> print(f"Loaded {adata.n_obs} cells, {adata.n_vars} genes")
    """
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Atlas file not found: {path}")

    if not path.suffix == ".h5ad":
        raise ValueError(f"Expected .h5ad file, got: {path.suffix}")

    try:
        if backed:
            adata = ad.read_h5ad(path, backed="r", **kwargs)
        else:
            adata = ad.read_h5ad(path, **kwargs)
    except Exception as e:
        raise ValueError(f"Failed to load atlas from {path}: {e}")

    print(f"✓ Loaded atlas: {adata.n_obs} cells × {adata.n_vars} features")
    if "celltype" in adata.obs.columns:
        n_celltypes = adata.obs["celltype"].nunique()
        print(f"  Cell types: {n_celltypes}")
    if "stage" in adata.obs.columns:
        stages = adata.obs["stage"].unique()
        print(f"  Stages: {len(stages)}")

    return adata


def validate_atlas(
    adata: ad.AnnData,
    organism: Optional[str] = None,
    required_obs: Optional[List[str]] = None,
    required_var: Optional[List[str]] = None,
    min_cells: int = 100,
    min_genes: int = 500,
) -> Dict[str, bool]:
    """
    Validate that atlas has expected structure and metadata.

    Args:
        adata: AnnData object to validate
        organism: Expected organism (e.g., 'zebrafish', 'human')
        required_obs: Required columns in adata.obs
        required_var: Required columns in adata.var
        min_cells: Minimum number of cells expected
        min_genes: Minimum number of genes expected

    Returns:
        Dictionary with validation results for each check

    Raises:
        AtlasValidationError: If critical validation checks fail

    Example:
        >>> results = validate_atlas(adata, organism='zebrafish',
        ...                          required_obs=['celltype', 'stage'])
        >>> if not all(results.values()):
        ...     print("Validation warnings detected")
    """
    results = {}

    # Check basic structure
    results["has_cells"] = adata.n_obs >= min_cells
    results["has_genes"] = adata.n_vars >= min_genes

    if not results["has_cells"]:
        raise AtlasValidationError(
            f"Too few cells: {adata.n_obs} < {min_cells}"
        )

    if not results["has_genes"]:
        raise AtlasValidationError(
            f"Too few genes: {adata.n_vars} < {min_genes}"
        )

    # Check expression matrix
    if adata.X is None:
        raise AtlasValidationError("Expression matrix (adata.X) is None")

    results["has_counts"] = True

    # Check if counts are sparse (common for scRNA-seq)
    results["is_sparse"] = sparse.issparse(adata.X)

    # Check for required observation metadata
    if required_obs is None:
        required_obs = ["celltype"]  # Minimum requirement

    for col in required_obs:
        results[f"has_obs_{col}"] = col in adata.obs.columns
        if not results[f"has_obs_{col}"]:
            print(f"⚠ Warning: Missing required obs column: {col}")

    # Check for required variable metadata
    if required_var:
        for col in required_var:
            results[f"has_var_{col}"] = col in adata.var.columns
            if not results[f"has_var_{col}"]:
                print(f"⚠ Warning: Missing required var column: {col}")

    # Check organism if specified
    if organism:
        if "organism" in adata.uns:
            results["correct_organism"] = adata.uns["organism"].lower() == organism.lower()
            if not results["correct_organism"]:
                print(
                    f"⚠ Warning: Expected organism '{organism}', "
                    f"found '{adata.uns['organism']}'"
                )
        else:
            results["correct_organism"] = None
            print("ℹ No organism metadata found in adata.uns")

    # Summary
    n_passed = sum(1 for v in results.values() if v is True)
    n_total = len([v for v in results.values() if v is not None])
    print(f"\n✓ Validation: {n_passed}/{n_total} checks passed")

    return results


def filter_by_celltype(
    adata: ad.AnnData,
    celltypes: Union[str, List[str]],
    celltype_col: str = "celltype",
    copy: bool = True,
) -> ad.AnnData:
    """
    Filter atlas to specific cell type(s).

    Args:
        adata: AnnData object
        celltypes: Cell type name(s) to keep
        celltype_col: Column in adata.obs containing cell type annotations
        copy: If True, return copy; if False, modify in place

    Returns:
        Filtered AnnData object

    Example:
        >>> muscle_adata = filter_by_celltype(adata, ['muscle', 'somite'])
        >>> print(f"Filtered to {muscle_adata.n_obs} muscle cells")
    """
    if celltype_col not in adata.obs.columns:
        raise ValueError(f"Cell type column '{celltype_col}' not found in adata.obs")

    if isinstance(celltypes, str):
        celltypes = [celltypes]

    # Case-insensitive matching
    mask = adata.obs[celltype_col].str.lower().isin([ct.lower() for ct in celltypes])
    n_cells = mask.sum()

    if n_cells == 0:
        available = adata.obs[celltype_col].unique()
        raise ValueError(
            f"No cells found for cell type(s) {celltypes}. "
            f"Available: {list(available)}"
        )

    if copy:
        adata_filtered = adata[mask].copy()
    else:
        adata_filtered = adata[mask]

    print(f"✓ Filtered to {n_cells} cells of type(s): {celltypes}")

    return adata_filtered


def filter_by_stage(
    adata: ad.AnnData,
    stage: Union[str, List[str]],
    stage_col: str = "stage",
    copy: bool = True,
) -> ad.AnnData:
    """
    Filter atlas to specific developmental stage(s).

    Args:
        adata: AnnData object
        stage: Stage name(s) to keep (e.g., '10-12hpf', '24hpf')
        stage_col: Column in adata.obs containing stage annotations
        copy: If True, return copy; if False, modify in place

    Returns:
        Filtered AnnData object

    Example:
        >>> early_adata = filter_by_stage(adata, '10-12hpf')
        >>> print(f"Filtered to {early_adata.n_obs} cells at 10-12hpf")
    """
    if stage_col not in adata.obs.columns:
        raise ValueError(f"Stage column '{stage_col}' not found in adata.obs")

    if isinstance(stage, str):
        stage = [stage]

    mask = adata.obs[stage_col].isin(stage)
    n_cells = mask.sum()

    if n_cells == 0:
        available = adata.obs[stage_col].unique()
        raise ValueError(
            f"No cells found for stage(s) {stage}. " f"Available: {list(available)}"
        )

    if copy:
        adata_filtered = adata[mask].copy()
    else:
        adata_filtered = adata[mask]

    print(f"✓ Filtered to {n_cells} cells at stage(s): {stage}")

    return adata_filtered


def filter_by_tissue(
    adata: ad.AnnData,
    tissue: Union[str, List[str]],
    tissue_col: str = "tissue",
    copy: bool = True,
) -> ad.AnnData:
    """
    Filter atlas to specific tissue(s).

    Args:
        adata: AnnData object
        tissue: Tissue name(s) to keep
        tissue_col: Column in adata.obs containing tissue annotations
        copy: If True, return copy; if False, modify in place

    Returns:
        Filtered AnnData object

    Example:
        >>> brain_adata = filter_by_tissue(adata, 'brain')
    """
    if tissue_col not in adata.obs.columns:
        raise ValueError(f"Tissue column '{tissue_col}' not found in adata.obs")

    if isinstance(tissue, str):
        tissue = [tissue]

    mask = adata.obs[tissue_col].isin(tissue)
    n_cells = mask.sum()

    if n_cells == 0:
        available = adata.obs[tissue_col].unique()
        raise ValueError(
            f"No cells found for tissue(s) {tissue}. " f"Available: {list(available)}"
        )

    if copy:
        adata_filtered = adata[mask].copy()
    else:
        adata_filtered = adata[mask]

    print(f"✓ Filtered to {n_cells} cells in tissue(s): {tissue}")

    return adata_filtered


def get_metadata_summary(adata: ad.AnnData) -> Dict[str, pd.DataFrame]:
    """
    Get summary statistics of atlas metadata.

    Args:
        adata: AnnData object

    Returns:
        Dictionary with summary DataFrames for each metadata column

    Example:
        >>> summary = get_metadata_summary(adata)
        >>> print(summary['celltype'])
        >>> print(summary['stage'])
    """
    summary = {}

    # Common metadata columns
    metadata_cols = ["celltype", "stage", "tissue", "batch"]

    for col in metadata_cols:
        if col in adata.obs.columns:
            value_counts = adata.obs[col].value_counts().sort_values(ascending=False)
            summary[col] = pd.DataFrame(
                {"count": value_counts, "percentage": value_counts / len(adata.obs) * 100}
            )

    return summary


def subset_highly_variable_genes(
    adata: ad.AnnData,
    n_top_genes: int = 2000,
    flavor: str = "seurat",
    copy: bool = True,
) -> ad.AnnData:
    """
    Subset atlas to highly variable genes for downstream analysis.

    Args:
        adata: AnnData object
        n_top_genes: Number of highly variable genes to select
        flavor: Method for HVG selection ('seurat', 'cell_ranger', 'seurat_v3')
        copy: If True, return copy; if False, modify in place

    Returns:
        AnnData object with only highly variable genes

    Example:
        >>> adata_hvg = subset_highly_variable_genes(adata, n_top_genes=2000)
        >>> print(f"Subset to {adata_hvg.n_vars} highly variable genes")

    Note:
        Requires scanpy to be installed and will run scanpy.pp.highly_variable_genes
    """
    try:
        import scanpy as sc
    except ImportError:
        raise ImportError("scanpy is required for HVG selection. Install with: pip install scanpy")

    if copy:
        adata_hvg = adata.copy()
    else:
        adata_hvg = adata

    # Compute highly variable genes if not already done
    if "highly_variable" not in adata_hvg.var.columns:
        sc.pp.highly_variable_genes(
            adata_hvg, n_top_genes=n_top_genes, flavor=flavor, subset=False
        )

    # Subset to highly variable genes
    adata_hvg = adata_hvg[:, adata_hvg.var.highly_variable].copy()

    print(f"✓ Subset to {adata_hvg.n_vars} highly variable genes")

    return adata_hvg


def save_atlas(
    adata: ad.AnnData,
    path: Union[str, Path],
    compression: str = "gzip",
) -> None:
    """
    Save AnnData object to H5AD file.

    Args:
        adata: AnnData object to save
        path: Output path for .h5ad file
        compression: Compression method ('gzip', 'lzf', or None)

    Example:
        >>> save_atlas(adata_filtered, 'data/processed/muscle_atlas.h5ad')
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    adata.write_h5ad(path, compression=compression)
    print(f"✓ Saved atlas to {path}")
