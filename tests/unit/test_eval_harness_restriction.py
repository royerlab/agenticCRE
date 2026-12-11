"""The mammalian live-biologist harness must deny the optimizer at the SDK boundary.

Background
----------
``_restrict_to_biologist()`` used to patch ``get_all_agents`` only. That drops the
two other role agents, so the orchestrator cannot *delegate* optimization — but
the orchestrator's own tool grant was untouched, and ``HARNESS_TOOLS`` carries
``mcp__optimization__*``. Recorded sessions confirm the sub-agent never
ran at all (0 Task calls), so every call came from the orchestrator with the
optimizer still on its list.

Two properties these tests pin, in increasing strength:

1. ``get_all_agents`` returns the biologist alone. This is the WEAK check, and it
   passed while the optimizer stayed reachable — asserting it alone is what let
   the false guarantee survive.
2. The optimizer is denied through ``disallowed_tools`` while preserving the
   execution profile's existing restrictions. ``allowed_tools`` grants automatic
   approval; removing a name does not exclude the tool. Optimizer denies remain
   necessary under both the default tool-only and explicit trusted-shell profiles.

These tests assert the deny reaches the SDK boundary. They do NOT prove the CLI
refuses an optimizer call at runtime; that needs a live session.
"""

import importlib.util
import inspect
import sys
from pathlib import Path

from unittest.mock import patch

import pytest

import agenticcre.agent as agent_mod
from agenticcre.agent import AgenticCREAgent
from agenticcre.sdk.execution_profile import BLOCKED_BUILTINS, BLOCKED_REPORT_TOOLS

_SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts/e2e-tests/mammalian_live_biologist_eval.py"
)
_spec = importlib.util.spec_from_file_location("mammalian_live_biologist_eval", _SCRIPT)
harness = importlib.util.module_from_spec(_spec)
sys.modules["mammalian_live_biologist_eval"] = harness
_spec.loader.exec_module(harness)


@pytest.fixture
def restricted():
    """Apply the harness restriction, then undo every global it patches.

    ``_restrict_to_biologist()`` rebinds module-level names, so without this the
    restriction leaks into unrelated tests in the same session.
    """
    saved_get_all_agents = agent_mod.get_all_agents
    saved_build_options = AgenticCREAgent._build_options
    harness._restrict_to_biologist()
    try:
        yield
    finally:
        agent_mod.get_all_agents = saved_get_all_agents
        AgenticCREAgent._build_options = saved_build_options


def _build(organism="human", **kwargs):
    with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}):
        return AgenticCREAgent(organism=organism, **kwargs)._build_options("goal")


def test_restricted_factory_matches_sdk_call_signature(restricted):
    from agenticcre.sdk_agents import get_all_agents

    def call_parameters(factory):
        return [
            (parameter.name, parameter.kind, parameter.default)
            for parameter in inspect.signature(factory).parameters.values()
        ]

    assert call_parameters(agent_mod.get_all_agents) == call_parameters(get_all_agents)
    assert set(agent_mod.get_all_agents("human", optimizer="ledidi")) == {"biologist-agent"}


def test_weak_check_alone_does_not_establish_the_restriction(restricted):
    """Registering one agent is necessary and NOT sufficient.

    This assertion also passed against the buggy version. It is kept to mark the
    trap: a reader who checks only this concludes the optimizer is unreachable.
    """
    assert sorted(agent_mod.get_all_agents("human")) == ["biologist-agent"]


def test_optimizer_server_denied_at_the_sdk_boundary(restricted):
    options = _build()
    denied = list(options.disallowed_tools or [])
    assert denied, "disallowed_tools is empty, so nothing is denied"
    assert "mcp__optimization__*" in denied
    # The wildcard alone relies on CLI glob support, so the concrete entry
    # points are named too.
    for tool in ("optimize_sequence", "decima_optimize", "grelu_optimize",
                 "ledidi_optimize", "multi_init_optimize"):
        assert f"mcp__optimization__{tool}" in denied, f"{tool} not denied"


def test_mammalian_optimize_denied_although_its_server_stays_granted(restricted):
    """``mammalian_optimize`` lives on the mammalian server, not the optimization
    server, and the harness needs the rest of that server. Denying
    ``mcp__optimization__*`` alone leaves this optimizer reachable."""
    options = _build()
    assert "mcp__mammalian__mammalian_optimize" in (options.disallowed_tools or [])


def test_read_only_mammalian_tools_survive_the_deny(restricted):
    """The harness measures Census grounding and one prediction. Denying the
    optimizer must not take those with it."""
    options = _build()
    denied = list(options.disallowed_tools or [])
    for keep in ("mcp__mammalian__mammalian_predict",
                 "mcp__mammalian__mammalian_list_celltypes",
                 "mcp__mammalian__mammalian_known_cres"):
        assert keep not in denied
    assert "mcp__mammalian__*" in options.allowed_tools
    assert "mcp__discovery__*" in options.allowed_tools


def test_optimizer_wildcard_removed_from_the_grant(restricted):
    """Belt and braces alongside the deny: stop advertising the optimizer."""
    options = _build()
    assert "mcp__optimization__*" not in options.allowed_tools


@pytest.mark.parametrize("profile", ["tool-only", "trusted-shell"])
@pytest.mark.parametrize("hooks", [False, True])
@pytest.mark.parametrize("use_harness", [False, True])
def test_eval_denies_compose_with_profile_at_sdk_boundary(restricted, profile, hooks, use_harness):
    """Evaluation narrows either profile without replacing its existing policy."""
    options = _build(execution_profile=profile, enable_sdk_hooks=hooks, use_harness=use_harness)
    denied = set(options.disallowed_tools)
    assert set(harness.DENIED_OPTIMIZER_TOOLS) <= denied
    assert len(options.disallowed_tools) == len(denied)
    if profile == "tool-only":
        assert options.permission_mode == "default"
        assert set(BLOCKED_BUILTINS) | set(BLOCKED_REPORT_TOOLS) <= denied
        assert set(options.tools) == ({"Task", "AskUserQuestion", "ToolSearch"}
                                      if use_harness else {"ToolSearch"})
        if not use_harness:
            assert "mcp__synthesis__*" in denied
    else:
        assert options.permission_mode == "bypassPermissions"
        assert options.tools is None
        assert not (set(BLOCKED_BUILTINS) & denied)
    assert "mcp__mammalian__*" in options.allowed_tools
    assert "mcp__optimization__*" not in options.allowed_tools
    assert len(options.agents) == (1 if use_harness else 0)
    # The installed SDK must serialize the composed denies, not just the
    # underlying application dataclass. No CLI/API execution is needed.
    from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport
    options.cli_path = "/unused/claude"
    command = SubprocessCLITransport(prompt="goal", options=options)._build_command()
    assert set(command[command.index("--disallowedTools") + 1].split(",")) == denied


@pytest.mark.parametrize("profile", ["tool-only", "trusted-shell"])
def test_eval_application_is_idempotent_and_options_do_not_share_lists(restricted, profile):
    wrapper = AgenticCREAgent._build_options
    harness._restrict_to_biologist()
    assert AgenticCREAgent._build_options is wrapper
    first = _build(execution_profile=profile)
    baseline_denies = list(first.disallowed_tools)
    first.disallowed_tools.append("custom-local-deny")
    second = _build(execution_profile=profile)
    assert second.disallowed_tools == baseline_denies
    assert len(second.disallowed_tools) == len(set(second.disallowed_tools))
    assert len(second.agents) == 1


@pytest.mark.parametrize("profile", ["tool-only", "trusted-shell"])
def test_eval_restriction_does_not_leak_to_regular_agents(profile):
    """Outside evaluation, the requested profile survives and all roles load."""
    options = _build(execution_profile=profile)
    denied = set(options.disallowed_tools)
    assert denied.isdisjoint(harness.DENIED_OPTIMIZER_TOOLS)
    if profile == "tool-only":
        assert denied == set(BLOCKED_BUILTINS) | set(BLOCKED_REPORT_TOOLS)
        assert options.permission_mode == "default"
    else:
        assert not denied
        assert options.permission_mode == "bypassPermissions"
    assert "mcp__optimization__*" in options.allowed_tools
    assert len(options.agents) == 3


def _load_harness():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "scripts" / "e2e-tests" / \
        "mammalian_live_biologist_eval.py"
    spec = importlib.util.spec_from_file_location("_eval_harness", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_noop_run_is_detected_and_overrides_reported_status():
    """A run that did nothing must not be scored as a success.

    Observed in a live run: the orchestrator dispatched the biologist via the Agent
    tool, ended its turn saying it would "wait for its completion notification",
    and the session terminated -- headless run_once has no later turn for that
    notification to land on. 90 s, 2 tool calls, 0 Census, 0 predictions, and
    status="completed" with exit 0.

    Every check the harness had passed. Only the MAGNITUDE of the tool counts
    betrayed it, which is the same shape as a suite going green because tests
    silently became skips. So absence of work is asserted, not left to a reader
    comparing runs.
    """
    ev = _load_harness()

    # The exact sequence from that live run.
    reason = ev._detect_noop(["ToolSearch", "Agent"], "")
    assert reason is not None
    assert "sub-agent" in reason, reason

    # Scaffolding-only, without delegation, is also a no-op.
    assert ev._detect_noop(["ToolSearch", "Bash", "Bash"], "") is not None

    # A run that actually worked is NOT flagged -- including one that delegated
    # AND got results back, which must stay distinguishable from that run.
    assert ev._detect_noop(
        ["ToolSearch", "mcp__discovery__census_de_genes",
         "mcp__mammalian__mammalian_predict"], ""
    ) is None
    assert ev._detect_noop(
        ["Agent", "mcp__discovery__census_browse", "mcp__mammalian__mammalian_predict"], ""
    ) is None


def test_substantive_tools_cover_every_scored_category():
    """The no-op gate must not be narrower than what the run is scored on.

    If a category counted in the summary were missing here, a run could score
    non-zero on it and still be called a no-op.
    """
    ev = _load_harness()
    for tool in ev.CENSUS_TOOLS + ev.PREDICT_TOOLS + ev.ANNOTATION_TOOLS:
        assert tool in ev.SUBSTANTIVE_TOOLS, tool
