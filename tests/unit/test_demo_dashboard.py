"""The recorded-tool-call demo renders through the mission-control dashboard.

A session that carries ``tool_calls.jsonl`` used to drive ``AgenticCREDisplay``
and never reached the dashboard. These tests pin which branch each layout takes
and assert the rendered text, not a call count. See issue #739.
"""

import json
from pathlib import Path

import pytest
from rich.console import Console

from agenticcre.cli import demo_mode
from agenticcre.cli.demo_dashboard import demo_frames, play_demo_dashboard
from agenticcre.cli.demo_data import load_prerun_results

CSV_HEADER = (
    "round,position,base,specificity,target_mean,background_mean,"
    "sequence,time_elapsed,converged\n"
)
SEQ = "ACGTACGTAC" * 6  # 60 bp, long enough for the sequence panel to render


def _csv_rows(n: int) -> str:
    rows = []
    for i in range(1, n + 1):
        seq = SEQ[: i - 1] + "T" + SEQ[i:]
        rows.append(
            f"{i},{i},T,{0.10 * i:.4f},{0.5 + 0.01 * i:.4f},"
            f"{0.20:.4f},{seq},{1.5 * i:.2f},False"
        )
    return CSV_HEADER + "\n".join(rows) + "\n"


TOOL_CALLS = [
    ("decima_filter_tasks", "Narrow the head space to the target cell type."),
    ("decima_optimize", "Run in-silico mutagenesis against the chosen heads."),
    ("jaspar_scan", "Check the designed element for the expected motifs."),
]


@pytest.fixture
def session_dir(tmp_path: Path) -> Path:
    """A demo directory that carries recorded tool calls and five rounds."""
    d = tmp_path / "recorded"
    (d / "session_20260101_000000_abcd").mkdir(parents=True)
    (d / "trajectory.csv").write_text(_csv_rows(5))
    (d / "metadata.json").write_text(json.dumps(
        {"target_celltype": "midbrain-hindbrain boundary", "timepoint": "16hpf"}
    ))
    session = d / "session_20260101_000000_abcd"
    (session / "metadata.json").write_text(json.dumps(
        {"goal": "Design an MHB-specific enhancer at 16hpf", "session_id": "abcd"}
    ))
    (session / "tool_calls.jsonl").write_text("\n".join(
        json.dumps({
            "timestamp": "2026-01-01T00:00:0%d" % i,
            "tool_name": name,
            "tool_input": {"celltype": "MHB"},
            "tool_output": {"ok": True},
            "success": True,
            "duration_ms": 1200.0,
            "reasoning": {"specific_goal": goal, "tool_rationale": "Recorded."},
        })
        for i, (name, goal) in enumerate(TOOL_CALLS)
    ) + "\n")
    return d


@pytest.fixture
def empty_dir(tmp_path: Path) -> Path:
    """A demo directory with a trajectory and no recorded tool calls."""
    d = tmp_path / "trajectory_only"
    d.mkdir()
    (d / "trajectory.csv").write_text(_csv_rows(5))
    return d


def _runner(data_dir: Path, layout: str, *, width: int, interactive: bool):
    console = Console(width=width, height=40, force_terminal=interactive, record=True)
    console.is_interactive = interactive
    config = demo_mode.DemoConfig(data_dir=data_dir, layout=layout, show_plots=False)
    runner = demo_mode.DemoRunner(config, demo_mode.AgenticCREDisplay(console=console), console)
    assert runner.load_prerun_data()
    return runner, console


def _screen(data_dir: Path, layout: str, *, width: int = 120, interactive: bool = True) -> str:
    runner, console = _runner(data_dir, layout, width=width, interactive=interactive)
    runner.run("")
    return console.export_text()


# --------------------------------------------------------------------------
# Which branch each layout takes
# --------------------------------------------------------------------------
@pytest.mark.parametrize("layout,width,interactive,expected", [
    ("dashboard", 120, True, True),
    ("dashboard", 50, True, True),      # an explicit choice ignores the width
    ("calm", 120, True, True),
    ("adaptive", 120, True, False),     # an explicit choice ignores the width
    ("auto", 120, True, True),
    ("auto", 50, True, False),          # too narrow for the dashboard
    ("auto", 120, False, False),        # a pipe is not interactive
])
def test_layout_chooses_the_branch(session_dir, layout, width, interactive, expected):
    runner, _ = _runner(session_dir, layout, width=width, interactive=interactive)
    assert runner.uses_dashboard() is expected


def test_adaptive_reaches_the_illustrated_walkthrough(session_dir, monkeypatch):
    """The narrative path must stay reachable and must still animate planning."""
    reached = []
    monkeypatch.setattr(demo_mode.DemoRunner, "_animate_planning_phase",
                        lambda self: reached.append("planning"))
    monkeypatch.setattr(demo_mode.DemoRunner, "_animate_demo",
                        lambda self: reached.append("demo"))
    runner, _ = _runner(session_dir, "adaptive", width=120, interactive=True)
    runner.run("")
    assert reached == ["planning", "demo"]


def test_dashboard_skips_the_illustrated_walkthrough(session_dir, monkeypatch):
    monkeypatch.setattr(demo_mode.DemoRunner, "_animate_planning_phase",
                        lambda self: pytest.fail("planning animated on the dashboard path"))
    screen = _screen(session_dir, "dashboard")
    assert "offline replay" in screen


# --------------------------------------------------------------------------
# What the dashboard actually shows
# --------------------------------------------------------------------------
def test_dashboard_shows_goal_tools_and_sequence(session_dir):
    screen = _screen(session_dir, "dashboard")
    assert "Design an MHB-specific enhancer at 16hpf" in screen
    assert "jaspar_scan" in screen          # a recorded tool name
    assert "ISM optimization" in screen     # the sequence panel
    assert "Scores" in screen
    assert "offline replay" in screen       # never presented as a live run


def test_dashboard_renders_below_the_narrow_threshold(session_dir):
    """An explicit --layout dashboard renders even on a narrow terminal."""
    screen = _screen(session_dir, "dashboard", width=50)
    assert "offline replay" in screen


def test_calm_shows_the_ism_block_and_no_tool_rows(session_dir):
    screen = _screen(session_dir, "calm")
    assert "ISM optimization" in screen
    assert "no tool calls yet" in screen    # the tool panel stays empty in calm
    assert "jaspar_scan" not in screen


def test_frames_reveal_tools_then_rounds(session_dir):
    data = load_prerun_results(session_dir)
    runner, _ = _runner(session_dir, "dashboard", width=120, interactive=True)
    frames = demo_frames(data, runner._ism_rounds())
    assert len(frames) == len(TOOL_CALLS) + 5
    assert [len(f.tools) for f in frames[: len(TOOL_CALLS)]] == [1, 2, 3]
    assert frames[0].tools[0]["state"] == "running"
    assert not frames[0].sequence           # no round replayed yet
    last = frames[-1]
    assert last.done is True
    assert len(last.sequence) == 60
    assert last.gap == pytest.approx(0.5)   # the fifth round's specificity
    # A task is done only when the recording holds a call for its tool. The
    # fixture records no "report" call, so that task stays pending. Marking it
    # done would invent an event the recording does not contain.
    done = {t["label"] for t in last.tasks if t["state"] == "done"}
    pending = {t["label"] for t in last.tasks if t["state"] == "pending"}
    assert "Optimize sequence via ISM" in done
    assert "Validate with motif analysis" in done
    assert pending == {"Generate final report"}


def test_calm_frames_drop_the_tool_phase(session_dir):
    data = load_prerun_results(session_dir)
    runner, _ = _runner(session_dir, "calm", width=120, interactive=True)
    frames = demo_frames(data, runner._ism_rounds(), calm=True)
    assert len(frames) == 5
    assert all(f.tools == [] for f in frames)


def test_play_does_not_sleep_when_the_loop_is_driven(session_dir):
    """The frame loop must be drivable without waiting, so tests stay fast."""
    data = load_prerun_results(session_dir)
    runner, console = _runner(session_dir, "dashboard", width=120, interactive=True)
    waited = []
    play_demo_dashboard(console, data, runner._ism_rounds(), seconds=60.0,
                        sleep=waited.append)
    assert waited and sum(waited) == pytest.approx(60.0)
    assert "offline replay" in console.export_text()


def test_event_log_end_records_do_not_become_rows(tmp_path):
    """A tool_end record names no tool and must not reach the dashboard.

    hooks.py writes tool_calls.jsonl as an event log. parse_tool_calls_jsonl
    turns every line into a ToolCallInfo without reading the event field, so a
    real session yields nameless records. Shape copied from
    logs/mammalian_pre_ism_dry_runs/session_20260527_161921_633a3c02, which
    holds five lines for two tool calls: two starts and three ends.
    """
    from agenticcre.cli.demo_dashboard import usable_tool_calls
    from agenticcre.cli.demo_data import parse_tool_calls_jsonl

    path = tmp_path / "tool_calls.jsonl"
    path.write_text("\n".join(json.dumps(rec) for rec in [
        {"event": "tool_start", "tool_name": "ToolSearch", "tool_use_id": "a",
         "timestamp": "2026-05-27T16:19:21"},
        {"event": "tool_end", "tool_name": None, "tool_use_id": "a",
         "timestamp": "2026-05-27T16:19:22"},
        {"event": "tool_start", "tool_name": "mcp__mammalian__mammalian_list_celltypes",
         "tool_use_id": "b", "timestamp": "2026-05-27T16:19:23"},
        {"event": "tool_end", "tool_name": None, "tool_use_id": "b",
         "timestamp": "2026-05-27T16:19:24"},
        {"event": "tool_end", "tool_name": None, "tool_use_id": "orphan",
         "timestamp": "2026-05-27T16:19:25"},
    ]) + "\n")

    parsed = parse_tool_calls_jsonl(path)
    # Five lines, two calls. The orphaned end matches nothing and is dropped.
    assert [c.tool_name for c in parsed] == [
        "ToolSearch", "mcp__mammalian__mammalian_list_celltypes"
    ]
    assert parsed[0].duration_ms == 1000.0   # read from the two timestamps
    assert usable_tool_calls(parsed) == parsed


def test_a_repeated_tool_stays_two_calls(tmp_path):
    """Back-to-back repeats are the common case and must not merge.

    Measured across five live sessions, 2026-12-15 to 2026-12-18, counted by
    distinct tool_use_id: 107 calls, of which 23 repeat the previous tool
    name. An adjacency rule would report 84. The design loop scores candidate
    after candidate, so consecutive repeats are what a real run looks like.
    """
    from agenticcre.cli.demo_dashboard import usable_tool_calls
    from agenticcre.cli.demo_data import parse_tool_calls_jsonl

    path = tmp_path / "tool_calls.jsonl"
    path.write_text("\n".join(json.dumps(rec) for rec in [
        {"event": "tool_start", "tool_name": "predict_activity", "tool_use_id": "1",
         "timestamp": "2026-12-18T10:00:00"},
        {"event": "tool_end", "tool_name": "predict_activity", "tool_use_id": "1",
         "is_error": False, "timestamp": "2026-12-18T10:00:02"},
        {"event": "tool_start", "tool_name": "predict_activity", "tool_use_id": "2",
         "timestamp": "2026-12-18T10:00:03"},
        {"event": "tool_end", "tool_name": "predict_activity", "tool_use_id": "2",
         "is_error": False, "timestamp": "2026-12-18T10:00:04"},
        {"event": "tool_start", "tool_name": "jaspar_scan", "tool_use_id": "3",
         "timestamp": "2026-12-18T10:00:05"},
        {"event": "tool_failure", "tool_name": "jaspar_scan", "tool_use_id": "3",
         "is_error": True, "error": "no motif database",
         "timestamp": "2026-12-18T10:00:06"},
    ]) + "\n")

    kept = usable_tool_calls(parse_tool_calls_jsonl(path))
    assert [c.tool_name for c in kept] == [
        "predict_activity", "predict_activity", "jaspar_scan"
    ]
    assert [c.duration_ms for c in kept] == [2000.0, 1000.0, 1000.0]
    assert [c.success for c in kept] == [True, True, False]


def test_a_doubled_start_is_one_call(tmp_path):
    """One call can write its start twice under a single tool_use_id.

    Measured in a live run on 2026-12-18: 27 calls wrote 54 starts, each pair
    2 to 9 ms apart and naming the same tool. Four sessions from May and June
    2026 in logs/ write one start per id, so the parser meets both shapes. The
    second end of a pair carries neither a name nor an id.
    """
    from agenticcre.cli.demo_data import parse_tool_calls_jsonl

    path = tmp_path / "tool_calls.jsonl"
    path.write_text("\n".join(json.dumps(rec) for rec in [
        {"event": "tool_start", "tool_name": "predict_activity", "tool_use_id": "1",
         "timestamp": "2026-12-18T10:00:00.000"},
        {"event": "tool_start", "tool_name": "predict_activity", "tool_use_id": "1",
         "timestamp": "2026-12-18T10:00:00.005"},
        {"event": "tool_end", "tool_name": "predict_activity", "tool_use_id": "1",
         "is_error": False, "timestamp": "2026-12-18T10:00:02.000"},
        {"event": "tool_end", "tool_name": None, "tool_use_id": None,
         "timestamp": "2026-12-18T10:00:02.005"},
    ]) + "\n")

    parsed = parse_tool_calls_jsonl(path)
    assert [c.tool_name for c in parsed] == ["predict_activity"]
    # The duration spans the first start to the first end, not the doubles.
    assert parsed[0].duration_ms == 2000.0


def test_an_unclosed_start_is_a_call_that_was_still_running(tmp_path):
    """A cut-off run leaves starts with no end. That is normal, not a defect.

    Measured: 14 of 51 calls in one killed session, 2 of 27 in another.
    """
    from agenticcre.cli.demo_data import parse_tool_calls_jsonl

    path = tmp_path / "tool_calls.jsonl"
    path.write_text("\n".join(json.dumps(rec) for rec in [
        {"event": "tool_start", "tool_name": "decima_optimize", "tool_use_id": "1",
         "timestamp": "2026-12-18T10:00:00"},
        {"event": "tool_end", "tool_name": "decima_optimize", "tool_use_id": "1",
         "is_error": False, "timestamp": "2026-12-18T10:00:01"},
        {"event": "tool_start", "tool_name": "jaspar_scan", "tool_use_id": "2",
         "timestamp": "2026-12-18T10:00:02"},
    ]) + "\n")

    parsed = parse_tool_calls_jsonl(path)
    assert [c.tool_name for c in parsed] == ["decima_optimize", "jaspar_scan"]
    assert parsed[1].duration_ms == 0.0   # never closed, so no measured duration


def test_a_complete_record_needs_no_end(tmp_path):
    """The documented demo format carries no event field and is already whole."""
    from agenticcre.cli.demo_data import parse_tool_calls_jsonl

    path = tmp_path / "tool_calls.jsonl"
    path.write_text("\n".join(json.dumps(rec) for rec in [
        {"tool_name": "decima_predict", "tool_input": {"seq": "ACGT"},
         "tool_output": {"score": 1.0}, "success": True, "duration_ms": 12.0},
        {"event": "tool_call", "tool_name": "jaspar_scan", "tool_use_id": "z"},
    ]) + "\n")

    parsed = parse_tool_calls_jsonl(path)
    assert [c.tool_name for c in parsed] == ["decima_predict", "jaspar_scan"]
    assert parsed[0].duration_ms == 12.0


# --------------------------------------------------------------------------
# The trajectory-only path is untouched
# --------------------------------------------------------------------------
def test_trajectory_only_still_uses_play_recording(empty_dir, monkeypatch):
    called = []
    import agenticcre.cli.playback as playback
    monkeypatch.setattr(playback, "play_recording",
                        lambda *a, **k: called.append(k.get("layout")))
    runner, _ = _runner(empty_dir, "dashboard", width=120, interactive=True)
    assert not runner.data.tool_calls
    runner.run("")
    assert called == ["dashboard"]
