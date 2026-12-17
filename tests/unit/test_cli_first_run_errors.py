"""First-run commands must fail in words that name the mistake (issue #711).

Each case pins behaviour: the exit code, and that the output names the thing the
user must fix (the missing path or the fetch command). The expected values are
literals written here. None of them is read from the code under test.

The console, model client and viewer are stubbed where needed, so no case
needs a checkpoint, a GPU, an API call or a real polling wait.
"""

import io
from unittest.mock import patch

import pytest
from rich.console import Console
from typer.testing import CliRunner

from agenticcre.cli import main
from agenticcre.cli.main import app

FETCH_COMMAND = "agenticcre fetch-data --artifact daniodecima_checkpoint"


@pytest.fixture
def text(monkeypatch):
    """Capture everything the commands print through the module console."""
    buf = io.StringIO()
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.setattr(
        main, "console", Console(file=buf, width=400, color_system=None, highlight=False)
    )
    return buf


def run(args):
    result = CliRunner().invoke(app, args)
    assert result.exception is None or isinstance(result.exception, SystemExit), repr(
        result.exception
    )
    return result


# --- 1. predict refuses an empty sequence -----------------------------------


@pytest.mark.parametrize("sequence", ["", " ", "  \t\n "])
def test_predict_refuses_empty_or_blank_sequence_before_any_model_work(sequence, text):
    with patch("agenticcre.sdk.client.AgenticCREClient") as client:
        result = run(["predict", sequence])
    assert result.exit_code != 0, result.output
    client.assert_not_called()
    assert "Mean:" not in result.output
    assert "Mean:" not in text.getvalue()
    assert "empty" in result.output.lower()


def test_predict_keeps_a_short_sequence_valid(text):
    # The model places the element in a fixed window and has no minimum length,
    # so a 4 bp element is a legal input and must reach the client.
    reply = {"mean": 1.0, "max": 2.0, "min": 0.5}
    with patch("agenticcre.sdk.client.AgenticCREClient") as client, patch(
        "agenticcre.data.paths.require", return_value="/x"
    ):
        client.return_value.predict.return_value = reply
        result = run(["predict", "ACGT"])
    assert result.exit_code == 0, result.output + text.getvalue()
    assert client.return_value.predict.call_args.args[0] == "ACGT"


# --- 2. predict names the unstaged checkpoint first ---------------------------


def test_predict_without_checkpoint_names_the_fetch_command_first(text, monkeypatch):
    monkeypatch.delenv("DECIMA_CHECKPOINT_DIR", raising=False)
    with patch("agenticcre.data.paths.resolve", return_value=None), patch(
        "agenticcre.sdk.client.AgenticCREClient"
    ) as client:
        result = run(["predict", "ACGTACGTACGT"])
    out = text.getvalue()
    assert result.exit_code == 1, out
    client.assert_not_called()
    assert FETCH_COMMAND in out
    assert "daniodecima_checkpoint" in out
    # The fix is named before any word about a timepoint.
    assert "timepoint" not in out.lower()


def test_predict_error_result_with_fetch_command_names_it(text):
    payload = {
        "error": "Required external-data path 'decima_checkpoint' is not configured.",
        "missing_artifact": "daniodecima_checkpoint",
        "fetch_command": FETCH_COMMAND,
    }
    with patch("agenticcre.data.paths.require", return_value="/x"), patch(
        "agenticcre.sdk.client.AgenticCREClient"
    ) as client:
        client.return_value.predict.return_value = payload
        result = run(["predict", "ACGTACGTACGT"])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert FETCH_COMMAND in out


# --- 3. ism-demo separates a missing file from an empty one -------------------


def test_ism_demo_missing_csv_names_the_path(text, tmp_path):
    missing = tmp_path / "no_such_run.csv"
    result = run(["ism-demo", "--csv", str(missing)])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert str(missing) in out
    assert "not found" in out.lower()
    assert "No data found" not in out


def test_ism_demo_existing_empty_csv_keeps_its_own_message(text, tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    result = run(["ism-demo", "--csv", str(empty)])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert "No data found in CSV." in out
    assert "not found" not in out.lower()


def test_ism_demo_directory_is_not_called_missing(text, tmp_path):
    result = run(["ism-demo", "--csv", str(tmp_path)])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert str(tmp_path) in out
    assert "directory" in out.lower()


# --- 4. watch fails fast on a missing path, waits only on request ------------


def test_watch_missing_path_fails_at_once_without_polling(text, tmp_path):
    missing = tmp_path / "optimization_history.csv"
    with patch("agenticcre.cli.ism_viewer.ISMViewer") as viewer:
        result = run(["watch", str(missing)])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert str(missing) in out
    viewer.assert_not_called()


def test_watch_wait_flag_keeps_the_wait_for_a_file_not_written_yet(text, tmp_path):
    missing = tmp_path / "optimization_history.csv"
    with patch("agenticcre.cli.ism_viewer.ISMViewer") as viewer:
        result = run(["watch", "--wait", str(missing)])
    assert result.exit_code == 0, text.getvalue()
    viewer.assert_called_once()
    assert viewer.call_args.args[0] == str(missing)
    viewer.return_value.run_standalone.assert_called_once()


def test_watch_existing_file_still_runs(text, tmp_path):
    present = tmp_path / "optimization_history.csv"
    present.write_text("")
    with patch("agenticcre.cli.ism_viewer.ISMViewer") as viewer:
        result = run(["watch", str(present)])
    assert result.exit_code == 0, text.getvalue()
    viewer.return_value.run_standalone.assert_called_once()


# --- 5. seeds-demo prints the path it tried ---------------------------------


def test_seeds_demo_missing_directory_names_the_path(text, tmp_path):
    missing = tmp_path / "no_such_seed_dir"
    result = run(["seeds-demo", str(missing)])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert str(missing) in out


def test_seeds_demo_existing_directory_without_csv_names_the_path(text, tmp_path):
    result = run(["seeds-demo", str(tmp_path)])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert str(tmp_path) in out
    assert "No CSV files found" in out


# --- 6. explicit seed paths and watch timeouts name the files ----------------


@pytest.mark.parametrize("with_valid_first", [False, True], ids=["single", "multiple"])
def test_seeds_demo_explicit_missing_csv_names_first_bad_path(
    text, tmp_path, with_valid_first
):
    missing = tmp_path / "missing.csv"
    args = ["seeds-demo"]
    if with_valid_first:
        present = tmp_path / "present.csv"
        present.write_text("")
        args += ["--csv", str(present)]
    args += ["--csv", str(missing)]
    if with_valid_first:
        args += ["--csv", str(tmp_path / "also_missing.csv")]
    with patch("agenticcre.cli.ism_viewer.ISMViewer") as viewer:
        result = run(args)
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert f"File not found: {missing}" in out
    assert "also_missing.csv" not in out
    viewer.assert_not_called()


def test_seeds_demo_explicit_directory_names_the_path(text, tmp_path):
    with patch("agenticcre.cli.ism_viewer.ISMViewer") as viewer:
        result = run(["seeds-demo", "--csv", str(tmp_path)])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert f"Not a file (it is a directory): {tmp_path}" in out
    viewer.assert_not_called()


@pytest.mark.parametrize("count", [1, 2], ids=["single", "multiple"])
def test_seeds_demo_explicit_empty_csv_names_every_file(text, tmp_path, count):
    files = [tmp_path / f"empty_{i}.csv" for i in range(count)]
    args = ["seeds-demo"]
    for path in files:
        path.write_text("")
        args += ["--csv", str(path)]
    result = run(args)
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert f"No data found in CSV files: {', '.join(str(p) for p in files)}" in out


def test_watch_wait_timeout_names_the_missing_csv(text, tmp_path):
    missing = tmp_path / "optimization_history.csv"
    with patch("agenticcre.cli.ism_viewer.ISMViewer") as viewer:
        viewer.return_value.run_standalone.return_value = False
        viewer.return_value.initial_timeout = 300.0
        result = run(["watch", "--wait", str(missing)])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert f"No data read from {missing} (initial timeout: 300 s)." in out
    viewer.return_value.run_standalone.assert_called_once_with()


def test_watch_empty_csv_timeout_names_the_path(text, tmp_path):
    empty = tmp_path / "empty.csv"
    empty.write_text("")
    with patch("agenticcre.cli.ism_viewer.ISMViewer") as viewer:
        viewer.return_value.run_standalone.return_value = False
        viewer.return_value.initial_timeout = 300.0
        result = run(["watch", str(empty)])
    out = text.getvalue()
    assert result.exit_code == 1, out
    assert f"No data read from {empty} (initial timeout: 300 s)." in out
    viewer.return_value.run_standalone.assert_called_once_with()


@pytest.mark.parametrize("arrival", ["never", "initial", "later"])
def test_standalone_reports_whether_it_read_a_round(tmp_path, arrival):
    from agenticcre.cli.ism_viewer import ISMViewer
    from agenticcre.cli.theme import make_console

    path = tmp_path / "trajectory.csv"
    csv = (
        "round,position,base,specificity,target_mean,background_mean,sequence,"
        "time_elapsed,converged\n"
        "1,0,A,1.0,2.0,1.0,ACGT,1,converged\n"
    )
    path.write_text(csv if arrival == "initial" else "")
    viewer = ISMViewer(str(path), console=make_console(file=io.StringIO()))

    def poll_without_waiting(_interval):
        if arrival == "later":
            path.write_text(csv)

    with patch("agenticcre.cli.ism_viewer.Live"), patch(
        "agenticcre.cli.ism_viewer.time.sleep", side_effect=poll_without_waiting
    ):
        read_round = viewer.run_standalone()

    assert read_round is (arrival != "never")
