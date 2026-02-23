"""
Ollama backend implementation for local open-source models.

This module provides the OllamaBackend class for using locally-hosted
models via Ollama (Llama, Mistral, Qwen, etc.).

Requirements:
    - Ollama installed and running: https://ollama.ai
    - Model pulled: `ollama pull llama3.1:70b`

Usage:
    from agenticcre.llm.backends.ollama import OllamaBackend

    backend = OllamaBackend(model="llama3.1:70b")
    response = backend.chat(
        messages=[{"role": "user", "content": "Hello"}],
        system="You are a helpful assistant.",
    )
    print(response.text)
"""

from typing import Any, Dict, List, Optional, Set

from ..backend import LLMBackend
from ..types import (
    LLMResponse,
    ToolDefinition,
    ContentBlock,
    TextBlock,
    ToolUseBlock,
    TokenUsage,
)


class OllamaBackend(LLMBackend):
    """
    Ollama backend for local open-source models.

    Supports Llama, Mistral, Qwen, Gemma, and other models via Ollama.
    Tool calling support depends on the specific model being used.

    Features:
    - Local inference (no API costs, full privacy)
    - Support for quantized models (4-bit, 8-bit)
    - Tool calling for supported models (Llama 3.1+, Mistral, Qwen 2.5+)

    Example:
        # Basic usage
        backend = OllamaBackend(model="llama3.1:8b")
        response = backend.chat(
            messages=[{"role": "user", "content": "Hello"}],
        )

        # With custom host
        backend = OllamaBackend(
            model="llama3.1:70b",
            host="http://gpu-server:11434",
        )

        # With tool calling (supported models only)
        backend = OllamaBackend(model="llama3.1:70b")
        response = backend.chat(
            messages=[{"role": "user", "content": "What's the weather?"}],
            tools=[weather_tool],
        )
    """

    # Models known to support tool calling
    # This list may need updates as new models are released
    TOOL_CAPABLE_MODELS: Set[str] = {
        "llama3.1",
        "llama3.2",
        "llama3.3",
        "mistral",
        "mixtral",
        "qwen2",
        "qwen2.5",
        "command-r",
        "command-r-plus",
        "firefunction",
        "nemotron",
    }

    def __init__(
        self,
        model: str = "llama3.1:8b",
        timeout: float = 600.0,
        host: str = "http://localhost:11434",
        **kwargs: Any,
    ):
        """
        Initialize the Ollama backend.

        Args:
            model: Ollama model identifier. Format: "model:tag"
                Examples:
                - "llama3.1:8b" (8B parameters)
                - "llama3.1:70b" (70B parameters)
                - "llama3.1:8b-instruct-q4_0" (4-bit quantized)
                - "mistral:7b"
                - "qwen2.5:72b"
            timeout: Request timeout in seconds (default: 600s)
            host: Ollama server URL (default: http://localhost:11434)
            **kwargs: Additional configuration passed to parent
        """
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
        self._ollama = ollama  # Keep reference for type checking

    @property
    def name(self) -> str:
        return "Ollama"

    def supports_tools(self) -> bool:
        """
        Check if the current model supports tool calling.

        Tool support is model-dependent. This method checks against
        a known list of tool-capable model families.

        Returns:
            True if the model likely supports tools
        """
        # Extract base model name (before the colon)
        model_base = self.model.split(":")[0].lower()

        # Check against known tool-capable models
        return any(
            model_base.startswith(capable) or model_base == capable
            for capable in self.TOOL_CAPABLE_MODELS
        )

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
        Send a chat completion request to Ollama.

        Args:
            messages: Conversation history
            system: System prompt (prepended as system message)
            tools: Tool definitions for function calling
            max_tokens: Maximum response tokens (num_predict in Ollama)
            temperature: Sampling temperature
            **kwargs: Additional Ollama-specific parameters

        Returns:
            LLMResponse with Ollama's response

        Raises:
            ValueError: If tools are provided but model doesn't support them
        """
        # Validate tools if provided
        if tools:
            self.validate_tools(tools)

        # Prepend system message if provided
        full_messages: List[Dict[str, Any]] = []
        if system:
            full_messages.append({"role": "system", "content": system})
        full_messages.extend(messages)

        # Convert tools to Ollama format (OpenAI-compatible)
        ollama_tools = None
        if tools:
            ollama_tools = [self._convert_tool(t) for t in tools]

        # Build request parameters
        # Ollama uses "options" for model parameters
        options: Dict[str, Any] = {
            "num_predict": max_tokens,
            "temperature": temperature,
        }

        # Add any additional options from kwargs
        if "options" in kwargs:
            options.update(kwargs.pop("options"))

        request_kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": full_messages,
            "options": options,
            **kwargs,
        }

        if ollama_tools:
            request_kwargs["tools"] = ollama_tools

        # Make API request
        response = self._client.chat(**request_kwargs)

        # Convert to unified format
        return self._convert_response(response)

    def _convert_tool(self, tool: ToolDefinition) -> Dict[str, Any]:
        """
        Convert unified ToolDefinition to Ollama format.

        Ollama uses OpenAI-compatible tool format.

        Args:
            tool: Unified tool definition

        Returns:
            Ollama-format tool dict
        """
        return tool.to_openai_format()

    def _convert_response(self, response: Dict[str, Any]) -> LLMResponse:
        """
        Convert Ollama API response to unified LLMResponse.

        Args:
            response: Raw Ollama API response dict

        Returns:
            Unified LLMResponse
        """
        content_blocks: List[ContentBlock] = []
        message = response.get("message", {})

        # Add text content if present
        content = message.get("content")
        if content:
            content_blocks.append(TextBlock(text=content))

        # Add tool calls if present
        tool_calls = message.get("tool_calls", [])
        for i, tool_call in enumerate(tool_calls):
            func = tool_call.get("function", {})
            # Ollama may return arguments as dict or string
            args = func.get("arguments", {})
            if isinstance(args, str):
                import json
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {"raw": args}

            content_blocks.append(
                ToolUseBlock(
                    id=tool_call.get("id", f"call_{func.get('name', 'unknown')}_{i}"),
                    name=func.get("name", ""),
                    input=args,
                )
            )

        # Determine stop reason
        stop_reason = "end_turn"
        if tool_calls:
            stop_reason = "tool_use"
        elif response.get("done_reason") == "length":
            stop_reason = "max_tokens"
        elif response.get("done_reason") == "stop":
            stop_reason = "end_turn"

        # Ollama provides token counts but not always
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

    def list_models(self) -> List[str]:
        """
        List available models on the Ollama server.

        Returns:
            List of model names available locally

        Example:
            backend = OllamaBackend()
            models = backend.list_models()
            print(models)  # ['llama3.1:8b', 'mistral:7b', ...]
        """
        response = self._client.list()
        return [model["name"] for model in response.get("models", [])]

    def pull_model(self, model: Optional[str] = None) -> None:
        """
        Pull a model from Ollama registry.

        Args:
            model: Model to pull (defaults to self.model)

        Example:
            backend = OllamaBackend(model="llama3.1:70b")
            backend.pull_model()  # Downloads if not present
        """
        target = model or self.model
        self._client.pull(target)
