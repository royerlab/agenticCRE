"""
Factory functions for creating LLM backends.

This module provides convenient functions for creating and managing
LLM backends without importing specific backend classes.

Usage:
    from agenticcre.llm.factory import create_backend, get_backend_from_model

    # Explicit provider
    backend = create_backend("claude", "claude-sonnet-4-5-20250929")

    # Auto-detect from model name
    backend = get_backend_from_model("gpt-4-turbo")
"""

from typing import Any, Dict, Optional, Type

from .backend import LLMBackend


# Backend registry - maps provider names to backend classes
_BACKENDS: Dict[str, Type[LLMBackend]] = {}


def _ensure_backends_registered() -> None:
    """
    Lazily register built-in backends.

    This avoids import errors if optional dependencies (openai, ollama)
    are not installed.
    """
    if _BACKENDS:
        return

    # Register Claude backend
    try:
        from .backends.claude import ClaudeBackend
        _BACKENDS["claude"] = ClaudeBackend
        _BACKENDS["anthropic"] = ClaudeBackend  # Alias
    except ImportError:
        pass

    # Register OpenAI backend
    try:
        from .backends.openai import OpenAIBackend
        _BACKENDS["openai"] = OpenAIBackend
        _BACKENDS["gpt"] = OpenAIBackend  # Alias
    except ImportError:
        pass

    # Register Ollama backend
    try:
        from .backends.ollama import OllamaBackend
        _BACKENDS["ollama"] = OllamaBackend
        _BACKENDS["local"] = OllamaBackend  # Alias
    except ImportError:
        pass


def create_backend(
    provider: str,
    model: str,
    **kwargs: Any,
) -> LLMBackend:
    """
    Create an LLM backend for the specified provider.

    This is the primary factory function for creating backends.
    Use this when you know which provider you want to use.

    Args:
        provider: Backend provider name. Options:
            - "claude" or "anthropic": Anthropic Claude models
            - "openai" or "gpt": OpenAI GPT models
            - "ollama" or "local": Local Ollama models
        model: Model identifier (provider-specific)
        **kwargs: Backend-specific configuration options

    Returns:
        Configured LLMBackend instance

    Raises:
        ValueError: If provider is unknown or not available

    Example:
        # Claude
        backend = create_backend("claude", "claude-sonnet-4-5-20250929")

        # OpenAI
        backend = create_backend("openai", "gpt-4-turbo")

        # OpenAI with custom base URL (Azure, etc.)
        backend = create_backend(
            "openai",
            "gpt-4",
            base_url="https://your-resource.openai.azure.com/"
        )

        # Local Llama via Ollama
        backend = create_backend("ollama", "llama3.1:70b")

        # Ollama on remote server
        backend = create_backend(
            "ollama",
            "llama3.1:70b",
            host="http://gpu-server:11434"
        )
    """
    _ensure_backends_registered()

    provider_lower = provider.lower()

    if provider_lower not in _BACKENDS:
        available = ", ".join(sorted(_BACKENDS.keys()))
        raise ValueError(
            f"Unknown provider '{provider}'. "
            f"Available providers: {available}. "
            f"Make sure the required package is installed."
        )

    backend_class = _BACKENDS[provider_lower]
    return backend_class(model=model, **kwargs)


def get_backend_from_model(model: str, **kwargs: Any) -> LLMBackend:
    """
    Auto-detect and create backend from model name.

    This function examines the model name to determine which provider
    to use, then creates the appropriate backend.

    Args:
        model: Model identifier
        **kwargs: Backend-specific configuration options

    Returns:
        Configured LLMBackend instance

    Raises:
        ValueError: If provider cannot be detected from model name

    Example:
        # Auto-detects Claude
        backend = get_backend_from_model("claude-sonnet-4-5-20250929")

        # Auto-detects OpenAI
        backend = get_backend_from_model("gpt-4-turbo")

        # Auto-detects Ollama (colon indicates Ollama tag format)
        backend = get_backend_from_model("llama3.1:70b")

        # Auto-detects Ollama (known model families)
        backend = get_backend_from_model("mistral")
    """
    _ensure_backends_registered()

    model_lower = model.lower()

    # Check for Claude models
    if "claude" in model_lower:
        if "claude" not in _BACKENDS:
            raise ValueError(
                "Claude backend not available. Install with: pip install anthropic"
            )
        return _BACKENDS["claude"](model=model, **kwargs)

    # Check for OpenAI models
    if any(x in model_lower for x in ["gpt", "o1", "o3", "davinci", "turbo"]):
        if "openai" not in _BACKENDS:
            raise ValueError(
                "OpenAI backend not available. Install with: pip install openai"
            )
        return _BACKENDS["openai"](model=model, **kwargs)

    # Check for Ollama models (colon indicates tag, or known model families)
    ollama_indicators = [
        ":",  # Tag separator (e.g., llama3.1:70b)
        "llama",
        "mistral",
        "mixtral",
        "qwen",
        "gemma",
        "phi",
        "codellama",
        "deepseek",
        "yi",
        "solar",
        "command-r",
        "orca",
        "vicuna",
        "wizardlm",
        "openchat",
        "neural-chat",
        "starling",
    ]

    if any(indicator in model_lower for indicator in ollama_indicators):
        if "ollama" not in _BACKENDS:
            raise ValueError(
                "Ollama backend not available. Install with: pip install ollama"
            )
        return _BACKENDS["ollama"](model=model, **kwargs)

    # Cannot determine provider
    available = ", ".join(sorted(set(
        k for k in _BACKENDS.keys()
        if k not in ["anthropic", "gpt", "local"]  # Skip aliases
    )))
    raise ValueError(
        f"Cannot auto-detect backend for model '{model}'. "
        f"Use create_backend() with explicit provider. "
        f"Available providers: {available}"
    )


def register_backend(name: str, backend_class: Type[LLMBackend]) -> None:
    """
    Register a custom backend.

    Use this to add support for additional LLM providers not built into
    AgenticCRE.

    Args:
        name: Provider name for the backend (case-insensitive)
        backend_class: Class implementing LLMBackend

    Raises:
        TypeError: If backend_class doesn't inherit from LLMBackend

    Example:
        from agenticcre.llm import LLMBackend, register_backend

        class MyCustomBackend(LLMBackend):
            def __init__(self, model: str, **kwargs):
                super().__init__(model=model, **kwargs)
                # Initialize your client

            def chat(self, messages, **kwargs):
                # Implement chat
                pass

            def supports_tools(self) -> bool:
                return True

            @property
            def name(self) -> str:
                return "MyCustom"

        register_backend("mycustom", MyCustomBackend)
        backend = create_backend("mycustom", "my-model")
    """
    _ensure_backends_registered()

    if not isinstance(backend_class, type) or not issubclass(backend_class, LLMBackend):
        raise TypeError(
            f"{backend_class} must be a class that inherits from LLMBackend"
        )

    _BACKENDS[name.lower()] = backend_class


def list_available_backends() -> Dict[str, str]:
    """
    List all available backends and their status.

    Returns:
        Dict mapping provider names to availability status

    Example:
        >>> list_available_backends()
        {
            'claude': 'available',
            'openai': 'available',
            'ollama': 'not installed (pip install ollama)'
        }
    """
    _ensure_backends_registered()

    result = {}

    # Check Claude
    try:
        from .backends.claude import ClaudeBackend
        result["claude"] = "available"
    except ImportError:
        result["claude"] = "not installed (pip install anthropic)"

    # Check OpenAI
    try:
        from .backends.openai import OpenAIBackend
        result["openai"] = "available"
    except ImportError:
        result["openai"] = "not installed (pip install openai)"

    # Check Ollama
    try:
        from .backends.ollama import OllamaBackend
        result["ollama"] = "available"
    except ImportError:
        result["ollama"] = "not installed (pip install ollama)"

    return result
