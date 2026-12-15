"""Keep SDK option and metadata tests independent of the user's Claude login."""

import subprocess
from pathlib import Path

import pytest

from agenticcre.auth import reset_auth_probe_cache


@pytest.fixture(autouse=True)
def isolate_claude_cli(monkeypatch):
    # Mocking the SDK client alone still leaves auth and version probes. Only
    # block the bundled executable so tests can run their own CLI stand-ins.
    # This hides key withdrawal when a stored login is available, covered by
    # test_no_harness_toggle.py::TestProviderRouting::test_login_withdraws_key_without_routing.
    real_run = subprocess.run

    def run(args, *positional, **kwargs):
        if isinstance(args, (list, tuple)) and args and Path(args[0]).parts[-2:] in (
            ("_bundled", "claude"), ("_bundled", "claude.exe"),
        ):
            raise FileNotFoundError("The bundled Claude CLI is unavailable in unit tests")
        return real_run(args, *positional, **kwargs)

    monkeypatch.delenv("AGENTICCRE_CLAUDE_BIN", raising=False)
    monkeypatch.delenv("AGENTICCRE_AUTH", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    monkeypatch.setattr(subprocess, "run", run)
    reset_auth_probe_cache()
    yield
    reset_auth_probe_cache()
