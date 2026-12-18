"""Render a recorded demo session through the mission-control dashboard.

A demo makes no agent call and no model call. Every value on screen comes from
the recorded session: the tool calls in ``tool_calls.jsonl`` and the rounds in
the optimization history. The status line says ``offline replay`` so a reader
never mistakes a replay for a live run.

``DemoRunner`` uses this module only when the session carries recorded tool
calls. A session that holds a trajectory alone goes to
:func:`agenticcre.cli.playback.play_recording` instead.
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional, Sequence

from rich.console import Console
from rich.live import Live

from agenticcre.sdk.prompts import TOOL_RISK_CLASSIFICATION

from . import dashboard
from .demo_data import PrerunData, ToolCallInfo
from .ism_viewer import ISMRound
from .theme import THEME

# The task plan a design session follows. ``DemoRunner._setup_tasks`` reads the
# same list, so the narrative path and the dashboard path name the tasks
# identically.
TASK_SPECS = (
    ("Identify target cell type indices", "decima_filter_tasks"),
    ("Optimize sequence via ISM", "decima_optimize"),
    ("Validate with motif analysis", "jaspar_scan"),
    ("Generate final report", "report"),
)

# The ISM task is the one the recorded rounds advance.
_ISM_TOOL = "decima_optimize"

# Cap the reasoning panel the way StreamingUI does.
_REASONING_LINES = 12


def _risk(tool_name: str) -> str:
    """Return the dashboard risk key for a tool name."""
    tier = TOOL_RISK_CLASSIFICATION.get(tool_name, "LOW").upper()
    if tier == "HIGH":
        return "high"
    if tier == "MEDIUM":
        return "med"
    return "low"


def _detail(call: ToolCallInfo) -> str:
    """Summarize one recorded tool call in a single short line."""
    if call.reasoning is not None and call.reasoning.outcome_details:
        text = call.reasoning.outcome_details
    elif isinstance(call.tool_output, dict) and call.tool_output:
        text = ", ".join(f"{k}={v}" for k, v in list(call.tool_output.items())[:2])
    elif isinstance(call.tool_input, dict) and call.tool_input:
        text = ", ".join(f"{k}={v}" for k, v in list(call.tool_input.items())[:2])
    else:
        text = ""
    text = " ".join(str(text).split())
    if len(text) > 60:
        text = text[:57] + "..."
    return text


def _reasoning(call: ToolCallInfo) -> str:
    """Return the recorded rationale for one tool call, capped for the panel."""
    info = call.reasoning
    if info is None:
        return ""
    parts = [p for p in (info.specific_goal, info.tool_rationale) if p]
    if not parts:
        return ""
    return "\n".join("\n".join(parts).splitlines()[-_REASONING_LINES:])


def usable_tool_calls(calls: Sequence[ToolCallInfo]) -> List[ToolCallInfo]:
    """Drop the records that name no tool.

    ``parse_tool_calls_jsonl`` now pairs each start with its own end, so a
    call reaches this function once. A record can still carry no name when an
    older session wrote one without a ``tool_use_id`` to pair it by. A row
    with no tool name tells a reader nothing, so leave it out.
    """
    return [c for c in calls if (c.tool_name or "").strip()]


def _tool_rows(calls: Sequence[ToolCallInfo], shown: int) -> List[Dict[str, Any]]:
    """Build the tool rows for a frame that has revealed ``shown`` calls.

    The last revealed call is running. Every earlier call is done.
    """
    rows: List[Dict[str, Any]] = []
    for i, call in enumerate(calls[:shown]):
        last = i == shown - 1
        rows.append(dict(
            name=call.tool_name,
            risk=_risk(call.tool_name),
            state="running" if last else "done",
            detail="" if last else _detail(call),
            duration="" if last else f"{call.duration_ms / 1000:.1f}s",
        ))
    return rows


def _task_rows(done_tools: Sequence[str], running_tool: Optional[str]) -> List[Dict[str, str]]:
    """Build the task plan rows from the tools that have finished."""
    rows = []
    for label, tool_name in TASK_SPECS:
        if tool_name in done_tools:
            state = "done"
        elif tool_name == running_tool:
            state = "running"
        else:
            state = "pending"
        rows.append(dict(label=label, state=state))
    return rows


def _ism_fields(rounds: Sequence[ISMRound]) -> Dict[str, Any]:
    """Return the score and sequence fields for the rounds replayed so far."""
    if not rounds:
        return {}
    row = rounds[-1]
    return dict(
        target=row.target_mean,
        background=row.background_mean,
        gap=row.specificity,
        gap_history=[r.specificity for r in rounds],
        sequence=row.sequence,
        mutated_positions={r.position for r in rounds},
        current_pos=row.position,
        mutation_log=[
            dict(round=r.round_num, pos=r.position, old=r.old_base,
                 new=r.base, delta=r.delta_specificity)
            for r in rounds
        ],
    )


def demo_frames(
    data: PrerunData,
    rounds: Sequence[ISMRound],
    *,
    calm: bool = False,
) -> List[dashboard.RunState]:
    """Return one :class:`dashboard.RunState` per frame of the replay.

    The frames reveal the recorded tool calls one at a time, then advance
    through the recorded ISM rounds. ``calm`` drops the tool-call phase and
    replays the rounds alone.
    """
    goal = (data.goal or "").strip().split("\n")[0]
    if not goal:
        goal = f"Replay {data.target_celltype} @ {data.timepoint}"
    calls = usable_tool_calls(data.tool_calls)
    frames: List[dashboard.RunState] = []

    def snapshot(**kwargs: Any) -> dashboard.RunState:
        base = dict(goal=goal, turns=len(calls))
        base.update(kwargs)
        return dashboard.RunState(**base)

    if not calm:
        for shown in range(1, len(calls) + 1):
            call = calls[shown - 1]
            done_tools = [c.tool_name for c in calls[:shown - 1]]
            frames.append(snapshot(
                status=f"offline replay · {call.tool_name}",
                reasoning=_reasoning(call),
                tools=_tool_rows(calls, shown),
                tasks=_task_rows(done_tools, call.tool_name),
            ))

    done_tools = [c.tool_name for c in calls]
    final_tools = [
        dict(name=c.tool_name, risk=_risk(c.tool_name), state="done",
             detail=_detail(c), duration=f"{c.duration_ms / 1000:.1f}s")
        for c in calls
    ]
    total = len(rounds)
    for count in range(1, total + 1):
        last = count == total
        frames.append(snapshot(
            status=f"offline replay · ISM round {rounds[count - 1].round_num}/{total}",
            reasoning="" if calm else _reasoning(calls[-1]) if calls else "",
            tools=[] if calm else final_tools,
            tasks=_task_rows(
                done_tools if last else [t for t in done_tools if t != _ISM_TOOL],
                None if last else _ISM_TOOL,
            ),
            done=last,
            **_ism_fields(rounds[:count]),
        ))

    if not frames:
        frames.append(snapshot(status="offline replay", done=True))
    return frames


def play_demo_dashboard(
    console: Console,
    data: PrerunData,
    rounds: Sequence[ISMRound],
    *,
    seconds: float,
    calm: bool = False,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Replay a recorded session as dashboard frames.

    ``seconds`` is the wall time the whole replay should take. A console that
    is not interactive, such as a pipe, receives the final frame alone and no
    delay. ``sleep`` is injectable so a test can run the loop without waiting.
    """
    frames = demo_frames(data, rounds, calm=calm)
    width = console.size.width

    with console.use_theme(THEME):
        if not console.is_interactive or len(frames) == 1:
            console.print(dashboard.render_dashboard(frames[-1], width=width))
            return
        # Bound the refresh rate at 12 Hz, as recorded playback does.
        steps = min(len(frames) - 1, max(1, int(min(seconds, len(frames)) * 12)))
        with Live(
            dashboard.render_dashboard(frames[0], width=width),
            console=console,
            auto_refresh=False,
        ) as live:
            for i in range(1, steps + 1):
                sleep(seconds / steps)
                frame = frames[(len(frames) - 1) * i // steps]
                live.update(
                    dashboard.render_dashboard(frame, width=console.size.width),
                    refresh=True,
                )
