"""An optimizer must keep the trajectory it already computed.

Issue #832. ``ledidi_edit`` collected the full history and wrote it only
when the caller named a file, so a design run that did not know the
parameter existed threw the record away. ``ledidi_optimize`` named a file
and ignored the output directory, so its trajectory landed wherever the
MCP server was started rather than with the run.

Every expected value here is a literal.
"""

import os
import re

import pytest

from agenticcre.agent import (
    TRAJECTORY_OUTPUT_DIR_ENV,
    _apply_trajectory_output_dir,
)
from agenticcre.sdk.tools.ledidi_tools import (
    HISTORY_SERIES,
    _auto_history_csv,
    _history_frame,
)

# The variable's name, stated once here. A rename that misses a reader is
# the failure this pins.
EXPECTED_ENV = "AGENTICCRE_SLURM_OUTPUT_DIR"

# <stage>_<target>_<timepoint>_<YYYYmmdd>_<HHMMSS>.csv
TIMESTAMP = re.compile(r"_\d{8}_\d{6}\.csv$")


def test_the_variable_both_sides_read_is_the_same_one():
    from agenticcre.sdk.tools import ledidi_tools

    assert TRAJECTORY_OUTPUT_DIR_ENV == EXPECTED_ENV
    assert ledidi_tools.TRAJECTORY_OUTPUT_DIR_ENV == EXPECTED_ENV


class TestAutoHistoryCsv:
    def test_unset_environment_gives_a_bare_relative_name(self, monkeypatch):
        """ledidi_optimize's caller, which has always produced a bare name."""
        monkeypatch.delenv(EXPECTED_ENV, raising=False)

        path = _auto_history_csv("ledidi_edit", "notochord", "24hpf")

        assert os.path.dirname(path) == ""
        assert path.startswith("optimization_history_ledidi_edit_notochord_24hpf_")
        assert TIMESTAMP.search(path)

    def test_only_when_configured_refuses_an_arbitrary_working_directory(
        self, monkeypatch,
    ):
        """ledidi_edit's caller. A bare name lands wherever the MCP server
        was started, which is the pollution #832 set out to stop."""
        monkeypatch.delenv(EXPECTED_ENV, raising=False)

        assert _auto_history_csv(
            "ledidi_edit", "notochord", "24hpf", only_when_configured=True
        ) is None

    def test_only_when_configured_names_a_file_once_a_directory_is_set(
        self, tmp_path, monkeypatch,
    ):
        monkeypatch.setenv(EXPECTED_ENV, str(tmp_path))

        path = _auto_history_csv(
            "ledidi_edit", "notochord", "24hpf", only_when_configured=True)

        assert os.path.dirname(path) == str(tmp_path)

    def test_a_set_directory_is_used_and_created(self, tmp_path, monkeypatch):
        target = tmp_path / "out" / "trajectories"
        monkeypatch.setenv(EXPECTED_ENV, str(target))

        path = _auto_history_csv("ledidi_edit", "notochord", "24hpf")

        assert os.path.dirname(path) == str(target)
        assert target.is_dir()

    def test_ledidi_optimize_keeps_the_name_it_has_always_written(self, monkeypatch):
        """The stage token stays "ledidi", so only the directory changes."""
        monkeypatch.delenv(EXPECTED_ENV, raising=False)

        path = _auto_history_csv("ledidi", "notochord", "24hpf")

        assert path.startswith("optimization_history_ledidi_notochord_24hpf_")

    def test_a_list_argument_never_reaches_the_path_as_a_repr(self, monkeypatch):
        monkeypatch.delenv(EXPECTED_ENV, raising=False)

        path = _auto_history_csv("ledidi_edit", ["notochord"], ["24hpf"])

        for forbidden in ("[", "]", "'", " "):
            assert forbidden not in path

    def test_missing_fields_fall_back_to_named_tokens(self, monkeypatch):
        monkeypatch.delenv(EXPECTED_ENV, raising=False)

        path = _auto_history_csv("ledidi_edit", None, None)

        assert path.startswith("optimization_history_ledidi_edit_target_allstages_")


class TestApplyTrajectoryOutputDir:
    def test_a_log_directory_sets_the_variable(self):
        env = {}
        _apply_trajectory_output_dir(env, "/runs/loop6")
        assert env[EXPECTED_ENV] == "/runs/loop6"
        assert os.path.isabs(env[EXPECTED_ENV])

    def test_a_caller_s_own_path_is_kept(self):
        env = {EXPECTED_ENV: "/chosen/by/the/caller"}
        _apply_trajectory_output_dir(env, "/runs/loop6")
        assert env[EXPECTED_ENV] == "/chosen/by/the/caller"

    def test_no_log_directory_sets_nothing(self):
        env = {}
        _apply_trajectory_output_dir(env, None)
        assert EXPECTED_ENV not in env

    def test_a_relative_path_is_resolved_to_an_absolute_one(self, tmp_path, monkeypatch):
        """SLURM job paths are built under this directory and embedded in a
        submitted script. A relative value means a different directory in
        every process that reads it."""
        monkeypatch.chdir(tmp_path)
        (tmp_path / "run1").mkdir()
        env = {}

        _apply_trajectory_output_dir(env, "run1")

        assert os.path.isabs(env[EXPECTED_ENV])
        assert env[EXPECTED_ENV] == str((tmp_path / "run1").resolve())

    def test_an_absolute_path_is_unchanged(self, tmp_path):
        env = {}
        _apply_trajectory_output_dir(env, str(tmp_path))
        assert env[EXPECTED_ENV] == str(tmp_path.resolve())

    def test_a_path_object_is_written_as_a_string(self, tmp_path):
        env = {}
        _apply_trajectory_output_dir(env, tmp_path)
        assert env[EXPECTED_ENV] == str(tmp_path)
        assert isinstance(env[EXPECTED_ENV], str)


class TestHistoryFrame:
    """The frame builder itself, called, not copied.

    An earlier version of these tests reimplemented this loop inside the
    test file and asserted on its own copy, which proved nothing about the
    code that runs.
    """

    def test_the_series_it_builds_are_the_ones_a_trajectory_carries(self):
        assert HISTORY_SERIES == ("input_loss", "output_loss", "total_loss")

    def test_a_full_history_reports_nothing_incomplete(self):
        frame, incomplete = _history_frame({
            "input_loss": [84.0, 82.0],
            "output_loss": [6.937864780426025, 7.1026530265808105],
            "total_loss": [7.021864891052246, 7.184652805328369],
        })

        assert incomplete == []
        assert list(frame["iteration"]) == [0, 1]
        assert frame["input_loss"].tolist() == [84.0, 82.0]
        assert frame["output_loss"].tolist() == [
            6.937864780426025, 7.1026530265808105]

    def test_only_total_loss_still_builds_and_names_what_is_missing(self):
        """The shape the mocked optimizers in this suite return.

        Handing this straight to pandas raises "All arrays must be of the
        same length", which is what failed six tests before the fix.
        """
        frame, incomplete = _history_frame({"total_loss": [0.0, 0.1, 0.2]})

        assert len(frame) == 3
        assert incomplete == ["input_loss", "output_loss"]
        assert frame["input_loss"].isna().all()

    def test_a_longer_series_is_cut_to_the_iteration_count(self):
        frame, incomplete = _history_frame(
            {"total_loss": [1.0, 2.0], "input_loss": [9.0, 8.0, 7.0]})

        assert len(frame) == 2
        # input_loss is too long and output_loss is absent. Both are
        # named: the fixture carries only two of the three series.
        assert incomplete == ["input_loss", "output_loss"]
        assert frame["input_loss"].tolist() == [9.0, 8.0]

    def test_an_empty_history_builds_an_empty_frame(self):
        frame, incomplete = _history_frame({})

        assert len(frame) == 0
        assert incomplete == []

    def test_pandas_would_have_raised_on_the_ragged_case(self):
        """The control: the old code's expression, on the same input.

        Pins that the defect was real rather than asserting the fix alone.
        """
        import pandas as pd

        history = {"total_loss": [0.0, 0.1, 0.2]}
        with pytest.raises(ValueError, match="same length"):
            pd.DataFrame({
                "iteration": range(len(history.get("total_loss", []))),
                "input_loss": history.get("input_loss", []),
                "output_loss": history.get("output_loss", []),
                "total_loss": history.get("total_loss", []),
            })


class TestOutputCsvKeepsItsMeaning:
    """The auto-named path must not enter ``output_csv``.

    Three readers key on that field meaning "the file the caller asked
    for": cli/stream.py opens an ISM viewer for it, the returned history
    appears only when a caller asked for a file, and ledidi_optimize
    derives its per-restart names from it.
    """

    def test_the_result_separates_what_was_asked_for_from_what_was_written(self):
        import inspect

        from agenticcre.sdk.tools.ledidi_tools import ledidi_edit

        returned = inspect.getsource(ledidi_edit)
        body = returned[returned.rindex("return {"):]
        for key in ("output_csv", "trajectory_csv", "history_incomplete",
                    "history_error"):
            assert f'"{key}"' in body

    def test_the_stream_ui_still_keys_on_the_callers_field(self):
        """If this moves, the ISM viewer slot changes behaviour."""
        import inspect

        from agenticcre.cli import stream

        source = inspect.getsource(stream)
        assert 'elif "output_csv" in data:' in source
        assert "trajectory_csv" not in source
