"""
Tests for LLM backend abstraction layer.

Tests cover:
- Type definitions (LLMResponse, TextBlock, ToolUseBlock, etc.)
- Factory functions (create_backend, get_backend_from_model)
- Backend implementations (mocked API calls)
- Tool definition conversion
"""

import json
import os
import pytest
from unittest.mock import MagicMock, patch
from dataclasses import dataclass

import sys
from pathlib import Path

# Add source to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from agenticcre.llm.types import (
    ContentBlockType,
    TextBlock,
    ToolUseBlock,
    TokenUsage,
    LLMResponse,
    ToolDefinition,
    Message,
)
from agenticcre.llm.backend import LLMBackend
from agenticcre.llm.factory import (
    create_backend,
    get_backend_from_model,
    register_backend,
    list_available_backends,
)


# ============================================================================
# Type Tests
# ============================================================================

class TestTextBlock:
    """Tests for TextBlock dataclass."""

    def test_creation(self):
        block = TextBlock(text="Hello, world!")
        assert block.text == "Hello, world!"
        assert block.type == ContentBlockType.TEXT

    def test_empty_text(self):
        block = TextBlock()
        assert block.text == ""


class TestToolUseBlock:
    """Tests for ToolUseBlock dataclass."""

    def test_creation(self):
        block = ToolUseBlock(
            id="call_123",
            name="calculator",
            input={"expression": "2+2"},
        )
        assert block.id == "call_123"
        assert block.name == "calculator"
        assert block.input == {"expression": "2+2"}
        assert block.type == ContentBlockType.TOOL_USE

    def test_empty_input(self):
        block = ToolUseBlock(id="call_1", name="test")
        assert block.input == {}


class TestTokenUsage:
    """Tests for TokenUsage dataclass."""

    def test_creation(self):
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        assert usage.input_tokens == 100
        assert usage.output_tokens == 50

    def test_total_tokens(self):
        usage = TokenUsage(input_tokens=100, output_tokens=50)
        assert usage.total_tokens == 150

    def test_defaults(self):
        usage = TokenUsage()
        assert usage.input_tokens == 0
        assert usage.output_tokens == 0
        assert usage.total_tokens == 0


class TestLLMResponse:
    """Tests for LLMResponse dataclass."""

    def test_text_property(self):
        response = LLMResponse(
            content=[
                TextBlock(text="Hello "),
                TextBlock(text="world!"),
            ]
        )
        assert response.text == "Hello world!"

    def test_tool_calls_property(self):
        response = LLMResponse(
            content=[
                TextBlock(text="Let me calculate that."),
                ToolUseBlock(id="call_1", name="calc", input={"x": 1}),
                ToolUseBlock(id="call_2", name="calc", input={"x": 2}),
            ]
        )
        assert len(response.tool_calls) == 2
        assert response.tool_calls[0].name == "calc"
        assert response.tool_calls[1].input == {"x": 2}

    def test_has_tool_calls(self):
        response_with_tools = LLMResponse(
            content=[ToolUseBlock(id="1", name="test", input={})]
        )
        response_without_tools = LLMResponse(
            content=[TextBlock(text="No tools here")]
        )

        assert response_with_tools.has_tool_calls is True
        assert response_without_tools.has_tool_calls is False

    def test_first_tool_call(self):
        response = LLMResponse(
            content=[
                ToolUseBlock(id="call_1", name="first", input={}),
                ToolUseBlock(id="call_2", name="second", input={}),
            ]
        )
        assert response.first_tool_call.name == "first"

        empty_response = LLMResponse(content=[TextBlock(text="Hi")])
        assert empty_response.first_tool_call is None

    def test_mixed_content(self):
        response = LLMResponse(
            content=[
                TextBlock(text="I'll help you. "),
                ToolUseBlock(id="1", name="search", input={"q": "test"}),
                TextBlock(text="Here's what I found."),
            ],
            stop_reason="tool_use",
            usage=TokenUsage(input_tokens=10, output_tokens=20),
            model="test-model",
        )

        assert response.text == "I'll help you. Here's what I found."
        assert len(response.tool_calls) == 1
        assert response.stop_reason == "tool_use"
        assert response.usage.total_tokens == 30


class TestToolDefinition:
    """Tests for ToolDefinition dataclass."""

    @pytest.fixture
    def sample_tool(self):
        return ToolDefinition(
            name="calculator",
            description="Perform arithmetic calculations",
            parameters={
                "type": "object",
                "properties": {
                    "expression": {
                        "type": "string",
                        "description": "Math expression"
                    }
                },
                "required": ["expression"]
            }
        )

    def test_to_claude_format(self, sample_tool):
        claude_format = sample_tool.to_claude_format()
        assert claude_format["name"] == "calculator"
        assert claude_format["description"] == "Perform arithmetic calculations"
        assert "input_schema" in claude_format
        assert claude_format["input_schema"]["type"] == "object"

    def test_to_openai_format(self, sample_tool):
        openai_format = sample_tool.to_openai_format()
        assert openai_format["type"] == "function"
        assert openai_format["function"]["name"] == "calculator"
        assert "parameters" in openai_format["function"]

    def test_from_claude_format(self):
        claude_dict = {
            "name": "test_tool",
            "description": "A test tool",
            "input_schema": {"type": "object", "properties": {}}
        }
        tool = ToolDefinition.from_claude_format(claude_dict)
        assert tool.name == "test_tool"
        assert tool.description == "A test tool"

    def test_from_openai_format(self):
        openai_dict = {
            "type": "function",
            "function": {
                "name": "test_tool",
                "description": "A test tool",
                "parameters": {"type": "object"}
            }
        }
        tool = ToolDefinition.from_openai_format(openai_dict)
        assert tool.name == "test_tool"


class TestMessage:
    """Tests for Message dataclass."""

    def test_simple_message(self):
        msg = Message(role="user", content="Hello")
        d = msg.to_dict()
        assert d["role"] == "user"
        assert d["content"] == "Hello"

    def test_tool_result_message(self):
        msg = Message(
            role="tool",
            content="Result: 42",
            tool_call_id="call_123",
            name="calculator"
        )
        d = msg.to_dict()
        assert d["role"] == "tool"
        assert d["tool_call_id"] == "call_123"
        assert d["name"] == "calculator"


# ============================================================================
# Factory Tests
# ============================================================================

class TestFactory:
    """Tests for backend factory functions."""

    def test_list_available_backends(self):
        backends = list_available_backends()
        assert "claude" in backends
        assert "openai" in backends
        assert "ollama" in backends

    def test_create_backend_unknown_provider(self):
        with pytest.raises(ValueError, match="Unknown provider"):
            create_backend("unknown_provider", "some-model")

    def test_get_backend_from_model_claude(self):
        # Since anthropic is installed, this should work directly
        # We're testing the auto-detection logic, not the API call
        backend = get_backend_from_model("claude-sonnet-4-5-20250929")
        assert backend.name == "Claude"
        assert backend.model == "claude-sonnet-4-5-20250929"

    def test_get_backend_from_model_unknown(self):
        with pytest.raises(ValueError, match="Cannot auto-detect"):
            get_backend_from_model("totally-unknown-model-xyz")


class TestRegisterBackend:
    """Tests for custom backend registration."""

    def test_register_custom_backend(self):
        class CustomBackend(LLMBackend):
            def chat(self, messages, **kwargs):
                return LLMResponse(content=[TextBlock(text="Custom response")])

            def supports_tools(self):
                return False

            @property
            def name(self):
                return "Custom"

        register_backend("custom_test", CustomBackend)
        backend = create_backend("custom_test", "my-model")
        assert backend.name == "Custom"

    def test_register_invalid_backend(self):
        with pytest.raises(TypeError, match="must be a class"):
            register_backend("invalid", "not a class")

        class NotABackend:
            pass

        with pytest.raises(TypeError, match="inherits from LLMBackend"):
            register_backend("invalid", NotABackend)


# ============================================================================
# Backend Implementation Tests (Mocked)
# ============================================================================

class TestClaudeBackendMocked:
    """Tests for ClaudeBackend with mocked API."""

    def test_chat_basic(self):
        """Test basic chat with mocked Anthropic client."""
        # Mock the anthropic module before importing backend
        mock_anthropic_module = MagicMock()

        # Create mock response
        mock_response = MagicMock()
        mock_response.content = [
            MagicMock(type="text", text="Hello!"),
        ]
        mock_response.stop_reason = "end_turn"
        mock_response.usage.input_tokens = 10
        mock_response.usage.output_tokens = 5
        mock_response.model = "claude-sonnet-4-5-20250929"

        mock_anthropic_module.Anthropic.return_value.messages.create.return_value = mock_response

        with patch.dict('sys.modules', {'anthropic': mock_anthropic_module}):
            # Need to reload the module to pick up the mock
            import importlib
            import agenticcre.llm.backends.claude as claude_module
            importlib.reload(claude_module)

            backend = claude_module.ClaudeBackend(model="claude-sonnet-4-5-20250929")
            response = backend.chat(
                messages=[{"role": "user", "content": "Hi"}]
            )

            assert response.text == "Hello!"
            assert response.stop_reason == "end_turn"
            assert response.usage.input_tokens == 10

    def test_chat_with_tools(self):
        """Test chat with tool calling."""
        mock_anthropic_module = MagicMock()

        # Create mock tool_use block with explicit attribute values
        mock_tool_block = MagicMock()
        mock_tool_block.type = "tool_use"
        mock_tool_block.id = "call_1"
        mock_tool_block.name = "calc"  # This needs to be a real string
        mock_tool_block.input = {"x": 1}

        # Create mock response with tool use
        mock_response = MagicMock()
        mock_response.content = [mock_tool_block]
        mock_response.stop_reason = "tool_use"
        mock_response.usage.input_tokens = 10
        mock_response.usage.output_tokens = 5
        mock_response.model = "claude-sonnet-4-5-20250929"

        mock_anthropic_module.Anthropic.return_value.messages.create.return_value = mock_response

        with patch.dict('sys.modules', {'anthropic': mock_anthropic_module}):
            import importlib
            import agenticcre.llm.backends.claude as claude_module
            importlib.reload(claude_module)

            backend = claude_module.ClaudeBackend(model="claude-sonnet-4-5-20250929")
            tool = ToolDefinition(
                name="calc",
                description="Calculator",
                parameters={"type": "object", "properties": {}}
            )
            response = backend.chat(
                messages=[{"role": "user", "content": "Calculate"}],
                tools=[tool]
            )

            assert response.has_tool_calls
            assert response.tool_calls[0].name == "calc"


class TestOpenAIBackendMocked:
    """Tests for OpenAIBackend with mocked API."""

    def test_chat_basic(self):
        """Test basic chat with mocked OpenAI client."""
        mock_openai_module = MagicMock()

        # Create mock response
        mock_message = MagicMock()
        mock_message.content = "Hello from GPT!"
        mock_message.tool_calls = None

        mock_choice = MagicMock()
        mock_choice.message = mock_message
        mock_choice.finish_reason = "stop"

        mock_usage = MagicMock()
        mock_usage.prompt_tokens = 10
        mock_usage.completion_tokens = 5

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_response.usage = mock_usage
        mock_response.model = "gpt-4-turbo"

        mock_openai_module.OpenAI.return_value.chat.completions.create.return_value = mock_response

        with patch.dict('sys.modules', {'openai': mock_openai_module}):
            import importlib
            import agenticcre.llm.backends.openai as openai_module
            importlib.reload(openai_module)

            backend = openai_module.OpenAIBackend(model="gpt-4-turbo")
            response = backend.chat(
                messages=[{"role": "user", "content": "Hi"}]
            )

            assert response.text == "Hello from GPT!"
            assert response.stop_reason == "end_turn"

    def test_chat_with_system(self):
        """Test that system prompt is prepended correctly."""
        mock_openai_module = MagicMock()

        mock_message = MagicMock()
        mock_message.content = "OK"
        mock_message.tool_calls = None

        mock_choice = MagicMock()
        mock_choice.message = mock_message
        mock_choice.finish_reason = "stop"

        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_response.usage = MagicMock(prompt_tokens=10, completion_tokens=5)
        mock_response.model = "gpt-4-turbo"

        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai_module.OpenAI.return_value = mock_client

        with patch.dict('sys.modules', {'openai': mock_openai_module}):
            import importlib
            import agenticcre.llm.backends.openai as openai_module
            importlib.reload(openai_module)

            backend = openai_module.OpenAIBackend(model="gpt-4-turbo")
            backend.chat(
                messages=[{"role": "user", "content": "Hi"}],
                system="You are helpful."
            )

            # Verify system message was prepended
            call_args = mock_client.chat.completions.create.call_args
            messages = call_args.kwargs["messages"]
            assert messages[0]["role"] == "system"
            assert messages[0]["content"] == "You are helpful."


class TestOllamaBackendMocked:
    """Tests for OllamaBackend with mocked API."""

    def test_chat_basic(self):
        """Test basic chat with mocked Ollama client."""
        mock_ollama_module = MagicMock()

        mock_client = MagicMock()
        mock_client.chat.return_value = {
            "message": {
                "content": "Hello from Llama!",
                "role": "assistant",
            },
            "done": True,
            "done_reason": "stop",
            "prompt_eval_count": 10,
            "eval_count": 5,
        }
        mock_ollama_module.Client.return_value = mock_client

        with patch.dict('sys.modules', {'ollama': mock_ollama_module}):
            import importlib
            import agenticcre.llm.backends.ollama as ollama_module
            importlib.reload(ollama_module)

            backend = ollama_module.OllamaBackend(model="llama3.1:8b")
            response = backend.chat(
                messages=[{"role": "user", "content": "Hi"}]
            )

            assert response.text == "Hello from Llama!"
            assert response.stop_reason == "end_turn"

    def test_supports_tools(self):
        """Test tool support detection based on model name."""
        mock_ollama_module = MagicMock()
        mock_ollama_module.Client.return_value = MagicMock()

        with patch.dict('sys.modules', {'ollama': mock_ollama_module}):
            import importlib
            import agenticcre.llm.backends.ollama as ollama_module
            importlib.reload(ollama_module)

            # Tool-capable model
            backend = ollama_module.OllamaBackend(model="llama3.1:70b")
            assert backend.supports_tools() is True

            # Non-tool-capable model
            backend = ollama_module.OllamaBackend(model="phi:latest")
            assert backend.supports_tools() is False

    def test_list_models(self):
        """Test listing available models."""
        mock_ollama_module = MagicMock()
        mock_client = MagicMock()
        mock_client.list.return_value = {
            "models": [
                {"name": "llama3.1:8b"},
                {"name": "mistral:7b"},
            ]
        }
        mock_ollama_module.Client.return_value = mock_client

        with patch.dict('sys.modules', {'ollama': mock_ollama_module}):
            import importlib
            import agenticcre.llm.backends.ollama as ollama_module
            importlib.reload(ollama_module)

            backend = ollama_module.OllamaBackend(model="llama3.1:8b")
            models = backend.list_models()

            assert "llama3.1:8b" in models
            assert "mistral:7b" in models


# ============================================================================
# Integration Tests (live, BILLED API calls - opt-in only)
# ============================================================================
#
# These send real requests to a paid provider API. A key alone is not consent:
# the README's "Set up access to the language model" section leaves every user
# with ANTHROPIC_API_KEY exported, and the pre-commit sweep
# (`make test` / `pytest tests/ -m "not e2e and not slow"`) must stay offline.
#
# So they are gated twice:
#   1. @pytest.mark.e2e  - pyproject.toml defines e2e as "requiring GPU and API
#      access", which is exactly what these need. TEST_MODE=fast/standard also
#      skip the marker (tests/conftest.py).
#   2. AGENTICCRE_LIVE_LLM_TESTS=1 - an explicit opt-in on top of the key.
#
# To run them:
#     AGENTICCRE_LIVE_LLM_TESTS=1 TEST_MODE=full pytest tests/test_llm_backends.py \
#         -m e2e -k Integration
#
# One model constant per provider, overridable without editing this file.
# Keep them pointed at a model the repo itself currently uses.
LIVE_LLM_OPT_IN = os.getenv("AGENTICCRE_LIVE_LLM_TESTS", "").lower() in ("1", "true", "yes")
LIVE_LLM_OPT_IN_REASON = (
    "live, billed API test - set AGENTICCRE_LIVE_LLM_TESTS=1 to run"
)

# ClaudeBackend's own default (src/agenticcre/llm/backends/claude.py) and the
# temperature-safe default the CLI picks for the legacy engine.
CLAUDE_LIVE_MODEL = os.getenv("AGENTICCRE_LIVE_CLAUDE_MODEL", "claude-opus-4-6")
OPENAI_LIVE_MODEL = os.getenv("AGENTICCRE_LIVE_OPENAI_MODEL", "gpt-4o-mini")


@pytest.mark.e2e
@pytest.mark.skipif(not LIVE_LLM_OPT_IN, reason=LIVE_LLM_OPT_IN_REASON)
@pytest.mark.skipif(
    not os.getenv("ANTHROPIC_API_KEY"),
    reason="ANTHROPIC_API_KEY not set"
)
class TestClaudeBackendIntegration:
    """Integration tests for Claude backend (live API call - costs money)."""

    def test_real_chat(self):
        from agenticcre.llm.backends.claude import ClaudeBackend

        backend = ClaudeBackend(model=CLAUDE_LIVE_MODEL)
        response = backend.chat(
            messages=[{"role": "user", "content": "Say 'hello' and nothing else."}],
            max_tokens=10,
        )

        assert "hello" in response.text.lower()
        assert response.usage.total_tokens > 0


@pytest.mark.e2e
@pytest.mark.skipif(not LIVE_LLM_OPT_IN, reason=LIVE_LLM_OPT_IN_REASON)
@pytest.mark.skipif(
    not os.getenv("OPENAI_API_KEY"),
    reason="OPENAI_API_KEY not set"
)
class TestOpenAIBackendIntegration:
    """Integration tests for OpenAI backend (live API call - costs money)."""

    def test_real_chat(self):
        from agenticcre.llm.backends.openai import OpenAIBackend

        backend = OpenAIBackend(model=OPENAI_LIVE_MODEL)
        response = backend.chat(
            messages=[{"role": "user", "content": "Say 'hello' and nothing else."}],
            max_tokens=10,
        )

        assert "hello" in response.text.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
