"""Data model for night watch.

One dataclass per row of the board. Everything here is plain data: the
collector fills it, `rules.lane()` reads it, the renderer prints it. No
module in this package holds state between calls.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


# The board's columns, in display order. `rules.lane()` returns one of these.
LANES = ("NEEDS YOU", "STALLED", "WORKING", "ON COMPUTE", "IDLE", "PARKED", "GONE")

# Lanes that mean "this agent cannot make progress without you".
# STALLED is deliberately NOT here: a session wedged on an unconsumed peer
# message is stuck, but it is not asking you anything, and an alarm you learn
# to dismiss is worse than no alarm.
ALARM_LANES = ("NEEDS YOU",)


@dataclass
class SlurmJob:
    """One SLURM job attributed to a session."""

    job_id: str = ""
    name: str = ""
    state: str = ""
    time_left: str = ""
    work_dir: str = ""


@dataclass
class Repo:
    """Git facts about the directory a session runs in."""

    worktree: str = ""
    branch: str = ""
    dirty: int = 0
    ahead: int = 0
    behind: int = 0
    last_commit_age_s: float | None = None
    pr_number: int | None = None
    pr_state: str = ""
    pr_checks: str = ""
    pr_url: str = ""
    # True when more than one live session runs from this directory, so its
    # dirt and unpushed counts describe the tree, not any one agent.
    shared_tree: bool = False


@dataclass
class Session:
    """One live Claude Code session, as the board sees it.

    Fields up to `socket` come straight from ~/.claude/sessions/<pid>.json.
    Everything after is derived by the collector or the rules.
    """

    # --- straight from the registry file ---
    name: str = ""
    pid: int = 0
    session_id: str = ""
    cwd: str = ""
    tmux: str = ""
    status: str = ""            # busy | idle | waiting
    waiting_for: str = ""       # "input needed", when the harness sets it
    version: str = ""
    kind: str = ""
    socket: str = ""
    started_at_ms: int = 0
    status_updated_ms: int = 0

    # --- derived by the collector ---
    host: str = ""
    alive: bool = True
    status_age_s: float = 0.0
    uptime_s: float = 0.0
    tempo: str = ""             # flowing | slowing | stuck
    task: str = ""              # the last prompt this session was given
    activity: str = ""          # the last meaningful line on its tmux pane
    pane_ok: bool = False       # tmux capture-pane succeeded
    at_prompt: bool = False     # the pane ends at an empty input prompt
    open_asks: list[dict[str, Any]] = field(default_factory=list)  # unanswered AskUserQuestion, newest first
    pane_question: str = ""     # a question the agent wrote as prose and then stopped
    peer_queued: int = 0        # cross-session messages enqueued and never consumed
    peer_from: str = ""         # who sent the oldest unconsumed one
    jobs: list[SlurmJob] = field(default_factory=list)
    repo: Repo = field(default_factory=Repo)

    # --- decided by rules.py ---
    lane: str = ""
    reasons: list[str] = field(default_factory=list)
    badges: list[str] = field(default_factory=list)
    attach: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
