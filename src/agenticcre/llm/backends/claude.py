"""
Anthropic Claude backend implementation.

This module provides the ClaudeBackend class for using Claude models
(claude-sonnet-4, claude-opus-4, etc.) through the Anthropic API.

Also supports Anthropic-compatible endpoints (e.g., vLLM on HPC) via base_url.

Usage:
    from agenticcre.llm.backends.claude import ClaudeBackend

    # Standard Anthropic API
    backend = ClaudeBackend(model="claude-sonnet-4-5-20250929")

    # HPC vLLM endpoint with open-source models
    backend = ClaudeBackend(
        model="meta-llama/Llama-3.1-70B-Instruct",
        base_url="http://sam.clusternet:8000",
    )

    response = backend.chat(
        messages=[{"role": "user", "content": "Hello"}],
        system="You are a helpful assistant.",
    )
    print(response.text)
"""

from typing import Any, Dict, List, Optional

from ..backend import LLMBackend
from ..types import (
    LLMResponse,
    ToolDefinition,
    ContentBlock,
    TextBlock,
    ToolUseBlock,
    TokenUsage,
)


class ClaudeBackend(LLMBackend):
    """
    Anthropic Claude backend implementation.

    Supports all Claude models with native tool calling support.
    This is the recommended backend for AgenticCRE as the system
    was originally designed for Claude.

    Features:
    - Full tool calling support with parallel tool execution
    - Native system prompt support
    - Streaming support (future)

    Example:
        backend = ClaudeBackend(model="claude-sonnet-4-5-20250929")
        response = backend.chat(
            messages=[{"role": "user", "content": "What's 2+2?"}],
            tools=[calculator_tool],
        )

        if response.has_tool_calls:
            for tool in response.tool_calls:
                print(f"Call {tool.name} with {tool.input}")
    """

    def __init__(
        self,
        model: str = "claude-sonnet-4-5-20250929",
        timeout: float = 600.0,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        **kwargs: Any,
    ):
        """
        Initialize the Claude backend.

        Args:
            model: Model identifier. For Anthropic API:
                - "claude-sonnet-4-5-20250929" (default, balanced)
                - "claude-opus-4-5-20250929" (most capable)
                - "claude-haiku-3-5-20250929" (fastest)
                For HPC vLLM endpoints (with base_url):
                - "meta-llama/Llama-3.1-70B-Instruct"
                - "Qwen/Qwen2.5-72B-Instruct"
                - etc.
            timeout: Request timeout in seconds (default: 600s)
            api_key: Anthropic API key. If not provided, uses ANTHROPIC_API_KEY env var
            base_url: Custom API endpoint URL. Use for:
                - HPC vLLM endpoints (e.g., http://sam.clusternet:8000)
                - Local testing
                Reads from ANTHROPIC_BASE_URL env var if not provided.
            **kwargs: Additional configuration passed to parent
        """
        super().__init__(model=model, timeout=timeout, **kwargs)

        try:
            from anthropic import Anthropic
        except ImportError:
            raise ImportError(
                "anthropic package required for Claude backend. "
                "Install with: pip install anthropic"
            )

        # Initialize client
        client_kwargs: Dict[str, Any] = {"timeout": timeout}
        if api_key:
            client_kwargs["api_key"] = api_key
        if base_url:
            client_kwargs["base_url"] = base_url

        self._client = Anthropic(**client_kwargs)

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
        **kwargs: Any,
    ) -> LLMResponse:
        """
        Send a chat completion request to Claude.

        Args:
            messages: Conversation history
            system: System prompt
            tools: Tool definitions for function calling
            max_tokens: Maximum response tokens
            temperature: Sampling temperature
            **kwargs: Additional Anthropic-specific parameters

        Returns:
            LLMResponse with Claude's response
        """
        # Validate tools if provided
        if tools:
            self.validate_tools(tools)

        # Convert tools to Claude format
        claude_tools = None
        if tools:
            claude_tools = [self._convert_tool(t) for t in tools]

        # Build request parameters
        request_kwargs: Dict[str, Any] = {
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

        # Make API request
        response = self._client.messages.create(**request_kwargs)

        # Convert to unified format
        return self._convert_response(response)

    def _convert_tool(self, tool: ToolDefinition) -> Dict[str, Any]:
        """
        Convert unified ToolDefinition to Claude format.

        Args:
            tool: Unified tool definition

        Returns:
            Claude-format tool dict
        """
        return tool.to_claude_format()

    def _convert_response(self, response: Any) -> LLMResponse:
        """
        Convert Claude API response to unified LLMResponse.

        Args:
            response: Raw Anthropic API response

        Returns:
            Unified LLMResponse
        """
        content_blocks: List[ContentBlock] = []

        for block in response.content:
            if block.type == "text":
                content_blocks.append(TextBlock(text=block.text))
            elif block.type == "tool_use":
                content_blocks.append(
                    ToolUseBlock(
                        id=block.id,
                        name=block.name,
                        input=block.input,
                    )
                )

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
