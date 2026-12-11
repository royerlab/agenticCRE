"""
LLM Backend Configuration Module.

Provides centralized configuration for LLM backends through:
1. Environment variables (highest priority)
2. Config files (YAML format)
3. Default values (lowest priority)

Environment Variables:
    AGENTICCRE_LLM_PROVIDER: Provider name (claude, openai, ollama)
    AGENTICCRE_LLM_MODEL: Model identifier
    AGENTICCRE_LLM_TIMEOUT: Request timeout in seconds
    AGENTICCRE_LLM_TEMPERATURE: Default temperature
    AGENTICCRE_LLM_MAX_TOKENS: Default max tokens

    Provider-specific (API keys should ONLY be set via env vars, NEVER in config files):
    ANTHROPIC_API_KEY: Claude API key
    ANTHROPIC_BASE_URL: Anthropic-compatible API base URL (for HPC/vLLM endpoints)
    OPENAI_API_KEY: OpenAI API key
    OPENAI_BASE_URL: OpenAI-compatible API base URL (for Azure, proxies)
    OLLAMA_HOST: Ollama server URL (default: http://localhost:11434)

    HPC Setup (for using open-source models via vLLM):
    export ANTHROPIC_BASE_URL=http://llm-proxy.example:8000

Config File:
    Default location: configs/llm.yaml (or AGENTICCRE_LLM_CONFIG env var)
    The repository ships only configs/llm.yaml.example. Copy it to
    configs/llm.yaml to use it.

    Example config (DO NOT include API keys in config files):
    ```yaml
    llm:
      provider: ollama
      model: llama3.1:70b
      timeout: 600
      temperature: 0.7
      max_tokens: 4096

      # Provider-specific settings (non-sensitive only)
      ollama:
        host: http://localhost:11434
    ```

SECURITY NOTE:
    API keys and credentials should NEVER be stored in config files.
    Always use environment variables for sensitive data:
    - ANTHROPIC_API_KEY
    - OPENAI_API_KEY

    The config file should only contain non-sensitive settings like
    model names, timeouts, and server URLs for local services.

Usage:
    from agenticcre.llm.config import LLMConfig, get_default_config

    # Get configuration (merges env vars + config file + defaults)
    config = get_default_config()
    print(config.provider)  # "claude"
    print(config.model)     # "claude-opus-4-6"

    # Create backend from config
    from agenticcre.llm import create_backend
    backend = create_backend(
        provider=config.provider,
        model=config.model,
        timeout=config.timeout,
    )
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Optional

from agenticcre.data import paths

if TYPE_CHECKING:
    from .backend import LLMBackend

# Try to import yaml, but make it optional
try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False


# Default values
DEFAULT_PROVIDER = "claude"
DEFAULT_MODEL = "claude-opus-4-6"
DEFAULT_TIMEOUT = 600.0
DEFAULT_TEMPERATURE = 0.7
DEFAULT_MAX_TOKENS = 4096
DEFAULT_OLLAMA_HOST = "http://localhost:11434"

# Environment variable names
ENV_PREFIX = "AGENTICCRE_LLM_"
ENV_PROVIDER = f"{ENV_PREFIX}PROVIDER"
ENV_MODEL = f"{ENV_PREFIX}MODEL"
ENV_TIMEOUT = f"{ENV_PREFIX}TIMEOUT"
ENV_TEMPERATURE = f"{ENV_PREFIX}TEMPERATURE"
ENV_MAX_TOKENS = f"{ENV_PREFIX}MAX_TOKENS"
ENV_CONFIG_FILE = f"{ENV_PREFIX}CONFIG"


@dataclass
class LLMConfig:
    """
    Configuration for LLM backend.

    Attributes:
        provider: LLM provider name (claude, openai, ollama)
        model: Model identifier
        timeout: Request timeout in seconds
        temperature: Default sampling temperature
        max_tokens: Default max tokens for responses
        extra: Provider-specific configuration (non-sensitive only)
    """
    provider: str = DEFAULT_PROVIDER
    model: str = DEFAULT_MODEL
    timeout: float = DEFAULT_TIMEOUT
    temperature: float = DEFAULT_TEMPERATURE
    max_tokens: int = DEFAULT_MAX_TOKENS
    extra: Dict[str, Any] = field(default_factory=dict)

    def get_extra(self, key: str, default: Any = None) -> Any:
        """Get provider-specific configuration value."""
        return self.extra.get(key, default)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "provider": self.provider,
            "model": self.model,
            "timeout": self.timeout,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "extra": self.extra,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LLMConfig":
        """Create from dictionary."""
        return cls(
            provider=data.get("provider", DEFAULT_PROVIDER),
            model=data.get("model", DEFAULT_MODEL),
            timeout=float(data.get("timeout", DEFAULT_TIMEOUT)),
            temperature=float(data.get("temperature", DEFAULT_TEMPERATURE)),
            max_tokens=int(data.get("max_tokens", DEFAULT_MAX_TOKENS)),
            extra=data.get("extra", {}),
        )


def _find_config_file() -> Optional[Path]:
    """
    Find the LLM config file.

    Search order:
    1. AGENTICCRE_LLM_CONFIG environment variable
    2. configs/llm.yaml in current directory
    3. configs/llm.yaml relative to package

    Returns:
        Path to config file if found, None otherwise
    """
    # Check environment variable first
    env_path = os.environ.get(ENV_CONFIG_FILE)
    if env_path:
        path = Path(env_path)
        if path.exists():
            return path

    # Check current directory
    local_path = Path("configs/llm.yaml")
    if local_path.exists():
        return local_path

    # Check the checkout or the resources bundled into the installed package.
    package_path = paths.repo_path("configs", "llm.yaml")
    if package_path.exists():
        return package_path

    return None


def _load_config_file(path: Path) -> Dict[str, Any]:
    """
    Load configuration from YAML file.

    Args:
        path: Path to config file

    Returns:
        Configuration dictionary

    Raises:
        ImportError: If PyYAML is not installed
    """
    if not YAML_AVAILABLE:
        raise ImportError(
            "PyYAML is required for config file support. "
            "Install with: pip install pyyaml"
        )

    with open(path, "r") as f:
        data = yaml.safe_load(f)

    return data.get("llm", {}) if data else {}


def _load_from_env() -> Dict[str, Any]:
    """
    Load configuration from environment variables.

    Returns:
        Configuration dictionary with values from environment
    """
    config = {}

    # Core settings
    if ENV_PROVIDER in os.environ:
        config["provider"] = os.environ[ENV_PROVIDER]

    if ENV_MODEL in os.environ:
        config["model"] = os.environ[ENV_MODEL]

    if ENV_TIMEOUT in os.environ:
        try:
            config["timeout"] = float(os.environ[ENV_TIMEOUT])
        except ValueError:
            pass

    if ENV_TEMPERATURE in os.environ:
        try:
            config["temperature"] = float(os.environ[ENV_TEMPERATURE])
        except ValueError:
            pass

    if ENV_MAX_TOKENS in os.environ:
        try:
            config["max_tokens"] = int(os.environ[ENV_MAX_TOKENS])
        except ValueError:
            pass

    # Provider-specific extras (non-sensitive)
    extra = {}

    # Ollama host (not sensitive - just a URL)
    ollama_host = os.environ.get("OLLAMA_HOST")
    if ollama_host:
        extra["ollama_host"] = ollama_host

    # OpenAI base URL (not sensitive - for Azure/proxy configuration)
    openai_base_url = os.environ.get("OPENAI_BASE_URL")
    if openai_base_url:
        extra["openai_base_url"] = openai_base_url

    # Anthropic base URL (for HPC vLLM endpoints with open-source models)
    anthropic_base_url = os.environ.get("ANTHROPIC_BASE_URL")
    if anthropic_base_url:
        extra["anthropic_base_url"] = anthropic_base_url

    if extra:
        config["extra"] = extra

    return config


def load_config(config_path: Optional[Path] = None) -> LLMConfig:
    """
    Load LLM configuration from all sources.

    Priority (highest to lowest):
    1. Environment variables
    2. Config file
    3. Default values

    Args:
        config_path: Optional explicit path to config file

    Returns:
        Merged LLMConfig
    """
    # Start with defaults
    config_dict: Dict[str, Any] = {
        "provider": DEFAULT_PROVIDER,
        "model": DEFAULT_MODEL,
        "timeout": DEFAULT_TIMEOUT,
        "temperature": DEFAULT_TEMPERATURE,
        "max_tokens": DEFAULT_MAX_TOKENS,
        "extra": {},
    }

    # Load from config file (if exists)
    if config_path is None:
        config_path = _find_config_file()

    if config_path and config_path.exists():
        try:
            file_config = _load_config_file(config_path)

            # Merge file config (but not extra yet)
            for key in ["provider", "model", "timeout", "temperature", "max_tokens"]:
                if key in file_config:
                    config_dict[key] = file_config[key]

            # Handle provider-specific config from file
            provider = file_config.get("provider", config_dict["provider"])
            if provider in file_config:
                provider_config = file_config[provider]
                if isinstance(provider_config, dict):
                    for key, value in provider_config.items():
                        # Skip anything that looks like a secret
                        if _is_sensitive_key(key):
                            continue
                        config_dict["extra"][f"{provider}_{key}"] = value

        except Exception:
            # If config file fails to load, continue with defaults
            pass

    # Load from environment (highest priority)
    env_config = _load_from_env()
    for key, value in env_config.items():
        if key == "extra":
            config_dict["extra"].update(value)
        else:
            config_dict[key] = value

    return LLMConfig.from_dict(config_dict)


def _is_sensitive_key(key: str) -> bool:
    """Check if a config key might contain sensitive data."""
    sensitive_patterns = [
        "key", "secret", "token", "password", "credential",
        "api_key", "apikey", "auth", "bearer"
    ]
    key_lower = key.lower()
    return any(pattern in key_lower for pattern in sensitive_patterns)


# Module-level cached config
_cached_config: Optional[LLMConfig] = None


def get_default_config(reload: bool = False) -> LLMConfig:
    """
    Get the default LLM configuration.

    Loads configuration on first call and caches it.

    Args:
        reload: Force reload from sources (ignore cache)

    Returns:
        LLMConfig instance
    """
    global _cached_config

    if _cached_config is None or reload:
        _cached_config = load_config()

    return _cached_config


def reset_config_cache() -> None:
    """Reset the cached configuration (useful for testing)."""
    global _cached_config
    _cached_config = None


def get_provider_kwargs(config: LLMConfig) -> Dict[str, Any]:
    """
    Get provider-specific kwargs for backend creation.

    Extracts relevant configuration for the specified provider
    without including API keys (those should come from env vars
    directly via the backend implementation).

    Args:
        config: LLMConfig instance

    Returns:
        Dict of kwargs for create_backend()
    """
    kwargs: Dict[str, Any] = {
        "timeout": config.timeout,
    }

    provider = config.provider.lower()

    if provider == "ollama":
        host = config.get_extra("ollama_host") or config.get_extra("host")
        if host:
            kwargs["host"] = host

    elif provider in ("openai", "gpt"):
        base_url = config.get_extra("openai_base_url") or config.get_extra("base_url")
        if base_url:
            kwargs["base_url"] = base_url

    elif provider in ("claude", "anthropic"):
        # Support HPC vLLM endpoints via ANTHROPIC_BASE_URL
        base_url = config.get_extra("anthropic_base_url") or config.get_extra("base_url")
        if base_url:
            kwargs["base_url"] = base_url

    return kwargs


# Convenience function for creating backend from config
def create_backend_from_config(
    config: Optional[LLMConfig] = None,
    **override_kwargs: Any,
) -> "LLMBackend":
    """
    Create an LLM backend from configuration.

    Args:
        config: Optional LLMConfig (uses default if None)
        **override_kwargs: Override any config values

    Returns:
        Configured LLMBackend instance

    Example:
        # Use default config
        backend = create_backend_from_config()

        # Override model
        backend = create_backend_from_config(model="gpt-4-turbo")
    """
    from .factory import create_backend

    if config is None:
        config = get_default_config()

    # Get base kwargs from config
    kwargs = get_provider_kwargs(config)

    # Apply overrides
    kwargs.update(override_kwargs)

    # Get provider and model (can be overridden)
    provider = kwargs.pop("provider", config.provider)
    model = kwargs.pop("model", config.model)

    return create_backend(provider=provider, model=model, **kwargs)
