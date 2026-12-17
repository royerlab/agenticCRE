"""Credential-free replays should work without local run outputs."""

import ast
import json
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

import click
import pandas as pd
import pytest
from rich.console import Console
from typer.testing import CliRunner

from agenticcre.cli import demo_data
from agenticcre.cli.demo_mode import DemoConfig, DemoRunner, run_demo_mode
from agenticcre.cli.main import app
from tests.cli_color import assert_color_state


REPO = Path(__file__).resolve().parents[2]
DEMO_DIR = REPO / "data" / "demo"


@pytest.fixture(autouse=True)
def _no_repo_override(monkeypatch):
    monkeypatch.delenv("AGENTICCRE_REPO_ROOT", raising=False)


def test_default_demo_dir_has_readable_adaxial_trajectory():
    directory = demo_data.get_default_demo_data_dir()
    assert directory.is_dir()
    assert directory.parts[-3:] == ("data", "demo", "adaxial")
    history = pd.read_csv(directory / "trajectory.csv")
    assert {
        "round", "position", "base", "specificity", "target_mean",
        "background_mean", "sequence", "time_elapsed", "converged",
    } <= set(history.columns)


def test_default_demo_loads_all_rounds_and_final_sequence():
    data = demo_data.load_prerun_results(demo_data.get_default_demo_data_dir())
    assert data.total_rounds == 100
    assert data.final_sequence


@pytest.mark.parametrize("name, celltype", [
    ("adaxial", "adaxial cells"),
    ("mhb", "midbrain-hindbrain boundary"),
])
def test_shipped_demo_metadata(name, celltype):
    data = demo_data.load_prerun_results(demo_data.shipped_demo_dir(name))
    assert data.target_celltype == celltype
    assert data.timepoint == "16hpf"
    assert data.goal == ""


@pytest.mark.parametrize("sidecar, celltype, timepoint", [
    ({"target_celltype": "adaxial cells", "timepoint": "16hpf"}, "adaxial cells", "16hpf"),
    ({"target_celltype": "", "timepoint": "16hpf"}, "eye", "16hpf"),
    ({"target_celltype": "adaxial cells", "timepoint": ""}, "adaxial cells", "24hpf"),
    (None, "eye", "24hpf"),
])
def test_prerun_prefers_sidecar_over_goal_per_field(tmp_path, sidecar, celltype, timepoint):
    (tmp_path / "trajectory.csv").symlink_to(DEMO_DIR / "adaxial" / "trajectory.csv")
    session = tmp_path / "session_001"
    session.mkdir()
    goal = "Design an eye enhancer at 24hpf"
    (session / "metadata.json").write_text(json.dumps({"goal": goal}))
    if sidecar is not None:
        (tmp_path / "metadata.json").write_text(json.dumps(sidecar))

    data = demo_data.load_prerun_results(tmp_path)
    assert data.target_celltype == celltype
    assert data.timepoint == timepoint
    assert data.goal == goal
    assert data.session_metadata["goal"] == goal


def test_default_demo_validates_celltype_and_timepoint():
    data = demo_data.load_prerun_results(demo_data.get_default_demo_data_dir())
    warnings = demo_data.validate_demo_data(data)
    assert "Could not extract target celltype from goal" not in warnings
    assert "Could not extract timepoint from goal" not in warnings


@pytest.mark.parametrize("goal, expected", [
    ("Design an adaxial enhancer at 16hpf", "adaxial"),
    ("Target the midbrain-hindbrain boundary", "midbrain-hindbrain_boundary"),
    ("Target the MHB at 16hpf", "mhb"),
    ("Target an xmhby enhancer", "unknown"),
    ("Design an enhancer", "unknown"),
])
def test_extract_celltype_from_goal(goal, expected):
    assert demo_data.extract_celltype_from_goal(goal) == expected


def test_prerun_accepts_trajectory_and_prefers_optimization_history(tmp_path):
    trajectory = DEMO_DIR / "adaxial" / "trajectory.csv"
    (tmp_path / "trajectory.csv").symlink_to(trajectory)
    data = demo_data.load_prerun_results(tmp_path)
    pd.testing.assert_frame_equal(data.optimization_history, pd.read_csv(trajectory))

    history = DEMO_DIR / "mhb" / "trajectory.csv"
    (tmp_path / "optimization_history.csv").symlink_to(history)
    data = demo_data.load_prerun_results(tmp_path)
    pd.testing.assert_frame_equal(data.optimization_history, pd.read_csv(history))


@pytest.mark.parametrize("missing", [False, True], ids=["empty", "missing"])
def test_missing_demo_data_explains_recovery(tmp_path, missing):
    directory = tmp_path / "missing" if missing else tmp_path
    with pytest.raises(demo_data.DemoDataValidationError) as error:
        demo_data.load_prerun_results(directory)
    message = str(error.value)
    assert str(directory) in message
    assert "--demo-data <dir>" in message
    assert "$AGENTICCRE_REPO_ROOT" in message


def test_load_optimization_history_without_loss():
    history = demo_data.load_optimization_history(DEMO_DIR / "mhb" / "trajectory.csv")
    assert "loss" not in history.columns
    assert len(history) == 100


def test_planning_uses_loaded_target_and_stage(tmp_path):
    display = Mock()
    runner = DemoRunner(DemoConfig(data_dir=tmp_path), display, Mock())
    runner.data = Mock(target_celltype="example", timepoint="unknown")
    runner._animate_planning_phase()
    first_step = display.animate_reasoning.call_args_list[0].args[0]
    assert "Target tissue: example" in first_step.decision_factors
    assert "Developmental stage: unknown" in first_step.decision_factors


@pytest.mark.parametrize("name", ["adaxial", "mhb"])
@pytest.mark.parametrize("terminal", [False, True])
def test_recording_only_shows_loaded_data(name, terminal, monkeypatch):
    directory = demo_data.shipped_demo_dir(name)
    data = demo_data.load_prerun_results(directory)
    output = StringIO()
    console = Console(file=output, width=100, force_terminal=terminal)
    monkeypatch.setitem(sys.modules, "agenticcre.cli.demo_visualization", None)
    clock = Mock()
    monkeypatch.setattr("agenticcre.cli.demo_mode.time", clock)

    result = run_demo_mode(
        "This prompt was never run", demo_data_dir=directory, demo_speed=1000,
        show_plots=False, verbose=True, console=console,
    )
    text = click.unstyle(output.getvalue())
    assert f"Replaying 100 recorded rounds for {data.target_celltype} @ {data.timepoint}" in text
    assert "This prompt was never run" not in text
    assert "PARSING GOAL" not in text
    assert "Motifs validated" not in text
    assert "Warning:" not in text
    assert result["designed_sequence"] == data.final_sequence
    assert result["scores"]["specificity"] == data.final_specificity
    if terminal:
        assert "100/100" in text
        assert f"{data.final_specificity:.4f}" in text
    else:
        clock.sleep.assert_not_called()


def test_replay_shows_real_session_goal_when_available(tmp_path):
    (tmp_path / "trajectory.csv").symlink_to(DEMO_DIR / "adaxial" / "trajectory.csv")
    session = tmp_path / "session_001"
    session.mkdir()
    (session / "metadata.json").write_text(json.dumps({"goal": "Recorded request\nDetails"}))
    output = StringIO()
    run_demo_mode(
        "An unrelated prompt", demo_data_dir=tmp_path, show_plots=False,
        console=Console(file=output, force_terminal=False),
    )
    assert "Recorded request" in output.getvalue()
    assert "An unrelated prompt" not in output.getvalue()


def test_interactive_replay_asks_only_for_unspecified_options():
    with patch("agenticcre.cli.main._optimizer_summary") as preflight, \
            patch("agenticcre.cli.main._run_with_ui") as live:
        result = CliRunner().invoke(app, ["design", "--interactive", "--demo"], input="9\n2\n1\n")
        assert result.exit_code == 0, result.output
        output = click.unstyle(result.output)
        assert output.count("Which recording?") == 1
        assert "Choose a number" in output
        assert output.index("1/2") < output.index("2/2") < output.index("DEMO COMPLETE")
        assert "data/demo/mhb" in output and "10x playback" in output
        second = CliRunner().invoke(app, [
            "design", "--demo", "-i", "--demo-speed", "5",
        ], input="1\n")
        assert second.exit_code == 0, second.output
        assert "How fast" not in second.output
        assert "5x playback" in second.output
    preflight.assert_not_called()
    live.assert_not_called()


@pytest.mark.parametrize("answers", ["", "\n", "1\n\n"])
def test_interactive_replay_can_exit_without_loading_a_recording(answers):
    with patch("agenticcre.cli.main._run_demo_mode") as replay:
        result = CliRunner().invoke(app, ["design", "--demo", "-i"], input=answers)
    assert result.exit_code == 0
    assert "Playback cancelled" in result.output
    replay.assert_not_called()


def test_design_demo_replays_default_trajectory(tmp_path):
    result = CliRunner().invoke(app, [
        "design", "--demo", "--no-demo-plots", "--demo-speed", "1000",
        "--output", str(tmp_path), "Replay a demo",
    ])
    assert result.exit_code == 0, result.output
    assert "DEMO COMPLETE" in result.output
    assert "Target: adaxial cells @ 16hpf" in click.unstyle(result.output).replace("\n", "")
    # The summary and the saved record must name the directory replayed, not
    # the word "default": a reader has to be able to find the trajectory again.
    saved = json.loads((tmp_path / "demo_result.json").read_text())
    assert Path(saved["metadata"]["data_dir"]).parts[-3:] == ("data", "demo", "adaxial")


def test_ism_demo_defaults_to_mhb(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["ism-demo", "--speed", "1000"])
    assert result.exit_code == 0, result.output
    assert "data/demo/mhb/trajectory.csv" in result.output.replace("\n", "")
    assert "Replaying 100 rounds" in result.output


def test_seeds_demo_discovers_shipped_trajectories(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(app, ["seeds-demo", "--speed", "1000"])
    assert result.exit_code == 0, result.output
    assert "data/demo" in result.output.replace("\n", "")
    assert "adaxial" in result.output
    assert "mhb" in result.output


@pytest.mark.parametrize("command", ["ism-demo", "seeds-demo"])
def test_missing_packaged_demos_report_install_problem(command, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AGENTICCRE_REPO_ROOT", str(tmp_path))
    result = CliRunner().invoke(app, [command, "--speed", "1000"])
    assert result.exit_code == 1, result.output
    assert "missing its packaged demo data" in result.output


@pytest.mark.parametrize("command", ["design", "ism-demo", "seeds-demo"])
def test_demo_help_names_shipped_paths(command, typer_color):
    result = CliRunner().invoke(app, [command, "--help"], env={"COLUMNS": "80"})
    assert result.exit_code == 0, result.output
    assert_color_state(result, typer_color)
    help_text = click.unstyle(result.output)
    assert "No demo bundle ships" not in help_text
    if command == "design":
        help_text = help_text.split("--demo-data", 1)[1].split("--demo-speed", 1)[0]
        assert "optimization_history.csv" in help_text
        # --demo-data takes a directory, and naming only the directory keeps the
        # line inside Rich's 80-column option column, which truncates with "…".
        assert "data/demo/adaxial" in help_text
    else:
        assert "data/demo/mhb/trajectory.csv" in help_text
        assert "data/demo/adaxial/trajectory.csv" in help_text


def test_demo_trajectories_ship_in_wheel_and_sdist():
    tree = ast.parse((REPO / "setup.py").read_text())
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "RUNTIME_RESOURCES"
            for target in node.targets
        ):
            resources = ast.literal_eval(node.value)
            break
    else:
        pytest.fail("setup.py must declare RUNTIME_RESOURCES")

    # Driven off the constant the CLI resolves through, so a trajectory named
    # there but never packaged fails here instead of only in a wheel.
    for name in demo_data.SHIPPED_DEMO_TRAJECTORIES:
        assert f"data/demo/{name}/trajectory.csv" in resources
        assert f"data/demo/{name}/metadata.json" in resources
    manifest = (REPO / "MANIFEST.in").read_text().splitlines()
    for filename in resources:
        assert (REPO / filename).is_file(), filename
        assert f"include {filename}" in manifest
