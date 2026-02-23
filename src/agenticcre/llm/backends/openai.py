"""
OpenAI backend implementation.

This module provides the OpenAIBackend class for using OpenAI GPT models
(gpt-4, gpt-4-turbo, gpt-4o, etc.) through the OpenAI API.

Also compatible with OpenAI-compatible APIs (Azure OpenAI, local proxies, etc.)
by specifying a custom base_url.

Usage:
    from agenticcre.llm.backends.openai import OpenAIBackend

    backend = OpenAIBackend(model="gpt-4-turbo")
    response = backend.chat(
        messages=[{"role": "user", "content": "Hello"}],
        system="You are a helpful assistant.",
    )
    print(response.text)
"""

import json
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


class OpenAIBackend(LLMBackend):
    """
    OpenAI backend implementation.

    Supports GPT models with function calling. Also compatible with
    OpenAI-compatible APIs (Azure OpenAI, local proxies, vLLM with
    OpenAI-compatible server, etc.).

    Features:
    - Full tool/function calling support
    - Parallel tool calls
    - Compatible with Azure OpenAI and other OpenAI-compatible APIs

    Example:
        # Standard OpenAI
        backend = OpenAIBackend(model="gpt-4-turbo")

        # Azure OpenAI
        backend = OpenAIBackend(
            model="gpt-4",
            base_url="https://your-resource.openai.azure.com/",
            api_key="your-azure-key",
        )

        # Local vLLM server
        backend = OpenAIBackend(
            model="meta-llama/Llama-3.1-70B-Instruct",
            base_url="http://localhost:8000/v1",
        )
    """

    def __init__(
        self,
        model: str = "gpt-4-turbo",
        timeout: float = 600.0,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        organization: Optional[str] = None,
        **kwargs: Any,
    ):
        """
        Initialize the OpenAI backend.

        Args:
            model: OpenAI model identifier. Options include:
                - "gpt-4-turbo" (recommended)
                - "gpt-4o" (faster, multimodal)
                - "gpt-4" (original GPT-4)
                - "gpt-3.5-turbo" (faster, cheaper)
            timeout: Request timeout in seconds (default: 600s)
            api_key: OpenAI API key. If not provided, uses OPENAI_API_KEY env var
            base_url: Custom API base URL for Azure or compatible APIs
            organization: OpenAI organization ID (optional)
            **kwargs: Additional configuration passed to parent
        """
        super().__init__(model=model, timeout=timeout, **kwargs)

        try:
            from openai import OpenAI
        except ImportError:
            raise ImportError(
                "openai package required for OpenAI backend. "
                "Install with: pip install openai"
            )

        # Build client kwargs
        client_kwargs: Dict[str, Any] = {"timeout": timeout}
        if api_key:
            client_kwargs["api_key"] = api_key
        if base_url:
            client_kwargs["base_url"] = base_url
        if organization:
            client_kwargs["organization"] = organization

        self._client = OpenAI(**client_kwargs)
        self._base_url = base_url

    @property
    def name(self) -> str:
        if self._base_url:
            return f"OpenAI-compatible ({self._base_url})"
        return "OpenAI"

    def supports_tools(self) -> bool:
        # Most modern OpenAI models support tools
        # Some OpenAI-compatible endpoints might not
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
        Send a chat completion request to OpenAI.

        Args:
            messages: Conversation history
            system: System prompt (prepended as system message)
            tools: Tool definitions for function calling
            max_tokens: Maximum response tokens
            temperature: Sampling temperature
            **kwargs: Additional OpenAI-specific parameters

        Returns:
            LLMResponse with OpenAI's response
        """
        # Validate tools if provided
        if tools:
            self.validate_tools(tools)

        # Prepend system message if provided
        full_messages: List[Dict[str, Any]] = []
        if system:
            full_messages.append({"role": "system", "content": system})
        full_messages.extend(messages)

        # Convert tools to OpenAI format
        openai_tools = None
        if tools:
            openai_tools = [self._convert_tool(t) for t in tools]

        # Build request parameters
        request_kwargs: Dict[str, Any] = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": full_messages,
            **kwargs,
        }

        if openai_tools:
            request_kwargs["tools"] = openai_tools

        # Make API request
        response = self._client.chat.completions.create(**request_kwargs)

        # Convert to unified format
        return self._convert_response(response)

    def _convert_tool(self, tool: ToolDefinition) -> Dict[str, Any]:
        """
        Convert unified ToolDefinition to OpenAI format.

        Args:
            tool: Unified tool definition

        Returns:
            OpenAI-format tool dict
        """
        return tool.to_openai_format()

    def _convert_response(self, response: Any) -> LLMResponse:
        """
        Convert OpenAI API response to unified LLMResponse.

        Args:
            response: Raw OpenAI API response

        Returns:
            Unified LLMResponse
        """
        content_blocks: List[ContentBlock] = []
        message = response.choices[0].message

        # Add text content if present
        if message.content:
            content_blocks.append(TextBlock(text=message.content))

        # Add tool calls if present
        if message.tool_calls:
            for tool_call in message.tool_calls:
                # Parse arguments from JSON string
                try:
                    args = json.loads(tool_call.function.arguments)
                except json.JSONDecodeError:
                    args = {"raw": tool_call.function.arguments}

                content_blocks.append(
                    ToolUseBlock(
                        id=tool_call.id,
                        name=tool_call.function.name,
                        input=args,
                    )
                )

        # Map OpenAI stop reasons to unified format
        stop_reason_map = {
            "stop": "end_turn",
            "tool_calls": "tool_use",
            "length": "max_tokens",
            "content_filter": "content_filter",
        }
        finish_reason = response.choices[0].finish_reason
        stop_reason = stop_reason_map.get(finish_reason, finish_reason or "end_turn")

        return LLMResponse(
            content=content_blocks,
            stop_reason=stop_reason,
            usage=TokenUsage(
                input_tokens=response.usage.prompt_tokens if response.usage else 0,
                output_tokens=response.usage.completion_tokens if response.usage else 0,
            ),
            model=response.model,
            raw_response=response,
        )
