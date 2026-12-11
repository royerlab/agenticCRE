"""
Tests for LLM configuration module.

Tests cover:
- Environment variable loading
- Config file loading
- Configuration priority (env > file > defaults)
- Sensitive data filtering
- Backend creation from config
"""

import os
import tempfile
from pathlib import Path
from unittest.mock import patch
import pytest

import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from agenticcre.llm.config import (
    LLMConfig,
    load_config,
    get_default_config,
    reset_config_cache,
    get_provider_kwargs,
    create_backend_from_config,
    _is_sensitive_key,
    _load_from_env,
    DEFAULT_PROVIDER,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT,
    ENV_PROVIDER,
    ENV_MODEL,
    ENV_TIMEOUT,
)


class TestLLMConfig:
    """Tests for LLMConfig dataclass."""

    def test_defaults(self):
        config = LLMConfig()
        assert config.provider == DEFAULT_PROVIDER
        assert config.model == DEFAULT_MODEL
        assert config.timeout == DEFAULT_TIMEOUT

    def test_custom_values(self):
        config = LLMConfig(
            provider="openai",
            model="gpt-4-turbo",
            timeout=120.0,
            temperature=0.5,
        )
        assert config.provider == "openai"
        assert config.model == "gpt-4-turbo"
        assert config.timeout == 120.0
        assert config.temperature == 0.5

    def test_extra_config(self):
        config = LLMConfig(
            extra={"ollama_host": "http://localhost:11434"}
        )
        assert config.get_extra("ollama_host") == "http://localhost:11434"
        assert config.get_extra("missing", "default") == "default"

    def test_to_dict(self):
        config = LLMConfig(provider="openai", model="gpt-4")
        d = config.to_dict()
        assert d["provider"] == "openai"
        assert d["model"] == "gpt-4"

    def test_from_dict(self):
        d = {"provider": "ollama", "model": "llama3.1:8b", "timeout": 300}
        config = LLMConfig.from_dict(d)
        assert config.provider == "ollama"
        assert config.model == "llama3.1:8b"
        assert config.timeout == 300.0


class TestSensitiveKeyDetection:
    """Tests for sensitive key filtering."""

    def test_detects_api_key(self):
        assert _is_sensitive_key("api_key") is True
        assert _is_sensitive_key("API_KEY") is True
        assert _is_sensitive_key("anthropic_api_key") is True

    def test_detects_secret(self):
        assert _is_sensitive_key("secret") is True
        assert _is_sensitive_key("client_secret") is True

    def test_detects_password(self):
        assert _is_sensitive_key("password") is True
        assert _is_sensitive_key("db_password") is True

    def test_detects_token(self):
        assert _is_sensitive_key("token") is True
        assert _is_sensitive_key("access_token") is True
        assert _is_sensitive_key("bearer_token") is True

    def test_non_sensitive_keys(self):
        assert _is_sensitive_key("model") is False
        assert _is_sensitive_key("timeout") is False
        assert _is_sensitive_key("host") is False
        assert _is_sensitive_key("base_url") is False


class TestEnvironmentLoading:
    """Tests for loading config from environment variables."""

    def test_load_provider_from_env(self):
        with patch.dict(os.environ, {ENV_PROVIDER: "openai"}, clear=False):
            env_config = _load_from_env()
            assert env_config["provider"] == "openai"

    def test_load_model_from_env(self):
        with patch.dict(os.environ, {ENV_MODEL: "gpt-4-turbo"}, clear=False):
            env_config = _load_from_env()
            assert env_config["model"] == "gpt-4-turbo"

    def test_load_timeout_from_env(self):
        with patch.dict(os.environ, {ENV_TIMEOUT: "300"}, clear=False):
            env_config = _load_from_env()
            assert env_config["timeout"] == 300.0

    def test_invalid_timeout_ignored(self):
        with patch.dict(os.environ, {ENV_TIMEOUT: "not_a_number"}, clear=False):
            env_config = _load_from_env()
            assert "timeout" not in env_config

    def test_load_ollama_host(self):
        with patch.dict(os.environ, {"OLLAMA_HOST": "http://custom:11434"}, clear=False):
            env_config = _load_from_env()
            assert env_config["extra"]["ollama_host"] == "http://custom:11434"

    def test_load_anthropic_base_url(self):
        with patch.dict(os.environ, {"ANTHROPIC_BASE_URL": "http://llm-proxy.example:8000"}, clear=False):
            env_config = _load_from_env()
            assert env_config["extra"]["anthropic_base_url"] == "http://llm-proxy.example:8000"


class TestConfigFilLoading:
    """Tests for loading config from YAML files."""

    def test_load_basic_config_file(self):
        yaml_content = """
llm:
  provider: ollama
  model: llama3.1:70b
  timeout: 900
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            config_path = Path(f.name)

        try:
            config = load_config(config_path)
            assert config.provider == "ollama"
            assert config.model == "llama3.1:70b"
            assert config.timeout == 900.0
        finally:
            config_path.unlink()

    def test_env_overrides_file(self):
        """Environment variables should override config file values."""
        yaml_content = """
llm:
  provider: ollama
  model: llama3.1:8b
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(yaml_content)
            f.flush()
            config_path = Path(f.name)

        try:
            # Env var should override file
            with patch.dict(os.environ, {ENV_MODEL: "llama3.1:70b"}, clear=False):
                config = load_config(config_path)
                assert config.provider == "ollama"  # From file
                assert config.model == "llama3.1:70b"  # From env (overrides file)
        finally:
            config_path.unlink()


class TestGetDefaultConfig:
    """Tests for cached config loading."""

    def setup_method(self):
        reset_config_cache()

    def teardown_method(self):
        reset_config_cache()

    def test_returns_defaults_without_file(self):
        config = get_default_config()
        assert config.provider == DEFAULT_PROVIDER
        assert config.model == DEFAULT_MODEL

    def test_caches_config(self):
        config1 = get_default_config()
        config2 = get_default_config()
        assert config1 is config2  # Same object

    def test_reload_ignores_cache(self):
        config1 = get_default_config()

        with patch.dict(os.environ, {ENV_PROVIDER: "openai"}, clear=False):
            config2 = get_default_config(reload=True)

        assert config2.provider == "openai"


class TestGetProviderKwargs:
    """Tests for provider-specific kwargs extraction."""

    def test_ollama_host(self):
        config = LLMConfig(
            provider="ollama",
            extra={"ollama_host": "http://custom:11434"}
        )
        kwargs = get_provider_kwargs(config)
        assert kwargs["host"] == "http://custom:11434"

    def test_openai_base_url(self):
        config = LLMConfig(
            provider="openai",
            extra={"openai_base_url": "https://azure.endpoint.com"}
        )
        kwargs = get_provider_kwargs(config)
        assert kwargs["base_url"] == "https://azure.endpoint.com"

    def test_claude_base_url(self):
        config = LLMConfig(
            provider="claude",
            extra={"anthropic_base_url": "http://llm-proxy.example:8000"}
        )
        kwargs = get_provider_kwargs(config)
        assert kwargs["base_url"] == "http://llm-proxy.example:8000"

    def test_timeout_always_included(self):
        config = LLMConfig(timeout=300.0)
        kwargs = get_provider_kwargs(config)
        assert kwargs["timeout"] == 300.0


class TestCreateBackendFromConfig:
    """Tests for backend creation from config."""

    def setup_method(self):
        reset_config_cache()

    def teardown_method(self):
        reset_config_cache()

    def test_creates_claude_backend_by_default(self):
        backend = create_backend_from_config()
        assert backend.name == "Claude"

    def test_override_model(self):
        backend = create_backend_from_config(model="claude-opus-4-5-20250929")
        assert backend.model == "claude-opus-4-5-20250929"

    def test_uses_custom_config(self):
        config = LLMConfig(
            provider="claude",
            model="claude-haiku-3-5-20250929",
            timeout=120.0,
        )
        backend = create_backend_from_config(config=config)
        assert backend.model == "claude-haiku-3-5-20250929"


class TestHPCSetup:
    """Tests for HPC vLLM endpoint configuration."""

    def setup_method(self):
        reset_config_cache()

    def teardown_method(self):
        reset_config_cache()

    def test_hpc_base_url_from_env(self):
        """Test HPC endpoint configuration via environment variable."""
        env_vars = {
            "ANTHROPIC_BASE_URL": "http://llm-proxy.example:8000",
            ENV_MODEL: "meta-llama/Llama-3.1-70B-Instruct",
        }

        with patch.dict(os.environ, env_vars, clear=False):
            config = load_config()

            assert config.model == "meta-llama/Llama-3.1-70B-Instruct"
            assert config.get_extra("anthropic_base_url") == "http://llm-proxy.example:8000"

            # Verify kwargs include base_url
            kwargs = get_provider_kwargs(config)
            assert kwargs["base_url"] == "http://llm-proxy.example:8000"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
