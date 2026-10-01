"""
Unit tests for AgenticCREAgent.

Tests that:
1. Agent construction validates options
2. Options building includes all required components
3. Result assembly extracts sequences and scores
4. MCP prefix stripping works in result extraction
"""

import pytest
from unittest.mock import patch, MagicMock

from agenticcre.agent import AgenticCREAgent
from agenticcre.sdk.result import DesignResult, SequenceProvenance

try:
    from claude_agent_sdk import ToolResultBlock, UserMessage
except ImportError:
    ToolResultBlock = None
    UserMessage = None


class TestAgentConstruction:
    """Tests for AgenticCREAgent initialization."""

    def test_default_construction(self):
        agent = AgenticCREAgent()
        assert agent.organism == "zebrafish"
        assert agent.model == "claude-opus-4-7"
        assert agent.verbose is True
        assert agent.max_turns == 50

    def test_custom_construction(self):
        agent = AgenticCREAgent(
            organism="human",
            model="claude-opus-4-6",
            verbose=False,
            log_dir="/tmp/test-logs",
            max_turns=100,
        )
        assert agent.organism == "human"
        assert agent.model == "claude-opus-4-6"
        assert agent.verbose is False
        assert agent.log_dir == "/tmp/test-logs"
        assert agent.max_turns == 100

    def test_session_id_generated(self):
        agent1 = AgenticCREAgent()
        agent2 = AgenticCREAgent()
        assert agent1._session_id != agent2._session_id

    def test_initial_result_is_pending(self):
        agent = AgenticCREAgent()
        assert agent._result.status == "pending"

    def test_clarify_at_start_default_true(self):
        """D-6: clarify_at_start defaults to True for interactive runs."""
        agent = AgenticCREAgent()
        assert agent.clarify_at_start is True

    def test_clarify_at_start_can_be_disabled(self):
        """D-6: clarify_at_start=False for query() / SLURM batch runs."""
        agent = AgenticCREAgent(clarify_at_start=False)
        assert agent.clarify_at_start is False


class TestBuildOptions:
    """Tests for _build_options()."""

    def test_options_have_system_prompt(self):
        agent = AgenticCREAgent()
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_agents", return_value={}):
            options = agent._build_options("Test goal")
            assert options.system_prompt is not None
            assert len(options.system_prompt) > 100

    def test_options_have_mcp_servers(self):
        mock_servers = {"prediction": MagicMock(), "optimization": MagicMock()}
        agent = AgenticCREAgent()
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value=mock_servers), \
             patch("agenticcre.agent.get_all_agents", return_value={}):
            options = agent._build_options("Test goal")
            assert options.mcp_servers == mock_servers

    def test_options_have_agents(self):
        mock_agents = {"design-specialist": MagicMock()}
        agent = AgenticCREAgent()
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_agents", return_value=mock_agents):
            options = agent._build_options("Test goal")
            assert options.agents == mock_agents

    def test_options_have_hooks(self):
        agent = AgenticCREAgent()
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_agents", return_value={}):
            options = agent._build_options("Test goal")
            assert options.hooks is not None
            assert "PreToolUse" in options.hooks

    def test_options_can_disable_logging_hooks_but_keep_headless_guard(self):
        agent = AgenticCREAgent(enable_sdk_hooks=False)
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_agents", return_value={}):
            options = agent._build_options("Test goal")
            assert set(options.hooks) == {"PreToolUse"}

    def test_options_have_allowed_tools(self):
        agent = AgenticCREAgent()
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_agents", return_value={}):
            options = agent._build_options("Test goal")
            assert "Task" in options.allowed_tools
            assert "AskUserQuestion" in options.allowed_tools
            assert "mcp__mammalian__*" in options.allowed_tools

    def test_options_with_cli_path(self):
        agent = AgenticCREAgent(cli_path="/custom/path/claude")
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_agents", return_value={}):
            options = agent._build_options("Test goal")
            assert options.cli_path == "/custom/path/claude"


class TestResultExtraction:
    """Tests for result extraction from tool calls."""

    def test_extract_decima_optimize_result(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({
            "tool_name": "mcp__optimization__decima_optimize",
            "tool_input": {"target_celltype": "myotome"},
            "tool_output": {
                "best_sequence": "ATCG" * 50,
                "best_score": 0.7,
                "start_score": 0.1,
                "improvement": 0.6,
                "target_mean": 0.8,
                "background_mean": 0.1,
            },
        })

        agent._extract_results_from_tool_calls()
        assert agent._result.designed_sequence == "ATCG" * 50
        assert agent._result.scores["specificity"] == 0.7
        assert agent._result.status == "designed"

    def test_extract_similarity_optimize_result(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({
            "tool_name": "mcp__optimization__similarity_optimize",
            "tool_input": {},
            "tool_output": {
                "best_sequence": "GCTA" * 50,
                "best_score": 0.5,
                "similarity": 0.85,
            },
        })

        agent._extract_results_from_tool_calls()
        assert agent._result.designed_sequence == "GCTA" * 50
        assert agent._result.scores["sequence_similarity"] == 0.85
        assert agent._result.metadata["optimization_method"] == "similarity_weighted"

    def test_extract_ledidi_edit_result(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({
            "tool_name": "mcp__optimization__ledidi_edit",
            "tool_input": {},
            "tool_output": {
                "edited_sequence": "ATCG" * 50,
                "final_score": 0.6,
                "num_edits": 5,
            },
        })

        agent._extract_results_from_tool_calls()
        assert agent._result.designed_sequence == "ATCG" * 50
        assert agent._result.scores["num_edits"] == 5

    def test_extract_prediction_metadata(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({
            "tool_name": "mcp__prediction__decima_predict",
            "tool_input": {},
            "tool_output": {"mean": 0.5, "max": 0.9, "min": 0.1},
        })

        agent._extract_results_from_tool_calls()
        assert agent._result.metadata["last_prediction"]["mean"] == 0.5

    def test_extract_jaspar_metadata(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({
            "tool_name": "mcp__analysis__jaspar_scan",
            "tool_input": {},
            "tool_output": {"motifs": [{"tf": "SOX2"}], "n_motifs": 1},
        })

        agent._extract_results_from_tool_calls()
        assert agent._result.metadata["n_motifs_found"] == 1

    def test_skip_error_outputs(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({
            "tool_name": "mcp__optimization__decima_optimize",
            "tool_input": {},
            "tool_output": {"error": "GPU timeout"},
        })

        agent._extract_results_from_tool_calls()
        assert agent._result.designed_sequence is None

    def test_extract_sequence_from_text(self):
        agent = AgenticCREAgent()
        agent._final_text = "Here is the designed sequence: " + "ATCGATCG" * 30
        agent._extract_sequence_from_text(attempted_design=True)
        assert agent._result.designed_sequence is not None
        assert len(agent._result.designed_sequence) >= 100


class TestParseToolOutput:
    """Tests for _parse_tool_output() — the JSON parsing helper."""

    def test_dict_passthrough(self):
        agent = AgenticCREAgent()
        data = {"best_sequence": "ATCG", "best_score": 0.5}
        assert agent._parse_tool_output(data) == data

    def test_json_string(self):
        """Real SDK runs deliver content as a JSON string, not a dict."""
        import json
        agent = AgenticCREAgent()
        data = {"best_sequence": "ATCG" * 50, "best_score": 0.72}
        result = agent._parse_tool_output(json.dumps(data))
        assert result == data

    def test_content_block_list_dict_form(self):
        """SDK may wrap the JSON string in [{"type": "text", "text": "..."}]."""
        import json
        agent = AgenticCREAgent()
        data = {"best_sequence": "GCTA" * 50, "best_score": 0.65}
        raw = [{"type": "text", "text": json.dumps(data)}]
        assert agent._parse_tool_output(raw) == data

    def test_content_block_list_object_form(self):
        """SDK may use TextBlock objects instead of dicts."""
        import json
        agent = AgenticCREAgent()
        data = {"best_sequence": "TTAA" * 50, "best_score": 0.88}

        class FakeTextBlock:
            def __init__(self, text):
                self.text = text

        raw = [FakeTextBlock(json.dumps(data))]
        assert agent._parse_tool_output(raw) == data

    def test_invalid_json_string_returns_none(self):
        agent = AgenticCREAgent()
        assert agent._parse_tool_output("not json") is None

    def test_none_returns_none(self):
        agent = AgenticCREAgent()
        assert agent._parse_tool_output(None) is None

    def test_empty_list_returns_none(self):
        agent = AgenticCREAgent()
        assert agent._parse_tool_output([]) is None


class TestResultExtractionRealSDKForms:
    """Tests for the actual forms the SDK delivers tool outputs in."""

    def test_extract_from_json_string_output(self):
        """Regression: tool_output is a JSON string, not a dict."""
        import json
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({
            "tool_name": "mcp__optimization__decima_optimize",
            "tool_input": {"target_celltype": "myotome"},
            "tool_output": json.dumps({
                "best_sequence": "ATCG" * 50,
                "best_score": 0.72,
                "start_score": 0.05,
                "improvement": 0.67,
                "target_mean": 0.85,
                "background_mean": 0.13,
                "target_celltype": "myotome",
                "timepoint": "16hpf",
            }),
        })
        agent._extract_results_from_tool_calls()
        assert agent._result.designed_sequence == "ATCG" * 50
        assert agent._result.scores["specificity"] == 0.72
        assert agent._result.scores["target_mean"] == 0.85
        assert agent._result.status == "designed"

    def test_extract_from_content_block_list_output(self):
        """Regression: tool_output is [{"type": "text", "text": "{...}"}]."""
        import json
        agent = AgenticCREAgent()
        payload = {
            "best_sequence": "GCTA" * 50,
            "best_score": 0.65,
            "start_score": 0.02,
            "improvement": 0.63,
            "target_mean": 0.78,
            "background_mean": 0.13,
            "target_celltype": "adaxial_cell",
            "timepoint": "16hpf",
        }
        agent._result.tool_calls.append({
            "tool_name": "mcp__optimization__decima_optimize",
            "tool_input": {},
            "tool_output": [{"type": "text", "text": json.dumps(payload)}],
        })
        agent._extract_results_from_tool_calls()
        assert agent._result.designed_sequence == "GCTA" * 50
        assert agent._result.scores["specificity"] == 0.65
        assert agent._result.status == "designed"

    @pytest.mark.skipif(ToolResultBlock is None, reason="claude_agent_sdk not installed")
    def test_process_usermessage_toolresultblock_in_content(self):
        """Regression: SDK delivers tool results in UserMessage.content as ToolResultBlock."""
        import json
        from unittest.mock import MagicMock

        agent = AgenticCREAgent()
        # Simulate a prior ToolUseBlock establishing the tool_use_id
        agent._result.tool_calls.append({
            "tool_name": "mcp__optimization__decima_optimize",
            "tool_input": {},
            "tool_use_id": "tid_123",
        })

        payload = json.dumps({
            "best_sequence": "TTAA" * 50,
            "best_score": 0.88,
            "start_score": 0.10,
            "improvement": 0.78,
            "target_mean": 0.92,
            "background_mean": 0.04,
        })

        # Simulate UserMessage with ToolResultBlock in .content
        mock_block = MagicMock(spec=ToolResultBlock)
        mock_block.tool_use_id = "tid_123"
        mock_block.content = payload
        mock_block.is_error = False

        mock_msg = MagicMock()
        mock_msg.__class__ = UserMessage
        mock_msg.content = [mock_block]
        mock_msg.tool_use_result = None  # primary path, not fallback

        agent._process_message(mock_msg)

        # tool_output should be populated from UserMessage.content
        assert agent._result.tool_calls[0]["tool_output"] == payload

        # Now extract results
        agent._extract_results_from_tool_calls()
        assert agent._result.scores["specificity"] == 0.88
        assert agent._result.designed_sequence == "TTAA" * 50


class TestSubagentLiveCapture:
    """Tests for parent_tool_use_id-based reasoning routing.

    PR #134 follow-up (2026-05-10). The SDK's ``query()`` mode does not
    fire SubagentStart/Stop hooks reliably, but it *does* tag sub-agent
    messages with ``parent_tool_use_id``. ``_process_message`` routes
    text/thinking blocks into a per-sub-agent buffer keyed off that
    field, so each sub-agent's tool calls land in the observation log
    with their own reasoning + agent_role + agent_id tag.
    """

    @pytest.mark.skipif(UserMessage is None, reason="claude_agent_sdk not installed")
    def test_orchestrator_text_does_not_leak_into_subagent(self):
        """Orchestrator text emitted before a Task tool_use must NOT
        attach to a subsequent sub-agent tool call."""
        from unittest.mock import MagicMock
        from claude_agent_sdk import AssistantMessage, TextBlock, ToolUseBlock

        agent = AgenticCREAgent()

        # Step 1: orchestrator emits text + Task tool_use (delegating to biologist)
        orch_text = MagicMock(spec=TextBlock)
        orch_text.text = "I'll delegate biology questions to the biologist sub-agent."
        task_use = MagicMock(spec=ToolUseBlock)
        task_use.name = "Task"
        task_use.id = "task_call_1"
        task_use.input = {"subagent_type": "biologist-agent", "prompt": "Find MHB markers"}

        orch_msg = MagicMock(spec=AssistantMessage)
        orch_msg.content = [orch_text, task_use]
        orch_msg.parent_tool_use_id = None
        agent._process_message(orch_msg)

        # The Task call itself should have the orchestrator's text as reasoning,
        # and an empty agent_role (it IS the orchestrator's call).
        assert agent._result.tool_calls[0]["tool_name"] == "Task"
        assert "delegate biology" in agent._result.tool_calls[0]["reasoning"]
        assert agent._result.tool_calls[0]["agent_role"] == ""

        # Step 2: biologist sub-agent emits text then a tool_use
        bio_text = MagicMock(spec=TextBlock)
        bio_text.text = "I'll search the atlas for MHB markers first."
        bio_tool = MagicMock(spec=ToolUseBlock)
        bio_tool.name = "mcp__discovery__atlas_search"
        bio_tool.id = "atlas_call_1"
        bio_tool.input = {"celltype": "MHB", "timepoint": "16hpf"}

        bio_msg = MagicMock(spec=AssistantMessage)
        bio_msg.content = [bio_text, bio_tool]
        bio_msg.parent_tool_use_id = "task_call_1"
        agent._process_message(bio_msg)

        # Sub-agent's atlas_search must have biologist's text, NOT orchestrator's.
        atlas_call = agent._result.tool_calls[1]
        assert atlas_call["tool_name"] == "mcp__discovery__atlas_search"
        assert "search the atlas" in atlas_call["reasoning"]
        assert "delegate biology" not in atlas_call["reasoning"]
        assert atlas_call["agent_role"] == "biologist"
        assert atlas_call["agent_id"] == "task_call_1"

    @pytest.mark.skipif(UserMessage is None, reason="claude_agent_sdk not installed")
    def test_two_subagents_have_independent_buffers(self):
        """Concurrent (or interleaved) sub-agents must not share reasoning."""
        from unittest.mock import MagicMock
        from claude_agent_sdk import AssistantMessage, TextBlock, ToolUseBlock

        agent = AgenticCREAgent()

        # Register two sub-agent roles via Task calls
        for tid, role in [("t1", "biologist-agent"), ("t2", "ml-scientist-agent")]:
            tu = MagicMock(spec=ToolUseBlock)
            tu.name = "Task"
            tu.id = tid
            tu.input = {"subagent_type": role, "prompt": "x"}
            m = MagicMock(spec=AssistantMessage)
            m.content = [tu]
            m.parent_tool_use_id = None
            agent._process_message(m)

        # Biologist text → ml tool_use (different parents) → biologist tool_use
        bt = MagicMock(spec=TextBlock); bt.text = "biologist thinking"
        mt = MagicMock(spec=TextBlock); mt.text = "ml scientist thinking"
        b_tool = MagicMock(spec=ToolUseBlock); b_tool.name = "atlas_search"; b_tool.id = "b1"; b_tool.input = {}
        m_tool = MagicMock(spec=ToolUseBlock); m_tool.name = "predict_activity"; m_tool.id = "m1"; m_tool.input = {}

        bm = MagicMock(spec=AssistantMessage); bm.content = [bt]; bm.parent_tool_use_id = "t1"
        agent._process_message(bm)
        mm = MagicMock(spec=AssistantMessage); mm.content = [mt, m_tool]; mm.parent_tool_use_id = "t2"
        agent._process_message(mm)
        bm2 = MagicMock(spec=AssistantMessage); bm2.content = [b_tool]; bm2.parent_tool_use_id = "t1"
        agent._process_message(bm2)

        calls_by_id = {c["tool_use_id"]: c for c in agent._result.tool_calls}
        assert calls_by_id["m1"]["agent_role"] == "ml-scientist"
        assert "ml scientist" in calls_by_id["m1"]["reasoning"]
        assert "biologist" not in calls_by_id["m1"]["reasoning"]
        assert calls_by_id["b1"]["agent_role"] == "biologist"
        assert "biologist thinking" in calls_by_id["b1"]["reasoning"]
        assert "ml scientist" not in calls_by_id["b1"]["reasoning"]

    @pytest.mark.skipif(UserMessage is None, reason="claude_agent_sdk not installed")
    def test_observation_record_tagged_with_role(self):
        """The pending observation entry must carry agent_role + agent_id."""
        from unittest.mock import MagicMock
        from claude_agent_sdk import AssistantMessage, TextBlock, ToolUseBlock

        agent = AgenticCREAgent()
        agent._subagent_role_by_parent["task_x"] = "comp-biologist"

        text = MagicMock(spec=TextBlock); text.text = "running fimo"
        tu = MagicMock(spec=ToolUseBlock); tu.name = "fimo_scan"; tu.id = "fimo_1"; tu.input = {"db": "cisbp"}
        msg = MagicMock(spec=AssistantMessage)
        msg.content = [text, tu]
        msg.parent_tool_use_id = "task_x"
        agent._process_message(msg)

        obs = agent._pending_obs["fimo_1"]
        assert obs["agent_role"] == "comp-biologist"
        assert obs["agent_id"] == "task_x"
        assert obs["tool"] == "fimo_scan"
        assert "running fimo" in obs["reasoning"]


def test_design_result_to_dict_includes_authoritative_status():
    result = DesignResult(status="designed", success=True)

    assert result.to_dict()["status"] == "designed"


class TestGetDesignResult:
    """Tests for get_design_result()."""

    def test_result_has_reasoning_trace(self):
        agent = AgenticCREAgent()
        result = agent.get_design_result()
        assert result.reasoning is not None

    def test_pending_with_a_tool_sequence_becomes_designed(self):
        agent = AgenticCREAgent()
        agent._result.set_designed_sequence(
            "ATCG" * 50, SequenceProvenance.TOOL
        )
        result = agent.get_design_result()
        assert result.status == "designed"
        assert result.success is True

    def test_pending_with_an_unprovenanced_sequence_is_not_designed(self):
        """A sequence nothing accounts for is not promoted to a design."""
        agent = AgenticCREAgent()
        agent._result.designed_sequence = "ATCG" * 50
        result = agent.get_design_result()
        assert result.status == "unverified_sequence"
        assert result.success is False

    def test_pending_tool_dispatch_without_result_is_not_completion(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({"tool_name": "test", "tool_input": {}})
        result = agent.get_design_result()
        assert result.status == "failed"
        assert result.success is False

    def test_completed_tool_call_becomes_completed(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({"tool_name": "test", "tool_input": {}, "tool_output": {"result": []}})
        result = agent.get_design_result()
        assert result.status == "completed"
        assert result.success is True

    def test_pending_no_calls_becomes_completed(self):
        agent = AgenticCREAgent()
        result = agent.get_design_result()
        assert result.status == "completed"
