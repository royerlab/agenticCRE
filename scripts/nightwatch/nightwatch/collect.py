"""Collect the board's facts from the machine. Stdlib only, no daemon.

Every source is read fresh on each sweep. A full 10-session sweep including
tmux panes, git and squeue measures well under two seconds, so nothing here
caches across calls and there is no state to go stale.

Source of truth for each field:
  ~/.claude/sessions/<pid>.json  live session registry (19 fields)
  /proc/<pid>                    liveness; `status` in the registry never expires
  tmux capture-pane              what is on the agent's screen right now
  ~/.claude/history.jsonl        the last prompt each session was given
  squeue                         SLURM jobs the agent launched
  git / gh                       branch, dirt, and the PR the work landed in
  <spine>/asks.jsonl             unanswered AskUserQuestion hook events

Never read `claude agents --json` for these. It returns 8 fields and drops
tmux, messagingSocketPath and every timestamp -- exactly the three the board
needs most. Verified 2026-08-24: registry file 19 keys, --json output 8.
"""

from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import time
from pathlib import Path

from .model import Repo, Session, SlurmJob

CLAUDE_HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))
SESSIONS_DIR = CLAUDE_HOME / "sessions"
HISTORY = CLAUDE_HOME / "history.jsonl"
SPINE = Path(os.environ.get("NIGHTWATCH_SPINE", CLAUDE_HOME / "nightwatch"))

# tmux chrome: rendered furniture that is never "what the agent is doing".
# Each alternative was taken from a real pane on this machine, not guessed.
_CHROME = re.compile(
    r"(auto mode on|esc to interrupt|shift\+tab|Jump to bottom|"
    r"for agents|shift\+click|to see all|for shortcuts|Context left|"
    r"tokens?\s*(used|left)|^\s*[⧉◯●✻✽✢·]|^\s*[─━═╌-]{6,}|"
    r"new task\?|/clear to save|Update installed|Restart to update|"
    r"^\s*✔\s|^\s*⏸|Press up to edit|^\s*/\w+\s|Approaching \w+ limit|"
    r"^\s*\d+%\s|resets? (at|in)\b|^\s*Tip:|^\s*Try\b.*\bfor\b|"
    r"^\s*[╭╰│╮╯├┤┌┐└┘]|^\s*\d+\s*(files?|lines?)\s+(changed|added)|"
    r"^\s*⏵⏵|^\s*\+\d+ more)",
    re.I,
)
# A bare prompt: the agent is parked with an empty input line.
_PROMPT_EMPTY = re.compile(r"^\s*[❯>›]\s*$")
# A prompt carrying text: the last thing the human typed, still on screen.
_PROMPT_TEXT = re.compile(r"^\s*[❯>›]\s+(?P<text>\S.*)$")

# An agent that asks in PROSE and then ends its turn goes status=idle, exactly
# like one that finished cleanly. The registry cannot tell them apart, and the
# harness never fires a tool event, so the only trace is the words on screen.
#
# Measured 2026-08-24: of seven sessions the board called PARKED, three had
# written an explicit blocking ask -- "Want me to run it?", "Still needing you,
# unchanged", "Everything now sits with you. Five open decisions" -- and the
# board reported nobody needed anything. Two of the three ask mid-message, so a
# last-line-ends-with-? test catches only one; scan a window, not one line.
#
# This is the same failure this project already recorded for its own agents:
# a sentinel keyed on a tool call is bypassed when the agent asks in prose.
_ASKS_YOU = re.compile(
    r"(\?\s*$|"
    r"\b(want me to|should i|shall i|do you want|would you like|let me know|"
    r"please confirm|your call|need(s|ing)? (you|your input|a decision)|"
    r"waiting (on|for) you|sits with you|over to you|which (one|of these)|"
    r"still unanswered|open decisions|tell me which|say the word)\b)",
    re.I,
)
# Lines that merely quote or plan a question, rather than asking one.
_NOT_A_QUESTION = re.compile(
    r"^\s*([-*+]\s+)?(TODO|FIXME|e\.g\.|i\.e\.)\b|^\s*[0-9]+\.\s*$|"
    r"^\s*(>|\||//|#)\s", re.I)
PROSE_WINDOW = 25


def _run(cmd: list[str], timeout: float = 3.0) -> str:
    """Run a command, return stdout, never raise. A probe must not break a sweep."""
    try:
        # stdin=DEVNULL, always. A probe that inherits the terminal can eat
        # the user's keystrokes -- `gh` blocking on an auth prompt is the case
        # that bites, and it looks like a hang, not a prompt.
        p = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, check=False,
            stdin=subprocess.DEVNULL,
        )
        return p.stdout
    except (subprocess.TimeoutExpired, OSError):
        return ""


def _alive(pid: int, proc_start: str | None = None) -> bool:
    """Is this pid still the process the registry recorded?

    /proc/<pid> existing is not enough: PIDs are reused, and the registry hands
    us `procStart` (field 22 of /proc/<pid>/stat, the process start time in
    clock ticks) precisely so a recycled PID does not read as a live agent.
    """
    if pid <= 0:
        return False
    stat = Path(f"/proc/{pid}/stat")
    if not stat.exists():
        return False
    if not proc_start:
        return True
    try:
        # comm can contain spaces and parens; everything after the last ')'
        # is the stable, space-separated tail.
        tail = stat.read_text().rsplit(")", 1)[1].split()
        return tail[19] == str(proc_start)      # field 22 overall
    except (OSError, IndexError, ValueError):
        return True


# --------------------------------------------------------------------------
# the registry
# --------------------------------------------------------------------------


def read_registry() -> list[Session]:
    """One Session per ~/.claude/sessions/<pid>.json.

    Every field is .get()-guarded: the records are not uniform. Measured across
    10 live files -- pid/sessionId/cwd/status/tmux present on 10, nameSince on 9,
    peerFeatures on 5, waitingFor on 2.
    """
    host = socket.gethostname()
    now_ms = time.time() * 1000
    out: list[Session] = []
    if not SESSIONS_DIR.is_dir():
        return out
    for f in sorted(SESSIONS_DIR.glob("*.json")):
        try:
            d = json.loads(f.read_text())
        except OSError:
            continue
        except ValueError:
            # The CLI writes these files live, so a read can land mid-write.
            # Dropping the row would silently remove a session from the board --
            # and if that session was the one waiting on you, silently clear the
            # alarm. Retry once, then surface it as a row we could not read.
            time.sleep(0.05)
            try:
                d = json.loads(f.read_text())
            except (OSError, ValueError):
                out.append(Session(name=f"unreadable:{f.stem}", pid=0,
                                   host=host, alive=True, status="unknown"))
                continue
        try:
            pid = int(d.get("pid") or 0)
        except (TypeError, ValueError):
            pid = 0
        raw_ms = d.get("statusUpdatedAt") or d.get("updatedAt") or 0
        try:
            status_ms = int(raw_ms)
        except (TypeError, ValueError):
            status_ms = 0
        # A missing timestamp must read as ancient, not as brand new -- otherwise
        # a registry row with no clock renders as a healthy live agent.
        age_s = (now_ms - status_ms) / 1000 if status_ms else float("inf")
        s = Session(
            name=d.get("name") or f.stem,
            pid=pid,
            session_id=d.get("sessionId") or "",
            cwd=d.get("cwd") or "",
            tmux=d.get("tmux") or "",
            status=d.get("status") or "",
            waiting_for=d.get("waitingFor") or "",
            version=d.get("version") or "",
            kind=d.get("kind") or "",
            socket=d.get("messagingSocketPath") or "",
            started_at_ms=int(d.get("startedAt") or 0),
            status_updated_ms=int(status_ms),
            # ~/.claude/sessions sits on NFS home and is keyed by bare PID with
            # no hostname field. A second login node would silently alias into
            # the same roster, so stamp the host we read it on.
            host=host,
            alive=_alive(pid, d.get("procStart")),
            status_age_s=max(0.0, age_s),
            uptime_s=max(0.0, (now_ms - (d.get("startedAt") or now_ms)) / 1000),
        )
        out.append(s)
    return out


# --------------------------------------------------------------------------
# what is on screen
# --------------------------------------------------------------------------


# Which sessions already took their task from the pane this sweep. Keyed by
# id() and cleared per call, so it never outlives one read_pane.
_from_pane: dict[int, bool] = {}


def read_pane(session: Session, lines: int = 80) -> None:
    """Fill activity / at_prompt / pane_ok from the agent's tmux pane.

    Two different facts come off one screen:
      `at_prompt`  the last line is a bare prompt, so the agent is parked
      `activity`   the last line of real output -- what it actually said
    A prompt line carrying text is the human's last instruction still on
    screen. It is fresher than history.jsonl, so it wins for `task`.
    """
    if not session.tmux:
        return
    text = _run(["tmux", "capture-pane", "-p", "-t", session.tmux], timeout=2.0)
    if not text:
        return
    session.pane_ok = True
    tail = [r.rstrip() for r in text.splitlines()[-lines:] if r.strip()]
    if not tail:
        return
    _from_pane.pop(id(session), None)
    session.at_prompt = bool(_PROMPT_EMPTY.match(tail[-1]))
    scanned = 0
    for row in reversed(tail):
        if _PROMPT_EMPTY.match(row):
            continue
        m = _PROMPT_TEXT.match(row)
        if m:
            # A typed prompt still on screen beats history.jsonl, which lags.
            # We walk the pane bottom-up, so the FIRST match is the newest;
            # without this guard the scan keeps going and ends up reporting
            # the oldest prompt on screen as the current task.
            if not _from_pane.get(id(session)):
                session.task = m.group("text").strip()[:220]
                _from_pane[id(session)] = True
            continue
        if _CHROME.search(row):
            continue
        stripped = row.strip()
        if len(stripped) < 3:
            continue
        if not session.activity:
            session.activity = stripped[:220]
        # Keep scanning past the last line: two of three real prose asks
        # measured here were mid-message, not final.
        if (not session.pane_question
                and not _NOT_A_QUESTION.match(row)
                and _ASKS_YOU.search(stripped)):
            session.pane_question = stripped[:220]
        if session.activity and session.pane_question:
            break
        if scanned >= PROSE_WINDOW:
            break
        scanned += 1


def read_last_prompts() -> dict[str, str]:
    """sessionId -> the most recent prompt that session was given.

    ~/.claude/history.jsonl is a flat cross-project log of five fields
    (display, timestamp, project, pastedContents, sessionId). sessionId is
    absent on some rows; those are skipped rather than guessed at.
    """
    out: dict[str, str] = {}
    if not HISTORY.exists():
        return out
    try:
        with HISTORY.open(errors="replace") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                sid = d.get("sessionId")
                disp = d.get("display")
                if sid and disp:
                    out[sid] = disp.strip().replace("\n", " ")[:220]
    except OSError:
        pass
    return out


# --------------------------------------------------------------------------
# the hook spine
# --------------------------------------------------------------------------


# An ask older than this is treated as an orphan, not a live question. The
# spine can leak: pressing ESC on a dialog fires PostToolUseFailure, and a
# session that dies mid-question never fires anything. Without a bound, one
# leaked record pins a session in NEEDS YOU forever.
ASK_TTL_S = 12 * 3600


def read_open_asks(ttl_s: float = ASK_TTL_S) -> dict[str, list[dict]]:
    """sessionId -> its unanswered AskUserQuestions, NEWEST FIRST.

    hook.py appends one record per PreToolUse:AskUserQuestion and one per
    matching PostToolUse or PostToolUseFailure. A tool_use_id seen only as
    `ask` is still open.

    Newest first, not oldest: the newest is what the agent is blocked on right
    now. Oldest-wins lets a single leaked record shadow every live question
    that session ever asks again.
    """
    path = SPINE / "asks.jsonl"
    if not path.exists():
        return {}
    open_by_id: dict[str, dict] = {}
    try:
        with path.open(errors="replace") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                tid = d.get("tool_use_id")
                if not tid:
                    continue
                if d.get("event") == "ask":
                    open_by_id[tid] = d
                else:
                    open_by_id.pop(tid, None)
    except OSError:
        return {}
    cutoff = time.time() - ttl_s
    by_session: dict[str, list[dict]] = {}
    for rec in open_by_id.values():
        sid = rec.get("session_id")
        if not sid or rec.get("ts", 0) < cutoff:
            continue
        by_session.setdefault(sid, []).append(rec)
    for rows in by_session.values():
        rows.sort(key=lambda r: r.get("ts", 0), reverse=True)
    return by_session


# --------------------------------------------------------------------------
# the transcript tail: unconsumed cross-session messages
# --------------------------------------------------------------------------

_PEER_FROM = re.compile(r'from-name="([^"]{1,60})"')


def transcript_path(cwd: str, session_id: str) -> Path | None:
    """Where the harness writes this session's transcript.

    ~/.claude/projects/<cwd with every non-alphanumeric replaced by '->/<sid>.jsonl
    """
    if not cwd or not session_id:
        return None
    slug = re.sub(r"[^A-Za-z0-9]", "-", cwd)
    path = CLAUDE_HOME / "projects" / slug / f"{session_id}.jsonl"
    return path if path.exists() else None


def read_peer_queue(session: Session, tail_bytes: int = 512_000) -> None:
    """Count cross-session messages enqueued for this session and never consumed.

    WHY THIS EXISTS. The registry sets status="waiting" with
    waitingFor="input needed" for more than one reason, and only one of them is
    a human. Measured 2026-08-24: of eleven live sessions, exactly one reported
    `waiting` -- and its transcript's last record was a `queue-operation`
    enqueue of a cross-session message from a peer agent, with no matching
    dequeue, written 3.6 seconds before the status flipped. Its last answer to
    an actual human had landed 37 seconds earlier. Every other session had
    enqueue and dequeue counts equal.

    Alarming on that would have woken someone at 3am for a queue stall between
    two of their own agents. So: `waiting` plus an unconsumed peer message is
    STALLED, not NEEDS YOU.
    """
    path = transcript_path(session.cwd, session.session_id)
    if path is None:
        return
    try:
        size = path.stat().st_size
        with path.open("rb") as fh:
            if size > tail_bytes:
                fh.seek(size - tail_bytes)
                fh.readline()              # discard the partial first line
            blob = fh.read().decode("utf-8", "replace")
    except OSError:
        return
    open_msgs: list[str] = []
    for line in blob.splitlines():
        if '"queue-operation"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") != "queue-operation":
            continue
        if d.get("operation") == "enqueue":
            m = _PEER_FROM.search(str(d.get("content") or ""))
            open_msgs.append(m.group(1) if m else "")
        elif open_msgs:
            open_msgs.pop(0)
    session.peer_queued = len(open_msgs)
    session.peer_from = next((x for x in open_msgs if x), "")


# --------------------------------------------------------------------------
# SLURM
# --------------------------------------------------------------------------


def read_slurm() -> list[SlurmJob]:
    """Jobs in the user's queue.

    A timed-out squeue returns "" here, which is indistinguishable from an
    empty queue -- and an empty queue silently moves an agent out of ON
    COMPUTE. The caller cannot tell, so keep the probe cheap and bounded and
    let `doctor` be the place that reports whether squeue answers at all.
    """
    out = _run(
        ["squeue", "-u", os.environ.get("USER", ""), "-h",
         "-o", "%i|%j|%T|%L|%Z"],
        timeout=3.0,
    )
    jobs: list[SlurmJob] = []
    for line in out.splitlines():
        parts = line.split("|")
        if len(parts) < 5:
            continue
        jobs.append(SlurmJob(job_id=parts[0].strip(), name=parts[1].strip(),
                             state=parts[2].strip(), time_left=parts[3].strip(),
                             work_dir=parts[4].strip()))
    return jobs


def attribute_jobs(sessions: list[Session], jobs: list[SlurmJob]) -> None:
    """Attach each SLURM job to the session most likely to have launched it.

    Two joins, in order. WORK_DIR is tried first because it is exact when it
    works, but it usually does not: a job submitted from a worktree records the
    submit directory, and agents submit from the main checkout. Fall back to
    matching the declared job name against the session or worktree name.
    """
    # A cwd shared by several sessions identifies none of them. Handing every
    # job submitted from the main checkout to whichever session happened to be
    # read first is worse than leaving it unattributed, because the card then
    # states a false fact about who is on compute.
    from collections import Counter
    counts = Counter(s.cwd for s in sessions if s.cwd)
    by_cwd: dict[str, Session] = {}
    for s in sessions:
        if s.cwd and counts[s.cwd] == 1:
            by_cwd[s.cwd] = s
    for j in jobs:
        owner = by_cwd.get(j.work_dir)
        if owner is None:
            # Require the session token to sit on a word boundary in the job
            # name. A bare substring test matches far too much: "mhb" inside
            # "mhb-demo" is intended, but "eval" inside "reevaluate" is not,
            # and the longest-wins tiebreak then states it with confidence.
            jname = j.name.lower()
            best, best_len = None, 0
            for s in sessions:
                for token in (s.name, Path(s.cwd).name if s.cwd else ""):
                    t = (token or "").lower()
                    if len(t) < 4:
                        continue
                    if re.search(r"(?:^|[^a-z0-9])" + re.escape(t) + r"(?:[^a-z0-9]|$)",
                                 jname) and len(t) > best_len:
                        best, best_len = s, len(t)
            owner = best
        if owner is not None:
            owner.jobs.append(j)


# --------------------------------------------------------------------------
# git and GitHub
# --------------------------------------------------------------------------


def read_repo(cwd: str, with_pr: bool = False) -> Repo:
    r = Repo(worktree=cwd)
    if not cwd or not Path(cwd).is_dir():
        return r
    def git(*args: str, timeout: float = 3.0) -> str:
        # --no-optional-locks: `git status` is NOT read-only. It refreshes the
        # index stat cache and writes it back, which means it takes
        # .git/index.lock. _run kills on timeout (SIGKILL, no cleanup), so a
        # probe that times out mid-refresh leaves a zero-byte index.lock behind
        # and every later commit in that repo fails with "Unable to create
        # '.git/index.lock': File exists" until a human removes it by hand.
        #
        # Observed twice in agenticCRE (2026-08-25 14:13, 2026-08-27 11:39):
        # 0 bytes, no holding process, main worktree only (worktrees keep their
        # own index under .git/worktrees/<name>/). A 1651-file repo on shared
        # NFS routinely exceeds the 3 s budget.
        #
        # The flag tells git to skip that optional write, so the probe cannot
        # damage the repo it is observing. Keep it: a monitor must not corrupt
        # the state it monitors, and _run's "never raise" contract protects the
        # sweep while displacing the failure onto whoever commits next.
        return _run(
            ["git", "--no-optional-locks", "-C", cwd, *args], timeout=timeout
        ).strip()

    r.branch = git("rev-parse", "--abbrev-ref", "HEAD")
    porcelain = git("status", "--porcelain")
    r.dirty = len([x for x in porcelain.splitlines() if x.strip()])
    counts = git("rev-list", "--left-right", "--count", "@{upstream}...HEAD")
    if counts:
        parts = counts.split()
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            r.behind, r.ahead = int(parts[0]), int(parts[1])
    ts = git("log", "-1", "--format=%ct")
    if ts.isdigit():
        r.last_commit_age_s = time.time() - int(ts)
    if with_pr and r.branch and r.branch != "HEAD":
        out = _run(
            ["gh", "pr", "list", "--head", r.branch, "--state", "all",
             "--limit", "1", "--json", "number,state,url,statusCheckRollup"],
            timeout=8.0,
        )
        try:
            rows = json.loads(out) if out.strip() else []
        except ValueError:
            rows = []
        if rows:
            pr = rows[0]
            r.pr_number = pr.get("number")
            r.pr_state = pr.get("state") or ""
            r.pr_url = pr.get("url") or ""
            roll = pr.get("statusCheckRollup") or []
            states = {c.get("conclusion") or c.get("state") for c in roll}
            if {"FAILURE", "ERROR", "TIMED_OUT"} & states:
                r.pr_checks = "FAILING"
            elif states and states <= {"SUCCESS", "NEUTRAL", "SKIPPED", "COMPLETED"}:
                r.pr_checks = "PASSING"
            elif states:
                r.pr_checks = "PENDING"
    return r
