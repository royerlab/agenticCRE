"""Check the narrow and wide versions of the live command's help."""

import pytest
from rich.text import Text
from typer.testing import CliRunner

from agenticcre.cli.main import app


@pytest.mark.parametrize("columns", [80, 120])
def test_stream_help_keeps_examples_and_gateway_settings_readable(monkeypatch, columns):
    monkeypatch.setenv("COLUMNS", str(columns))
    result = CliRunner().invoke(app, ["stream", "--help"])
    assert result.exit_code == 0, result.output
    help_text = Text.from_ansi(result.output).plain
    assert "charges may apply" in help_text.lower()
    assert 'agenticcre stream --once "' in help_text
    assert 'agenticcre stream --batch "' in help_text
    assert "docs/reference/llm-provider-compatibility.md" in help_text
    assert "DISABLE_PROMPT_CACHING=1" in help_text
    assert "…" not in help_text
