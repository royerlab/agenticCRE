"""A failed scientific task must not look successful to a shell or workflow runner."""

from contextlib import ExitStack
import json
import warnings
from unittest.mock import AsyncMock, patch

import pytest
from typer.testing import CliRunner

from agenticcre.cli.main import app
from agenticcre.sdk.result import DesignResult


@pytest.fixture(autouse=True)
def _ready_for_mocked_results(monkeypatch):
    """These tests exercise terminal status after a successful local check."""
    monkeypatch.setattr(
        "agenticcre.cli.main._optimizer_summary", lambda *args: ("Mock runtime", None, None)
    )


@pytest.mark.parametrize('engine,no_ui', [('sdk', True), ('sdk', False), ('legacy', True), ('legacy', False)])
@pytest.mark.parametrize('status,success,diagnostic,expected', [
    ('failed', False, 'model checkpoint unavailable', 1),
    ('error', False, 'SDK error retained', 1),
    ('cancelled', False, 'cancelled by operator', 130),
    ('pending', False, None, 1),
    ('running', True, None, 1),
    ('unverified_sequence', False, None, 1),
    ('unknown_status', True, None, 1),
    ('completed', False, None, 0),  # status supersedes deprecated success
    ('completed', True, 'unresolved tool failure', 1),
    ('designed', True, None, 0),
    (None, False, None, 1),
])
def test_design_result_controls_process_exit_and_preserves_diagnostics(
    tmp_path, engine, no_ui, status, success, diagnostic, expected,
):
    result = None if status is None else DesignResult(
        status=status, success=success, error_message=diagnostic,
        designed_sequence='ACGT' if status == 'designed' else None,
        sequence_provenance='tool' if status == 'designed' else 'unknown',
    )
    with ExitStack() as stack:
        stack.enter_context(patch('agenticcre.agent.AgenticCREAgent.run', new=AsyncMock(return_value=result)))
        ui = stack.enter_context(patch('agenticcre.cli.stream.StreamingUI'))
        ui.return_value.run_agent = AsyncMock(return_value=result)
        client = stack.enter_context(patch('agenticcre.sdk.client.AgenticCREClient'))
        client.return_value.design.return_value = result
        orchestrator = stack.enter_context(patch('agenticcre.cli.main.CLIOrchestrator'))
        orchestrator.return_value.run.return_value = result
        stack.enter_context(patch('agenticcre.cli.main.AgenticCREDisplay'))
        args = ['design', 'Design a myotome enhancer', '--engine', engine,
                '--optimizer', 'ledidi', '--output', str(tmp_path)]
        if no_ui:
            args.append('--no-ui')
        outcome = CliRunner().invoke(app, args)
    assert outcome.exit_code == expected, outcome.output
    if result is not None:
        saved = json.loads((tmp_path / 'design_result.json').read_text())
        assert saved['status'] == status
        assert saved['error_message'] == diagnostic
        assert saved['success'] is success
        assert (tmp_path / 'summary.txt').is_file()
        if status == 'designed':
            assert (tmp_path / 'sequence.txt').read_text() == (
                '>None_None_designed_provenance-tool\nACGT\n')
    else:
        assert 'without a result' in outcome.output


@pytest.mark.parametrize('flags', [['--once'], ['--batch'], ['--batch', '--repl']])
@pytest.mark.parametrize('status,expected', [('failed', 1), ('cancelled', 130), ('pending', 1), ('completed', 0)])
def test_stream_single_turn_propagates_terminal_status(status, expected, flags):
    with patch('agenticcre.cli.stream.StreamingUI') as ui:
        ui.return_value.run_agent = AsyncMock(return_value=DesignResult(status=status))
        outcome = CliRunner().invoke(app, ['stream', 'Analyze this request', *flags])
    assert outcome.exit_code == expected, outcome.output
    assert ui.return_value.run_agent.await_args.kwargs['repl'] is False


@pytest.mark.parametrize('args,expected', [
    (['stream', '--batch'], 'prompt'),
    (['stream', '--batch', '   '], 'prompt'),
    (['stream', '   '], 'prompt'),
    (['design', '--no-ui', '   '], 'goal'),
    (['design', '   '], 'goal'),
    (['design', 'hello', '--engine', 'skd'], 'sdk'),
])
def test_invalid_input_stops_before_launch(args, expected):
    with patch('agenticcre.cli.stream.StreamingUI') as ui, \
            patch('agenticcre.cli.main._run_with_ui') as interactive, \
            patch('agenticcre.cli.main._run_plain') as batch:
        outcome = CliRunner().invoke(app, args)
    assert outcome.exit_code == 2, outcome.output
    assert expected in outcome.output.lower()
    ui.assert_not_called()
    interactive.assert_not_called()
    batch.assert_not_called()


@pytest.mark.parametrize('flags', [[], ['--interactive']])
def test_unavailable_local_runtime_stops_before_goal_prompt(flags, tmp_path):
    output = tmp_path / 'unused'
    warning = 'Local runtime unavailable'
    with patch('agenticcre.cli.main._optimizer_summary', return_value=('', warning, None)), \
            patch('agenticcre.sdk.environment.should_use_slurm', return_value=False), \
            patch('agenticcre.cli.main.Prompt.ask', return_value='') as prompt, \
            patch('agenticcre.cli.main._run_with_ui') as live:
        outcome = CliRunner().invoke(app, ['design', *flags, '--output', str(output)])
    prompt.assert_not_called()
    live.assert_not_called()
    assert outcome.exit_code == 1, outcome.output
    assert warning in outcome.output
    assert 'Stopped before sending a model request.' in outcome.output
    assert 'Install the missing packages' not in outcome.output
    assert 'agenticcre design --demo' in outcome.output
    assert not output.exists()


def test_stream_repl_retains_interactive_exit_semantics():
    with patch('agenticcre.cli.stream.StreamingUI') as ui:
        ui.return_value.run_agent = AsyncMock(return_value=DesignResult(status='failed'))
        outcome = CliRunner().invoke(app, ['stream', 'Analyze this request', '--repl'])
    assert outcome.exit_code == 0, outcome.output


@pytest.mark.parametrize('command', [['stream'], ['stream', '--once'], ['design', '--interactive']])
@pytest.mark.parametrize('user_input', ['', '\n', 'QUIT\n', ' exit \n', ':q\n'])
def test_quit_at_first_input_never_starts_a_request(command, user_input):
    with patch('agenticcre.agent.AgenticCREAgent') as agent, \
            patch('agenticcre.cli.main._run_with_ui') as live:
        outcome = CliRunner().invoke(app, command, input=user_input)
    assert outcome.exit_code == 0, outcome.output
    assert 'without a result' not in outcome.output
    agent.assert_not_called()
    live.assert_not_called()


@pytest.mark.parametrize("verbose", [True, False])
def test_cli_keeps_permission_warnings_and_only_shortens_known_notice(monkeypatch, capsys, verbose):
    from agenticcre.cli import main
    sdk = pytest.importorskip("claude_agent_sdk")
    if not hasattr(sdk, "CanUseToolShadowedWarning"):
        pytest.skip("SDK predates the permission advisory")
    notice = "can_use_tool will not be invoked for: Task, Search. An allowed_tools entry auto-approves them."
    bypass = "can_use_tool will not be invoked: permission_mode 'bypassPermissions'"

    def emit_warnings():
        warnings.warn(notice, sdk.CanUseToolShadowedWarning)
        warnings.warn(bypass, sdk.CanUseToolShadowedWarning)
        warnings.warn("Unrelated warning", UserWarning)

    monkeypatch.setattr(main, "app", emit_warnings)
    monkeypatch.setattr("sys.argv", ["agenticcre", "design"] + (["--verbose"] if verbose else []))
    original = warnings.showwarning
    with warnings.catch_warnings(record=True) as other:
        warnings.simplefilter("always")
        main.cli()
    assert warnings.showwarning is original
    output = capsys.readouterr().err
    if verbose:
        assert notice in [str(item.message) for item in other]
    else:
        assert "pre-approved: Task, Search" in output
        assert "Settings" in output
    assert [str(item.message) for item in other][-2:] == [bypass, "Unrelated warning"]


@pytest.mark.parametrize('options', [
    ['--demo-data', 'replay'], ['--demo-speed', '1'], ['--demo-plots'], ['--no-demo-plots'],
    ['--demo', '--demo-speed', '0'], ['--demo', '--demo-speed', 'nan'],
])
def test_invalid_playback_options_never_start_a_live_run(options):
    with patch('agenticcre.cli.main._run_with_ui') as live, \
            patch('agenticcre.cli.main._run_demo_mode') as replay:
        outcome = CliRunner().invoke(app, ['design', 'hello', *options])
    assert outcome.exit_code == 2, outcome.output
    live.assert_not_called()
    replay.assert_not_called()


@pytest.mark.parametrize('flags,show_plots', [([], False), (['--demo-plots'], True)])
def test_recording_does_not_run_or_adopt_the_supplied_goal(flags, show_plots):
    with patch('agenticcre.cli.main._run_demo_mode') as replay, \
            patch('agenticcre.cli.main._optimizer_summary') as preflight:
        outcome = CliRunner().invoke(app, ['design', 'my live request', '--demo', *flags])
    assert outcome.exit_code == 0, outcome.output
    preflight.assert_not_called()
    assert 'goal is ignored' in outcome.output
    assert 'my live request' not in outcome.output
    assert replay.call_args.kwargs['goal'] != 'my live request'
    assert replay.call_args.kwargs['demo_speed'] == 10.0
    assert replay.call_args.kwargs['show_plots'] is show_plots


def test_demo_missing_data_exits_with_failure_without_writing_outputs(tmp_path):
    output = tmp_path / 'output'
    outcome = CliRunner().invoke(app, [
        'design', 'Replay a demo', '--demo', '--no-demo-plots',
        '--demo-data', str(tmp_path / 'missing'), '--output', str(output),
    ])

    assert outcome.exit_code == 1, outcome.output
    assert 'DEMO FAILED' in outcome.output
    assert 'Failed to load demo data' in outcome.output
    assert 'Error in demo mode' not in outcome.output
    assert not output.exists()


def test_demo_success_exits_zero_and_preserves_outputs(tmp_path):
    result = {
        'success': True,
        'target_celltype': 'myotome',
        'timepoint': '16hpf',
        'scores': {'specificity': 0.5},
        'designed_sequence': 'ACGT',
    }
    with patch('agenticcre.cli.demo_mode.run_demo_mode', return_value=result):
        outcome = CliRunner().invoke(app, [
            'design', 'Replay a demo', '--demo', '--no-demo-plots',
            '--output', str(tmp_path),
        ])

    assert outcome.exit_code == 0, outcome.output
    assert 'DEMO COMPLETE' in outcome.output
    saved = json.loads((tmp_path / 'demo_result.json').read_text())
    assert saved['success'] is True
    assert saved['sequence_length'] == 4
    # The demo writes the same header the design run writes. A replayed
    # sequence is not a design, and provenance-unknown is how the file says so.
    assert (tmp_path / 'sequence.txt').read_text().splitlines() == [
        '>myotome_16hpf_demo_provenance-unknown', 'ACGT',
    ]


def test_demo_interruption_exits_cancelled():
    with patch('agenticcre.cli.demo_mode.run_demo_mode', side_effect=KeyboardInterrupt):
        outcome = CliRunner().invoke(app, ['design', 'Replay a demo', '--demo'])

    assert outcome.exit_code == 130, outcome.output
    assert 'Demo cancelled by user' in outcome.output


def test_real_streaming_ui_interruption_is_cancelled_before_finalization(tmp_path):
    """Run the actual UI/finalizer; only the SDK transport is interrupted."""
    from agenticcre.agent import AgenticCREAgent
    from claude_agent_sdk import ClaudeAgentOptions

    with patch.object(AgenticCREAgent, '_build_options', return_value=ClaudeAgentOptions()), \
            patch('claude_agent_sdk.ClaudeSDKClient') as sdk:
        client = sdk.return_value.__aenter__.return_value
        client.query = AsyncMock(side_effect=KeyboardInterrupt)
        outcome = CliRunner().invoke(app, [
            'design', 'Design a myotome enhancer', '--optimizer', 'ledidi',
            '--output', str(tmp_path),
        ])
    assert outcome.exit_code == 130, outcome.output
    saved = json.loads((tmp_path / 'design_result.json').read_text())
    assert saved['status'] == 'cancelled'
    assert saved['success'] is False
    assert saved['error_message'] == 'Agent stopped by user'
    assert outcome.output.count('Agent stopped by user') == 1
    assert 'Waiting for agent response' not in outcome.output


@pytest.fixture(autouse=True)
def _restore_default_optimizer():
    """Put ``$AGENTICCRE_DEFAULT_OPTIMIZER`` back after every test here.

    Two tests below drive the CLI with ``--optimizer ledidi``, and the CLI
    writes that variable into ``os.environ`` DIRECTLY -- it has to, because the
    MCP subprocesses inherit the environment. `monkeypatch` never sees the
    write, so the value survived the file and stayed set for the rest of the
    session. `prompts.apply_optimizer_to_ml_prompt` reads it on every call and
    swaps the mandatory ISM sweep out of the ai-ml-scientist prompt when it
    says "ledidi", so four later tests read a prompt with no ISM mandate and
    no start-ceiling section, and failed only in full-suite order.

    `test_cli_optimizer_wiring.py` already guards the same write for the same
    reason; this is that guard, applied to the file that also performs it.
    """
    import os

    from agenticcre.sdk.prompts import DEFAULT_OPTIMIZER_ENV

    before = os.environ.get(DEFAULT_OPTIMIZER_ENV)
    try:
        yield
    finally:
        os.environ.pop(DEFAULT_OPTIMIZER_ENV, None)
        if before is not None:
            os.environ[DEFAULT_OPTIMIZER_ENV] = before
