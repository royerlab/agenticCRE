"""The legacy agents must not depend on the top-level ``virtual_lab`` name.

``virtual-lab`` is a separate PyPI distribution (zou-group/virtual-lab). Shipping
our own ``virtual_lab/__init__.py`` and ``virtual_lab/agent.py`` makes pip resolve
two distributions that claim the same paths by last-writer-wins, with no warning.
The ``Agent`` base class now lives in ``agenticcre.agents.base_agent`` instead.
"""

import subprocess
import sys

import pytest


REPO_SRC = str(__import__("pathlib").Path(__file__).resolve().parents[2] / "src")


class TestNoVirtualLabImport:
    """The import graph below ``agenticcre.agents`` must stay free of the name."""

    def test_importing_base_agent_does_not_load_virtual_lab(self):
        # A subprocess, because an earlier test in this session may already have
        # imported the module and poisoned sys.modules.
        probe = (
            "import sys; sys.path.insert(0, %r);"
            " import agenticcre.agents.base_agent;"
            " print('virtual_lab' in sys.modules)" % REPO_SRC
        )
        result = subprocess.run(
            [sys.executable, "-I", "-c", probe],
            text=True, capture_output=True, timeout=180,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert result.stdout.strip() == "False", result.stdout + result.stderr

    def test_legacy_agents_still_import(self):
        from agenticcre.agents import BiologicalAgent, DesignAgent, MetaAgent

        assert BiologicalAgent is not None
        assert DesignAgent is not None
        assert MetaAgent is not None


class TestAgentContract:
    """The folded base class keeps the field order and default it shipped with."""

    def test_agent_is_importable_from_base_agent(self):
        from agenticcre.agents.base_agent import Agent

        assert Agent is not None

    def test_positional_field_order(self):
        from agenticcre.agents.base_agent import Agent

        agent = Agent("Design Specialist", "optimization", "design enhancers", "select tools")
        assert agent.title == "Design Specialist"
        assert agent.expertise == "optimization"
        assert agent.goal == "design enhancers"
        assert agent.role == "select tools"

    def test_model_default(self):
        from agenticcre.agents.base_agent import Agent

        assert Agent("t", "e", "g", "r").model == "claude-sonnet-4"
        assert Agent("t", "e", "g", "r", "gpt-4o").model == "gpt-4o"

    def test_prompt_is_built_from_metadata(self):
        from agenticcre.agents.base_agent import Agent

        prompt = Agent("Design Specialist", "optimization", "design enhancers", "select tools").prompt
        assert "You are Design Specialist." in prompt
        assert "Expertise: optimization" in prompt
        assert "Goal: design enhancers" in prompt
        assert "Role: select tools" in prompt

    def test_repr(self):
        from agenticcre.agents.base_agent import Agent

        assert repr(Agent("t", "e", "g", "r")) == "Agent(title='t', model='claude-sonnet-4')"

    def test_biological_agent_inherits_the_base_class(self):
        from agenticcre.agents.base_agent import Agent, BiologicalAgent

        assert issubclass(BiologicalAgent, Agent)
        # BiologicalAgent forwards the five base fields positionally.
        agent = BiologicalAgent("t", "e", "g", "r")
        assert agent.model == "claude-opus-4-6"
        assert agent.prompt.startswith("You are t.")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
