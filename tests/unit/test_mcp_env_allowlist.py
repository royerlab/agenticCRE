"""Regression tests for the environment serialized into --mcp-config."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from agenticcre.mcp import server_runner
from agenticcre.mcp.server_runner import get_stdio_mcp_configs


SENTINEL = "SENTINEL-not-a-real-key-0000"
# Mirror the computation in get_stdio_mcp_configs rather than the repository
# layout, so the assertion still means "the source tree this module was
# imported from" when the suite runs against an installed copy.
SRC_DIR = os.path.abspath(
    os.path.join(os.path.dirname(server_runner.__file__), "..", "..")
)


def test_secrets_stay_out_of_mcp_config(monkeypatch: pytest.MonkeyPatch) -> None:
    secrets = (
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "CLAUDE_CODE_OAUTH_TOKEN",
        "AWS_SECRET_ACCESS_KEY",
        "AWS_SESSION_TOKEN",
        "GOOGLE_APPLICATION_CREDENTIALS",
        "HF_TOKEN",
        "NCBI_API_KEY",
        "OPENAI_API_KEY",
    )
    for key in secrets:
        monkeypatch.setenv(key, SENTINEL)

    configs = get_stdio_mcp_configs()

    for config in configs.values():
        for key in secrets:
            assert key not in config["env"]
    assert SENTINEL not in json.dumps(configs)


def test_unknown_variables_are_excluded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOME_FUTURE_PROVIDER_TOKEN", SENTINEL)

    for config in get_stdio_mcp_configs().values():
        assert "SOME_FUTURE_PROVIDER_TOKEN" not in config["env"]


def test_prefixed_credentials_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """The AGENTICCRE_ prefix must not carry a secret into the command line.

    ``docs/reference/llm-provider-compatibility.md`` has the operator export
    AGENTICCRE_GATEWAY_TOKEN, the proxy bearer token, so the prefix alone would
    put a real credential in ``--mcp-config``. Settings whose name merely ends
    in a plural, such as AGENTICCRE_LLM_MAX_TOKENS, still travel.
    """
    monkeypatch.setenv("AGENTICCRE_GATEWAY_TOKEN", SENTINEL)
    monkeypatch.setenv("AGENTICCRE_FUTURE_API_KEY", SENTINEL)
    monkeypatch.setenv("AGENTICCRE_LLM_MAX_TOKENS", "4096")

    configs = get_stdio_mcp_configs()

    for config in configs.values():
        assert "AGENTICCRE_GATEWAY_TOKEN" not in config["env"]
        assert "AGENTICCRE_FUTURE_API_KEY" not in config["env"]
        assert config["env"]["AGENTICCRE_LLM_MAX_TOKENS"] == "4096"
    assert SENTINEL not in json.dumps(configs)


def test_manifest_env_overrides_are_allowlisted(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every data_manifest.yaml ``env_var`` must survive into the server config.

    These are the names ``paths.resolve`` consults for lab-local checkpoints and
    reference data. Dropping one raises nothing: the worker falls back to a
    download or to a different file. So the allowlist's advertised worst case --
    a missing setting you can see -- holds only while these names stay in it.
    """
    from agenticcre import paths

    declared = sorted(
        record["env_var"]
        for record in paths.load_manifest().get("artifacts", {}).values()
        if record.get("env_var")
    )
    assert declared, "manifest declares no env_var overrides; check the fixture"
    for name in declared:
        monkeypatch.setenv(name, f"/lab/{name.lower()}")

    env = get_stdio_mcp_configs()["prediction"]["env"]

    assert [name for name in declared if name not in env] == []


def test_mcp_settings_and_worktree_pythonpath(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = {
        "AGENTICCRE_EXECUTION_MODE": "slurm",
        "AGENTICCRE_SLURM_OUTPUT_DIR": "/tmp/slurm-output",
        "HDF5_USE_FILE_LOCKING": "FALSE",
        "MCP_TOOL_TIMEOUT": "7200000",
        "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": "3600000",
        "TMPDIR": "/tmp/mcp",
        "LANG": "C",
        "PATH": "/usr/bin",
        "HOME": "/tmp/home",
    }
    for key, value in settings.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("PYTHONPATH", "/stale/src")
    monkeypatch.setenv("AGENTICCREX_EXECUTION_MODE", "direct")

    for config in get_stdio_mcp_configs().values():
        env = config["env"]
        for key, value in settings.items():
            assert env[key] == value
        assert env["PYTHONPATH"] == SRC_DIR
        assert "AGENTICCREX_EXECUTION_MODE" not in env


def test_explicit_env_replaces_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AGENTICCRE_EXECUTION_MODE", "direct")
    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL)
    monkeypatch.setenv("HOME", "/parent/home")
    supplied = {"PATH": "/usr/bin", "AGENTICCRE_EXECUTION_MODE": "slurm"}

    configs = get_stdio_mcp_configs(env=supplied)

    for config in configs.values():
        assert config["env"] == {**supplied, "PYTHONPATH": SRC_DIR}
    assert SENTINEL not in json.dumps(configs)


def test_server_environments_are_independent() -> None:
    configs = get_stdio_mcp_configs()
    original = configs["analysis"]["env"].copy()

    configs["prediction"]["env"]["X"] = "prediction-only"

    assert configs["analysis"]["env"] == original


def test_agent_filters_merged_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from agenticcre.agent import AgenticCREAgent

    monkeypatch.setenv("ANTHROPIC_API_KEY", SENTINEL)
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://stale.example")
    agent = AgenticCREAgent(
        log_dir=str(tmp_path), verbose=False, base_url="http://constructor.example"
    )

    options = agent._build_options("t")

    assert SENTINEL not in json.dumps(options.mcp_servers)
    for config in options.mcp_servers.values():
        assert config["env"]["ANTHROPIC_BASE_URL"] == "http://constructor.example"
        assert "ANTHROPIC_API_KEY" not in config["env"]
    # The CLI's own environment is a separate guarantee from the MCP configs
    # above. A gateway run deliberately WITHDRAWS an inherited key by setting it
    # to the empty string (agent.py), which the CLI reads as "no key", so the
    # name is present and the value is not. What must never happen is a key
    # value reaching the CLI; asserting the name is absent tests the mechanism
    # rather than the guarantee, and breaks the moment the withdrawal is
    # explicit.
    assert options.env.get("ANTHROPIC_API_KEY", "") == ""
    assert SENTINEL not in json.dumps(options.env)
