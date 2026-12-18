"""The launch guide and recorded playback must work on an offline Mac."""

import json
from io import StringIO
from unittest.mock import AsyncMock, patch

import click
import pytest
from rich.cells import cell_len
from typer.testing import CliRunner

from agenticcre.cli.demo_data import shipped_demo_dir
from agenticcre.cli.main import app
from agenticcre.cli.playback import play_recording, playback_frame
from agenticcre.cli.replay import (
    ReplayConfig,
    parse_ism_csv,
    rows_to_ism_rounds,
    run_replay,
)
from agenticcre.cli.theme import make_console


@pytest.fixture(autouse=True)
def _terminal(monkeypatch):
    # Rich disables cursor movement under TERM=dumb even with force_terminal.
    # Keep the test terminal independent of a CI runner or redirected shell.
    monkeypatch.setenv("TERM", "xterm-256color")
    monkeypatch.delenv("FORCE_COLOR", raising=False)


def _console(width, terminal=True):
    return make_console(
        file=StringIO(),
        width=width,
        height=24,
        force_terminal=terminal,
        force_interactive=terminal,
        color_system="truecolor" if terminal else None,
    )


def _run(args, width=80):
    result = CliRunner().invoke(app, args, env={"COLUMNS": str(width), "NO_COLOR": "1"})
    assert result.exit_code == 0, result.output
    return click.unstyle(result.output)


@pytest.mark.parametrize("width", [80, 120])
def test_short_guide_and_full_reference(width):
    with patch("agenticcre.cli.main._run_with_ui") as live:
        help_text = _run(["--help"], width)
        assert "agenticcre replay" in help_text and "charges may apply" in help_text
        assert "agenticcre --help-all" in help_text and "list-celltypes" not in help_text
        assert len(help_text.splitlines()) <= 24
        full = _run(["--help-all"], width)
        for command in (
            "stream",
            "replay",
            "design",
            "auth",
            "ism-demo",
            "seeds-demo",
            "predict",
            "watch",
            "review",
            "fetch-data",
            "version",
            "list-celltypes",
        ):
            assert command in full
        assert "--length-seconds" in _run(["replay", "--help"], width)
        assert "agenticcre replay" in _run([], width)
        live.assert_not_called()


@pytest.mark.parametrize("width", [80, 120])
def test_guide_banner_matches_terminal_and_flags(monkeypatch, width):
    monkeypatch.setenv("FORCE_COLOR", "1")
    help_text = _run(["--help"], width)
    assert "█" in help_text
    assert len(help_text.splitlines()) < 24
    assert "--help-all" in help_text
    assert "█" not in _run(["--quiet", "--help"], width)
    monkeypatch.delenv("FORCE_COLOR")
    assert "█" not in _run(["--help"], width)
    assert "█" in _run(["--big", "--help"], width)


@pytest.mark.parametrize("args", [[], ["design", "--demo"], ["replay"], ["stream"]])
def test_interactive_commands_show_the_wordmark(args, monkeypatch):
    monkeypatch.delenv("NO_COLOR", raising=False)
    console = _console(80)
    with patch("agenticcre.cli.main.console", console), \
            patch("agenticcre.cli.main._run_demo_mode"), \
            patch("agenticcre.cli.playback.play_recording"), \
            patch("agenticcre.cli.stream.StreamingUI.run_agent", new_callable=AsyncMock, return_value=None):
        result = CliRunner().invoke(app, args)
    assert result.exit_code == 0, result.output
    text = console.file.getvalue()
    assert "\x1b[" in text
    assert sum("█" in line for line in click.unstyle(text).splitlines()) == 7
    assert "╭──╮" not in text


def test_redirected_output_keeps_the_compact_mark():
    line = _run([]).splitlines()[0]
    assert "agenticCRE" in line and "█" not in line


@pytest.mark.parametrize("args", [[], ["--quiet"], ["--help"], ["--big"], ["--big", "--help"]])
def test_ascii_stdout_keeps_the_wordmark_and_guide_readable(args):
    result = CliRunner(charset="ascii").invoke(app, args, env={"COLUMNS": "80", "NO_COLOR": "1"})
    assert result.exit_code == 0, result.output
    text = result.stdout_bytes.decode("ascii")
    if "--big" in args:
        assert sum("#" in line for line in text.splitlines()) == 7
    else:
        assert text.startswith("agenticCRE v")
    assert "OFFLINE  -  No login or model charges" in text
    assert "agenticcre --help-all" in text


@pytest.mark.parametrize("args", [[], ["--help"]])
def test_narrow_guide_keeps_the_full_help_command_copyable(args):
    assert "agenticcre --help-all" in _run(args, width=40)


@pytest.mark.parametrize(
    "width,mode,log,sequence",
    [
        (120, "auto", True, True),
        (100, "dashboard", True, True),
        (120, "adaptive", False, True),
        (80, "auto", False, True),
        (80, "dashboard", False, True),
        (120, "calm", False, False),
        (40, "auto", False, False),
    ],
)
def test_recorded_frames_adapt_without_inventing_session_events(width, mode, log, sequence):
    console = _console(width, terminal=False)
    rounds = rows_to_ism_rounds(parse_ism_csv(shipped_demo_dir("mhb") / "trajectory.csv"))
    console.print(playback_frame(rounds[:23], len(rounds), "Sample", width=width, layout=mode))
    text = console.file.getvalue()
    assert ("MUTATION LOG" in text) is log
    assert ("ISM OPTIMIZATION" in text) is sequence
    assert "23/100" in text and f"{rounds[22].specificity:.4f}" in text
    assert "TOOL CALLS" not in text and "live" not in text
    assert max(map(cell_len, text.splitlines())) <= width
    assert len(text.splitlines()) <= 24


def test_bundled_replay_runs_without_a_session_or_delays_in_pipes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AGENTICCRE_REPO_ROOT", raising=False)
    with patch("agenticcre.cli.playback.time.sleep") as sleep:
        text = _run(["replay"], 120)
    sleep.assert_not_called()
    assert "Offline replay" in text and "100/100" in text
    assert "midbrain-hindbrain boundary" in text
    assert "TOOL CALLS" not in text and "MUTATION LOG" in text


@pytest.mark.parametrize("value", ["nan", "inf", "-1", "0"])
def test_invalid_replay_duration(value):
    result = CliRunner().invoke(app, ["replay", "-l", value])
    assert result.exit_code == 2


@pytest.mark.parametrize("width", [80, 120])
def test_live_playback_reaches_last_frame_and_restores_cursor(width):
    console = _console(width)
    rounds = rows_to_ism_rounds(parse_ism_csv(shipped_demo_dir("mhb") / "trajectory.csv"))
    with patch("agenticcre.cli.playback.time.sleep"):
        play_recording(console, rounds, "Recording", seconds=0.5, layout="auto")
    raw = console.file.getvalue()
    plain = click.unstyle(raw)
    assert "1/100" in plain and "100/100" in plain
    assert "● done" in plain and "\x1b[?25h" in raw


@pytest.mark.parametrize("width", [80, 120])
@pytest.mark.parametrize("terminal", [False, True])
def test_saved_session_retains_newest_event_and_qc(tmp_path, width, terminal):
    events = [
        {"step": i, "tool": "Task", "risk_tier": "HIGH", "result_summary": f"result {i}"}
        for i in range(1, 14)
    ]
    events.append({"step": 14, "tool": "compute_qc_score", "result_summary": "final [event]"})
    (tmp_path / "observation_log.jsonl").write_text("\n".join(map(json.dumps, events)))
    (tmp_path / "qc_report.json").write_text('{"overall_status":"PASS"}')
    console = _console(width, terminal)
    with patch("agenticcre.cli.replay.time.sleep") as sleep:
        run_replay(ReplayConfig(tmp_path), console=console)
    text = click.unstyle(console.file.getvalue())
    assert "HIGH" in text and "14/14" in text and "final [event]" in text
    assert "Replay complete" in text and "PASS" in text
    if not terminal:
        sleep.assert_not_called()
        assert "\x1b" not in text


def test_design_help_fits_a_standard_terminal():
    text = _run(["design", "--help"])
    assert "…" not in text
    assert "--cassette-fasta" in text
    assert "DISABLE_PROMPT_CACHING" in text
    assert "llm-provider-compatibility.md" in text
    assert "billable" in text


def test_missing_session_does_not_fall_back_to_a_demo(tmp_path):
    result = CliRunner().invoke(app, ["replay", str(tmp_path)])
    assert result.exit_code == 1
    assert "observation_log.jsonl" in click.unstyle(result.output)
    assert "100/100" not in result.output


def test_unknown_command_points_to_the_guide():
    result = CliRunner().invoke(app, ["typo"])
    assert result.exit_code == 2
    assert "--help" in click.unstyle(result.output)
    assert "agenticcre replay" in _run(["-h"])
