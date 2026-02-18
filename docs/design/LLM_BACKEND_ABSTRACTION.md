# LLM Backend Abstraction Layer

**Status:** Proposed
**Author:** AgenticCRE Team
**Created:** 2025-02-17

## Overview

This document describes the design for an LLM backend abstraction layer that enables AgenticCRE to work with multiple LLM providers (Claude, OpenAI, Ollama, vLLM, etc.) without code changes.

## Motivation

Currently, AgenticCRE has **4 locations** with hardcoded Anthropic client usage:

| File | Class | Current Pattern |
|------|-------|-----------------|
| `sdk/client.py` | `AgenticCREClient` | `anthropic.Anthropic().messages.create()` |
| `agents/base_agent.py` | `BiologicalAgent` | `anthropic.Anthropic().messages.create()` |
| `planning/task_planner.py` | `TaskPlanner` | `anthropic.Anthropic().messages.create()` |
| `tools/tool_discovery.py` | `ToolDiscovery` | `anthropic.Anthropic().messages.create()` |

**Problems:**
1. Cannot use open-source models (Llama, Mistral, Qwen) without code changes
2. Cannot use local inference (Ollama, vLLM) for cost savings or privacy
3. Duplicated client initialization logic across files
4. No easy way to switch providers for testing or comparison

**Goals:**
1. Support multiple LLM backends through a unified interface
2. Preserve existing functionality (tool calling, reasoning traces)
3. Minimal changes to existing code
4. Easy to add new backends

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        AgenticCREClient                             │
│                        BiologicalAgent                              │
│                        TaskPlanner                                  │
│                        ToolDiscovery                                │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         LLMBackend (ABC)                            │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  chat(messages, system, tools, max_tokens, temperature)     │   │
│  │  → LLMResponse                                               │   │
│  └─────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
          │              │              │              │
          ▼              ▼              ▼              ▼
    ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐
    │  Claude  │  │  OpenAI  │  │  Ollama  │  │   vLLM   │
    │ Backend  │  │ Backend  │  │ Backend  │  │ Backend  │
    └──────────┘  └──────────┘  └──────────┘  └──────────┘
```

## Interface Design

### Core Types

```python
# src/agenticcre/llm/types.py

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Union
from enum import Enum


class ContentBlockType(str, Enum):
    """Type of content block in a response."""
    TEXT = "text"
    TOOL_USE = "tool_use"


@dataclass
class TextBlock:
    """Text content from the model."""
    type: ContentBlockType = ContentBlockType.TEXT
    text: str = ""


@dataclass
class ToolUseBlock:
    """Tool call request from the model."""
    type: ContentBlockType = ContentBlockType.TOOL_USE
    id: str = ""
    name: str = ""
    input: Dict[str, Any] = field(default_factory=dict)


ContentBlock = Union[TextBlock, ToolUseBlock]


@dataclass
class TokenUsage:
    """Token usage statistics."""
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class LLMResponse:
    """
    Unified response format across all backends.

    This normalizes responses from different providers into a common format
    that the rest of AgenticCRE can consume without knowing the backend.
    """
    content: List[ContentBlock] = field(default_factory=list)
    stop_reason: str = "end_turn"  # end_turn, tool_use, max_tokens, stop_sequence
    usage: TokenUsage = field(default_factory=TokenUsage)
    model: str = ""
    raw_response: Optional[Any] = None  # Original response for debugging

    @property
    def text(self) -> str:
        """Extract all text content as a single string."""
        return "".join(
            block.text for block in self.content
            if isinstance(block, TextBlock)
        )

    @property
    def tool_calls(self) -> List[ToolUseBlock]:
        """Extract all tool use blocks."""
        return [
            block for block in self.content
            if isinstance(block, ToolUseBlock)
        ]

    @property
    def has_tool_calls(self) -> bool:
        """Check if response contains tool calls."""
        return len(self.tool_calls) > 0


@dataclass
class ToolDefinition:
    """
    Unified tool definition format.

    Backends are responsible for converting this to their native format.
    """
    name: str
    description: str
    parameters: Dict[str, Any]  # JSON Schema format
```

### Abstract Backend

```python
# src/agenticcre/llm/backend.py

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from .types import LLMResponse, ToolDefinition


class LLMBackend(ABC):
    """
    Abstract base class for LLM backends.

    All backends must implement the `chat` method, which provides a unified
    interface for chat completions with optional tool calling support.

    Example:
        backend = ClaudeBackend(model="claude-sonnet-4-5-20250929")
        response = backend.chat(
            messages=[{"role": "user", "content": "Hello"}],
            system="You are a helpful assistant.",
        )
        print(response.text)
    """

    def __init__(
        self,
        model: str,
        timeout: float = 600.0,
        **kwargs,
    ):
        """
        Initialize the backend.

        Args:
            model: Model identifier (e.g., "claude-sonnet-4-5-20250929", "gpt-4", "llama3")
            timeout: Request timeout in seconds
            **kwargs: Backend-specific configuration
        """
        self.model = model
        self.timeout = timeout
        self._config = kwargs

    @abstractmethod
    def chat(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs,
    ) -> LLMResponse:
        """
        Send a chat completion request.

        Args:
            messages: Conversation history in OpenAI format:
                [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]
            system: Optional system prompt
            tools: Optional list of tool definitions for function calling
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature (0.0-1.0)
            **kwargs: Backend-specific parameters

        Returns:
            LLMResponse with content blocks, stop reason, and usage stats
        """
        pass

    @abstractmethod
    def supports_tools(self) -> bool:
        """Check if this backend supports tool/function calling."""
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable backend name."""
        pass

    def validate_tools(self, tools: List[ToolDefinition]) -> None:
        """
        Validate tool definitions for this backend.

        Raises:
            ValueError: If tools are invalid or unsupported
        """
        if tools and not self.supports_tools():
            raise ValueError(f"{self.name} backend does not support tool calling")
```

### Claude Backend Implementation

```python
# src/agenticcre/llm/backends/claude.py

from typing import Any, Dict, List, Optional

from ..backend import LLMBackend
from ..types import (
    LLMResponse, ToolDefinition, ContentBlock,
    TextBlock, ToolUseBlock, TokenUsage
)


class ClaudeBackend(LLMBackend):
    """
    Anthropic Claude backend implementation.

    Supports Claude models with native tool calling.

    Example:
        backend = ClaudeBackend(model="claude-sonnet-4-5-20250929")
        response = backend.chat(
            messages=[{"role": "user", "content": "What's 2+2?"}],
            tools=[calculator_tool],
        )
    """

    def __init__(
        self,
        model: str = "claude-sonnet-4-5-20250929",
        timeout: float = 600.0,
        api_key: Optional[str] = None,
        **kwargs,
    ):
        super().__init__(model=model, timeout=timeout, **kwargs)

        try:
            from anthropic import Anthropic
        except ImportError:
            raise ImportError(
                "anthropic package required for Claude backend. "
                "Install with: pip install anthropic"
            )

        self._client = Anthropic(
            api_key=api_key,
            timeout=timeout,
        )

    @property
    def name(self) -> str:
        return "Claude"

    def supports_tools(self) -> bool:
        return True

    def chat(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs,
    ) -> LLMResponse:
        # Convert tools to Claude format
        claude_tools = None
        if tools:
            claude_tools = [self._convert_tool(t) for t in tools]

        # Build request kwargs
        request_kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": messages,
            **kwargs,
        }

        if system:
            request_kwargs["system"] = system
        if claude_tools:
            request_kwargs["tools"] = claude_tools

        # Make request
        response = self._client.messages.create(**request_kwargs)

        # Convert response to unified format
        return self._convert_response(response)

    def _convert_tool(self, tool: ToolDefinition) -> Dict[str, Any]:
        """Convert unified tool definition to Claude format."""
        return {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.parameters,
        }

    def _convert_response(self, response) -> LLMResponse:
        """Convert Claude response to unified format."""
        content_blocks: List[ContentBlock] = []

        for block in response.content:
            if block.type == "text":
                content_blocks.append(TextBlock(text=block.text))
            elif block.type == "tool_use":
                content_blocks.append(ToolUseBlock(
                    id=block.id,
                    name=block.name,
                    input=block.input,
                ))

        return LLMResponse(
            content=content_blocks,
            stop_reason=response.stop_reason,
            usage=TokenUsage(
                input_tokens=response.usage.input_tokens,
                output_tokens=response.usage.output_tokens,
            ),
            model=response.model,
            raw_response=response,
        )
```

### OpenAI Backend Implementation

```python
# src/agenticcre/llm/backends/openai.py

from typing import Any, Dict, List, Optional
import json

from ..backend import LLMBackend
from ..types import (
    LLMResponse, ToolDefinition, ContentBlock,
    TextBlock, ToolUseBlock, TokenUsage
)


class OpenAIBackend(LLMBackend):
    """
    OpenAI backend implementation.

    Supports GPT models with function calling.
    Also compatible with OpenAI-compatible APIs (Azure, local proxies).

    Example:
        backend = OpenAIBackend(model="gpt-4-turbo")
        response = backend.chat(
            messages=[{"role": "user", "content": "Hello"}],
        )
    """

    def __init__(
        self,
        model: str = "gpt-4-turbo",
        timeout: float = 600.0,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,  # For Azure or local proxies
        **kwargs,
    ):
        super().__init__(model=model, timeout=timeout, **kwargs)

        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError(
                "openai package required for OpenAI backend. "
                "Install with: pip install openai"
            )

        client_kwargs = {"timeout": timeout}
        if api_key:
            client_kwargs["api_key"] = api_key
        if base_url:
            client_kwargs["base_url"] = base_url

        self._client = OpenAI(**client_kwargs)

    @property
    def name(self) -> str:
        return "OpenAI"

    def supports_tools(self) -> bool:
        return True

    def chat(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs,
    ) -> LLMResponse:
        # Prepend system message if provided
        full_messages = []
        if system:
            full_messages.append({"role": "system", "content": system})
        full_messages.extend(messages)

        # Convert tools to OpenAI format
        openai_tools = None
        if tools:
            openai_tools = [self._convert_tool(t) for t in tools]

        # Build request kwargs
        request_kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": full_messages,
            **kwargs,
        }

        if openai_tools:
            request_kwargs["tools"] = openai_tools

        # Make request
        response = self._client.chat.completions.create(**request_kwargs)

        # Convert response to unified format
        return self._convert_response(response)

    def _convert_tool(self, tool: ToolDefinition) -> Dict[str, Any]:
        """Convert unified tool definition to OpenAI format."""
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }

    def _convert_response(self, response) -> LLMResponse:
        """Convert OpenAI response to unified format."""
        content_blocks: List[ContentBlock] = []
        message = response.choices[0].message

        # Add text content if present
        if message.content:
            content_blocks.append(TextBlock(text=message.content))

        # Add tool calls if present
        if message.tool_calls:
            for tool_call in message.tool_calls:
                content_blocks.append(ToolUseBlock(
                    id=tool_call.id,
                    name=tool_call.function.name,
                    input=json.loads(tool_call.function.arguments),
                ))

        # Map stop reason
        stop_reason_map = {
            "stop": "end_turn",
            "tool_calls": "tool_use",
            "length": "max_tokens",
        }
        stop_reason = stop_reason_map.get(
            response.choices[0].finish_reason,
            response.choices[0].finish_reason
        )

        return LLMResponse(
            content=content_blocks,
            stop_reason=stop_reason,
            usage=TokenUsage(
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
            ),
            model=response.model,
            raw_response=response,
        )
```

### Ollama Backend Implementation

```python
# src/agenticcre/llm/backends/ollama.py

from typing import Any, Dict, List, Optional
import json

from ..backend import LLMBackend
from ..types import (
    LLMResponse, ToolDefinition, ContentBlock,
    TextBlock, ToolUseBlock, TokenUsage
)


class OllamaBackend(LLMBackend):
    """
    Ollama backend for local open-source models.

    Supports Llama, Mistral, Qwen, and other models via Ollama.
    Tool calling support depends on the specific model.

    Example:
        backend = OllamaBackend(model="llama3.1:70b")
        response = backend.chat(
            messages=[{"role": "user", "content": "Hello"}],
        )

    Requirements:
        - Ollama installed and running locally
        - Model pulled: `ollama pull llama3.1:70b`
    """

    # Models known to support tool calling
    TOOL_CAPABLE_MODELS = {
        "llama3.1", "llama3.2", "llama3.3",
        "mistral", "mixtral",
        "qwen2.5",
        "command-r",
    }

    def __init__(
        self,
        model: str = "llama3.1:8b",
        timeout: float = 600.0,
        host: str = "http://localhost:11434",
        **kwargs,
    ):
        super().__init__(model=model, timeout=timeout, **kwargs)
        self.host = host

        try:
            import ollama
        except ImportError:
            raise ImportError(
                "ollama package required for Ollama backend. "
                "Install with: pip install ollama"
            )

        self._client = ollama.Client(host=host)

    @property
    def name(self) -> str:
        return "Ollama"

    def supports_tools(self) -> bool:
        """Check if the current model supports tools."""
        model_base = self.model.split(":")[0].lower()
        return any(
            model_base.startswith(capable)
            for capable in self.TOOL_CAPABLE_MODELS
        )

    def chat(
        self,
        messages: List[Dict[str, Any]],
        system: Optional[str] = None,
        tools: Optional[List[ToolDefinition]] = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        **kwargs,
    ) -> LLMResponse:
        # Prepend system message if provided
        full_messages = []
        if system:
            full_messages.append({"role": "system", "content": system})
        full_messages.extend(messages)

        # Convert tools to Ollama format (OpenAI-compatible)
        ollama_tools = None
        if tools:
            self.validate_tools(tools)
            ollama_tools = [self._convert_tool(t) for t in tools]

        # Build request kwargs
        request_kwargs = {
            "model": self.model,
            "messages": full_messages,
            "options": {
                "num_predict": max_tokens,
                "temperature": temperature,
            },
            **kwargs,
        }

        if ollama_tools:
            request_kwargs["tools"] = ollama_tools

        # Make request
        response = self._client.chat(**request_kwargs)

        # Convert response to unified format
        return self._convert_response(response)

    def _convert_tool(self, tool: ToolDefinition) -> Dict[str, Any]:
        """Convert unified tool definition to Ollama format."""
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }

    def _convert_response(self, response) -> LLMResponse:
        """Convert Ollama response to unified format."""
        content_blocks: List[ContentBlock] = []
        message = response["message"]

        # Add text content if present
        if message.get("content"):
            content_blocks.append(TextBlock(text=message["content"]))

        # Add tool calls if present
        if message.get("tool_calls"):
            for tool_call in message["tool_calls"]:
                func = tool_call.get("function", {})
                content_blocks.append(ToolUseBlock(
                    id=tool_call.get("id", f"call_{func.get('name', 'unknown')}"),
                    name=func.get("name", ""),
                    input=func.get("arguments", {}),
                ))

        # Determine stop reason
        stop_reason = "end_turn"
        if message.get("tool_calls"):
            stop_reason = "tool_use"
        elif response.get("done_reason") == "length":
            stop_reason = "max_tokens"

        # Ollama doesn't always provide token counts
        usage = TokenUsage(
            input_tokens=response.get("prompt_eval_count", 0),
            output_tokens=response.get("eval_count", 0),
        )

        return LLMResponse(
            content=content_blocks,
            stop_reason=stop_reason,
            usage=usage,
            model=self.model,
            raw_response=response,
        )
```

### Backend Factory

```python
# src/agenticcre/llm/factory.py

from typing import Optional, Dict, Any
from .backend import LLMBackend
from .backends.claude import ClaudeBackend
from .backends.openai import OpenAIBackend
from .backends.ollama import OllamaBackend


# Backend registry
_BACKENDS: Dict[str, type] = {
    "claude": ClaudeBackend,
    "openai": OpenAIBackend,
    "ollama": OllamaBackend,
}


def create_backend(
    provider: str,
    model: str,
    **kwargs,
) -> LLMBackend:
    """
    Factory function to create an LLM backend.

    Args:
        provider: Backend provider name ("claude", "openai", "ollama")
        model: Model identifier
        **kwargs: Backend-specific configuration

    Returns:
        Configured LLMBackend instance

    Example:
        # Claude
        backend = create_backend("claude", "claude-sonnet-4-5-20250929")

        # OpenAI
        backend = create_backend("openai", "gpt-4-turbo")

        # Local Llama via Ollama
        backend = create_backend("ollama", "llama3.1:70b")
    """
    provider = provider.lower()

    if provider not in _BACKENDS:
        available = ", ".join(_BACKENDS.keys())
        raise ValueError(
            f"Unknown provider '{provider}'. Available: {available}"
        )

    backend_class = _BACKENDS[provider]
    return backend_class(model=model, **kwargs)


def register_backend(name: str, backend_class: type) -> None:
    """
    Register a custom backend.

    Args:
        name: Provider name for the backend
        backend_class: Class implementing LLMBackend

    Example:
        class MyCustomBackend(LLMBackend):
            ...

        register_backend("custom", MyCustomBackend)
        backend = create_backend("custom", "my-model")
    """
    if not issubclass(backend_class, LLMBackend):
        raise TypeError(f"{backend_class} must be a subclass of LLMBackend")
    _BACKENDS[name.lower()] = backend_class


def get_backend_from_model(model: str, **kwargs) -> LLMBackend:
    """
    Auto-detect backend from model name.

    Args:
        model: Model identifier
        **kwargs: Backend-specific configuration

    Returns:
        Configured LLMBackend instance

    Example:
        backend = get_backend_from_model("claude-sonnet-4-5-20250929")  # → ClaudeBackend
        backend = get_backend_from_model("gpt-4-turbo")              # → OpenAIBackend
        backend = get_backend_from_model("llama3.1:70b")             # → OllamaBackend
    """
    model_lower = model.lower()

    if "claude" in model_lower:
        return ClaudeBackend(model=model, **kwargs)
    elif "gpt" in model_lower or "o1" in model_lower:
        return OpenAIBackend(model=model, **kwargs)
    elif ":" in model_lower or any(
        x in model_lower for x in ["llama", "mistral", "qwen", "gemma"]
    ):
        return OllamaBackend(model=model, **kwargs)
    else:
        raise ValueError(
            f"Cannot auto-detect backend for model '{model}'. "
            "Use create_backend() with explicit provider."
        )
```

## File Structure

```
src/agenticcre/llm/
├── __init__.py           # Public exports
├── types.py              # LLMResponse, ContentBlock, ToolDefinition, etc.
├── backend.py            # LLMBackend ABC
├── factory.py            # create_backend(), register_backend()
└── backends/
    ├── __init__.py
    ├── claude.py         # ClaudeBackend
    ├── openai.py         # OpenAIBackend
    └── ollama.py         # OllamaBackend
```

## Migration Plan

### Phase 1: Create Abstraction Layer (Non-breaking)

1. Create `src/agenticcre/llm/` package with all types and backends
2. Add comprehensive tests for each backend
3. No changes to existing code yet

**Estimated effort:** 1-2 days

### Phase 2: Migrate AgenticCREClient (Primary Interface)

Update `sdk/client.py` to use the backend abstraction:

```python
# Before
class AgenticCREClient:
    def __init__(self, model: str = "claude-sonnet-4-5-20250929", ...):
        self._client = Anthropic(timeout=api_timeout)

    def design(self, goal: str, ...):
        response = self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            ...
        )

# After
class AgenticCREClient:
    def __init__(
        self,
        model: str = "claude-sonnet-4-5-20250929",
        provider: str = "claude",  # NEW
        backend: Optional[LLMBackend] = None,  # NEW: allow injection
        ...
    ):
        if backend:
            self._backend = backend
        else:
            self._backend = create_backend(provider, model, timeout=api_timeout)

    def design(self, goal: str, ...):
        response = self._backend.chat(
            messages=messages,
            system=self._system_prompt,
            tools=self._tool_definitions,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
        )
```

**Estimated effort:** 1 day

### Phase 3: Migrate Remaining Components

Update in order of priority:

1. `agents/base_agent.py` - `BiologicalAgent`
2. `planning/task_planner.py` - `TaskPlanner`
3. `tools/tool_discovery.py` - `ToolDiscovery`

**Estimated effort:** 1 day

### Phase 4: Add Configuration Support

Enable backend selection via environment variables and config files:

```python
# Environment variable
export AGENTICCRE_LLM_PROVIDER=ollama
export AGENTICCRE_LLM_MODEL=llama3.1:70b

# Or config file (configs/llm.yaml)
llm:
  provider: ollama
  model: llama3.1:70b
  host: http://localhost:11434
```

**Estimated effort:** 0.5 days

## Usage Examples

### Basic Usage

```python
from agenticcre.sdk import AgenticCREClient

# Claude (default)
client = AgenticCREClient(organism="zebrafish")

# OpenAI
client = AgenticCREClient(
    organism="zebrafish",
    provider="openai",
    model="gpt-4-turbo",
)

# Local Llama via Ollama
client = AgenticCREClient(
    organism="zebrafish",
    provider="ollama",
    model="llama3.1:70b",
)
```

### Direct Backend Usage

```python
from agenticcre.llm import create_backend, ToolDefinition

# Create backend
backend = create_backend("ollama", "llama3.1:70b")

# Define a tool
calculator = ToolDefinition(
    name="calculate",
    description="Perform arithmetic calculations",
    parameters={
        "type": "object",
        "properties": {
            "expression": {"type": "string", "description": "Math expression"}
        },
        "required": ["expression"],
    },
)

# Chat with tool calling
response = backend.chat(
    messages=[{"role": "user", "content": "What's 42 * 17?"}],
    tools=[calculator],
)

if response.has_tool_calls:
    for tool_call in response.tool_calls:
        print(f"Tool: {tool_call.name}, Args: {tool_call.input}")
else:
    print(response.text)
```

### Backend Injection for Testing

```python
from unittest.mock import MagicMock
from agenticcre.sdk import AgenticCREClient
from agenticcre.llm import LLMResponse, TextBlock

# Create mock backend
mock_backend = MagicMock()
mock_backend.chat.return_value = LLMResponse(
    content=[TextBlock(text="Mocked response")],
    stop_reason="end_turn",
)

# Inject into client
client = AgenticCREClient(
    organism="zebrafish",
    backend=mock_backend,  # Injected mock
)

# Tests run without API calls
result = client.design("Design a muscle enhancer")
```

## Considerations

### Tool Calling Compatibility

Not all models support tool calling equally:

| Backend | Tool Support | Notes |
|---------|--------------|-------|
| Claude | Native | Full support, parallel tool calls |
| OpenAI | Native | Full support, parallel tool calls |
| Ollama | Model-dependent | Llama 3.1+, Mistral, Qwen support tools |

For models without tool calling, we could implement a fallback using structured output parsing (JSON mode), but this is lower priority.

### Reasoning Quality

Open-source models may not follow the `[REASONING]` block format as reliably as Claude. Options:

1. **Accept degraded parsing**: ReasoningParser returns None for unparsed blocks
2. **Model-specific prompts**: Adjust prompts per backend
3. **Fine-tuning**: Fine-tune open models on reasoning format (future)

Recommendation: Start with option 1, iterate based on testing.

### Cost vs Quality Trade-offs

| Provider | Cost | Quality | Speed | Privacy |
|----------|------|---------|-------|---------|
| Claude | $$$ | Excellent | Fast | Cloud |
| OpenAI | $$$ | Excellent | Fast | Cloud |
| Ollama (local) | Free | Good-Excellent | Varies | Full |

## Testing Strategy

### Unit Tests

```python
# tests/test_llm_backends.py

import pytest
from agenticcre.llm import create_backend, LLMResponse
from agenticcre.llm.types import ToolDefinition

class TestClaudeBackend:
    @pytest.mark.skipif(not os.getenv("ANTHROPIC_API_KEY"), reason="No API key")
    def test_chat_basic(self):
        backend = create_backend("claude", "claude-sonnet-4-5-20250929")
        response = backend.chat(
            messages=[{"role": "user", "content": "Say 'hello'"}],
        )
        assert "hello" in response.text.lower()

    def test_supports_tools(self):
        backend = create_backend("claude", "claude-sonnet-4-5-20250929")
        assert backend.supports_tools() is True

class TestOllamaBackend:
    @pytest.mark.skipif(not is_ollama_running(), reason="Ollama not running")
    def test_chat_basic(self):
        backend = create_backend("ollama", "llama3.1:8b")
        response = backend.chat(
            messages=[{"role": "user", "content": "Say 'hello'"}],
        )
        assert len(response.text) > 0
```

### Integration Tests

Test full design workflow with different backends.

## Timeline

| Phase | Task | Effort | Dependencies |
|-------|------|--------|--------------|
| 1 | Create abstraction layer | 1-2 days | None |
| 2 | Migrate AgenticCREClient | 1 day | Phase 1 |
| 3 | Migrate remaining components | 1 day | Phase 2 |
| 4 | Add configuration support | 0.5 days | Phase 3 |
| - | **Total** | **3.5-4.5 days** | - |

## Open Questions

1. **Should we support streaming responses?** Useful for long generations but adds complexity.
2. **How to handle rate limiting?** Each provider has different limits.
3. **Should we add a caching layer?** Could reduce costs for repeated queries.

## References

- [Anthropic Python SDK](https://github.com/anthropics/anthropic-sdk-python)
- [OpenAI Python SDK](https://github.com/openai/openai-python)
- [Ollama Python Library](https://github.com/ollama/ollama-python)
- [LiteLLM](https://github.com/BerriAI/litellm) - Similar abstraction (reference)
