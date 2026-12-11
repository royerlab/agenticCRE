"""
Unit tests for similarity_computer module.

Tests cover:
- Expression-based similarity computation
- ATAC-seq similarity (if available)
- Multi-modal integration
- Biological validation
- Matrix properties (symmetric, diagonal=1, range)
- I/O operations
"""

import importlib.util

import numpy as np
import pandas as pd
import pytest
from pathlib import Path
import tempfile

from agenticcre.similarity.similarity_computer import (
    CellTypeSimilarityComputer,
    compute_expression_similarity,
    save_similarity_matrix,
    load_similarity_matrix,
)


@pytest.fixture
def sample_profiles():
    """Create sample expression profiles for testing."""
    np.random.seed(42)

    # Create profiles with known structure
    n_celltypes = 5
    n_genes = 100

    celltypes = ["muscle", "somite", "neuron", "glia", "blood"]
    genes = [f"gene_{i}" for i in range(n_genes)]

    # Create base profiles
    profiles = pd.DataFrame(
        np.random.randn(n_celltypes, n_genes),
        index=celltypes,
        columns=genes
    )

    # Add structure: muscle and somite should be similar
    base_muscle = np.random.randn(n_genes)
    profiles.loc["muscle"] = base_muscle + np.random.randn(n_genes) * 0.2
    profiles.loc["somite"] = base_muscle + np.random.randn(n_genes) * 0.3

    # Neuron and glia should be similar
    base_neural = np.random.randn(n_genes)
    profiles.loc["neuron"] = base_neural + np.random.randn(n_genes) * 0.2
    profiles.loc["glia"] = base_neural + np.random.randn(n_genes) * 0.3

    return profiles


@pytest.fixture
def sample_atac_profiles():
    """Create sample ATAC-seq profiles for testing."""
    np.random.seed(43)

    n_celltypes = 5
    n_peaks = 50

    celltypes = ["muscle", "somite", "neuron", "glia", "blood"]
    peaks = [f"peak_{i}" for i in range(n_peaks)]

    # Create binary peak accessibility
    atac_profiles = pd.DataFrame(
        np.random.randint(0, 2, (n_celltypes, n_peaks)),
        index=celltypes,
        columns=peaks
    )

    return atac_profiles


class TestCellTypeSimilarityComputer:
    """Tests for CellTypeSimilarityComputer class."""

    def test_init(self, sample_profiles):
        """Test initialization."""
        computer = CellTypeSimilarityComputer(sample_profiles)

        assert len(computer.celltypes) == 5
        assert computer.expression_profiles.shape == (5, 100)
        assert computer.atac_profiles is None
        assert len(computer.similarity_matrices) == 0

    def test_init_with_atac(self, sample_profiles, sample_atac_profiles):
        """Test initialization with ATAC profiles."""
        computer = CellTypeSimilarityComputer(
            sample_profiles,
            atac_profiles=sample_atac_profiles
        )

        assert computer.atac_profiles is not None
        assert computer.atac_profiles.shape == (5, 50)

    def test_compute_expression_similarity_pearson(self, sample_profiles):
        """Test Pearson correlation computation."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity(method="correlation")

        # Check shape
        assert similarity.shape == (5, 5)

        # Check symmetric
        assert np.allclose(similarity, similarity.T)

        # Check diagonal is 1.0
        assert np.allclose(np.diag(similarity), 1.0)

        # Check range
        assert similarity.min().min() >= -1
        assert similarity.max().max() <= 1

        # Check stored
        assert "expression_correlation" in computer.similarity_matrices

    def test_compute_expression_similarity_spearman(self, sample_profiles):
        """Test Spearman correlation computation."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity(method="spearman")

        assert similarity.shape == (5, 5)
        assert np.allclose(similarity, similarity.T)

    def test_compute_expression_similarity_cosine(self, sample_profiles):
        """Test cosine similarity computation."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity(method="cosine")

        assert similarity.shape == (5, 5)
        assert np.allclose(similarity, similarity.T)

        # Cosine similarity should be in [0, 1] for non-negative data
        # (can be negative for centered data)
        # Use tolerance for floating point precision (self-similarity can exceed 1.0 by ~1e-15)
        assert similarity.max().max() <= 1 + 1e-10

    def test_compute_expression_similarity_euclidean(self, sample_profiles):
        """Test Euclidean distance-based similarity."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity(method="euclidean")

        assert similarity.shape == (5, 5)
        assert np.allclose(similarity, similarity.T)

        # Euclidean similarity should be in (0, 1]
        assert similarity.min().min() > 0
        assert similarity.max().max() <= 1

    def test_compute_expression_similarity_unknown_method(self, sample_profiles):
        """Test error for unknown method."""
        computer = CellTypeSimilarityComputer(sample_profiles)

        with pytest.raises(ValueError, match="Unknown method"):
            computer.compute_expression_similarity(method="unknown")

    def test_compute_expression_similarity_subset_genes(self, sample_profiles):
        """Test similarity computation with gene subset."""
        computer = CellTypeSimilarityComputer(sample_profiles)

        subset_genes = [f"gene_{i}" for i in range(20)]
        similarity = computer.compute_expression_similarity(
            method="correlation",
            subset_genes=subset_genes
        )

        assert similarity.shape == (5, 5)

    def test_compute_accessibility_similarity_no_atac(self, sample_profiles):
        """Test error when ATAC profiles not provided."""
        computer = CellTypeSimilarityComputer(sample_profiles)

        with pytest.raises(ValueError, match="ATAC profiles not provided"):
            computer.compute_accessibility_similarity()

    def test_compute_accessibility_similarity_jaccard(
        self, sample_profiles, sample_atac_profiles
    ):
        """Test Jaccard similarity for ATAC."""
        computer = CellTypeSimilarityComputer(
            sample_profiles,
            atac_profiles=sample_atac_profiles
        )

        similarity = computer.compute_accessibility_similarity(method="jaccard")

        assert similarity.shape == (5, 5)
        assert np.allclose(similarity, similarity.T)
        assert np.allclose(np.diag(similarity), 1.0)

        # Jaccard should be in [0, 1]
        assert similarity.min().min() >= 0
        assert similarity.max().max() <= 1

    def test_compute_accessibility_similarity_cosine(
        self, sample_profiles, sample_atac_profiles
    ):
        """Test cosine similarity for ATAC."""
        computer = CellTypeSimilarityComputer(
            sample_profiles,
            atac_profiles=sample_atac_profiles
        )

        similarity = computer.compute_accessibility_similarity(method="cosine")

        assert similarity.shape == (5, 5)
        assert np.allclose(similarity, similarity.T)

    def test_compute_multimodal_similarity(
        self, sample_profiles, sample_atac_profiles
    ):
        """Test multi-modal similarity integration."""
        computer = CellTypeSimilarityComputer(
            sample_profiles,
            atac_profiles=sample_atac_profiles
        )

        # Compute individual similarities
        computer.compute_expression_similarity()
        computer.compute_accessibility_similarity()

        # Combine
        multimodal = computer.compute_multimodal_similarity(
            modalities=["expression_correlation", "atac_jaccard"],
            weights=[0.6, 0.4],
            normalize=True
        )

        assert multimodal.shape == (5, 5)
        assert np.allclose(multimodal, multimodal.T)

    def test_compute_multimodal_similarity_no_modalities(self, sample_profiles):
        """Test error when no similarities computed."""
        computer = CellTypeSimilarityComputer(sample_profiles)

        with pytest.raises(ValueError, match="No similarity matrices computed"):
            computer.compute_multimodal_similarity()

    def test_compute_multimodal_similarity_weight_mismatch(self, sample_profiles):
        """Test error when weights don't match modalities."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        computer.compute_expression_similarity()

        with pytest.raises(ValueError, match="Number of weights"):
            computer.compute_multimodal_similarity(
                modalities=["expression_correlation"],
                weights=[0.5, 0.5]  # Too many weights
            )

    def test_compute_multimodal_similarity_weights_dont_sum_to_one(
        self, sample_profiles
    ):
        """Test error when weights don't sum to 1."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        computer.compute_expression_similarity()

        with pytest.raises(ValueError, match="Weights must sum to 1.0"):
            computer.compute_multimodal_similarity(
                modalities=["expression_correlation"],
                weights=[0.8]  # Doesn't sum to 1.0
            )

    def test_validate_similarity(self, sample_profiles):
        """Test biological validation."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity()

        # Define expected relationships
        expected = {
            ("muscle", "somite"): "high",
            ("neuron", "glia"): "high",
            ("muscle", "neuron"): "low",
        }

        validation = computer.validate_similarity(
            similarity,
            expected_relationships=expected
        )

        assert "passed" in validation
        assert "results" in validation
        assert "issues" in validation
        assert validation["n_checks"] == 3

        # Check that muscle-somite and neuron-glia validations pass
        # (due to how we constructed sample data)
        assert validation["results"][("muscle", "somite")]["status"] == "PASS"
        assert validation["results"][("neuron", "glia")]["status"] == "PASS"

    def test_validate_similarity_medium_failure_names_the_range(self, sample_profiles):
        """A failed 'medium' expectation reports the 0.4-0.7 range."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity()

        # muscle-somite passes the 'high' check above, so it is outside 'medium'.
        validation = computer.validate_similarity(
            similarity,
            expected_relationships={("muscle", "somite"): "medium"}
        )

        assert validation["results"][("muscle", "somite")]["status"] == "FAIL"
        assert validation["passed"] is False
        assert len(validation["issues"]) == 1
        assert "expected medium (threshold: 0.4-0.7)" in validation["issues"][0]

    def test_validate_similarity_missing_celltype(self, sample_profiles):
        """Test validation with missing cell type."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity()

        expected = {
            ("muscle", "missing_celltype"): "high",
        }

        validation = computer.validate_similarity(
            similarity,
            expected_relationships=expected
        )

        assert validation["results"][("muscle", "missing_celltype")]["status"] == "MISSING"

    def test_get_similar_celltypes(self, sample_profiles):
        """Test getting most similar cell types."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity()

        similar = computer.get_similar_celltypes("muscle", n_top=3)

        assert len(similar) == 3
        assert "muscle" not in similar  # Should exclude self
        assert "somite" in similar.index  # Should be high similarity

    def test_get_similar_celltypes_missing_target(self, sample_profiles):
        """Test error when target cell type not found."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity()

        with pytest.raises(ValueError, match="not found"):
            computer.get_similar_celltypes("missing_celltype")


class TestStandaloneFunctions:
    """Tests for standalone convenience functions."""

    def test_compute_expression_similarity(self, sample_profiles):
        """Test standalone compute function."""
        similarity = compute_expression_similarity(sample_profiles)

        assert similarity.shape == (5, 5)
        assert np.allclose(similarity, similarity.T)

    def test_compute_expression_similarity_methods(self, sample_profiles):
        """Test all methods work."""
        methods = ["correlation", "spearman", "cosine", "euclidean"]

        for method in methods:
            similarity = compute_expression_similarity(sample_profiles, method=method)
            assert similarity.shape == (5, 5)

    def test_save_and_load_similarity_csv(self, sample_profiles):
        """Test save and load CSV."""
        similarity = compute_expression_similarity(sample_profiles)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "similarity.csv"

            save_similarity_matrix(similarity, str(path), format="csv")
            assert path.exists()

            loaded = load_similarity_matrix(str(path), format="csv")

            assert loaded.shape == similarity.shape
            assert np.allclose(loaded, similarity)
            assert list(loaded.index) == list(similarity.index)

    @pytest.mark.skipif(
        not any(
            importlib.util.find_spec(pkg) is not None
            for pkg in ("pyarrow", "fastparquet")
        ),
        reason="pyarrow or fastparquet required for parquet support",
    )
    def test_save_and_load_similarity_parquet(self, sample_profiles):
        """Test save and load Parquet."""
        similarity = compute_expression_similarity(sample_profiles)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "similarity.parquet"

            save_similarity_matrix(similarity, str(path), format="parquet")
            assert path.exists()

            loaded = load_similarity_matrix(str(path), format="parquet")

            assert loaded.shape == similarity.shape
            assert np.allclose(loaded, similarity)

    def test_save_and_load_similarity_npy(self, sample_profiles):
        """Test save and load NumPy."""
        similarity = compute_expression_similarity(sample_profiles)

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "similarity.npy"

            save_similarity_matrix(similarity, str(path), format="npy")
            assert path.exists()

            # Should also create index file
            index_path = path.with_suffix(".index.txt")
            assert index_path.exists()

            loaded = load_similarity_matrix(str(path), format="npy")

            assert loaded.shape == similarity.shape
            assert np.allclose(loaded, similarity)
            assert list(loaded.index) == list(similarity.index)

    def test_load_similarity_not_found(self):
        """Test error when file not found."""
        with pytest.raises(FileNotFoundError):
            load_similarity_matrix("nonexistent.csv")


class TestBiologicalProperties:
    """Tests for biological properties of similarity."""

    def test_muscle_somite_high_similarity(self, sample_profiles):
        """Test that muscle and somite have high similarity (by design)."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity()

        muscle_somite_sim = similarity.loc["muscle", "somite"]

        # Should be high due to how we constructed data
        assert muscle_somite_sim > 0.7

    def test_neuron_glia_high_similarity(self, sample_profiles):
        """Test that neuron and glia have high similarity (by design)."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity()

        neuron_glia_sim = similarity.loc["neuron", "glia"]

        # Should be high due to how we constructed data
        assert neuron_glia_sim > 0.7

    def test_muscle_neuron_lower_than_muscle_somite(self, sample_profiles):
        """Test that muscle-neuron similarity < muscle-somite similarity."""
        computer = CellTypeSimilarityComputer(sample_profiles)
        similarity = computer.compute_expression_similarity()

        muscle_somite = similarity.loc["muscle", "somite"]
        muscle_neuron = similarity.loc["muscle", "neuron"]

        # Muscle should be more similar to somite than neuron
        assert muscle_somite > muscle_neuron


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
