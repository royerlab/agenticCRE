"""
LLM Backend Abstraction Layer for AgenticCRE.

This package provides a unified interface for working with multiple LLM
providers (Claude, OpenAI, Ollama) without changing application code.

Quick Start:
    from agenticcre.llm import create_backend

    # Use Claude (default for AgenticCRE)
    backend = create_backend("claude", "claude-sonnet-4-5-20250929")

    # Use OpenAI
    backend = create_backend("openai", "gpt-4-turbo")

    # Use local Ollama
    backend = create_backend("ollama", "llama3.1:70b")

    # Chat with the backend
    response = backend.chat(
        messages=[{"role": "user", "content": "Hello!"}],
        system="You are a helpful assistant.",
    )
    print(response.text)

Auto-detection:
    from agenticcre.llm import get_backend_from_model

    # Automatically selects the right backend
    backend = get_backend_from_model("claude-sonnet-4-5-20250929")
    backend = get_backend_from_model("gpt-4-turbo")
    backend = get_backend_from_model("llama3.1:70b")

Available Exports:
    - LLMBackend: Abstract base class for backends
    - LLMResponse: Unified response type
    - TextBlock, ToolUseBlock: Content block types
    - ToolDefinition: Unified tool definition
    - TokenUsage: Token usage statistics
    - create_backend: Factory function (explicit provider)
    - get_backend_from_model: Factory function (auto-detect)
    - register_backend: Register custom backends
    - list_available_backends: Check which backends are installed
"""

# Types
from .types import (
    ContentBlock,
    ContentBlockType,
    LLMResponse,
    Message,
    TextBlock,
    TokenUsage,
    ToolDefinition,
    ToolUseBlock,
)

# Abstract base class
from .backend import LLMBackend

# Factory functions
from .factory import (
    create_backend,
    get_backend_from_model,
    list_available_backends,
    register_backend,
)

__all__ = [
    # Types
    "ContentBlock",
    "ContentBlockType",
    "LLMResponse",
    "Message",
    "TextBlock",
    "TokenUsage",
    "ToolDefinition",
    "ToolUseBlock",
    # Base class
    "LLMBackend",
    # Factory functions
    "create_backend",
    "get_backend_from_model",
    "list_available_backends",
    "register_backend",
]
