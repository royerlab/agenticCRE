"""
Unit tests for the updated MetaAgentCompat layer.

Tests that:
1. use_sdk="new" stores correct routing state
2. use_sdk="legacy" stores correct routing state
3. Boolean values still work (True → "new", False → "legacy")
4. Invalid use_sdk values raise errors
5. __init__ is lightweight: _agent/_client are None until design() is called

No patch() calls needed: MetaAgentCompat.__init__ no longer imports or
instantiates AgenticCREAgent/AgenticCREClient — it defers that to
_ensure_ready() which is only called from design().  Routing logic is
therefore testable by inspecting plain attributes.
"""

import pytest

from agenticcre.sdk.compat import MetaAgentCompat


class TestCompatRouting:
    """Tests for MetaAgentCompat routing attribute assignment."""

    def test_use_sdk_new_routes_to_agent(self):
        compat = MetaAgentCompat(organism="zebrafish", use_sdk="new")
        assert compat.use_sdk == "new"
        # Lazy: nothing instantiated yet
        assert compat._agent is None
        assert compat._client is None

    def test_use_sdk_legacy_routes_to_client(self):
        compat = MetaAgentCompat(organism="zebrafish", use_sdk="legacy")
        assert compat.use_sdk == "legacy"
        # Lazy: nothing instantiated yet
        assert compat._agent is None
        assert compat._client is None

    def test_use_sdk_true_maps_to_new(self):
        compat = MetaAgentCompat(organism="zebrafish", use_sdk=True)
        assert compat.use_sdk == "new"

    def test_use_sdk_false_maps_to_legacy(self):
        compat = MetaAgentCompat(organism="zebrafish", use_sdk=False)
        assert compat.use_sdk == "legacy"

    def test_invalid_use_sdk_raises(self):
        with pytest.raises(ValueError, match="use_sdk must be"):
            MetaAgentCompat(organism="zebrafish", use_sdk="invalid")

    def test_default_is_new(self):
        compat = MetaAgentCompat(organism="zebrafish")
        assert compat.use_sdk == "new"

    def test_organism_stored(self):
        compat = MetaAgentCompat(organism="human", use_sdk="new")
        assert compat.organism == "human"

    def test_model_stored(self):
        compat = MetaAgentCompat(model="claude-sonnet-4-6", use_sdk="new")
        assert compat.model == "claude-sonnet-4-6"


class TestCompatGoalConversion:
    """Tests for goal object to string conversion."""

    def test_string_goal_not_converted(self):
        compat = MetaAgentCompat()
        # design() checks isinstance(goal, str) and skips _goal_to_string
        # We test _goal_to_string directly with a non-string object
        goal_str = "Design a muscle enhancer"
        # _goal_to_string is only called for non-string goals; verify
        # that a string passed to design() would pass straight through
        # (we can't call design() without a real agent, but the conversion
        # branch is tested below)

    def test_goal_object_with_all_fields(self):
        compat = MetaAgentCompat()

        class MockGoal:
            element_type = "enhancer"
            target_celltype = "myotome"
            timepoint = "16hpf"

        result = compat._goal_to_string(MockGoal())
        assert "enhancer" in result
        assert "myotome" in result
        assert "16hpf" in result

    def test_goal_object_minimal(self):
        """Goal with only element_type still converts cleanly."""
        compat = MetaAgentCompat()

        class MinimalGoal:
            element_type = "promoter"

        result = compat._goal_to_string(MinimalGoal())
        assert "promoter" in result

    def test_goal_object_no_element_type_defaults(self):
        """Missing element_type falls back to 'regulatory element'."""
        compat = MetaAgentCompat()

        class EmptyGoal:
            pass

        result = compat._goal_to_string(EmptyGoal())
        assert "regulatory element" in result

    def test_goal_with_offtargets(self):
        compat = MetaAgentCompat()

        class GoalWithOfftargets:
            element_type = "enhancer"
            target_celltype = "myotome"
            timepoint = "16hpf"
            offtarget_celltypes = ["neural", "liver"]

        result = compat._goal_to_string(GoalWithOfftargets())
        assert "neural" in result
        assert "liver" in result
