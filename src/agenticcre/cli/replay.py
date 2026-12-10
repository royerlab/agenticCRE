"""``agenticcre replay <session_dir>`` — animated terminal replay of an
agent run.

Takes a completed AgenticCRE session_dir on disk (the canonical M6
bundle layout: ``observation_log.jsonl``, ``ism_*.csv``,
``master_report.md``, ``qc_report.json``, ``metadata.json``) and
animates it as a split-pane Rich UI:

* **Top banner** — decorative HPC header (job id, node, wall, GPU class,
  ISM rounds).
* **Left pane** — chronological event stream from
  ``observation_log.jsonl``, indented by ``agent_role`` to show the
  orchestrator → sub-agent delegation hierarchy. Each entry shows the
  agent's reasoning quote, the tool call, the result snippet, and
  duration.
* **Right pane** — ``ISMViewer`` panel. Sleeps when no
  ``optimize_sequence`` call is active; wakes up and animates the
  trajectory CSV round-by-round during the long blocking ISM call.
* **Bottom HUD** — QC verdict + headline metrics, revealed when
  ``compute_qc_score`` fires in the timeline.
* **Closing card** — first ~10 lines of ``master_report.md``.

Design notes (PR #134 follow-up, 2026-05-12)
=============================================

The session_dir is the source of truth. The slurm log is NOT
consulted — it carries Bun "Stream closed" hook IPC noise and adds
nothing the observation log doesn't already have. The HPC header is
purely decorative.

Timing is budget-based, not multiplicative: ``--length-seconds`` sets
the total target wall time of the replay. A fixed fraction goes to
the ``optimize_sequence`` block (the long blocking call that
dominates the real run); the remainder is split across the other
agent-level tool calls. This avoids two failure modes:

1. Multiplicative scaling (speed=70 on a 1h48m run) makes the
   sub-second predict_activity calls invisible — they compress to
   ms-scale flickers no viewer can parse.
2. Per-entry minimum display time alone makes long runs sprawl
   beyond the target length.

The CLI default (``--ism-budget 0.65``) gives 65% of the budget to the
ISM animation and 35% to the other agent events. ``ReplayConfig``
defaults to 0.75. In a real run the optimizer call takes almost all of
the wall time, but the agent's reasoning and tool calls carry the
narrative, so the replay gives them a larger share than they had.
"""
from __future__ import annotations

import csv
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from rich.console import Console, Group, RenderableType
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.style import Style
from rich.table import Table
from rich.text import Text

from .ism_viewer import ISMRound, ISMState, ISMViewer


# ---------------------------------------------------------------------------
# Role styling — keep consistent across header, left pane, and HUD.
# ---------------------------------------------------------------------------


ROLE_COLOR: Dict[str, str] = {
    "":                  "white",          # orchestrator
    "biologist":         "green",
    "ai-ml-scientist":   "cyan",
    "comp-biologist":    "magenta",
}

ROLE_INDENT: Dict[str, int] = {
    "":                  0,                 # orchestrator at column 0
    "biologist":         2,
    "ai-ml-scientist":   2,
    "comp-biologist":    2,
}

ROLE_BADGE: Dict[str, str] = {
    "":                  "orch",
    "biologist":         "bio",
    "ai-ml-scientist":   "ml",
    "comp-biologist":    "comp",
}

# Tools that should DEFINITELY not consume narrative real estate. These
# are the file-I/O plumbing the sub-agents use to shuttle JSON reports;
# biologists shouldn't see them in the replay either.
FILE_IO_TOOLS = {"Bash", "Read", "Write", "Edit"}

# Tool name that triggers the ISM-viewer wake-up on the right pane.
ISM_TRIGGER_TOOL = "optimize_sequence"


# ---------------------------------------------------------------------------
# Timeline construction
# ---------------------------------------------------------------------------


@dataclass
class ReplayEntry:
    """One chronological event in the timeline."""

    step: int
    timestamp: datetime
    tool: str
    role: str                       # "" = orchestrator
    agent_id: str                   # parent_tool_use_id for sub-agents
    risk_tier: str
    reasoning: str
    args_summary: str
    result_summary: str
    success: bool
    duration_s: float


@dataclass
class ReplayConfig:
    """User-facing knobs for the replay."""

    session_dir: Path
    length_seconds: float = 300.0      # default 5 min total
    ism_budget_fraction: float = 0.75  # 75% goes to ISM viewer (it's the show)
    min_event_display: float = 0.25    # floor in seconds per non-ISM entry
    include_file_io: bool = False      # if False, file-I/O is hidden entirely
    curate: bool = True                # if True, show only key decisions per role
    fps: int = 10                       # Rich Live refresh rate
    pause_intro: float = 3.0            # hold the banner card
    pause_outro: float = 6.0            # hold the closing card (it's richer now)


def _parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def load_observation_log(session_dir: Path) -> List[ReplayEntry]:
    """Read observation_log.jsonl into ordered ReplayEntry list."""
    path = session_dir / "observation_log.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"observation_log.jsonl missing in {session_dir}")
    entries: List[ReplayEntry] = []
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        try:
            ts = _parse_iso(rec.get("timestamp") or "1970-01-01")
        except (TypeError, ValueError):
            ts = datetime.fromtimestamp(0)
        entries.append(ReplayEntry(
            step=int(rec.get("step", 0)),
            timestamp=ts,
            tool=str(rec.get("tool", "?")),
            role=str(rec.get("agent_role") or ""),
            agent_id=str(rec.get("agent_id") or ""),
            risk_tier=str(rec.get("risk_tier", "MEDIUM")),
            reasoning=str(rec.get("reasoning") or ""),
            args_summary=str(rec.get("args_summary") or ""),
            result_summary=str(rec.get("result_summary") or ""),
            success=bool(rec.get("success", True)),
            duration_s=float(rec.get("duration_s") or 0.0),
        ))
    # Defensive sort — observation_log is normally already in order but
    # SDK message stream can deliver out-of-order on rare occasions.
    entries.sort(key=lambda e: (e.timestamp, e.step))
    return entries


# Tools whose presence is decision-significant regardless of reasoning.
# These are HIGH-tier (optimize_*) plus "role-terminating" calls (the
# agent writes its report) and the orchestrator's Task delegations.
KEEP_REGARDLESS = {
    "optimize_sequence",     # the ISM block (we want this prominent)
    "Task", "Agent",         # orchestrator delegation moments
    "compute_qc_score",      # comp-biologist's terminal step
}


def filter_visible(
    entries: List[ReplayEntry], config: ReplayConfig,
) -> List[ReplayEntry]:
    """Drop entries that would clutter the visible stream.

    Rules:
    1. File-I/O (Bash/Read/Write/Edit) is hidden unless ``include_file_io``.
       These are infrastructure plumbing — agent uses them to move JSON
       reports around. Viewers shouldn't burn attention on them.
    2. When ``curate`` is True, keep only "key decision" entries:
       * Entries with non-empty reasoning (sub-agents flagged these
         via ``record_step``).
       * HIGH risk_tier calls (the optimization itself).
       * Tools in KEEP_REGARDLESS (delegation, QC, etc.).
    """
    out: List[ReplayEntry] = []
    for e in entries:
        if not config.include_file_io and e.tool in FILE_IO_TOOLS:
            continue
        if config.curate:
            has_reasoning = bool(e.reasoning.strip())
            is_high = e.risk_tier == "HIGH"
            is_keep = e.tool in KEEP_REGARDLESS
            if not (has_reasoning or is_high or is_keep):
                continue
        out.append(e)
    return out


def collapse_consecutive_runs(
    entries: List[ReplayEntry],
) -> List[Tuple[ReplayEntry, int]]:
    """Fold consecutive (same role, same tool) entries into a single
    rendering row carrying a multiplicity count.

    Returns ``[(representative_entry, count), ...]``. The representative
    is the FIRST entry in the run — its reasoning is what gets displayed;
    its duration is the SUM across the run (passed via mutation so the
    timing planner still sees the right cost).
    """
    if not entries:
        return []
    out: List[Tuple[ReplayEntry, int]] = []
    run_start: ReplayEntry = entries[0]
    run_dur = run_start.duration_s
    run_count = 1
    for e in entries[1:]:
        if e.tool == run_start.tool and e.role == run_start.role and e.tool not in KEEP_REGARDLESS:
            run_count += 1
            run_dur += e.duration_s
            continue
        # Close out the previous run
        rep = ReplayEntry(
            step=run_start.step,
            timestamp=run_start.timestamp,
            tool=run_start.tool,
            role=run_start.role,
            agent_id=run_start.agent_id,
            risk_tier=run_start.risk_tier,
            reasoning=run_start.reasoning,
            args_summary=run_start.args_summary,
            result_summary=run_start.result_summary,
            success=run_start.success,
            duration_s=run_dur,
        )
        out.append((rep, run_count))
        run_start = e
        run_dur = e.duration_s
        run_count = 1
    # Flush final run
    rep = ReplayEntry(
        step=run_start.step,
        timestamp=run_start.timestamp,
        tool=run_start.tool,
        role=run_start.role,
        agent_id=run_start.agent_id,
        risk_tier=run_start.risk_tier,
        reasoning=run_start.reasoning,
        args_summary=run_start.args_summary,
        result_summary=run_start.result_summary,
        success=run_start.success,
        duration_s=run_dur,
    )
    out.append((rep, run_count))
    return out


def find_ism_trajectory_csv(session_dir: Path) -> Optional[Path]:
    """First ism_*.csv file (the M6 pipeline emits one per random seed;
    we replay the first/only one)."""
    candidates = sorted(session_dir.glob("ism_*.csv"))
    return candidates[0] if candidates else None


def load_metadata(session_dir: Path) -> Dict[str, Any]:
    path = session_dir / "metadata.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return {}


def load_qc_report(session_dir: Path) -> Optional[Dict[str, Any]]:
    path = session_dir / "qc_report.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return None


def load_master_report(session_dir: Path) -> str:
    path = session_dir / "master_report.md"
    return path.read_text() if path.exists() else ""


def parse_ism_csv(csv_path: Path) -> List[Dict[str, Any]]:
    """Parse the trajectory CSV into a list of normalized dicts.

    Delegates to ``ISMViewer._normalize_row`` so we share the exact same
    column-map (round→Round, sequence→Current_Element, converged→
    Convergence_Status, etc.) as the live viewer.
    """
    if not csv_path.exists():
        return []
    with csv_path.open() as f:
        reader = csv.DictReader(f)
        raw_rows = list(reader)
    if not raw_rows:
        return []
    # Detect lower-case schema: if any row has a known lower-case key,
    # normalize all of them. Title-case rows pass through unchanged.
    if any(k in raw_rows[0] for k in ISMViewer._COLUMN_MAP):
        return [ISMViewer._normalize_row(r) for r in raw_rows]
    return raw_rows


def rows_to_ism_rounds(rows: List[Dict[str, Any]]) -> List[ISMRound]:
    """Convert normalized CSV rows into ISMRound objects suitable for
    direct injection into an ISMViewer's state.rounds list."""
    rounds: List[ISMRound] = []
    prev_seq: Optional[str] = None
    prev_spec: float = 0.0
    for row in rows:
        try:
            seq = row["Current_Element"]
            pos = int(row["Position"])
            base = row["Base"]
            spec = float(row["Specificity"])
            tgt = float(row["Target_Mean"])
            bg = float(row["Background_Mean"])
        except (KeyError, ValueError, TypeError):
            continue
        if prev_seq is not None and pos < len(prev_seq):
            old_base = prev_seq[pos]
        else:
            old_base = "N"
        rounds.append(ISMRound(
            round_num=int(row.get("Round", len(rounds) + 1)),
            position=pos,
            base=base,
            old_base=old_base,
            specificity=spec,
            target_mean=tgt,
            background_mean=bg,
            sequence=seq,
            time_elapsed=str(row.get("Time_Elapsed", "")),
            convergence_status=str(row.get("Convergence_Status", "continuing")),
            delta_specificity=spec - prev_spec,
        ))
        prev_seq = seq
        prev_spec = spec
    return rounds


# ---------------------------------------------------------------------------
# Timing — budget allocation per entry
# ---------------------------------------------------------------------------


@dataclass
class TimingPlan:
    """Per-entry hold time + dedicated ISM block budget."""

    per_entry: Dict[int, float] = field(default_factory=dict)   # step -> hold seconds
    ism_block_seconds: float = 60.0                              # total ISM animation budget
    ism_step_index: Optional[int] = None                         # which entry triggers ISM


def plan_timing(
    entries: List[ReplayEntry], config: ReplayConfig,
) -> TimingPlan:
    """Distribute ``config.length_seconds`` across entries + ISM block.

    Strategy:
    1. Identify the (first) ``optimize_sequence`` entry as the ISM
       trigger. Its dedicated wall-time = ``ism_budget_fraction *
       length_seconds``. That entry's own hold = 0; the ISM animation
       loop owns the budget.
    2. The remaining (``1 - ism_budget_fraction``) goes to all other
       entries, weighted by their real ``duration_s`` (clipped to the
       configured floor). Reasoning length also bumps display time —
       a 600-char reasoning paragraph gets ~3s minimum at speed=1×,
       scaled by the local agent-budget compression.
    3. File-I/O entries (Bash/Read/Write/Edit) get only the floor; we
       don't burn screen time on plumbing.
    """
    if not entries:
        return TimingPlan()

    # Find ISM trigger (first occurrence).
    ism_idx: Optional[int] = None
    for i, e in enumerate(entries):
        if e.tool == ISM_TRIGGER_TOOL:
            ism_idx = i
            break

    ism_block = (
        config.length_seconds * config.ism_budget_fraction
        if ism_idx is not None else 0.0
    )
    agent_budget = config.length_seconds - ism_block

    # File-I/O plumbing is held at the floor and EXCLUDED from the budget
    # allocation — they shouldn't consume narrative time. Their floor
    # cost is subtracted from the agent_budget up-front; the remainder
    # is distributed across the substantive entries weighted by their
    # real-run cost.
    per_entry: Dict[int, float] = {}
    substantive_weights: Dict[int, float] = {}

    file_io_floor_total = 0.0
    for i, e in enumerate(entries):
        if i == ism_idx:
            per_entry[i] = 0.0
            continue
        is_file_io = e.tool in FILE_IO_TOOLS
        if is_file_io and not config.include_file_io:
            per_entry[i] = config.min_event_display
            file_io_floor_total += config.min_event_display
            continue
        # Substantive entry: weight by real cost.
        duration_w = max(0.1, e.duration_s)
        # Cap orchestrator's Task/Agent calls — their duration_s includes
        # the entire sub-agent runtime (could be 256-630s), which would
        # crowd out the actual sub-agent steps from the budget.
        if e.tool in ("Task", "Agent"):
            duration_w = min(duration_w, 3.0)
        reasoning_w = (len(e.reasoning) / 200.0) if e.reasoning else 0.0
        substantive_weights[i] = max(
            config.min_event_display, duration_w, reasoning_w,
        )

    remaining = max(0.0, agent_budget - file_io_floor_total)
    total_w = sum(substantive_weights.values())
    if total_w > 0 and remaining > 0:
        scale = remaining / total_w
        for i, w in substantive_weights.items():
            per_entry[i] = max(config.min_event_display, w * scale)
    else:
        for i in substantive_weights:
            per_entry[i] = config.min_event_display

    return TimingPlan(
        per_entry={entries[i].step: per_entry[i] for i in range(len(entries))},
        ism_block_seconds=ism_block,
        ism_step_index=ism_idx,
    )


# ---------------------------------------------------------------------------
# Renderable builders
# ---------------------------------------------------------------------------


def _truncate(text: str, n: int) -> str:
    if not text:
        return ""
    s = text.replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def _job_id_from_path(session_dir: Path) -> Optional[str]:
    """Extract job ID from the SLURM run directory name pattern."""
    # Layout: .../run_<jobid>/session_<ts>_<rand>
    for part in session_dir.parts:
        m = re.match(r"^run_(\d+)$", part)
        if m:
            return m.group(1)
    return None


def build_header(config: ReplayConfig, metadata: Dict[str, Any]) -> Panel:
    """Decorative banner — job id + node + GPU class + wall + ISM rounds.

    All fields are best-effort; missing values are quietly omitted.
    Pulls from metadata.json keys where available; falls back to the
    session_dir path for job ID.
    """
    job_id = _job_id_from_path(config.session_dir) or "n/a"
    parts: List[Tuple[str, str]] = [
        ("Job", job_id),
    ]
    for k_meta, label in [
        ("node", "Node"),
        ("gpu", "GPU"),
        ("wall", "Wall"),
        ("ism_rounds", "ISM rounds"),
        ("model", "Model"),
    ]:
        v = metadata.get(k_meta)
        if v is not None:
            parts.append((label, str(v)))

    line = Text()
    for i, (k, v) in enumerate(parts):
        if i:
            line.append(" · ", style="dim")
        line.append(f"{k}: ", style="dim")
        line.append(v, style="bold")
    return Panel(line, border_style="dim", title="[bold]AgenticCRE replay[/bold]", title_align="left")


def _entry_renderable(e: ReplayEntry, count: int = 1) -> Text:
    """One entry rendered as a Rich Text block. Multi-line; preserves
    role color + indentation. ``count`` is the multiplicity of a
    collapsed consecutive same-tool run; rendered as ``×N``.
    """
    color = ROLE_COLOR.get(e.role, "white")
    badge = ROLE_BADGE.get(e.role, e.role[:4] if e.role else "?")
    indent = " " * ROLE_INDENT.get(e.role, 0)

    block = Text()

    # Reasoning quote — show only the first sentence (or first ~140 chars)
    # so the panel doesn't drown in prose. Sub-agent reasoning often
    # spans 400+ chars; the headline sentence is the part we want on screen.
    if e.reasoning.strip():
        head = e.reasoning.strip().split(". ")[0]
        if not head.endswith("."):
            head += "."
        head = _truncate(head, 150)
        block.append(f"{indent}💭 ", style=f"italic {color}")
        block.append(f"[{badge}] ", style=f"bold {color}")
        block.append(head, style=f"italic dim {color}")
        block.append("\n")

    # Tool call line. Suppress noisy args (the long Bash command bodies
    # the user complained about); show a compact arg summary only when
    # short and informative.
    ok = "✓" if e.success else "✗"
    ok_style = "green" if e.success else "red"
    block.append(f"{indent}→ ", style=color)
    block.append(f"{e.tool}", style=f"bold {color}")
    if count > 1:
        block.append(f" ×{count}", style=f"bold {color}")
    if (
        e.args_summary
        and e.args_summary != "{}"
        and e.tool not in FILE_IO_TOOLS
        and len(e.args_summary) < 90
    ):
        block.append(f" {_truncate(e.args_summary, 60)}", style="dim")
    block.append("  ", style="")
    block.append(ok, style=ok_style)
    if e.duration_s:
        if count > 1:
            block.append(f" avg {e.duration_s/count:.1f}s", style="dim")
        else:
            block.append(f" {e.duration_s:.1f}s", style="dim")
    block.append("\n")

    # Result snippet — only for substantive (non-FILE_IO) tools, only
    # if short. Bash exit codes / multi-line errors are NOT shown.
    if (
        e.result_summary.strip()
        and e.result_summary != "{}"
        and e.tool not in FILE_IO_TOOLS
        and len(e.result_summary) < 220
    ):
        block.append(f"{indent}  ← ", style=f"dim {color}")
        block.append(_truncate(e.result_summary, 120), style="dim")
        block.append("\n")
    return block


def build_left_pane(visible: List[Tuple[ReplayEntry, int]]) -> Panel:
    """Left pane: last N visible (entry, count) pairs stacked vertically."""
    if not visible:
        body: RenderableType = Text("Waiting for events…", style="dim")
    else:
        body = Text("")
        for e, count in visible:
            body.append(_entry_renderable(e, count))
    return Panel(
        body,
        title="[bold]Agent stream[/bold]",
        title_align="left",
        border_style="dim",
    )


def build_right_pane(
    viewer: Optional[ISMViewer], ism_active: bool, qc: Optional[Dict[str, Any]],
) -> Panel:
    """Right pane: ISMViewer when active, otherwise QC HUD or hint."""
    if ism_active and viewer is not None:
        try:
            body = viewer.render()
        except Exception:
            body = Text("ISM viewer error", style="red")
        return Panel(body, title="[bold cyan]ISM optimization[/bold cyan]", border_style="cyan")
    if qc is not None:
        body = _qc_renderable(qc)
        return Panel(
            body,
            title="[bold]QC report[/bold]",
            border_style=_qc_border_style(qc.get("overall_status")),
        )
    return Panel(
        Text("(idle — ISM viewer activates when optimize_sequence runs)", style="dim"),
        title="[bold]ISM optimization[/bold]",
        border_style="dim",
    )


def _qc_border_style(status: Optional[str]) -> str:
    if status == "FAIL":
        return "red"
    if status == "WARN":
        return "yellow"
    if status == "PASS":
        return "green"
    return "dim"


def _qc_renderable(qc: Dict[str, Any]) -> RenderableType:
    status = qc.get("overall_status", "?")
    composite = qc.get("composite_score", 0.0)
    m = qc.get("metrics") or {}

    tbl = Table.grid(padding=(0, 1))
    tbl.add_column(style="dim", justify="right")
    tbl.add_column(style="bold")
    tbl.add_row("status", str(status))
    tbl.add_row("composite", f"{composite:.3f}")
    if m.get("log_gap") is not None:
        tbl.add_row("log_gap", f"{m['log_gap']:.3f}")
    if m.get("target_mean") is not None:
        tbl.add_row("target", f"{m['target_mean']:.3f}")
    if m.get("background_mean") is not None:
        tbl.add_row("background", f"{m['background_mean']:.3f}")
    if m.get("naturalness") is not None:
        tbl.add_row("naturalness", f"{m['naturalness']:.3f}")
    warnings = qc.get("warnings") or []
    if warnings:
        tbl.add_row("warnings", f"{len(warnings)}")
    return tbl


def build_footer(
    qc: Optional[Dict[str, Any]], current_step: int, total_steps: int,
) -> Panel:
    """Bottom bar: progress + QC headline."""
    parts = Text()
    parts.append(f"step {current_step}/{total_steps}", style="dim")
    if qc is not None:
        parts.append("  ·  ", style="dim")
        parts.append(f"QC ", style="dim")
        status = qc.get("overall_status", "?")
        parts.append(
            status,
            style="bold " + {"PASS": "green", "WARN": "yellow", "FAIL": "red"}.get(status, "white"),
        )
        m = qc.get("metrics") or {}
        if m.get("log_gap") is not None:
            parts.append(f"  log_gap={m['log_gap']:.3f}", style="dim")
        if m.get("naturalness") is not None:
            parts.append(f"  natural={m['naturalness']:.3f}", style="dim")
        composite = qc.get("composite_score")
        if composite is not None:
            parts.append(f"  composite={composite:.3f}", style="dim")
    return Panel(parts, border_style="dim")


def _build_layout(
    header: Panel, left: Panel, right: Panel, footer: Panel,
) -> Layout:
    layout = Layout()
    layout.split_column(
        Layout(header, size=3, name="header"),
        Layout(name="body", ratio=1),
        Layout(footer, size=3, name="footer"),
    )
    layout["body"].split_row(
        Layout(left, ratio=2, name="left"),
        Layout(right, ratio=1, name="right"),
    )
    return layout


# ---------------------------------------------------------------------------
# Replay driver
# ---------------------------------------------------------------------------


def _make_intro_card(config: ReplayConfig, metadata: Dict[str, Any]) -> Panel:
    """Pre-run banner: prompt + setup."""
    job_id = _job_id_from_path(config.session_dir) or "n/a"
    goal = metadata.get("goal", "(unknown prompt)")
    organism = metadata.get("organism", "zebrafish")

    body = Text()
    body.append("USER PROMPT\n", style="bold")
    body.append(_truncate(goal, 360) + "\n\n", style="white")
    body.append("RUN CONTEXT\n", style="bold dim")
    body.append(f"  job {job_id} · organism {organism} · M6 role-based pipeline\n", style="dim")

    return Panel(
        body,
        title="[bold]AgenticCRE replay[/bold] — session_dir " + str(config.session_dir.name),
        border_style="cyan",
        padding=(1, 2),
    )


def _load_candidate_predictions(session_dir: Path) -> List[Dict[str, Any]]:
    """Read candidate_predictions.json → list of candidate dicts.
    Each entry has at least: gene, source, target_score, background_mean,
    log_gap, sequence.
    """
    path = session_dir / "candidate_predictions.json"
    if not path.exists():
        return []
    try:
        d = json.loads(path.read_text())
    except json.JSONDecodeError:
        return []
    cands = d.get("candidates") or d.get("predictions") or []
    return list(cands) if isinstance(cands, list) else []


def _load_interpretation_report(session_dir: Path) -> Dict[str, Any]:
    path = session_dir / "interpretation_report.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return {}


def _top_motifs_from_hits(motif_hits: List[Dict[str, Any]], n: int = 4) -> List[str]:
    """Dedup motif hits by tf_name, preserve first-occurrence order."""
    seen: set = set()
    out: List[str] = []
    for h in motif_hits or []:
        tf = h.get("tf_name") or h.get("motif_id") or ""
        if tf and tf not in seen:
            seen.add(tf)
            out.append(tf)
        if len(out) >= n:
            break
    return out


def _build_top5_table(
    candidate_preds: List[Dict[str, Any]], ism_record: Optional[Dict[str, Any]],
) -> Table:
    """Top-5 endogenous candidates (by log_gap desc) + the ISM-optimized
    winner pinned as the highlighted final row."""
    tbl = Table(title=None, expand=True, show_lines=False, padding=(0, 1))
    tbl.add_column("#", style="dim", justify="right", no_wrap=True)
    tbl.add_column("Label", style="bold", no_wrap=True)
    tbl.add_column("Source", style="dim", no_wrap=True)
    tbl.add_column("log_gap", justify="right", no_wrap=True)
    tbl.add_column("target", justify="right", style="dim", no_wrap=True)
    tbl.add_column("bg", justify="right", style="dim", no_wrap=True)
    tbl.add_column("top motifs", style="dim")

    # Top-5 endogenous
    ranked = sorted(
        candidate_preds,
        key=lambda c: (c.get("log_gap") if c.get("log_gap") is not None else -999.0),
        reverse=True,
    )[:5]
    for i, c in enumerate(ranked, start=1):
        log_gap = c.get("log_gap")
        log_gap_s = f"{log_gap:+.3f}" if isinstance(log_gap, (int, float)) else "—"
        tgt = c.get("target_score")
        tgt_s = f"{tgt:.3f}" if isinstance(tgt, (int, float)) else "—"
        bg = c.get("background_mean")
        bg_s = f"{bg:.3f}" if isinstance(bg, (int, float)) else "—"
        tbl.add_row(
            str(i),
            _truncate(str(c.get("gene") or "?"), 22),
            _truncate(str(c.get("source") or ""), 14),
            log_gap_s,
            tgt_s,
            bg_s,
            "(not scanned)",
        )

    # ISM-optimized winner — highlighted row
    if ism_record is not None:
        log_gap = ism_record.get("log_gap")
        log_gap_s = f"{log_gap:+.3f}" if isinstance(log_gap, (int, float)) else "—"
        tgt = ism_record.get("predicted_target_score")
        tgt_s = f"{tgt:.3f}" if isinstance(tgt, (int, float)) else "—"
        bg = ism_record.get("predicted_background_mean")
        bg_s = f"{bg:.3f}" if isinstance(bg, (int, float)) else "—"
        motifs = _top_motifs_from_hits(ism_record.get("motif_hits") or [])
        motif_s = ", ".join(motifs) if motifs else "(no hits)"
        tbl.add_row(
            "★",
            "[bold green]ISM optimized[/bold green]",
            "[bold green]de novo[/bold green]",
            f"[bold]{log_gap_s}[/bold]",
            f"[bold]{tgt_s}[/bold]",
            f"[bold]{bg_s}[/bold]",
            f"[bold]{motif_s}[/bold]",
        )
    return tbl


def _make_outro_card(
    master_report: str,
    qc: Optional[Dict[str, Any]],
    candidate_preds: List[Dict[str, Any]],
    interpretation: Dict[str, Any],
) -> Panel:
    """Rich post-run closing: top-5 endogenous candidates table + the
    ISM-optimized winner with motif profile + QC headline.

    Layout:

        ╭── Run complete ────────────────────────────────────────╮
        │ Top candidate sequences (sorted by log_gap)            │
        │ #  Label          Source       log_gap  T     bg  …    │
        │ 1  gfap           tss_proximal -0.284  0.082 0.080 …   │
        │ ...                                                    │
        │ ★  ISM optimized  de novo     +1.086  1.515 0.445 MyoD │
        │                                                        │
        │ QC: WARN  composite=0.721  naturalness=0.923           │
        │ ▶ Final 200bp sequence: ATAGAGAG...AAGCCAAG            │
        ╰────────────────────────────────────────────────────────╯
    """
    ism_record: Optional[Dict[str, Any]] = None
    per_seq = interpretation.get("per_sequence") if interpretation else None
    if per_seq:
        ism_record = per_seq[0]   # first (and usually only) sequence is the ISM winner

    body: List[RenderableType] = []
    body.append(Text("Top candidate sequences (sorted by log_gap)", style="bold"))
    body.append(_build_top5_table(candidate_preds, ism_record))

    # QC + designed sequence preview
    qc_line = Text()
    if qc is not None:
        status = qc.get("overall_status", "?")
        composite = qc.get("composite_score", 0.0)
        nat = (qc.get("metrics") or {}).get("naturalness")
        qc_line.append(
            f"\nQC: {status}",
            style="bold "
            + {"PASS": "green", "WARN": "yellow", "FAIL": "red"}.get(status, "white"),
        )
        qc_line.append(f"  composite={composite:.3f}", style="dim")
        if isinstance(nat, (int, float)):
            qc_line.append(f"  naturalness={nat:.3f}", style="dim")
        for w in (qc.get("warnings") or [])[:1]:
            qc_line.append(f"\n   ⚠ {_truncate(str(w), 100)}", style="yellow dim")

    body.append(qc_line)

    # Sequence preview (the actual designed 200bp)
    if ism_record and ism_record.get("sequence"):
        seq = str(ism_record["sequence"])
        seq_block = Text()
        seq_block.append("\n▶ ", style="bold green")
        seq_block.append("Designed sequence (200 bp): ", style="bold")
        # Wrap the sequence at 60 chars/line so it fits
        for i in range(0, len(seq), 60):
            seq_block.append("\n  ")
            seq_block.append(seq[i:i + 60], style="cyan")
        body.append(seq_block)

    return Panel(
        Group(*body),
        title="[bold]Run complete[/bold]",
        border_style="green",
        padding=(1, 2),
    )


def run_replay(config: ReplayConfig, console: Optional[Console] = None) -> None:
    """Main entry point. Renders the replay synchronously; the caller
    is expected to be screen-recording or be the user themselves.

    Raises FileNotFoundError if ``observation_log.jsonl`` is missing.
    Other artifacts (ISM CSV, qc_report, master_report) are optional
    and degraded gracefully.
    """
    console = console or Console()
    raw_entries = load_observation_log(config.session_dir)
    # Strip file-I/O + non-key-decision entries up-front. Everything
    # downstream (timing budget, rendering, step counter) operates on
    # the curated list — that's the honest stream of agent decisions.
    entries = filter_visible(raw_entries, config)
    # Fold runs of consecutive same-tool calls into single rows so the
    # left pane shows "predict_activity ×16" rather than 16 stacked lines.
    collapsed = collapse_consecutive_runs(entries)

    metadata = load_metadata(config.session_dir)
    qc = load_qc_report(config.session_dir)
    master = load_master_report(config.session_dir)
    candidate_preds = _load_candidate_predictions(config.session_dir)
    interpretation = _load_interpretation_report(config.session_dir)
    ism_csv = find_ism_trajectory_csv(config.session_dir)
    ism_rows = parse_ism_csv(ism_csv) if ism_csv else []
    # Timing operates on the post-collapse representative entries so
    # the budget reflects what's actually being displayed.
    timing = plan_timing([rep for rep, _ in collapsed], config)

    # Intro card (held for pause_intro)
    console.clear()
    console.print(_make_intro_card(config, metadata))
    time.sleep(config.pause_intro)
    console.clear()

    # Main animation
    header = build_header(config, metadata)
    visible: List[Tuple[ReplayEntry, int]] = []
    qc_revealed: Optional[Dict[str, Any]] = None
    ism_viewer: Optional[ISMViewer] = None
    ism_active = False

    with Live(
        _build_layout(
            header,
            build_left_pane(visible),
            build_right_pane(None, False, None),
            build_footer(None, 0, len(collapsed)),
        ),
        console=console,
        refresh_per_second=config.fps,
        screen=True,
    ) as live:
        for idx, (entry, count) in enumerate(collapsed, start=1):
            visible.append((entry, count))
            # Keep the left pane to a fixed visible window so it
            # doesn't grow unbounded (terminal would scroll).
            visible_window = visible[-12:]

            # Reveal QC HUD when compute_qc_score lands.
            if entry.tool == "compute_qc_score" and qc is not None:
                qc_revealed = qc

            # Update both panes pre-pause so the new entry shows up
            # immediately, THEN we hold for the dwell time.
            live.update(_build_layout(
                header,
                build_left_pane(visible_window),
                build_right_pane(ism_viewer, ism_active, qc_revealed),
                build_footer(qc_revealed, idx, len(collapsed)),
            ))

            # If this entry is the ISM trigger, animate the trajectory
            # in the right pane and absorb the dedicated ISM budget.
            if entry.tool == ISM_TRIGGER_TOOL and ism_csv is not None and ism_rows:
                ism_viewer = ISMViewer(
                    csv_path=str(ism_csv),
                    poll_interval=999.0,   # disabled; we drive state directly
                    console=console,
                    metric="log_gap",
                    label=(
                        f"{metadata['celltype']} ISM"
                        if metadata.get("celltype") else "ISM"
                    ),
                    compact=False,
                )
                # Inject the first row's seed sequence so the viewer
                # has an initial reference.
                if ism_rows and ism_viewer.state.initial_sequence is None:
                    seed = ism_rows[0].get("Current_Element")
                    if seed:
                        ism_viewer.state.initial_sequence = seed

                ism_active = True
                rounds = rows_to_ism_rounds(ism_rows)
                n = max(1, len(rounds))
                per_round = max(0.05, timing.ism_block_seconds / n)
                for r in rounds:
                    ism_viewer.state.rounds.append(r)
                    if r.position not in ism_viewer.state.mutated_positions:
                        ism_viewer.state.mutated_positions.add(r.position)
                    live.update(_build_layout(
                        header,
                        build_left_pane(visible_window),
                        build_right_pane(ism_viewer, True, qc_revealed),
                        build_footer(qc_revealed, idx, len(collapsed)),
                    ))
                    time.sleep(per_round)
                ism_viewer._done = True
                # Brief beat showing the converged ISM panel
                live.update(_build_layout(
                    header,
                    build_left_pane(visible_window),
                    build_right_pane(ism_viewer, True, qc_revealed),
                    build_footer(qc_revealed, idx, len(entries)),
                ))
                time.sleep(min(1.5, timing.per_entry.get(entry.step, 0.0) + 0.5))
                ism_active = False
            else:
                hold = timing.per_entry.get(entry.step, config.min_event_display)
                if hold > 0:
                    time.sleep(hold)

    # Outro card (held for pause_outro)
    console.clear()
    console.print(_make_outro_card(
        master,
        qc_revealed if qc_revealed else qc,
        candidate_preds,
        interpretation,
    ))
    time.sleep(config.pause_outro)
