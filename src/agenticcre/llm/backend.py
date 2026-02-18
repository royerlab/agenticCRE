"""
Abstract base class for LLM backends.

This module defines the interface that all LLM backends must implement,
enabling AgenticCRE to work with multiple providers (Claude, OpenAI, Ollama)
through a unified API.

Usage:
    from agenticcre.llm.backend import LLMBackend
    from agenticcre.llm.backends.claude import ClaudeBackend

    backend: LLMBackend = ClaudeBackend(model="claude-sonnet-4-5-20250929")
    response = backend.chat(
        messages=[{"role": "user", "content": "Hello"}],
        system="You are a helpful assistant.",
    )
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from .types import LLMResponse, ToolDefinition


class LLMBackend(ABC):
    """
    Abstract base class for LLM backends.

    All backends must implement the `chat` method, which provides a unified
    interface for chat completions with optional tool calling support.

    Subclasses should:
    1. Initialize their provider's client in __init__
    2. Implement chat() to call the provider's API
    3. Convert provider-specific responses to LLMResponse
    4. Implement supports_tools() to indicate tool calling capability
    5. Implement name property for identification

    Example:
        class MyBackend(LLMBackend):
            def __init__(self, model: str, **kwargs):
                super().__init__(model=model, **kwargs)
                self._client = MyProviderClient()

            def chat(self, messages, system=None, tools=None, **kwargs):
                response = self._client.complete(...)
                return self._convert_response(response)

            def supports_tools(self) -> bool:
                return True

            @property
            def name(self) -> str:
                return "MyProvider"
    """

    def __init__(
        self,
        model: str,
        timeout: float = 600.0,
        **kwargs: Any,
    ):
        """
        Initialize the backend.

        Args:
            model: Model identifier (e.g., "claude-sonnet-4-5-20250929", "gpt-4", "llama3.1:70b")
            timeout: Request timeout in seconds (default: 600s = 10 minutes)
            **kwargs: Backend-specific configuration options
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
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Send a chat completion request.

        This is the primary method that all backends must implement. It should:
        1. Convert messages to the provider's format
        2. Convert tools to the provider's format (if provided)
        3. Make the API request
        4. Convert the response to LLMResponse format

        Args:
            messages: Conversation history in OpenAI-style format:
                [
                    {"role": "user", "content": "Hello"},
                    {"role": "assistant", "content": "Hi there!"},
                    {"role": "user", "content": "How are you?"}
                ]

                For tool results, use:
                {
                    "role": "user",
                    "content": [
                        {"type": "tool_result", "tool_use_id": "...", "content": "..."}
                    ]
                }

            system: Optional system prompt. Backends should handle this according
                to their provider's conventions (separate parameter for Claude,
                system message for OpenAI, etc.)

            tools: Optional list of ToolDefinition objects for function calling.
                If the backend doesn't support tools, it should raise an error
                or ignore them (depending on implementation).

            max_tokens: Maximum number of tokens in the response

            temperature: Sampling temperature (0.0 = deterministic, 1.0 = creative)

            **kwargs: Backend-specific parameters passed through to the provider

        Returns:
            LLMResponse with normalized content blocks, stop reason, and usage

        Raises:
            ValueError: If tools are provided but not supported
            APIError: If the provider returns an error (provider-specific)
        """
        pass

    @abstractmethod
    def supports_tools(self) -> bool:
        """
        Check if this backend supports tool/function calling.

        Returns:
            True if the backend can handle ToolDefinition in chat()
        """
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        """
        Human-readable backend name.

        Returns:
            Provider name (e.g., "Claude", "OpenAI", "Ollama")
        """
        pass

    def validate_tools(self, tools: Optional[List[ToolDefinition]]) -> None:
        """
        Validate tool definitions for this backend.

        Called by subclasses before making API requests with tools.

        Args:
            tools: List of tool definitions to validate

        Raises:
            ValueError: If tools are invalid or unsupported by this backend
        """
        if tools and not self.supports_tools():
            raise ValueError(
                f"{self.name} backend does not support tool calling. "
                f"Model: {self.model}"
            )

    def get_config(self, key: str, default: Any = None) -> Any:
        """
        Get a backend-specific configuration value.

        Args:
            key: Configuration key
            default: Default value if key not found

        Returns:
            Configuration value or default
        """
        return self._config.get(key, default)

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}(model={self.model!r})"
