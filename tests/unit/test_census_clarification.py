"""Unit tests for the Census disambiguation enrichments.

Covers:
- `_classify_stage` prefix-based stage classifier (no OBO traversal)
- `_predominant_stage` skew-threshold aggregator
- `_celltype_stats` per-cell-type ontology + stage breakdown
- `_coverage_summary` matched-fraction + overall stage mix
- `CensusTools.browse_celltypes` Mode A & D return the new keys
  and remain backward-compatible when fixtures lack the new obs columns.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------


class TestClassifyStage:
    def test_human_fetal_labels(self):
        from agenticcre.tools.census_tools import _classify_stage

        assert _classify_stage("11th week post-fertilization stage") == "prenatal"
        assert _classify_stage("17th week post-fertilization stage") == "prenatal"
        assert _classify_stage("Carnegie stage 14") == "prenatal"

    def test_human_adult_labels(self):
        from agenticcre.tools.census_tools import _classify_stage

        assert _classify_stage("45-year-old stage") == "postnatal"
        assert _classify_stage("3-month-old stage") == "postnatal"
        assert _classify_stage("human adult stage") == "postnatal"

    def test_mouse_labels(self):
        from agenticcre.tools.census_tools import _classify_stage

        assert _classify_stage("Theiler stage 21") == "prenatal"
        assert _classify_stage("20-month-old stage and over") == "postnatal"
        assert _classify_stage("12-week-old stage") == "postnatal"
        assert _classify_stage("3-day-old stage") == "postnatal"

    def test_empty_or_unknown(self):
        from agenticcre.tools.census_tools import _classify_stage

        assert _classify_stage(None) == "other"
        assert _classify_stage("") == "other"
        assert _classify_stage("unknown") == "other"


class TestPredominantStage:
    def test_pure_prenatal(self):
        from agenticcre.tools.census_tools import _predominant_stage

        assert _predominant_stage({"prenatal": 100, "postnatal": 0, "other": 0}) == "prenatal"

    def test_pure_postnatal(self):
        from agenticcre.tools.census_tools import _predominant_stage

        assert _predominant_stage({"prenatal": 0, "postnatal": 100, "other": 0}) == "postnatal"

    def test_mixed_at_50_50(self):
        from agenticcre.tools.census_tools import _predominant_stage

        assert _predominant_stage({"prenatal": 50, "postnatal": 50, "other": 0}) == "mixed"

    def test_skew_threshold_default_80pct(self):
        from agenticcre.tools.census_tools import _predominant_stage

        # 80/20 → prenatal (>= 0.8)
        assert _predominant_stage({"prenatal": 80, "postnatal": 20, "other": 0}) == "prenatal"
        # 79/21 → mixed
        assert _predominant_stage({"prenatal": 79, "postnatal": 21, "other": 0}) == "mixed"

    def test_empty(self):
        from agenticcre.tools.census_tools import _predominant_stage

        assert _predominant_stage({"prenatal": 0, "postnatal": 0, "other": 0}) == "other"


# ---------------------------------------------------------------------------
# browse_celltypes integration with enriched obs
# ---------------------------------------------------------------------------


def _patch_census(get_obs_return):
    fake_census = MagicMock()
    fake_census.__enter__ = MagicMock(return_value=fake_census)
    fake_census.__exit__ = MagicMock(return_value=False)
    return (
        patch("cellxgene_census.open_soma", return_value=fake_census),
        patch("cellxgene_census.get_obs", return_value=get_obs_return),
    )


@pytest.fixture
def heart_cardiomyocyte_obs():
    """Mirror the production cardiomyocyte mishap: heart has 6M cells, but
    `contains="cardiomyocyte"` matches only a tiny fetal-only slice — the
    canonical Census label for fetal heart muscle is 'cardiac muscle cell'.
    """
    rows = []
    # 84K fetal cardiac muscle cells (the actual fetal majority — but the
    # bug is that contains='cardiomyocyte' MISSES this label entirely)
    rows.extend([{
        "cell_type": "cardiac muscle cell",
        "cell_type_ontology_term_id": "CL:0000746",
        "tissue_general": "heart",
        "development_stage": "13th week post-fertilization stage",
        "development_stage_ontology_term_id": "HsapDv:0000049",
    }] * 200)
    # 1,310 fetal cardiomyocyte — the slice the buggy substring search hits
    rows.extend([{
        "cell_type": "fetal cardiomyocyte",
        "cell_type_ontology_term_id": "CL:0002494",
        "tissue_general": "heart",
        "development_stage": "15th week post-fertilization stage",
        "development_stage_ontology_term_id": "HsapDv:0000051",
    }] * 50)
    # 1,067 adult ventricular cardiac muscle cells
    rows.extend([{
        "cell_type": "ventricular cardiac muscle cell",
        "cell_type_ontology_term_id": "CL:0002494",
        "tissue_general": "heart",
        "development_stage": "45-year-old stage",
        "development_stage_ontology_term_id": "HsapDv:0000139",
    }] * 30)
    # Heart filler so the heart total is large
    rows.extend([{
        "cell_type": "fibroblast",
        "cell_type_ontology_term_id": "CL:0000057",
        "tissue_general": "heart",
        "development_stage": "45-year-old stage",
        "development_stage_ontology_term_id": "HsapDv:0000139",
    }] * 1000)
    return pd.DataFrame(rows)


class TestModeAEnrichment:
    def test_mode_a_returns_stage_breakdown_per_celltype(self, heart_cardiomyocyte_obs):
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(heart_cardiomyocyte_obs)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(
                organism="human", tissue="heart", top_n=10
            )
        assert result["mode"] == "celltypes_in_tissue"
        # Each celltype row has the new disambiguation fields
        for row in result["top_celltypes"]:
            assert "cell_type_ontology_term_id" in row
            assert "stage_breakdown" in row
            assert set(row["stage_breakdown"].keys()) == {"prenatal", "postnatal", "other"}
            assert "predominant_stage" in row

    def test_mode_a_returns_coverage_summary(self, heart_cardiomyocyte_obs):
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(heart_cardiomyocyte_obs)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(
                organism="human", tissue="heart", top_n=10
            )
        cov = result["coverage_summary"]
        assert cov["tissue_scope"] == "tissue_general"
        assert cov["total_cells_in_tissue"] == 1280
        assert cov["matched_cells"] == 1280  # no contains filter → all
        assert cov["matched_fraction"] == 1.0
        # Heart fixture is heavily prenatal-mixed-with-adult
        assert cov["stage_mix"]["prenatal"] + cov["stage_mix"]["postnatal"] > 0
        assert cov["predominant_stage_overall"] in {"prenatal", "postnatal", "mixed", "other"}

    def test_mode_a_cardiomyocyte_contains_triggers_low_coverage(
        self, heart_cardiomyocyte_obs
    ):
        """The buggy contains='cardiomyocyte' should produce a low matched_fraction
        — the agent's clarification gate then fires."""
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(heart_cardiomyocyte_obs)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(
                organism="human",
                tissue="heart",
                contains="cardiomyocyte",
                top_n=10,
            )
        cov = result["coverage_summary"]
        assert cov["total_cells_in_tissue"] == 1280
        # Only 'fetal cardiomyocyte' (50 cells) matches the substring;
        # 'cardiac muscle cell' (200 cells) does NOT.
        assert cov["matched_cells"] == 50
        assert cov["matched_fraction"] == pytest.approx(50 / 1280, abs=1e-3)
        assert cov["n_distinct_celltypes_matched"] == 1
        # Stage of the matched slice is purely prenatal
        assert cov["predominant_stage_overall"] == "prenatal"
        # The single matched row also flags prenatal
        row = result["top_celltypes"][0]
        assert row["cell_type"] == "fetal cardiomyocyte"
        assert row["predominant_stage"] == "prenatal"
        assert row["stage_breakdown"]["prenatal"] == 50
        assert row["stage_breakdown"]["postnatal"] == 0

    def test_mode_a_backward_compat_when_dev_stage_missing(self):
        """Old fixtures without development_stage / ontology columns still work."""
        from agenticcre.tools.census_tools import CensusTools

        obs = pd.DataFrame({
            "cell_type": ["hepatocyte"] * 100 + ["T cell"] * 80,
            "tissue_general": ["liver"] * 180,
        })
        open_soma_p, get_obs_p = _patch_census(obs)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(organism="human", tissue="liver", top_n=10)
        # No crash; new keys are present but all "other" stage
        assert result["coverage_summary"]["total_cells_in_tissue"] == 180
        for row in result["top_celltypes"]:
            assert row["stage_breakdown"]["prenatal"] == 0
            assert row["stage_breakdown"]["postnatal"] == 0
            # All rows have unknown stage → "other"
            assert row["stage_breakdown"]["other"] == row["n_cells"]
            assert row["predominant_stage"] == "other"
            assert row["cell_type_ontology_term_id"] == ""


class TestModeDEnrichment:
    def test_mode_d_atlas_wide_has_coverage_summary(self, heart_cardiomyocyte_obs):
        from agenticcre.tools.census_tools import CensusTools

        open_soma_p, get_obs_p = _patch_census(heart_cardiomyocyte_obs)
        with open_soma_p, get_obs_p:
            tools = CensusTools()
            result = tools.browse_celltypes(
                organism="human", contains=None, top_n=10
            )
        assert result["mode"] == "atlas_wide"
        assert "coverage_summary" in result
        assert result["coverage_summary"]["n_distinct_celltypes_matched"] >= 1


class TestMammalianAtlasesSurfacing:
    def test_tissue_to_celltypes_passes_coverage_summary(
        self, heart_cardiomyocyte_obs
    ):
        """End-to-end through the mammalian wrapper: coverage_summary lifts to
        the top level of the agent-facing dict, not buried in `raw`."""
        from agenticcre.data import mammalian_atlases

        open_soma_p, get_obs_p = _patch_census(heart_cardiomyocyte_obs)
        with open_soma_p, get_obs_p:
            result = mammalian_atlases.tissue_to_celltypes(
                tissue="heart",
                organism="human",
                contains="cardiomyocyte",
                top_n=10,
            )
        assert "coverage_summary" in result
        assert result["coverage_summary"]["matched_cells"] == 50
        # Per-celltype enrichment also propagates through unchanged
        assert result["celltypes"][0]["predominant_stage"] == "prenatal"
        assert "cell_type_ontology_term_id" in result["celltypes"][0]
