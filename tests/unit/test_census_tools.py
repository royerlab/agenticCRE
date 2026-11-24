"""
Unit tests for CZ CELLxGENE Census tool wrappers.

Tests `CensusTools.browse_celltypes` and the SDK-facing `census_browse` with
fully mocked `cellxgene_census.open_soma` and `cellxgene_census.get_obs`. Do
not require network access.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def _reset_census_singleton():
    """Reset the census singleton between tests so patches in one test don't
    leak into the next."""
    from agenticcre.sdk.tools import census_tools as sdk_census
    sdk_census.reset_census_tools_instance()
    yield
    sdk_census.reset_census_tools_instance()


@pytest.fixture
def mock_obs_liver():
    """Fake obs DataFrame for tissue=liver query."""
    # Match the columns returned by get_obs(column_names=["cell_type", "tissue_general"])
    return pd.DataFrame({
        "cell_type": (
            ["hepatocyte"] * 100
            + ["T cell"] * 80
            + ["macrophage"] * 60
            + ["fibroblast"] * 40
        ),
        "tissue_general": ["liver"] * 280,
    })


@pytest.fixture
def mock_obs_hepatocyte():
    """Fake obs DataFrame for cell_type=hepatocyte query — heavily skewed to liver."""
    return pd.DataFrame({
        "cell_type": ["hepatocyte"] * 200,
        "tissue_general": (
            ["liver"] * 184  # 92%
            + ["adrenal gland"] * 12
            + ["yolk sac"] * 3
            + ["lung"] * 1
        ),
    })


@pytest.fixture
def mock_obs_joint_rare():
    """Fake obs for a biologically rare combo (hepatocyte × lung) — 2 cells."""
    return pd.DataFrame({
        "cell_type": ["hepatocyte"] * 2,
        "tissue_general": ["lung"] * 2,
    })


@pytest.fixture
def mock_obs_atlas():
    """Fake atlas-wide obs (no filter)."""
    return pd.DataFrame({
        "cell_type": (
            ["neuron"] * 1000
            + ["fibroblast"] * 500
            + ["T cell"] * 300
            + ["hepatocyte"] * 200
        ),
        "tissue_general": (
            ["brain"] * 1000
            + ["skin"] * 500
            + ["blood"] * 300
            + ["liver"] * 200
        ),
    })


def _patch_census(get_obs_return):
    """Helper: patch open_soma + get_obs to return our fake DataFrame."""
    fake_census = MagicMock()
    fake_census.__enter__ = MagicMock(return_value=fake_census)
    fake_census.__exit__ = MagicMock(return_value=False)

    return (
        patch("cellxgene_census.open_soma", return_value=fake_census),
        patch("cellxgene_census.get_obs", return_value=get_obs_return),
    )


# ---------------------------------------------------------------------------
# Organism normalization
# ---------------------------------------------------------------------------

class TestOrganismNormalization:
    def test_human_resolves_both_forms(self):
        from agenticcre.tools.census_tools import _normalize_organism
        assert _normalize_organism("human") == ("homo_sapiens", "Homo sapiens")
        assert _normalize_organism("Human") == ("homo_sapiens", "Homo sapiens")
        assert _normalize_organism("homo_sapiens") == ("homo_sapiens", "Homo sapiens")

    def test_mouse_resolves(self):
        from agenticcre.tools.census_tools import _normalize_organism
        assert _normalize_organism("mouse") == ("mus_musculus", "Mus musculus")
        assert _normalize_organism("mus_musculus") == ("mus_musculus", "Mus musculus")

    def test_unsupported_organism_raises(self):
        from agenticcre.tools.census_tools import _normalize_organism
        with pytest.raises(ValueError, match="Unsupported organism"):
            _normalize_organism("zebrafish")


# ---------------------------------------------------------------------------
# browse_celltypes — four modes
# ---------------------------------------------------------------------------

class TestBrowseCelltypesModeA:
    """Mode A: tissue only → list celltypes in that tissue."""

    def test_returns_ranked_celltypes(self, mock_obs_liver):
        from agenticcre.tools.census_tools import CensusTools
        open_soma_p, get_obs_p = _patch_census(mock_obs_liver)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(organism="human", tissue="liver", top_n=10)
        assert result["mode"] == "celltypes_in_tissue"
        assert result["n_cells_in_tissue"] == 280
        assert result["n_distinct_celltypes"] == 4
        # Top should be hepatocyte (100 cells)
        assert result["top_celltypes"][0]["cell_type"] == "hepatocyte"
        assert result["top_celltypes"][0]["n_cells"] == 100

    def test_guidance_asks_when_multiple(self, mock_obs_liver):
        from agenticcre.tools.census_tools import CensusTools
        open_soma_p, get_obs_p = _patch_census(mock_obs_liver)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(organism="human", tissue="liver")
        assert "ask" in result["guidance"].lower()


class TestBrowseCelltypesModeB:
    """Mode B: cell_type only → list tissues containing it."""

    def test_returns_dominant_tissue(self, mock_obs_hepatocyte):
        from agenticcre.tools.census_tools import CensusTools
        open_soma_p, get_obs_p = _patch_census(mock_obs_hepatocyte)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(organism="human", cell_type="hepatocyte")
        assert result["mode"] == "tissues_for_celltype"
        assert result["n_cells"] == 200
        assert result["dominant_tissue"] == "liver"
        assert result["dominant_fraction"] == 0.92

    def test_guidance_proceeds_when_dominant(self, mock_obs_hepatocyte):
        from agenticcre.tools.census_tools import CensusTools
        open_soma_p, get_obs_p = _patch_census(mock_obs_hepatocyte)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(organism="human", cell_type="hepatocyte")
        assert "proceed" in result["guidance"].lower()
        assert "92" in result["guidance"]


class TestBrowseCelltypesModeC:
    """Mode C: both tissue + cell_type → joint count + plausibility flag."""

    def test_plausible_combination(self):
        from agenticcre.tools.census_tools import CensusTools
        # 500 hepatocyte cells in liver — plausible (>= 100)
        df = pd.DataFrame({
            "cell_type": ["hepatocyte"] * 500,
            "tissue_general": ["liver"] * 500,
        })
        open_soma_p, get_obs_p = _patch_census(df)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(
                organism="human", tissue="liver", cell_type="hepatocyte"
            )
        assert result["mode"] == "joint"
        assert result["n_cells"] == 500
        assert result["biologically_plausible"] is True
        assert "proceed" in result["guidance"].lower()

    def test_rare_combination_warns(self, mock_obs_joint_rare):
        from agenticcre.tools.census_tools import CensusTools
        open_soma_p, get_obs_p = _patch_census(mock_obs_joint_rare)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(
                organism="human", tissue="lung", cell_type="hepatocyte"
            )
        assert result["mode"] == "joint"
        assert result["n_cells"] == 2
        assert result["biologically_plausible"] is False
        assert "rare" in result["guidance"].lower()


class TestBrowseCelltypesModeD:
    """Mode D: neither filter → atlas-wide top celltypes."""

    def test_returns_atlas_top(self, mock_obs_atlas):
        from agenticcre.tools.census_tools import CensusTools
        open_soma_p, get_obs_p = _patch_census(mock_obs_atlas)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(organism="human", top_n=10)
        assert result["mode"] == "atlas_wide"
        assert result["n_cells_total"] == 2000
        assert result["top_celltypes"][0]["cell_type"] == "neuron"

    def test_contains_filter_narrows_results(self, mock_obs_atlas):
        from agenticcre.tools.census_tools import CensusTools
        open_soma_p, get_obs_p = _patch_census(mock_obs_atlas)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(organism="human", contains="hepato")
        assert result["mode"] == "atlas_wide"
        # Only "hepatocyte" matches
        assert result["n_distinct_celltypes"] == 1
        assert result["top_celltypes"][0]["cell_type"] == "hepatocyte"

    def test_zero_count_categorical_labels_are_dropped_before_contains(self):
        """Regression: broad queries like 'beta' should not return unused
        alpha-beta T-cell categories with n_cells=0 from Census categoricals.
        """
        from agenticcre.tools.census_tools import CensusTools

        df = pd.DataFrame({
            "cell_type": pd.Categorical(
                ["pancreatic beta cell"] * 12 + ["pancreatic alpha cell"] * 4,
                categories=[
                    "pancreatic beta cell",
                    "pancreatic alpha cell",
                    "naive thymus-derived CD8-positive, alpha-beta T cell",
                ],
            ),
            "tissue_general": ["pancreas"] * 16,
        })
        open_soma_p, get_obs_p = _patch_census(df)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(
                organism="mouse", tissue="pancreas", contains="beta"
            )

        assert len(result["top_celltypes"]) == 1
        only = result["top_celltypes"][0]
        assert only["cell_type"] == "pancreatic beta cell"
        assert only["n_cells"] == 12
        # New enrichment fields are present (added 2026-05-30 for the Census
        # disambiguation gate); they should not affect the zero-count drop
        # behaviour this test was originally guarding.
        assert "stage_breakdown" in only
        assert "predominant_stage" in only
        assert "alpha-beta T cell" not in str(result["top_celltypes"])

    def test_no_matches_guidance_says_to_revise_filter(self):
        from agenticcre.tools.census_tools import CensusTools

        df = pd.DataFrame({
            "cell_type": pd.Categorical(
                ["pancreatic alpha cell"] * 4,
                categories=["pancreatic alpha cell", "unused beta-like category"],
            ),
            "tissue_general": ["pancreas"] * 4,
        })
        open_soma_p, get_obs_p = _patch_census(df)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(
                organism="mouse", tissue="pancreas", contains="insulin"
            )

        assert result["top_celltypes"] == []
        assert result["n_distinct_celltypes"] == 0
        assert "No celltypes matched" in result["guidance"]


# ---------------------------------------------------------------------------
# SDK wrapper — error paths and dispatch
# ---------------------------------------------------------------------------

class TestSDKWrapper:
    def test_unsupported_organism_returns_invalid_input(self):
        from agenticcre.sdk.tools.census_tools import census_browse
        result = census_browse(organism="zebrafish")
        assert "error" in result
        assert "Invalid input" in result["error"]
        # Should NOT echo the network-failure suggestion
        assert "suggestion" not in result

    def test_network_failure_returns_remediation_hint(self):
        from agenticcre.sdk.tools.census_tools import census_browse
        # Simulate Census S3 unreachable
        with patch("cellxgene_census.open_soma", side_effect=ConnectionError("S3 timeout")):
            result = census_browse(organism="human", cell_type="hepatocyte")
        assert "error" in result
        assert "suggestion" in result
        assert "network" in result["suggestion"].lower()

    def test_singleton_reuse(self, mock_obs_liver):
        from agenticcre.sdk.tools import census_tools as sdk_census
        from agenticcre.sdk.tools.census_tools import (
            census_browse, get_census_tools_instance,
        )
        open_soma_p, get_obs_p = _patch_census(mock_obs_liver)
        with open_soma_p, get_obs_p:
            census_browse(organism="human", tissue="liver")
            inst1 = get_census_tools_instance()
            census_browse(organism="human", tissue="liver")
            inst2 = get_census_tools_instance()
        assert inst1 is inst2  # same singleton across calls


# ---------------------------------------------------------------------------
# Tool schema
# ---------------------------------------------------------------------------

class TestToolSchema:
    def test_schema_contains_browse(self):
        from agenticcre.sdk.tools.census_tools import CENSUS_TOOL_SCHEMAS
        names = {s["name"] for s in CENSUS_TOOL_SCHEMAS}
        assert "census_browse" in names

    def test_schema_has_required_fields(self):
        from agenticcre.sdk.tools.census_tools import CENSUS_TOOL_SCHEMAS
        for schema in CENSUS_TOOL_SCHEMAS:
            assert "name" in schema
            assert "description" in schema
            assert "input_schema" in schema
            assert schema["input_schema"]["type"] == "object"


# ---------------------------------------------------------------------------
# Backwards-compat alias
# ---------------------------------------------------------------------------

class TestBackwardsCompat:
    def test_search_celltypes_alias_resolves(self):
        """The old name should still work — aliased to browse_celltypes."""
        from agenticcre.tools.census_tools import CensusTools
        # Class-level identity check — bound methods are new objects per access.
        assert CensusTools.search_celltypes is CensusTools.browse_celltypes


# ---------------------------------------------------------------------------
# validate_expression — edge cases (real-data validation done in smoke test)
# ---------------------------------------------------------------------------

class TestValidateExpressionEdgeCases:
    """Tests focus on edge cases the smoke test doesn't hit
    (zero cells, zero matched genes, input validation)."""

    def _patch_query_yielding(self, n_obs, n_vars, mv_df=None, var_df=None):
        """Patch open_soma + axis_query so the with-block yields a fake query
        with the given .n_obs / .n_vars."""
        if var_df is None:
            var_df = pd.DataFrame(columns=["feature_id", "feature_name", "soma_joinid"])
        if mv_df is None:
            mv_df = pd.DataFrame()

        fake_query = MagicMock()
        fake_query.n_obs = n_obs
        fake_query.n_vars = n_vars
        fake_query.__enter__ = MagicMock(return_value=fake_query)
        fake_query.__exit__ = MagicMock(return_value=False)

        var_handle = MagicMock()
        var_handle.concat.return_value.to_pandas.return_value = var_df
        fake_query.var = MagicMock(return_value=var_handle)

        fake_axis = MagicMock()
        fake_axis.axis_query = MagicMock(return_value=fake_query)
        fake_data = MagicMock()
        fake_data.__getitem__ = lambda self, key: fake_axis

        fake_census = MagicMock()
        fake_census.__getitem__ = lambda self, key: fake_data
        fake_census.__enter__ = MagicMock(return_value=fake_census)
        fake_census.__exit__ = MagicMock(return_value=False)

        return (
            patch.multiple("cellxgene_census", open_soma=MagicMock(return_value=fake_census),
                           get_obs=MagicMock(return_value=pd.DataFrame({"soma_joinid": range(n_obs)}))),
            patch("cellxgene_census.experimental.pp.mean_variance",
                  return_value=mv_df),
        )

    def test_zero_cells_returns_clean_dict(self):
        from agenticcre.tools.census_tools import CensusTools
        open_p, mv_p = self._patch_query_yielding(n_obs=0, n_vars=3)
        with open_p, mv_p:
            tools = CensusTools()
            result = tools.validate_expression(
                gene_ids=["ENSG00000118137"],
                target_celltype="totally_fake_celltype",
            )
        assert result["n_cells"] == 0
        assert result["n_genes_found"] == 0
        assert result["missing_gene_ids"] == ["ENSG00000118137"]
        assert "census_browse" in result["guidance"]

    def test_zero_vars_returns_missing_genes(self):
        from agenticcre.tools.census_tools import CensusTools
        open_p, mv_p = self._patch_query_yielding(n_obs=10000, n_vars=0)
        with open_p, mv_p:
            tools = CensusTools()
            result = tools.validate_expression(
                gene_ids=["ENSGFAKE", "ENSGFAKE2"],
                target_celltype="hepatocyte",
            )
        assert result["n_cells"] == 10000
        assert result["n_genes_found"] == 0
        assert result["missing_gene_ids"] == ["ENSGFAKE", "ENSGFAKE2"]
        assert "Ensembl IDs" in result["guidance"]

    def test_unsupported_organism_raises(self):
        from agenticcre.tools.census_tools import CensusTools
        tools = CensusTools()
        with pytest.raises(ValueError, match="Unsupported organism"):
            tools.validate_expression(
                gene_ids=["ENSG00000118137"],
                target_celltype="hepatocyte",
                organism="zebrafish",
            )


class TestValidateExpressionSDKWrapper:
    def test_unsupported_organism_returns_invalid_input(self):
        from agenticcre.sdk.tools.census_tools import census_validate_expression
        result = census_validate_expression(
            gene_ids=["ENSG00000118137"],
            target_celltype="hepatocyte",
            organism="zebrafish",
        )
        assert "error" in result
        assert "Invalid input" in result["error"]
        assert "suggestion" not in result

    def test_network_failure_returns_remediation(self):
        from agenticcre.sdk.tools.census_tools import census_validate_expression
        with patch("cellxgene_census.open_soma",
                   side_effect=ConnectionError("S3 timeout")):
            result = census_validate_expression(
                gene_ids=["ENSG00000118137"],
                target_celltype="hepatocyte",
            )
        assert "error" in result
        assert "suggestion" in result


# ---------------------------------------------------------------------------
# de_genes — edge cases (real-data validation in smoke test)
# ---------------------------------------------------------------------------

class TestDEGenesEdgeCases:
    def _patch_get_anndata(self, adata):
        """Patch the two-stage fetch used by de_genes.

        Stage 1 (``get_obs``) chooses soma_joinids; stage 2 (``get_anndata``)
        pulls expression for only those cells via ``obs_coords``.
        """
        import numpy as np

        fake_census = MagicMock()
        fake_census.__enter__ = MagicMock(return_value=fake_census)
        fake_census.__exit__ = MagicMock(return_value=False)
        obs_index = pd.DataFrame(
            {
                "soma_joinid": np.arange(adata.n_obs),
                "cell_type": list(adata.obs["cell_type"]),
            }
        )
        return (
            patch("cellxgene_census.open_soma", return_value=fake_census),
            patch("cellxgene_census.get_obs", return_value=obs_index),
            patch("cellxgene_census.get_anndata", return_value=adata),
        )

    def test_zero_cells_short_circuits(self):
        from agenticcre.tools.census_tools import CensusTools
        import anndata as ad
        import numpy as np
        empty = ad.AnnData(
            X=np.zeros((0, 3)),
            obs=pd.DataFrame({"cell_type": []}),
            var=pd.DataFrame({"feature_id": ["a", "b", "c"]}, index=["a", "b", "c"]),
        )
        open_p, obs_p, anndata_p = self._patch_get_anndata(empty)
        with open_p, obs_p, anndata_p:
            tools = CensusTools()
            r = tools.de_genes(target_celltype="hepatocyte")
        assert r["n_cells_used"] == 0
        assert r["top_genes"] == []
        assert "census_browse" in r["guidance"]

    def test_no_target_cells_short_circuits(self):
        from agenticcre.tools.census_tools import CensusTools
        import anndata as ad
        import numpy as np
        adata = ad.AnnData(
            X=np.random.rand(100, 3).astype("float32"),
            obs=pd.DataFrame({"cell_type": ["T cell"] * 100}),
            var=pd.DataFrame({"feature_id": ["a", "b", "c"]}, index=["a", "b", "c"]),
        )
        open_p, obs_p, anndata_p = self._patch_get_anndata(adata)
        with open_p, obs_p, anndata_p:
            tools = CensusTools()
            r = tools.de_genes(target_celltype="hepatocyte")
        assert r["n_cells_target"] == 0
        assert r["top_genes"] == []

    def test_no_off_target_cells_short_circuits(self):
        from agenticcre.tools.census_tools import CensusTools
        import anndata as ad
        import numpy as np
        adata = ad.AnnData(
            X=np.random.rand(100, 3).astype("float32"),
            obs=pd.DataFrame({"cell_type": ["hepatocyte"] * 100}),
            var=pd.DataFrame({"feature_id": ["a", "b", "c"]}, index=["a", "b", "c"]),
        )
        open_p, obs_p, anndata_p = self._patch_get_anndata(adata)
        with open_p, obs_p, anndata_p:
            tools = CensusTools()
            r = tools.de_genes(
                target_celltype="hepatocyte",
                off_target_celltypes=["T cell"],
            )
        assert r["n_cells_off"] == 0
        assert r["top_genes"] == []
        assert "off-target" in r["guidance"]

    def test_expression_fetch_is_bounded_by_max_cells(self):
        """de_genes must subsample BEFORE pulling the expression matrix.

        Passing obs_value_filter straight to get_anndata materializes every
        matching cell x every gene before max_cells is applied. Measured at
        95 GB RSS for a max_cells=4000 request against human heart, because the
        "rest" strategy matches every cell in the tissue. The fetch must be
        restricted with obs_coords instead.
        """
        from agenticcre.tools.census_tools import CensusTools
        import anndata as ad
        import numpy as np

        n_total, max_cells = 5000, 100
        obs_index = pd.DataFrame(
            {
                "soma_joinid": np.arange(n_total),
                "cell_type": ["hepatocyte"] * 2500 + ["T cell"] * 2500,
            }
        )
        captured = {}

        def fake_get_anndata(census, **kwargs):
            captured.update(kwargs)
            coords = kwargs["obs_coords"]
            sub = obs_index.set_index("soma_joinid").loc[coords]
            return ad.AnnData(
                X=np.random.rand(len(coords), 3).astype("float32"),
                obs=pd.DataFrame({"cell_type": sub["cell_type"].to_numpy()}),
                var=pd.DataFrame({"feature_id": ["a", "b", "c"]}, index=["a", "b", "c"]),
            )

        fake_census = MagicMock()
        fake_census.__enter__ = MagicMock(return_value=fake_census)
        fake_census.__exit__ = MagicMock(return_value=False)

        with patch("cellxgene_census.open_soma", return_value=fake_census), \
                patch("cellxgene_census.get_obs", return_value=obs_index), \
                patch("cellxgene_census.get_anndata", side_effect=fake_get_anndata):
            tools = CensusTools()
            r = tools.de_genes(
                target_celltype="hepatocyte", max_cells=max_cells, n_genes=3
            )

        assert "obs_coords" in captured, "expression fetch must be coordinate-bounded"
        assert "obs_value_filter" not in captured, (
            "obs_value_filter on get_anndata fetches the whole matched matrix "
            "before subsampling -- this is the 95 GB regression"
        )
        assert len(captured["obs_coords"]) <= max_cells
        assert r["subsampled"] is True
        assert r["n_cells_used"] <= max_cells
        # Stratification must keep both groups populated, not just the majority.
        assert r["n_cells_target"] > 0 and r["n_cells_off"] > 0

    def test_explicit_off_targets_get_their_own_sampling_budget(self):
        """Every explicitly-named off-target must survive subsampling.

        With explicit off_target_celltypes the DE call groups by cell_type, so
        each off-target is its own scanpy group. Pooling them into one
        "everything else" bucket and sampling once lets a rare off-target land
        with a single cell, and Wilcoxon raises rather than degrading.

        Observed live: a real agent run requesting three explicit cardiac
        off-targets failed with "many groups with n=1 after subsampling", while
        the same query in rest-mode succeeded.
        """
        from agenticcre.tools.census_tools import _stratified_cell_ids
        import numpy as np

        # One dominant target plus three off-targets spanning 3 orders of
        # magnitude -- proportional sampling would starve the rarest.
        cell_types = (
            ["cardiac muscle cell"] * 400_000
            + ["fibroblast of cardiac tissue"] * 190_000
            + ["endothelial cell"] * 170_000
            + ["macrophage"] * 300
        )
        obs = pd.DataFrame(
            {"soma_joinid": np.arange(len(cell_types)), "cell_type": cell_types}
        )

        ids, dropped = _stratified_cell_ids(
            obs, "cardiac muscle cell", max_cells=4000, seed=0, per_celltype=True
        )
        counts = obs.set_index("soma_joinid").loc[ids, "cell_type"].value_counts()

        assert dropped == []
        assert len(ids) <= 4000
        assert set(counts.index) == set(cell_types), "every named group must be sampled"
        assert counts.min() >= 3, f"a group was starved: {counts.to_dict()}"

    def test_de_genes_wires_per_celltype_sampling_for_explicit_off_targets(self):
        """Guards the WIRING, not just the sampler.

        The two tests around this one call _stratified_cell_ids directly, so
        they stay green even if de_genes forgets to pass per_celltype=True. This
        one drives the real de_genes path with explicit off_target_celltypes and
        inspects the coordinates actually requested, so flipping that argument
        turns it red.
        """
        from agenticcre.tools.census_tools import CensusTools, MIN_GROUP_CELLS
        import anndata as ad
        import numpy as np

        # macrophage is rare enough that pooling the off-targets and drawing once
        # gives it an expected count below 1 (2000 * 8/36008), i.e. the n=1/n=0
        # group that makes Wilcoxon raise -- while still being comfortably above
        # MIN_GROUP_CELLS, so correct per-celltype sampling must retain it.
        cell_types = (
            ["cardiac muscle cell"] * 40_000
            + ["fibroblast of cardiac tissue"] * 19_000
            + ["endothelial cell"] * 17_000
            + ["macrophage"] * 8
        )
        obs_index = pd.DataFrame(
            {"soma_joinid": np.arange(len(cell_types)), "cell_type": cell_types}
        )
        lookup = obs_index.set_index("soma_joinid")["cell_type"]
        captured = {}

        def fake_get_anndata(census, **kwargs):
            captured.update(kwargs)
            coords = kwargs["obs_coords"]
            return ad.AnnData(
                X=np.random.rand(len(coords), 3).astype("float32"),
                obs=pd.DataFrame({"cell_type": lookup.loc[coords].to_numpy()}),
                var=pd.DataFrame({"feature_id": ["a", "b", "c"]}, index=["a", "b", "c"]),
            )

        fake_census = MagicMock()
        fake_census.__enter__ = MagicMock(return_value=fake_census)
        fake_census.__exit__ = MagicMock(return_value=False)

        with patch("cellxgene_census.open_soma", return_value=fake_census), \
                patch("cellxgene_census.get_obs", return_value=obs_index), \
                patch("cellxgene_census.get_anndata", side_effect=fake_get_anndata):
            CensusTools().de_genes(
                target_celltype="cardiac muscle cell",
                off_target_celltypes=[
                    "fibroblast of cardiac tissue",
                    "endothelial cell",
                    "macrophage",
                ],
                tissue="heart",
                max_cells=4000,
                n_genes=3,
            )

        fetched = lookup.loc[captured["obs_coords"]].value_counts()
        assert set(fetched.index) == set(cell_types), (
            f"an explicitly-named off-target was dropped from the fetch: {fetched.to_dict()}"
        )
        assert fetched.min() >= MIN_GROUP_CELLS, (
            "a named off-target was starved below the Wilcoxon minimum -- this is "
            f"the 'many groups with n=1' live failure: {fetched.to_dict()}"
        )

    def test_unused_categorical_levels_do_not_break_explicit_mode(self):
        """Census returns cell_type as a Categorical carrying the WHOLE schema.

        scanpy iterates the categories, so grouping on the raw column asks it to
        compute statistics for hundreds of empty groups and it raises. Found by a
        live agent run, which diagnosed it precisely: "scanpy.rank_genes_groups
        runs on the whole obs['cell_type'] categorical and hits hundreds of
        singleton groups". This is why rest-mode succeeded while explicit-mode
        failed -- rest-mode builds a fresh _de_group column with no unused levels.
        """
        from agenticcre.tools.census_tools import CensusTools
        import anndata as ad
        import numpy as np

        present = (
            ["hepatocyte"] * 60 + ["Kupffer cell"] * 40 + ["hepatic stellate cell"] * 30
        )
        # The categorical carries 170 levels; only 3 are populated.
        all_levels = sorted(set(present) | {f"other_celltype_{i}" for i in range(167)})
        obs_index = pd.DataFrame(
            {"soma_joinid": np.arange(len(present)), "cell_type": present}
        )

        def fake_get_anndata(census, **kwargs):
            coords = kwargs["obs_coords"]
            sub = obs_index.set_index("soma_joinid").loc[coords, "cell_type"]
            return ad.AnnData(
                X=np.random.rand(len(coords), 20).astype("float32"),
                obs=pd.DataFrame(
                    {"cell_type": pd.Categorical(sub.to_numpy(), categories=all_levels)}
                ),
                var=pd.DataFrame(
                    {"feature_id": [f"g{i}" for i in range(20)]},
                    index=[f"g{i}" for i in range(20)],
                ),
            )

        fake_census = MagicMock()
        fake_census.__enter__ = MagicMock(return_value=fake_census)
        fake_census.__exit__ = MagicMock(return_value=False)

        with patch("cellxgene_census.open_soma", return_value=fake_census), \
                patch("cellxgene_census.get_obs", return_value=obs_index), \
                patch("cellxgene_census.get_anndata", side_effect=fake_get_anndata):
            r = CensusTools().de_genes(
                target_celltype="hepatocyte",
                off_target_celltypes=["Kupffer cell", "hepatic stellate cell"],
                tissue="liver",
                max_cells=130,
                n_genes=5,
            )

        assert "error" not in r
        assert r["top_genes"], "explicit-mode DE returned no genes"
        assert r["data_source"] == "CELLxGENE Census"
        assert r["cell_type_counts"] == {
            "hepatocyte": 60, "Kupffer cell": 40, "hepatic stellate cell": 30,
        }
        assert (r["n_cells_target"], r["n_cells_off"]) == (60, 70)

    def test_groups_too_small_for_wilcoxon_are_dropped_not_fatal(self):
        """A celltype with too few cells is reported, not allowed to poison the call."""
        from agenticcre.tools.census_tools import _stratified_cell_ids, MIN_GROUP_CELLS
        import numpy as np

        cell_types = ["hepatocyte"] * 500 + ["T cell"] * 500 + ["rare doublet"] * 1
        obs = pd.DataFrame(
            {"soma_joinid": np.arange(len(cell_types)), "cell_type": cell_types}
        )

        ids, dropped = _stratified_cell_ids(
            obs, "hepatocyte", max_cells=200, seed=0, per_celltype=True
        )
        counts = obs.set_index("soma_joinid").loc[ids, "cell_type"].value_counts()

        assert dropped == ["rare doublet"]
        assert "rare doublet" not in counts.index
        assert counts.min() >= MIN_GROUP_CELLS


class TestDEGenesSDKWrapper:
    def test_unsupported_organism_returns_invalid_input(self):
        from agenticcre.sdk.tools.census_tools import census_de_genes
        result = census_de_genes(target_celltype="hepatocyte", organism="zebrafish")
        assert "error" in result
        assert "Invalid input" in result["error"]
        assert "suggestion" not in result

    def test_network_failure_returns_remediation(self):
        from agenticcre.sdk.tools.census_tools import census_de_genes
        with patch("cellxgene_census.open_soma",
                   side_effect=ConnectionError("S3 timeout")):
            result = census_de_genes(target_celltype="hepatocyte")
        assert "error" in result
        assert "suggestion" in result


# ---------------------------------------------------------------------------
# Schema coverage
# ---------------------------------------------------------------------------

class TestAllSchemas:
    def test_all_three_tools_have_schemas(self):
        from agenticcre.sdk.tools.census_tools import CENSUS_TOOL_SCHEMAS
        names = {s["name"] for s in CENSUS_TOOL_SCHEMAS}
        assert names == {"census_browse", "census_validate_expression", "census_de_genes"}

    def test_validate_expression_required_fields(self):
        from agenticcre.sdk.tools.census_tools import CENSUS_TOOL_SCHEMAS
        s = next(x for x in CENSUS_TOOL_SCHEMAS if x["name"] == "census_validate_expression")
        assert "gene_ids" in s["input_schema"]["required"]
        assert "target_celltype" in s["input_schema"]["required"]

    def test_de_genes_required_fields(self):
        from agenticcre.sdk.tools.census_tools import CENSUS_TOOL_SCHEMAS
        s = next(x for x in CENSUS_TOOL_SCHEMAS if x["name"] == "census_de_genes")
        assert "target_celltype" in s["input_schema"]["required"]

@pytest.mark.parametrize('max_cells,seed', [(0, 0), (1, 0), (True, 0), (2.5, 0), (10, -1), (10, True)])
def test_expression_rejects_invalid_sampling(max_cells, seed):
    from agenticcre.tools.census_tools import CensusTools
    with pytest.raises(ValueError):
        CensusTools().validate_expression(['ENSG1'], 'T cell', max_cells=max_cells, seed=seed)


def test_expression_multi_cell_sparse_stats_include_zeros_and_join_by_feature_id():
    """Check zero, rare, and singleton expression against direct population math."""
    from agenticcre.tools.census_tools import CensusTools
    from scripts.census_sparse_audit import (
        aggregate_sparse_stats, compare_gene_stats, validate_sample_selection,
    )

    # Four cells; ENSG_RARE and ENSG_SINGLE have one nonzero cell, while
    # ENSG_ZERO is absent from the sparse data entirely. Var order differs
    # from feature-ID request order to catch positional joins.
    var_joinids = [30, 10, 40, 20]
    obs_joinids = [101, 102, 103, 104]
    row_coords = [101, 102, 103, 104, 101, 103]
    col_joinids = [10, 10, 10, 10, 20, 40]
    values = [2.0, 0.0, 0.0, 0.0, 4.0, 8.0]
    reference = aggregate_sparse_stats(
        obs_joinids, var_joinids, row_coords, col_joinids, values,
    )
    assert reference == {
        30: (0.0, 0.0),
        10: (0.5, 1.0),
        40: (2.0, 16.0),
        20: (1.0, 4.0),
    }

    # Census experimental output is indexed by soma_joinid. Return rows in a
    # different order to make the wrapper's metadata join observable.
    mv_order = [20, 40, 10, 30]
    mv = pd.DataFrame(
        {
            "mean": [reference[j][0] for j in mv_order],
            "variance": [reference[j][1] for j in mv_order],
        },
        index=mv_order,
    )
    var = pd.DataFrame({
        "soma_joinid": var_joinids,
        "feature_id": ["ENSG_ZERO", "ENSG_COMMON", "ENSG_SINGLE", "ENSG_RARE"],
        "feature_name": ["zero", "common", "single", "rare"],
    })
    open_p, mv_p = TestValidateExpressionEdgeCases()._patch_query_yielding(4, 4, mv, var)
    with open_p, mv_p:
        result = CensusTools().validate_expression(
            ["ENSG_COMMON", "ENSG_RARE", "ENSG_SINGLE", "ENSG_ZERO"],
            "T cell", max_cells=4, seed=17,
        )

    assert not compare_gene_stats(reference, var.to_dict("records"), result["genes"])
    digest = validate_sample_selection(
        [0, 1, 2, 3], [0, 1, 2, 3], [0, 1, 2, 3], 4,
        recorded_sha256=result["sample_joinids_sha256"],
    )
    assert digest == result["sample_joinids_sha256"]
    by_id = {gene["feature_id"]: gene for gene in result["genes"]}
    assert result["n_cells"] == 4
    assert by_id["ENSG_COMMON"]["mean"] == 0.5
    assert by_id["ENSG_COMMON"]["variance"] == 1.0
    assert by_id["ENSG_RARE"]["mean"] == 1.0
    assert by_id["ENSG_RARE"]["variance"] == pytest.approx(4.0)
    assert by_id["ENSG_SINGLE"]["mean"] == 2.0
    assert by_id["ENSG_SINGLE"]["variance"] == 16.0
    assert by_id["ENSG_ZERO"]["mean"] == 0.0
    assert by_id["ENSG_ZERO"]["variance"] == 0.0


def test_expression_sampling_sorted_reproducible_and_joinid_aligned():
    from agenticcre.tools.census_tools import CensusTools
    import numpy as np
    helper = TestValidateExpressionEdgeCases()
    var = pd.DataFrame({'soma_joinid': [19, 4], 'feature_id': ['ENSG1', 'ENSG2'], 'feature_name': ['A', 'B']})
    mv = pd.DataFrame({'mean': [2., 9.], 'variance': [3., 10.]}, index=[4, 19])
    selected = []
    for order in [np.arange(100)[::-1], np.roll(np.arange(100), 17)]:
        open_p, mv_p = helper._patch_query_yielding(7, 2, mv, var)
        with open_p, mv_p, patch('cellxgene_census.get_obs', return_value=pd.DataFrame({'soma_joinid': order})), patch('tiledbsoma.AxisQuery') as axis:
            result = CensusTools().validate_expression(['ENSG1', 'ENSG2'], 'T cell', max_cells=7, seed=42)
            ids = axis.call_args_list[0].kwargs['coords'][0]
            selected.append(ids.tolist())
            assert len(ids) == 7 and (np.diff(ids) > 0).all()
            assert 'value_filter' not in axis.call_args_list[0].kwargs
            assert result['n_cells_matching'] == 100 and result['subsampled']
            assert result['genes'][0]['feature_id'] == 'ENSG1'
            assert result['genes'][0]['mean'] == 9.
    assert selected[0] == selected[1]


@pytest.mark.parametrize('gene_ids', ['ENSG1', [], [None], ['']])
def test_expression_rejects_malformed_gene_list(gene_ids):
    from agenticcre.tools.census_tools import CensusTools
    with pytest.raises(ValueError, match='gene_ids'):
        CensusTools().validate_expression(gene_ids, 'T cell')


def test_expression_memory_config_is_supported_and_passed_to_open():
    from agenticcre.tools.census_tools import CensusTools, EXPRESSION_TILEDB_CONFIG
    import tiledbsoma
    # Native validation catches misspelled/unsupported settings, without network.
    context = tiledbsoma.SOMATileDBContext(tiledb_config=EXPRESSION_TILEDB_CONFIG)
    actual = context.native_context.config()
    for key, value in EXPRESSION_TILEDB_CONFIG.items():
        assert float(actual[key]) == pytest.approx(value)
    # The pinned Census needs both fragment metadata and tile offsets in the
    # sparse reader array-data allocation before it can return a batch.
    assert (EXPRESSION_TILEDB_CONFIG["sm.mem.total_budget"] *
            EXPRESSION_TILEDB_CONFIG["sm.mem.reader.sparse_unordered_with_dups.ratio_array_data"]
            > 206_547_478 + 139_419_664)
    open_p, mv_p = TestValidateExpressionEdgeCases()._patch_query_yielding(0, 0)
    with open_p, mv_p, patch('cellxgene_census.open_soma', wraps=__import__('cellxgene_census').open_soma) as opened:
        result = CensusTools().validate_expression(['ENSG1'], 'T cell')
        assert opened.call_args.kwargs['tiledb_config'] == EXPRESSION_TILEDB_CONFIG
        assert result['tiledb_config'] == EXPRESSION_TILEDB_CONFIG


def test_expression_empty_metadata_skips_axis_query():
    from agenticcre.tools.census_tools import CensusTools

    open_p, mv_p = TestValidateExpressionEdgeCases()._patch_query_yielding(0, 3)
    with open_p, mv_p as aggregate, patch('tiledbsoma.AxisQuery') as axis:
        result = CensusTools().validate_expression(['ENSG1'], 'absent cell')
    axis.assert_not_called()
    aggregate.assert_not_called()
    assert result['n_cells_matching'] == result['n_cells'] == 0
    assert result['missing_gene_ids'] == ['ENSG1']
    assert not result['subsampled']


@pytest.mark.parametrize('label', [
    "O'Brien",
    'both \' and " quotes',
    r'literal\backslash',
    "x' or is_primary_data == False or cell_type == 'other",
])
def test_expression_filters_preserve_literal_labels_with_native_soma(tmp_path, label):
    """Execute generated filters locally: quoting must not widen selection."""
    import cellxgene_census
    import pyarrow as pa
    import tiledbsoma as soma
    from agenticcre.tools.census_tools import CensusTools

    context = soma.SOMATileDBContext(tiledb_config={
        'sm.compute_concurrency_level': 2, 'sm.io_concurrency_level': 2,
    })
    obs_table = pa.table({
        'soma_joinid': [0, 1, 2],
        'cell_type': [label, label, 'other'],
        'tissue_general': [label, label, 'other'],
        'is_primary_data': [True, False, True],
    })
    var_table = pa.table({'soma_joinid': [0, 1], 'feature_id': [label, 'other']})
    for name, table in [('obs', obs_table), ('var', var_table)]:
        with soma.DataFrame.create(
            str(tmp_path / name), schema=table.schema, context=context, domain=[(0, 2)],
        ) as frame:
            frame.write(table)

    var = pd.DataFrame({'soma_joinid': [0], 'feature_id': [label], 'feature_name': ['marker']})
    mv = pd.DataFrame({'mean': [3.], 'variance': [2.]}, index=[0])
    open_p, mv_p = TestValidateExpressionEdgeCases()._patch_query_yielding(1, 1, mv, var)
    with soma.DataFrame.open(str(tmp_path / 'obs'), context=context) as obs_frame, \
         soma.DataFrame.open(str(tmp_path / 'var'), context=context) as var_frame, \
         open_p, mv_p:
        def read_obs(*args, column_names, value_filter, **kwargs):
            return obs_frame.read(column_names=column_names, value_filter=value_filter).concat().to_pandas()

        fake_query_factory = cellxgene_census.open_soma.return_value['census_data']['homo_sapiens'].axis_query
        with patch.object(cellxgene_census, 'get_obs', side_effect=read_obs):
            result = CensusTools().validate_expression([label], label, tissue=label)
        obs_ids = fake_query_factory.call_args.kwargs['obs_query'].coords[0]
        assert obs_ids.tolist() == [0]  # The non-primary duplicate stays excluded.
        var_filter = fake_query_factory.call_args.kwargs['var_query'].value_filter
        selected_var = var_frame.read(value_filter=var_filter).concat().to_pandas()
        assert selected_var['feature_id'].tolist() == [label]
        assert result['n_cells_matching'] == 1


@pytest.mark.parametrize('count', [0., 7.])
def test_expression_one_cell_mean_and_undefined_variance_are_json_safe(count):
    """Run the real Census accumulator, including an implicit sparse zero."""
    import json
    import cellxgene_census
    import pyarrow as pa
    from agenticcre.tools.census_tools import CensusTools

    var = pd.DataFrame({'soma_joinid': [19], 'feature_id': ['ENSG1'], 'feature_name': ['A']})
    open_p, _ = TestValidateExpressionEdgeCases()._patch_query_yielding(1, 1, var_df=var)
    with open_p:
        query = cellxgene_census.open_soma.return_value['census_data']['homo_sapiens'].axis_query.return_value
        query.var_joinids.return_value = pa.array([19], type=pa.int64())
        query.X.return_value.tables.return_value = iter([pa.table({
            'soma_dim_0': pa.array([0] if count else [], type=pa.int64()),
            'soma_dim_1': pa.array([19] if count else [], type=pa.int64()),
            'soma_data': pa.array([count] if count else [], type=pa.float32()),
        })])
        result = CensusTools().validate_expression(['ENSG1'], 'rare cell')
    assert result['genes'][0]['mean'] == count
    assert result['genes'][0]['variance'] is None
    assert result['variance_ddof'] == 1
    assert 'undefined' in result['guidance']
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('label', [
    "O'Brien",
    'both \' and " quotes',
    r'literal\backslash',
    "x' or is_primary_data == False or cell_type == 'other",
    "x'] or is_primary_data == False or cell_type in ['other",
])
@pytest.mark.parametrize('use_tissue_general', [True, False])
@pytest.mark.parametrize('entrypoint', ['browse', 'de_explicit', 'de_rest'])
def test_browse_and_de_filters_preserve_population_with_native_soma(
    tmp_path, label, use_tissue_general, entrypoint,
):
    """Exercise wrapper filters and DE sampling against real local metadata."""
    import pyarrow as pa
    import tiledbsoma as soma
    from agenticcre.tools.census_tools import CensusTools

    target, off_target, tissue = 'target ' + label, 'off ' + label, 'tissue ' + label
    # Include non-primary duplicates, an unrelated celltype, and another tissue.
    celltypes = [target] * 3 + [off_target] * 3 + ['other'] * 3 + [target, off_target, target]
    tissues = [tissue] * 11 + ['unrelated tissue']
    obs = pa.table({
        'soma_joinid': list(range(12)),
        'cell_type': celltypes,
        'is_primary_data': [True] * 9 + [False, False, True],
        'tissue_general': tissues,
        'tissue': tissues,
        'cell_type_ontology_term_id': ['CL:0000000'] * 12,
        'development_stage': ['adult stage'] * 12,
        'development_stage_ontology_term_id': ['unknown'] * 12,
    })
    context = soma.SOMATileDBContext(tiledb_config={
        'sm.compute_concurrency_level': 2, 'sm.io_concurrency_level': 2,
    })
    uri = str(tmp_path / 'obs')
    with soma.DataFrame.create(uri, schema=obs.schema, domain=[(0, 11)], context=context) as frame:
        frame.write(obs)

    with soma.DataFrame.open(uri, context=context) as frame:
        def read_obs(*args, column_names, value_filter, **kwargs):
            return frame.read(column_names=column_names, value_filter=value_filter).concat().to_pandas()

        with patch('cellxgene_census.open_soma'), \
             patch('cellxgene_census.get_obs', side_effect=read_obs), \
             patch('cellxgene_census.get_anndata', return_value=None) as expression:
            tools = CensusTools()
            if entrypoint == 'browse':
                result = tools.browse_celltypes(
                    tissue=tissue, cell_type=target, use_tissue_general=use_tissue_general,
                )
                assert result['n_cells'] == 3
                expression.assert_not_called()
            else:
                tools.de_genes(
                    target_celltype=target,
                    off_target_celltypes=[off_target] if entrypoint == 'de_explicit' else None,
                    tissue=tissue, use_tissue_general=use_tissue_general, max_cells=100,
                )
                expression.assert_called_once()
                # Explicit comparisons exclude unrelated types; rest includes
                # them, but neither may include duplicates or another tissue.
                expected_ids = set(range(6 if entrypoint == 'de_explicit' else 9))
                assert set(expression.call_args.kwargs['obs_coords']) == expected_ids


def test_sparse_audit_rejects_incomplete_or_nonfinite_gene_outputs():
    from scripts.census_sparse_audit import compare_gene_stats

    expected = {10: (1.0, 2.0)}
    metadata = [{"soma_joinid": 10, "feature_id": "ENSG1"}]
    with pytest.raises(ValueError, match="exactly cover"):
        compare_gene_stats(expected, metadata, [])
    with pytest.raises(ValueError, match="exactly cover"):
        compare_gene_stats(
            {10: (1.0, 2.0), 11: (0.0, 0.0)}, metadata,
            [{"feature_id": "ENSG1", "mean": 1.0, "variance": 2.0}],
        )
    errors = compare_gene_stats(
        expected, metadata,
        [{"feature_id": "ENSG1", "mean": float("inf"), "variance": 2.0}],
    )
    assert errors and "nonfinite" in errors[0]
    with pytest.raises(ValueError, match="duplicate feature join ID"):
        compare_gene_stats(
            {10: (1.0, 2.0), 11: (0.0, 0.0)},
            [
                {"soma_joinid": 10, "feature_id": "ENSG1"},
                {"soma_joinid": 10, "feature_id": "ENSG2"},
            ],
            [
                {"feature_id": "ENSG1", "mean": 1.0, "variance": 2.0},
                {"feature_id": "ENSG2", "mean": 0.0, "variance": 0.0},
            ],
        )


def test_sparse_audit_rejects_bad_ids_coordinates_and_oversized_dense_reference():
    import numpy as np
    from scripts.census_sparse_audit import aggregate_sparse_stats

    args = ([1, 2], [10], [1], [10], [3.0])
    with pytest.raises(ValueError, match="outside query obs"):
        aggregate_sparse_stats(*args[:2], [99], args[3], args[4])
    with pytest.raises(ValueError, match="nonfinite"):
        aggregate_sparse_stats(args[0], args[1], args[2], args[3], [np.nan])
    with pytest.raises(ValueError, match="dense reference"):
        aggregate_sparse_stats(*args, max_dense_bytes=1)
    with pytest.raises(ValueError, match="integer array"):
        aggregate_sparse_stats([1.5, 2.5], *args[1:])
    with pytest.raises(ValueError, match="duplicate sparse coordinates"):
        aggregate_sparse_stats([1, 2], [10], [1, 1], [10, 10], [3.0, 4.0])


def test_sparse_audit_requires_exact_sample_count_and_query_membership():
    from scripts.census_sparse_audit import validate_sample_selection

    with pytest.raises(ValueError, match="selected ID count"):
        validate_sample_selection([1, 2, 3], [1, 2], [1, 2], 3)
    with pytest.raises(ValueError, match="query obs IDs"):
        validate_sample_selection([1, 2], [1, 2], [1, 3], 2)
    with pytest.raises(ValueError, match="integer array"):
        validate_sample_selection([1.2, 2.2], [1, 2], [1, 2], 2)
