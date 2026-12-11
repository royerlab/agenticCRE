"""
Similarity Computer Module

Compute pairwise cell-type similarities from expression and accessibility profiles.
These similarities drive the spatiotemporal loss function for sequence design.

Key Concept:
    Cell types with high similarity (e.g., muscle-somite) should have lower off-target
    penalties than dissimilar cell types (e.g., muscle-neuron).

Example Usage:
    >>> from agenticcre.similarity.similarity_computer import CellTypeSimilarityComputer
    >>> computer = CellTypeSimilarityComputer(expression_profiles)
    >>> similarity = computer.compute_expression_similarity(method='correlation')
    >>> # Validate biological expectations
    >>> assert similarity.loc['muscle', 'somite'] > similarity.loc['muscle', 'neuron']
"""

from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from scipy.cluster import hierarchy
from scipy.spatial.distance import pdist, squareform


class CellTypeSimilarityComputer:
    """
    Compute and manage cell-type similarity matrices.

    Supports multiple modalities:
    - Expression similarity (scRNA-seq)
    - Accessibility similarity (scATAC-seq)
    - TF binding site similarity
    - Multi-modal integration

    Attributes:
        expression_profiles: DataFrame (n_celltypes × n_genes)
        atac_profiles: Optional DataFrame (n_celltypes × n_peaks)
        tf_motifs: Optional dict of TF motif enrichment
        similarity_matrices: Dict storing computed similarities
    """

    def __init__(
        self,
        expression_profiles: pd.DataFrame,
        atac_profiles: Optional[pd.DataFrame] = None,
        tf_motifs: Optional[Dict] = None,
    ):
        """
        Initialize similarity computer.

        Args:
            expression_profiles: Cell-type expression profiles from profile_computer.py
                Shape: (n_celltypes, n_genes)
            atac_profiles: Optional scATAC-seq profiles (n_celltypes, n_peaks)
            tf_motifs: Optional TF motif enrichment data
        """
        self.expression_profiles = expression_profiles
        self.atac_profiles = atac_profiles
        self.tf_motifs = tf_motifs
        self.similarity_matrices = {}

        # Store cell types
        self.celltypes = list(expression_profiles.index)

        print(f"Initialized CellTypeSimilarityComputer:")
        print(f"  Cell types: {len(self.celltypes)}")
        print(f"  Genes: {expression_profiles.shape[1]}")
        if atac_profiles is not None:
            print(f"  ATAC peaks: {atac_profiles.shape[1]}")

    def compute_expression_similarity(
        self,
        method: str = "correlation",
        subset_genes: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        """
        Compute pairwise cell-type similarity from expression profiles.

        Args:
            method: Similarity metric
                - 'correlation' (Pearson): Linear relationship, default
                - 'spearman': Rank-based, robust to outliers
                - 'cosine': Angle between vectors, ignores magnitude
                - 'euclidean': Distance-based (converted to similarity)
            subset_genes: Optional list of genes to use (e.g., highly variable)

        Returns:
            Symmetric similarity matrix (n_celltypes × n_celltypes)
            Values in [0, 1] for most methods, [-1, 1] for correlation

        Example:
            >>> sim = computer.compute_expression_similarity(method='correlation')
            >>> muscle_somite_sim = sim.loc['muscle', 'somite']
            >>> print(f"Muscle-somite similarity: {muscle_somite_sim:.3f}")
        """
        # Subset genes if requested
        if subset_genes is not None:
            profiles = self.expression_profiles[subset_genes]
            print(f"Using {len(subset_genes)} genes for similarity computation")
        else:
            profiles = self.expression_profiles

        # Compute similarity based on method
        if method == "correlation":
            # Pearson correlation
            similarity = profiles.T.corr(method="pearson")

        elif method == "spearman":
            # Spearman rank correlation
            similarity = profiles.T.corr(method="spearman")

        elif method == "cosine":
            # Cosine similarity
            from sklearn.metrics.pairwise import cosine_similarity

            similarity = cosine_similarity(profiles)
            similarity = pd.DataFrame(
                similarity, index=profiles.index, columns=profiles.index
            )

        elif method == "euclidean":
            # Euclidean distance → similarity
            distances = pdist(profiles.values, metric="euclidean")
            distance_matrix = squareform(distances)

            # Convert distance to similarity: sim = 1 / (1 + dist)
            similarity = 1.0 / (1.0 + distance_matrix)
            similarity = pd.DataFrame(
                similarity, index=profiles.index, columns=profiles.index
            )

        else:
            raise ValueError(
                f"Unknown method: {method}. "
                f"Choose from: correlation, spearman, cosine, euclidean"
            )

        # Store result
        self.similarity_matrices[f"expression_{method}"] = similarity

        print(f"✓ Computed expression similarity using '{method}' method")
        print(f"  Matrix shape: {similarity.shape}")
        print(f"  Range: [{similarity.min().min():.3f}, {similarity.max().max():.3f}]")
        print(
            f"  Mean off-diagonal: {self._get_offdiagonal_mean(similarity):.3f}"
        )

        return similarity

    def compute_accessibility_similarity(
        self,
        method: str = "jaccard",
    ) -> pd.DataFrame:
        """
        Compute pairwise cell-type similarity from scATAC-seq profiles.

        Args:
            method: Similarity metric
                - 'jaccard': Jaccard index for binary peak accessibility
                - 'cosine': Cosine similarity on accessibility values
                - 'correlation': Pearson correlation

        Returns:
            Symmetric similarity matrix (n_celltypes × n_celltypes)

        Raises:
            ValueError: If ATAC profiles not provided

        Example:
            >>> sim = computer.compute_accessibility_similarity(method='jaccard')
        """
        if self.atac_profiles is None:
            raise ValueError(
                "ATAC profiles not provided. "
                "Initialize with atac_profiles parameter."
            )

        profiles = self.atac_profiles

        if method == "jaccard":
            # Jaccard index: intersection / union
            # Binarize peaks (accessible vs not accessible)
            binary_profiles = (profiles > profiles.median()).astype(int)

            n = len(binary_profiles)
            similarity = np.zeros((n, n))

            for i in range(n):
                for j in range(n):
                    intersection = (
                        binary_profiles.iloc[i] & binary_profiles.iloc[j]
                    ).sum()
                    union = (
                        binary_profiles.iloc[i] | binary_profiles.iloc[j]
                    ).sum()
                    similarity[i, j] = intersection / union if union > 0 else 0

            similarity = pd.DataFrame(
                similarity, index=profiles.index, columns=profiles.index
            )

        elif method == "cosine":
            from sklearn.metrics.pairwise import cosine_similarity

            similarity = cosine_similarity(profiles)
            similarity = pd.DataFrame(
                similarity, index=profiles.index, columns=profiles.index
            )

        elif method == "correlation":
            similarity = profiles.T.corr(method="pearson")

        else:
            raise ValueError(
                f"Unknown method: {method}. Choose from: jaccard, cosine, correlation"
            )

        # Store result
        self.similarity_matrices[f"atac_{method}"] = similarity

        print(f"✓ Computed ATAC similarity using '{method}' method")
        print(f"  Matrix shape: {similarity.shape}")
        print(f"  Range: [{similarity.min().min():.3f}, {similarity.max().max():.3f}]")

        return similarity

    def compute_tfbs_similarity(
        self,
        tf_list: Optional[List[str]] = None,
    ) -> pd.DataFrame:
        """
        Compute cell-type similarity based on TF binding site composition.

        Args:
            tf_list: Optional list of TFs to consider. If None, use all available.

        Returns:
            Similarity matrix based on TF binding patterns

        Note:
            This is a placeholder for future TF motif analysis.
            Requires TF motif enrichment data for each cell type.
        """
        if self.tf_motifs is None:
            raise ValueError(
                "TF motif data not provided. "
                "Initialize with tf_motifs parameter."
            )

        # TODO: Implement TF motif-based similarity
        # This would involve:
        # 1. Compute TF motif enrichment for each cell type
        # 2. Compare TF motif profiles (correlation or cosine similarity)
        # 3. Weight by TF importance (e.g., known regulators)

        raise NotImplementedError(
            "TF binding site similarity not yet implemented. "
            "Will be added in future version with motif analysis."
        )

    def compute_multimodal_similarity(
        self,
        modalities: Optional[List[str]] = None,
        weights: Optional[List[float]] = None,
        normalize: bool = True,
    ) -> pd.DataFrame:
        """
        Combine multiple similarity modalities with learned weights.

        Args:
            modalities: List of modality keys to combine
                Example: ['expression_correlation', 'atac_jaccard']
                If None, uses all available modalities
            weights: Weights for each modality (must sum to 1.0)
                If None, uses equal weights
            normalize: If True, normalize each similarity to [0, 1] before combining

        Returns:
            Integrated similarity matrix

        Example:
            >>> # Compute individual similarities
            >>> computer.compute_expression_similarity()
            >>> computer.compute_accessibility_similarity()
            >>> # Combine with custom weights
            >>> multimodal = computer.compute_multimodal_similarity(
            ...     modalities=['expression_correlation', 'atac_jaccard'],
            ...     weights=[0.6, 0.4]
            ... )
        """
        # Determine which modalities to use
        if modalities is None:
            modalities = list(self.similarity_matrices.keys())

        if len(modalities) == 0:
            raise ValueError(
                "No similarity matrices computed yet. "
                "Run compute_expression_similarity() or "
                "compute_accessibility_similarity() first."
            )

        # Check all modalities exist
        for mod in modalities:
            if mod not in self.similarity_matrices:
                raise ValueError(
                    f"Modality '{mod}' not found. "
                    f"Available: {list(self.similarity_matrices.keys())}"
                )

        # Set default weights if not provided
        if weights is None:
            weights = [1.0 / len(modalities)] * len(modalities)
        else:
            if len(weights) != len(modalities):
                raise ValueError(
                    f"Number of weights ({len(weights)}) must match "
                    f"number of modalities ({len(modalities)})"
                )
            if not np.isclose(sum(weights), 1.0):
                raise ValueError(f"Weights must sum to 1.0, got {sum(weights)}")

        # Normalize similarities to [0, 1] if requested
        normalized_matrices = []
        for mod in modalities:
            sim = self.similarity_matrices[mod].copy()

            if normalize:
                # Min-max normalization to [0, 1]
                min_val = sim.min().min()
                max_val = sim.max().max()

                if max_val > min_val:
                    sim = (sim - min_val) / (max_val - min_val)

            normalized_matrices.append(sim)

        # Weighted combination
        multimodal_sim = sum(
            w * sim for w, sim in zip(weights, normalized_matrices)
        )

        # Store result
        modality_str = "+".join(modalities)
        self.similarity_matrices[f"multimodal_{modality_str}"] = multimodal_sim

        print(f"✓ Computed multimodal similarity:")
        print(f"  Modalities: {modalities}")
        print(f"  Weights: {weights}")
        print(f"  Range: [{multimodal_sim.min().min():.3f}, {multimodal_sim.max().max():.3f}]")

        return multimodal_sim

    def validate_similarity(
        self,
        similarity_matrix: pd.DataFrame,
        expected_relationships: Dict[Tuple[str, str], str],
        thresholds: Optional[Dict[str, float]] = None,
    ) -> Dict[str, any]:
        """
        Validate that similarity matrix matches biological expectations.

        Args:
            similarity_matrix: Similarity matrix to validate
            expected_relationships: Dict mapping cell type pairs to expected similarity
                Example: {('muscle', 'somite'): 'high', ('muscle', 'neuron'): 'low'}
            thresholds: Optional custom thresholds with keys 'high',
                'medium_min', 'medium_max' and 'low'
                Default: {'high': 0.7, 'medium_min': 0.4, 'medium_max': 0.7, 'low': 0.4}

        Returns:
            Dict with validation results:
                - 'passed': bool, whether all validations passed
                - 'results': dict of individual checks
                - 'issues': list of validation failures

        Example:
            >>> expected = {
            ...     ('muscle', 'somite'): 'high',
            ...     ('muscle', 'neuron'): 'low'
            ... }
            >>> validation = computer.validate_similarity(similarity, expected)
            >>> if validation['passed']:
            ...     print("✓ All biological validations passed")
        """
        # Default thresholds
        if thresholds is None:
            thresholds = {"high": 0.7, "medium_min": 0.4, "medium_max": 0.7, "low": 0.4}

        results = {}
        issues = []

        # Check each expected relationship
        for (ct1, ct2), expected_level in expected_relationships.items():
            # Get similarity value
            if ct1 not in similarity_matrix.index or ct2 not in similarity_matrix.columns:
                issues.append(
                    f"Cell type '{ct1}' or '{ct2}' not found in similarity matrix"
                )
                results[(ct1, ct2)] = {"expected": expected_level, "status": "MISSING"}
                continue

            sim_value = similarity_matrix.loc[ct1, ct2]

            # Check against threshold
            if expected_level == "high":
                passed = sim_value >= thresholds["high"]
                status = "PASS" if passed else "FAIL"
            elif expected_level == "medium":
                passed = (
                    thresholds["medium_min"]
                    <= sim_value
                    <= thresholds["medium_max"]
                )
                status = "PASS" if passed else "FAIL"
            elif expected_level == "low":
                passed = sim_value <= thresholds["low"]
                status = "PASS" if passed else "FAIL"
            else:
                raise ValueError(
                    f"Unknown expected level: {expected_level}. "
                    f"Use 'high', 'medium', or 'low'"
                )

            results[(ct1, ct2)] = {
                "expected": expected_level,
                "value": sim_value,
                "status": status,
            }

            if not passed:
                if expected_level == "medium":
                    threshold_text = (
                        f"{thresholds['medium_min']}-{thresholds['medium_max']}"
                    )
                else:
                    threshold_text = f"{thresholds[expected_level]}"
                issues.append(
                    f"{ct1}-{ct2}: expected {expected_level} "
                    f"(threshold: {threshold_text}), "
                    f"got {sim_value:.3f}"
                )

        # Overall validation status
        all_passed = len(issues) == 0

        validation_result = {
            "passed": all_passed,
            "results": results,
            "issues": issues,
            "n_checks": len(expected_relationships),
            "n_passed": len([r for r in results.values() if r["status"] == "PASS"]),
            "n_failed": len(issues),
        }

        # Print summary
        print("\n" + "=" * 60)
        print("Similarity Validation Report")
        print("=" * 60)
        print(f"Total checks: {validation_result['n_checks']}")
        print(f"Passed: {validation_result['n_passed']}")
        print(f"Failed: {validation_result['n_failed']}")

        if all_passed:
            print("\n✓ All biological validations PASSED")
        else:
            print("\n✗ Some validations FAILED:")
            for issue in issues:
                print(f"  - {issue}")

        print("=" * 60 + "\n")

        return validation_result

    def plot_similarity_matrix(
        self,
        similarity_matrix: Optional[pd.DataFrame] = None,
        method: str = "clustermap",
        figsize: Tuple[int, int] = (10, 8),
        cmap: str = "RdBu_r",
        save_path: Optional[str] = None,
        **kwargs,
    ) -> plt.Figure:
        """
        Visualize similarity matrix with hierarchical clustering.

        Args:
            similarity_matrix: Matrix to plot. If None, uses last computed.
            method: Visualization method
                - 'clustermap': Heatmap with dendrograms (default)
                - 'heatmap': Simple heatmap without clustering
            figsize: Figure size (width, height)
            cmap: Colormap name
            save_path: Optional path to save figure
            **kwargs: Additional arguments for seaborn plotting functions

        Returns:
            Matplotlib figure object

        Example:
            >>> fig = computer.plot_similarity_matrix(
            ...     similarity_matrix=sim,
            ...     method='clustermap',
            ...     save_path='reports/figures/similarity.png'
            ... )
        """
        # Use provided matrix or last computed
        if similarity_matrix is None:
            if len(self.similarity_matrices) == 0:
                raise ValueError("No similarity matrices computed yet")
            key = list(self.similarity_matrices.keys())[-1]
            similarity_matrix = self.similarity_matrices[key]
            print(f"Using similarity matrix: {key}")

        if method == "clustermap":
            # Clustered heatmap with dendrograms
            g = sns.clustermap(
                similarity_matrix,
                cmap=cmap,
                center=0 if similarity_matrix.min().min() < 0 else None,
                figsize=figsize,
                cbar_kws={"label": "Similarity"},
                **kwargs,
            )
            g.fig.suptitle("Cell-Type Similarity Matrix", y=1.01)
            fig = g.fig

        elif method == "heatmap":
            # Simple heatmap without clustering
            fig, ax = plt.subplots(figsize=figsize)
            sns.heatmap(
                similarity_matrix,
                cmap=cmap,
                center=0 if similarity_matrix.min().min() < 0 else None,
                square=True,
                cbar_kws={"label": "Similarity"},
                ax=ax,
                **kwargs,
            )
            ax.set_title("Cell-Type Similarity Matrix")

        else:
            raise ValueError(f"Unknown method: {method}. Use 'clustermap' or 'heatmap'")

        plt.tight_layout()

        # Save if requested
        if save_path:
            Path(save_path).parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(save_path, dpi=300, bbox_inches="tight")
            print(f"✓ Saved figure to {save_path}")

        return fig

    def get_similar_celltypes(
        self,
        target_celltype: str,
        similarity_matrix: Optional[pd.DataFrame] = None,
        n_top: int = 5,
    ) -> pd.Series:
        """
        Get cell types most similar to target cell type.

        Args:
            target_celltype: Cell type to find similar cell types for
            similarity_matrix: Matrix to use. If None, uses last computed.
            n_top: Number of top similar cell types to return

        Returns:
            Series with top similar cell types and their similarity scores

        Example:
            >>> similar = computer.get_similar_celltypes('muscle', n_top=5)
            >>> print(similar)
            somite         0.85
            cardiac        0.72
            mesenchymal    0.55
            ...
        """
        # Use provided matrix or last computed
        if similarity_matrix is None:
            if len(self.similarity_matrices) == 0:
                raise ValueError("No similarity matrices computed yet")
            key = list(self.similarity_matrices.keys())[-1]
            similarity_matrix = self.similarity_matrices[key]

        if target_celltype not in similarity_matrix.index:
            raise ValueError(
                f"Cell type '{target_celltype}' not found in similarity matrix"
            )

        # Get similarities for target cell type
        similarities = similarity_matrix.loc[target_celltype].copy()

        # Remove self-similarity
        similarities = similarities.drop(target_celltype)

        # Sort and return top N
        top_similar = similarities.nlargest(n_top)

        return top_similar

    def _get_offdiagonal_mean(self, matrix: pd.DataFrame) -> float:
        """Get mean of off-diagonal elements (excluding self-similarity)."""
        mask = ~np.eye(matrix.shape[0], dtype=bool)
        return matrix.values[mask].mean()


# Standalone functions for convenience

def compute_expression_similarity(
    profiles: pd.DataFrame,
    method: str = "correlation",
) -> pd.DataFrame:
    """
    Compute expression-based similarity (standalone function).

    Args:
        profiles: Expression profiles (n_celltypes × n_genes)
        method: Similarity metric ('correlation', 'spearman', 'cosine', 'euclidean')

    Returns:
        Similarity matrix (n_celltypes × n_celltypes)

    Example:
        >>> from agenticcre.similarity import compute_expression_similarity
        >>> similarity = compute_expression_similarity(profiles)
    """
    computer = CellTypeSimilarityComputer(profiles)
    return computer.compute_expression_similarity(method=method)


def save_similarity_matrix(
    similarity_matrix: pd.DataFrame,
    path: str,
    format: str = "csv",
) -> None:
    """
    Save similarity matrix to file.

    Args:
        similarity_matrix: Similarity matrix to save
        path: Output file path
        format: File format ('csv', 'tsv', 'parquet', 'npy')

    Example:
        >>> save_similarity_matrix(sim, 'data/similarities/expression_sim.csv')
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if format == "csv":
        similarity_matrix.to_csv(path)
    elif format == "tsv":
        similarity_matrix.to_csv(path, sep="\t")
    elif format == "parquet":
        similarity_matrix.to_parquet(path)
    elif format == "npy":
        np.save(path, similarity_matrix.values)
        # Also save index/columns
        index_path = path.with_suffix(".index.txt")
        with open(index_path, "w") as f:
            f.write("\n".join(similarity_matrix.index))
    else:
        raise ValueError(f"Unknown format: {format}")

    print(f"✓ Saved similarity matrix to {path}")


def load_similarity_matrix(
    path: str,
    format: str = "csv",
) -> pd.DataFrame:
    """
    Load similarity matrix from file.

    Args:
        path: Input file path
        format: File format ('csv', 'tsv', 'parquet', 'npy')

    Returns:
        Similarity matrix

    Example:
        >>> sim = load_similarity_matrix('data/similarities/expression_sim.csv')
    """
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"Similarity matrix not found: {path}")

    if format == "csv":
        similarity_matrix = pd.read_csv(path, index_col=0)
    elif format == "tsv":
        similarity_matrix = pd.read_csv(path, sep="\t", index_col=0)
    elif format == "parquet":
        similarity_matrix = pd.read_parquet(path)
    elif format == "npy":
        values = np.load(path)
        # Load index/columns
        index_path = path.with_suffix(".index.txt")
        with open(index_path, "r") as f:
            index = [line.strip() for line in f]
        similarity_matrix = pd.DataFrame(values, index=index, columns=index)
    else:
        raise ValueError(f"Unknown format: {format}")

    print(f"✓ Loaded similarity matrix from {path}: {similarity_matrix.shape}")

    return similarity_matrix
