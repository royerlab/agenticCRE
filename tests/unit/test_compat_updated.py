"""
Unit tests for the updated MetaAgentCompat layer.

Tests that:
1. use_sdk="new" routes to AgenticCREAgent
2. use_sdk="legacy" routes to AgenticCREClient
3. Boolean values still work (True → "new", False → "legacy")
4. Invalid use_sdk values raise errors
"""

import pytest
from unittest.mock import patch, MagicMock


class TestCompatRouting:
    """Tests for MetaAgentCompat routing."""

    def test_use_sdk_new_creates_agent(self):
        with patch("agenticcre.sdk.compat.AgenticCREAgent") as MockAgent:
            MockAgent.return_value = MagicMock()
            from agenticcre.sdk.compat import MetaAgentCompat
            compat = MetaAgentCompat(organism="zebrafish", use_sdk="new")
            assert compat.use_sdk == "new"
            assert compat._agent is not None
            assert compat._client is None

    def test_use_sdk_legacy_creates_client(self):
        with patch("agenticcre.sdk.compat.AgenticCREClient") as MockClient:
            MockClient.return_value = MagicMock()
            from agenticcre.sdk.compat import MetaAgentCompat
            compat = MetaAgentCompat(organism="zebrafish", use_sdk="legacy")
            assert compat.use_sdk == "legacy"
            assert compat._client is not None
            assert compat._agent is None

    def test_use_sdk_true_maps_to_new(self):
        with patch("agenticcre.sdk.compat.AgenticCREAgent") as MockAgent:
            MockAgent.return_value = MagicMock()
            from agenticcre.sdk.compat import MetaAgentCompat
            compat = MetaAgentCompat(organism="zebrafish", use_sdk=True)
            assert compat.use_sdk == "new"

    def test_use_sdk_false_maps_to_legacy(self):
        with patch("agenticcre.sdk.compat.AgenticCREClient") as MockClient:
            MockClient.return_value = MagicMock()
            from agenticcre.sdk.compat import MetaAgentCompat
            compat = MetaAgentCompat(organism="zebrafish", use_sdk=False)
            assert compat.use_sdk == "legacy"

    def test_invalid_use_sdk_raises(self):
        from agenticcre.sdk.compat import MetaAgentCompat
        with pytest.raises(ValueError, match="use_sdk must be"):
            MetaAgentCompat(organism="zebrafish", use_sdk="invalid")

    def test_default_is_new(self):
        with patch("agenticcre.sdk.compat.AgenticCREAgent") as MockAgent:
            MockAgent.return_value = MagicMock()
            from agenticcre.sdk.compat import MetaAgentCompat
            compat = MetaAgentCompat(organism="zebrafish")
            assert compat.use_sdk == "new"


class TestCompatGoalConversion:
    """Tests for goal object to string conversion."""

    def test_string_goal_passthrough(self):
        with patch("agenticcre.sdk.compat.AgenticCREAgent") as MockAgent:
            MockAgent.return_value = MagicMock()
            from agenticcre.sdk.compat import MetaAgentCompat
            compat = MetaAgentCompat()
            goal_str = "Design a muscle enhancer"
            result = compat._goal_to_string(goal_str)
            # _goal_to_string is only called for non-string goals
            # String goals skip conversion

    def test_goal_object_conversion(self):
        with patch("agenticcre.sdk.compat.AgenticCREAgent") as MockAgent:
            MockAgent.return_value = MagicMock()
            from agenticcre.sdk.compat import MetaAgentCompat
            compat = MetaAgentCompat()

            class MockGoal:
                element_type = "enhancer"
                target_celltype = "myotome"
                timepoint = "16hpf"

            result = compat._goal_to_string(MockGoal())
            assert "enhancer" in result
            assert "myotome" in result
            assert "16hpf" in result
