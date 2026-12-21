"""Unit tests for CI1: per-role token accumulator + exact ResultMessage.usage
capture + _compute_cost_breakdown on AgenticCREAgent.

Hermetic: builds real claude_agent_sdk message objects and feeds them through a
fresh AgenticCREAgent._process_message with no real query()/model.
"""

from claude_agent_sdk import (
    AssistantMessage,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

from agenticcre.agent import AgenticCREAgent
from agenticcre.hooks import ReasoningCaptureHooks
from agenticcre.sdk.result import DesignResult


def _bare_agent() -> AgenticCREAgent:
    """Construct a real AgenticCREAgent, but never run a query against it.

    ``__init__`` only assigns attributes and one uuid4 — no GPU, no network, no
    disk — so the real constructor is the hermetic choice. Leaving ``log_dir``
    unset gives ``_hooks = ReasoningCaptureHooks``, and every ``_direct_log`` /
    ``write_observation`` call site guards on ``isinstance(..., FileLoggingHooks)``,
    so the instrumentation runs without touching disk.

    This used to be ``AgenticCREAgent.__new__(AgenticCREAgent)`` plus a hand-listed
    set of attributes. That set went stale when ``__init__`` gained
    ``_reasoning_provenance``, and ``_process_message`` then raised
    ``AttributeError`` from production code on a half-built object (issue #255).
    Construct the object properly instead, so the fixture cannot drift again.
    """
    return AgenticCREAgent(log_dir=None, verbose=False)


def test_agent_fixture_carries_every_constructor_attribute():
    """Canary: ``_bare_agent()`` must keep delegating to ``AgenticCREAgent.__init__``.

    READ THIS BEFORE DELETING. While ``_bare_agent()`` returns a real
    construction, the comparison below is a self-comparison and cannot fail. That
    is intended. This is a regression canary, not an independent check of the
    constructor — it has exactly one trigger: someone replaces ``_bare_agent()``
    with a hand-rolled partial object (``__new__`` plus a list of attributes, a
    mock, a stubbed fixture) that no longer matches ``__init__``.

    That failure mode is real and recurring. It is what issue #255 was: the
    fixture used ``AgenticCREAgent.__new__``, ``__init__`` never ran, and
    ``_process_message`` raised ``AttributeError: '_reasoning_provenance'`` from
    ``agent.py`` — which reads as a production bug rather than a stale fixture.
    This test's RED evidence is that pre-fix run, where it named all 24
    attributes the fixture was missing instead of surfacing one at a time.

    A failure here means the fixture stopped matching the constructor. Fix the
    fixture. Do not add a default for the named attribute in ``agent.py``.
    """
    agent = _bare_agent()
    real = AgenticCREAgent(log_dir=None, verbose=False)
    missing = sorted(set(vars(real)) - set(vars(agent)))
    assert not missing, f"fixture is missing constructor attributes: {missing}"

    # Hermetic: every _direct_log / write_observation call site guards on
    # isinstance(_hooks, FileLoggingHooks), so ReasoningCaptureHooks — an
    # unrelated class — keeps the instrumentation off disk.
    assert isinstance(agent._hooks, ReasoningCaptureHooks)


def test_resultmessage_usage_captured():
    agent = _bare_agent()
    rm = ResultMessage(
        subtype="success",
        duration_ms=1000,
        duration_api_ms=900,
        is_error=False,
        num_turns=3,
        session_id="sess1",
        total_cost_usd=2.0,
        usage={
            "input_tokens": 100,
            "output_tokens": 50,
            "cache_read_input_tokens": 900,
            "cache_creation_input_tokens": 10,
        },
        result=None,
    )
    agent._process_message(rm)

    assert agent._result.metadata["usage"]["output_tokens"] == 50
    assert agent._result.metadata["usage"]["input_tokens"] == 100
    assert agent._result.metadata["usage"]["cache_read_input_tokens"] == 900
    assert agent._result.metadata["total_cost_usd"] == 2.0


def test_per_role_token_tally_and_breakdown():
    agent = _bare_agent()

    # 1) Orchestrator emits a Task tool_use binding role 'biologist'.
    orchestrator_msg = AssistantMessage(
        content=[
            ToolUseBlock(
                id="task1",
                name="Task",
                input={"subagent_type": "biologist-agent"},
            )
        ],
        model="claude-opus-4-7",
        parent_tool_use_id=None,
    )
    agent._process_message(orchestrator_msg)
    assert agent._subagent_role_by_parent["task1"] == "biologist"

    # 2) Sub-agent AssistantMessage (parent_tool_use_id="task1") with reasoning
    #    text -> tallies to 'biologist' out_tokens.
    subagent_msg = AssistantMessage(
        content=[TextBlock(text="reasoning text " * 10)],
        model="claude-opus-4-7",
        parent_tool_use_id="task1",
    )
    agent._process_message(subagent_msg)
    assert agent._role_usage_est["biologist"]["out_tokens"] > 0

    # 3) A biologist tool call result -> biologist result_tokens ~100.
    agent._start_observation(
        "t1",
        "mcp__discovery__census_de_genes",
        {"gene": "pax2a"},
        reasoning="r",
        agent_role="biologist",
    )
    agent._finalize_observation("t1", "X" * 400, False)
    assert agent._role_usage_est["biologist"]["result_tokens"] > 0

    # 4) Compute the breakdown apportioning an exact total_cost_usd.
    agent._result.metadata["total_cost_usd"] = 10.0
    cb = agent._compute_cost_breakdown()

    assert "biologist" in cb["per_role"]
    bio = cb["per_role"]["biologist"]
    assert bio["est_output_tokens"] > 0
    assert bio["est_result_tokens"] > 0
    assert bio["est_cost_usd"] > 0

    # Sum of per-role est_cost_usd should ~ equal the exact total (rounding).
    total_attributed = sum(
        v["est_cost_usd"] for v in cb["per_role"].values()
    )
    assert abs(total_attributed - 10.0) < 0.01


def test_end_session_persists_cost_breakdown(tmp_path):
    """CI2: FileLoggingHooks.end_session writes cost_breakdown.json and embeds
    cost_breakdown + usage in metadata.json when the result carries them."""
    import json

    from agenticcre.hooks import FileLoggingHooks

    hooks = FileLoggingHooks(log_dir=str(tmp_path), session_id="ci2", goal="g")
    hooks.start_session(session_id="ci2", goal="g", model="claude-opus-4-7")
    assert hooks.session_dir is not None
    assert (hooks.session_dir / "metadata.json").exists()

    result = DesignResult(
        metadata={
            "total_cost_usd": 3.0,
            "usage": {"output_tokens": 10},
            "cost_breakdown": {
                "total_cost_usd": 3.0,
                "per_role": {
                    "biologist": {
                        "turns": 2,
                        "est_output_tokens": 100,
                        "est_result_tokens": 50,
                        "volume_share": 1.0,
                        "est_cost_usd": 3.0,
                    }
                },
            },
        },
        status="completed",
    )

    hooks.end_session(result)

    cb_path = hooks.session_dir / "cost_breakdown.json"
    assert cb_path.exists()
    with open(cb_path) as f:
        cb = json.load(f)
    assert cb["per_role"]["biologist"]["est_cost_usd"] == 3.0

    with open(hooks.session_dir / "metadata.json") as f:
        metadata = json.load(f)
    assert "cost_breakdown" in metadata
    assert metadata["cost_breakdown"]["per_role"]["biologist"]["est_cost_usd"] == 3.0
    assert metadata["usage"]["output_tokens"] == 10


# ---------------------------------------------------------------------------
# #784: every run path records its cost, not only the headless one.
#
# test_end_session_persists_cost_breakdown above hands end_session a
# DesignResult that ALREADY carries metadata["cost_breakdown"], so it proves
# end_session writes what it is given. It cannot fail when nothing sets that
# key, and nothing did on the `design` / `stream` path. The tests below run
# assembly and assert the key appears without a test having put it there.
# ---------------------------------------------------------------------------

TOTAL_COST_USD = 4.25
OUTPUT_TOKENS = 50
INPUT_TOKENS = 100


def _result_message() -> ResultMessage:
    return ResultMessage(
        subtype="success",
        duration_ms=1000,
        duration_api_ms=900,
        is_error=False,
        num_turns=3,
        session_id="sess784",
        total_cost_usd=TOTAL_COST_USD,
        usage={
            "input_tokens": INPUT_TOKENS,
            "output_tokens": OUTPUT_TOKENS,
            "cache_read_input_tokens": 900,
            "cache_creation_input_tokens": 10,
        },
        result=None,
    )


def test_assembly_records_cost_without_run_once():
    """``get_design_result`` is the single assembly path, so it owns the cost record.

    ``run_once`` used to set ``cost_breakdown`` itself. The ``design`` and
    ``stream`` CLIs and ``__aexit__`` reach ``end_session`` without calling
    ``run_once``, so an interactive run recorded no cost at all (#784). Nothing
    in this test writes the key.
    """
    agent = _bare_agent()
    agent._process_message(_result_message())

    result = agent.get_design_result(user_goal="design a notochord enhancer")

    assert "cost_breakdown" in result.metadata
    assert "run_config" in result.metadata
    assert result.metadata["cost_breakdown"]["total_cost_usd"] == TOTAL_COST_USD


def test_assembly_records_cost_even_with_no_result_message():
    """A run that never received a ResultMessage still records the attempt.

    The dollar figure is unknown, so it is None. An absent file and a file
    saying None are different claims, and only the second one is true.
    """
    agent = _bare_agent()

    result = agent.get_design_result(user_goal="g")

    assert "cost_breakdown" in result.metadata
    assert result.metadata["cost_breakdown"]["total_cost_usd"] is None


def test_cost_record_is_idempotent_across_two_assemblies():
    """Assembly runs again on ``__aexit__``. The cost must not drift or double."""
    agent = _bare_agent()
    agent._process_message(_result_message())

    first = agent.get_design_result(user_goal="g").metadata["cost_breakdown"]
    second = agent.get_design_result(user_goal="g").metadata["cost_breakdown"]

    assert first == second
    assert second["total_cost_usd"] == TOTAL_COST_USD


def test_cost_breakdown_reaches_disk_on_the_stream_path(tmp_path):
    """The #784 scenario end to end: assemble, then end_session, with no run_once.

    ``cli/stream.py`` calls ``end_session(result)`` directly. Before the fix
    this left no cost_breakdown.json and no ``usage`` key in metadata.json,
    silently, on an exit-0 run.
    """
    import json as _json

    from agenticcre.hooks import FileLoggingHooks

    agent = _bare_agent()
    agent._hooks = FileLoggingHooks(log_dir=str(tmp_path), session_id="s784", goal="g")
    agent._hooks.start_session(session_id="s784", goal="g", model="claude-opus-5")
    agent._process_message(_result_message())

    result = agent.get_design_result(user_goal="g")
    agent._hooks.end_session(result)

    cb_path = agent._hooks.session_dir / "cost_breakdown.json"
    assert cb_path.exists(), "the stream path wrote no cost record"
    with open(cb_path) as f:
        assert _json.load(f)["total_cost_usd"] == TOTAL_COST_USD

    with open(agent._hooks.session_dir / "metadata.json") as f:
        metadata = _json.load(f)
    assert metadata["cost_breakdown"]["total_cost_usd"] == TOTAL_COST_USD
    assert metadata["usage"]["output_tokens"] == OUTPUT_TOKENS


def test_verbose_run_once_survives_an_assembly_that_left_no_cost_record():
    """A verbose print must not be what fails the run.

    ``run_once`` reads the cost record after assembly. A caller that replaces
    ``get_design_result`` — which the CLI tests do — reaches that line with the
    key absent, and a bracket read raised ``KeyError('cost_breakdown')`` and
    turned an exit 0 into an exit 1. The three tests that caught this in CI
    cannot run on every host, so the shape is pinned here too.
    """
    import asyncio

    agent = _bare_agent()
    agent.verbose = True

    async def _no_sdk_call(goal, options):
        return None

    def _assembly_that_sets_nothing(user_goal=""):
        agent._result.metadata.pop("cost_breakdown", None)
        return agent._result

    agent._run_once_bidirectional = _no_sdk_call
    agent._build_options = lambda goal: None
    agent.get_design_result = _assembly_that_sets_nothing

    result = asyncio.run(agent.run_once("design a notochord enhancer"))

    assert result is agent._result
    assert "cost_breakdown" not in result.metadata
