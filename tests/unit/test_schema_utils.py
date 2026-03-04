"""
Unit tests for MCP schema conversion utilities.

Tests the schema_utils module that converts existing Anthropic API
tool schemas to SDK @tool format and enriches descriptions.
"""

import pytest

from agenticcre.mcp.schema_utils import get_risk_tier, enrich_description
from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION


class TestGetRiskTier:
    """Tests for get_risk_tier()."""

    def test_all_high_risk_tools(self):
        high_risk = [k for k, v in TOOL_RISK_CLASSIFICATION.items() if v == "HIGH"]
        for tool_name in high_risk:
            assert get_risk_tier(tool_name) == "HIGH", f"{tool_name} should be HIGH"

    def test_all_medium_risk_tools(self):
        medium_risk = [k for k, v in TOOL_RISK_CLASSIFICATION.items() if v == "MEDIUM"]
        for tool_name in medium_risk:
            assert get_risk_tier(tool_name) == "MEDIUM", f"{tool_name} should be MEDIUM"

    def test_all_low_risk_tools(self):
        low_risk = [k for k, v in TOOL_RISK_CLASSIFICATION.items() if v == "LOW"]
        for tool_name in low_risk:
            assert get_risk_tier(tool_name) == "LOW", f"{tool_name} should be LOW"

    def test_unknown_tool_defaults_to_medium(self):
        assert get_risk_tier("nonexistent_tool") == "MEDIUM"
        assert get_risk_tier("") == "MEDIUM"


class TestEnrichDescription:
    """Tests for enrich_description()."""

    def test_basic_enrichment(self):
        result = enrich_description("Do something", "decima_predict")
        assert "Do something" in result
        assert "Risk: MEDIUM" in result
        assert result.endswith(".")

    def test_with_when_to_use(self):
        result = enrich_description(
            "Predict activity",
            "decima_predict",
            when_to_use="Use before optimization",
        )
        assert "Use before optimization" in result

    def test_with_prerequisites(self):
        result = enrich_description(
            "Optimize",
            "decima_optimize",
            prerequisites="Run filter_tasks first",
        )
        assert "Prerequisites: Run filter_tasks first" in result
        assert "Risk: HIGH" in result

    def test_risk_override(self):
        result = enrich_description(
            "Some tool",
            "decima_predict",  # normally MEDIUM
            risk_tier="LOW",
        )
        assert "Risk: LOW" in result

    def test_trailing_periods_stripped(self):
        result = enrich_description(
            "Description with period.",
            "decima_predict",
            when_to_use="Use this.",
            prerequisites="Need data.",
        )
        # Should not have double periods
        assert ".." not in result

    def test_full_enrichment(self):
        result = enrich_description(
            "Optimize a DNA sequence",
            "decima_optimize",
            when_to_use="Use for de novo design",
            prerequisites="Run filter_tasks first",
        )
        assert "Optimize a DNA sequence" in result
        assert "Use for de novo design" in result
        assert "Prerequisites: Run filter_tasks first" in result
        assert "Risk: HIGH" in result
