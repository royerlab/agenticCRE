"""
LLM Backend Implementations.

This package contains concrete implementations of LLMBackend for
different providers.

Available Backends:
    - ClaudeBackend: Anthropic Claude models
    - OpenAIBackend: OpenAI GPT models (and compatible APIs)
    - OllamaBackend: Local models via Ollama

Usage:
    # Direct import (if you know which backend you need)
    from agenticcre.llm.backends.claude import ClaudeBackend
    backend = ClaudeBackend(model="claude-sonnet-4-5-20250929")

    # Via factory (recommended)
    from agenticcre.llm import create_backend
    backend = create_backend("claude", "claude-sonnet-4-5-20250929")

Note:
    Each backend requires its respective SDK to be installed:
    - ClaudeBackend: pip install anthropic
    - OpenAIBackend: pip install openai
    - OllamaBackend: pip install ollama
"""

# Lazy imports to avoid ImportError if SDKs not installed
__all__ = [
    "ClaudeBackend",
    "OpenAIBackend",
    "OllamaBackend",
]


def __getattr__(name: str):
    """Lazy load backends to avoid ImportError."""
    if name == "ClaudeBackend":
        from .claude import ClaudeBackend
        return ClaudeBackend
    elif name == "OpenAIBackend":
        from .openai import OpenAIBackend
        return OpenAIBackend
    elif name == "OllamaBackend":
        from .ollama import OllamaBackend
        return OllamaBackend
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
