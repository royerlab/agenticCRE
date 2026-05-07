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
from agenticcre.sdk.result import DesignResult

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
        assert agent.model == "claude-sonnet-4-5"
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
             patch("agenticcre.agent.get_all_specialists", return_value={}):
            options = agent._build_options("Test goal")
            assert options.system_prompt is not None
            assert len(options.system_prompt) > 100

    def test_options_have_mcp_servers(self):
        mock_servers = {"prediction": MagicMock(), "optimization": MagicMock()}
        agent = AgenticCREAgent()
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value=mock_servers), \
             patch("agenticcre.agent.get_all_specialists", return_value={}):
            options = agent._build_options("Test goal")
            assert options.mcp_servers == mock_servers

    def test_options_have_agents(self):
        mock_agents = {"design-specialist": MagicMock()}
        agent = AgenticCREAgent()
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_specialists", return_value=mock_agents):
            options = agent._build_options("Test goal")
            assert options.agents == mock_agents

    def test_options_have_hooks(self):
        agent = AgenticCREAgent()
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_specialists", return_value={}):
            options = agent._build_options("Test goal")
            assert options.hooks is not None
            assert "PreToolUse" in options.hooks

    def test_options_have_allowed_tools(self):
        agent = AgenticCREAgent()
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_specialists", return_value={}):
            options = agent._build_options("Test goal")
            assert "Task" in options.allowed_tools
            assert "AskUserQuestion" in options.allowed_tools

    def test_options_with_cli_path(self):
        agent = AgenticCREAgent(cli_path="/custom/path/claude")
        with patch("agenticcre.agent.get_stdio_mcp_configs", return_value={}), \
             patch("agenticcre.agent.get_all_specialists", return_value={}):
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
        agent._extract_sequence_from_text()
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


class TestGetDesignResult:
    """Tests for get_design_result()."""

    def test_result_has_reasoning_trace(self):
        agent = AgenticCREAgent()
        result = agent.get_design_result()
        assert result.reasoning is not None

    def test_pending_with_sequence_becomes_designed(self):
        agent = AgenticCREAgent()
        agent._result.designed_sequence = "ATCG" * 50
        result = agent.get_design_result()
        assert result.status == "designed"
        assert result.success is True

    def test_pending_with_tool_calls_becomes_completed(self):
        agent = AgenticCREAgent()
        agent._result.tool_calls.append({"tool_name": "test", "tool_input": {}})
        result = agent.get_design_result()
        assert result.status == "completed"

    def test_pending_no_calls_becomes_completed(self):
        agent = AgenticCREAgent()
        result = agent.get_design_result()
        assert result.status == "completed"
