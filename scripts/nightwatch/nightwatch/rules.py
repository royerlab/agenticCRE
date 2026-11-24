"""The lane rules. A pure function of one Session, so it tests without a live agent.

WHY THERE IS NO TRANSCRIPT SCAN HERE
------------------------------------
An obvious-looking detector is "scan the session transcript for an
AskUserQuestion tool_use block with no matching tool_result". It does not work.
Measured on this machine 2026-08-24: 111 AskUserQuestion tool_use blocks across
22 transcripts, 0 of them unmatched, while a dialog was visibly on screen in the
agent-watcher pane whose transcript had not been appended to for 35 minutes.
The harness writes the transcript when the question is ANSWERED, not when it is
ASKED. A detector built on it passes every test and never fires at 3am.

The two detectors that do work:
  1. The registry's own `status` field. The harness sets it to "waiting" and
     sets waitingFor="input needed". This is the same signal `claude agents`
     renders in its "Needs input" column.
  2. A PreToolUse:AskUserQuestion hook event with no matching PostToolUse on the
     same tool_use_id. The hook fires at ASK time. This one also carries
     agent_id, so it attributes to a subagent, which the registry cannot do.

Detector 2 only sees questions asked after the hook is installed. Detector 1
works retroactively but is session-level only. The board uses both: 1 as the
floor, 2 to add the question text and subagent attribution.
"""

from __future__ import annotations

# The harness's own staleness model, lifted from the CLI binary:
#   let r = e.tempo === "active" ? 1 : 5
#   i = Date.now() - Date.parse(e.updatedAt)
#   i < r*3*60000  -> "flowing";  i < r*15*60000 -> "slowing";  else "stuck"
# We match it so the board and `claude agents` never disagree about staleness.
FLOWING_S = 3 * 60
SLOWING_S = 15 * 60
INACTIVE_MULTIPLIER = 5

# SLURM states that mean the session is legitimately parked behind compute.
LIVE_JOB_STATES = ("RUNNING", "PENDING", "CONFIGURING", "COMPLETING", "RESIZING")


def tempo(status_age_s: float, status: str) -> str:
    """flowing | slowing | stuck, on the harness's own thresholds.

    A session whose status is not `busy` gets the 5x-slacker inactive bands,
    because an idle session has no reason to touch its registry file.
    """
    mult = 1 if status == "busy" else INACTIVE_MULTIPLIER
    if status_age_s < mult * FLOWING_S:
        return "flowing"
    if status_age_s < mult * SLOWING_S:
        return "slowing"
    return "stuck"


def live_jobs(session) -> list:
    return [j for j in (session.jobs or []) if j.state in LIVE_JOB_STATES]


def lane(session) -> tuple[str, list[str]]:
    """Return (lane, reasons). Ordered, first match wins.

    Each rule is an if-and-only-if, because matching it implicitly negates
    every rule above it. Do not reorder without reading the comments: the order
    encodes which signal is allowed to raise an alarm, and two of these rules
    exist only because the obvious version of this function was measured wrong
    in both directions on 2026-08-24.
    """
    reasons: list[str] = []

    # 1. The process is gone. Nothing below this can be trusted, because
    #    `status` in the registry never expires -- a dead session goes on
    #    advertising whatever it last wrote.
    if not session.alive:
        return "GONE", ["pid_dead"]

    # 2. An unanswered AskUserQuestion from the hook spine. Strongest signal:
    #    it carries the question text and, for a subagent, the agent_id.
    #    Suppressed when the harness itself says the session is busy -- the
    #    spine leaks (ESC on a dialog fires PostToolUseFailure, a session that
    #    dies mid-question fires nothing), and a leaked record must not outrank
    #    live evidence that the agent is working.
    if session.open_asks and session.status != "busy":
        reasons.append("open_ask")
        if len(session.open_asks) > 1:
            reasons.append(f"{len(session.open_asks)}_open_asks")
        return "NEEDS YOU", reasons

    # 3. The harness says it is waiting -- but `waiting` has more than one
    #    cause, and only one of them is you.
    if session.status == "waiting":
        # 3a. FALSE POSITIVE GUARD. A cross-session message enqueued and never
        #     consumed sets exactly the same registry state as a human
        #     question. Measured: of eleven live sessions, the only one
        #     reporting `waiting` was wedged on a peer message from another of
        #     the user's own agents, 3.6s before the flag flipped, with its
        #     last human answer 37s earlier. Every other session had enqueue
        #     and dequeue counts equal. Alarming on that is crying wolf.
        if session.peer_queued:
            r = ["unconsumed_peer_message"]
            if session.peer_from:
                r.append(f"from_{session.peer_from}")
            return "STALLED", r
        reasons.append("registry_waiting")
        if session.waiting_for:
            reasons.append(session.waiting_for.replace(" ", "_"))
        return "NEEDS YOU", reasons

    # 4. Actively working. Split on staleness: a session that claims `busy` but
    #    has not touched its registry file in 15 minutes is an anomaly worth
    #    seeing, not a healthy worker.
    if session.status == "busy":
        if session.tempo == "stuck":
            return "WORKING", ["busy_but_stale"]
        return "WORKING", ["busy"]

    # 5. FALSE NEGATIVE GUARD. An agent that asks in PROSE and ends its turn
    #    goes status=idle, exactly like one that finished cleanly. No tool
    #    event fires and the registry cannot tell them apart, so the only trace
    #    is the words left on screen. Measured: three of the seven sessions
    #    this board called PARKED had written an explicit blocking ask.
    #    Checked here, after `busy`, so a mid-render question does not fire.
    if session.pane_question:
        return "NEEDS YOU", ["prose_question"]

    # 6. Idle, but a SLURM job it launched is still on the cluster. The honest
    #    reading of a six-hour Decima run: the agent has nothing to do and
    #    should not be nudged.
    jobs = live_jobs(session)
    if jobs:
        return "ON COMPUTE", [f"{len(jobs)}_live_jobs"]

    # 7. Idle and recent. Finished its turn; you can pick it up.
    if session.tempo in ("flowing", "slowing"):
        return "IDLE", ["idle_recent"]

    # 8. Idle and old. Alive, but nobody has spoken to it in over an hour.
    return "PARKED", ["idle_stale"]


def badges(session) -> list[str]:
    """Non-alarming annotations. A badge can appear on a card in any lane."""
    out: list[str] = []
    jobs = live_jobs(session)
    if jobs:
        running = sum(1 for j in jobs if j.state == "RUNNING")
        pending = len(jobs) - running
        if running:
            out.append(f"{running} running")
        if pending:
            out.append(f"{pending} queued")
    r = session.repo
    if r.pr_number:
        label = f"PR #{r.pr_number}"
        if r.pr_state and r.pr_state != "OPEN":
            label += f" {r.pr_state.lower()}"
        out.append(label)
    if r.pr_checks in ("FAILING", "ERROR"):
        out.append("checks failing")
    # On a checkout shared by several sessions these counts are true of the
    # tree and false of the agent, so they are not the agent's badge.
    if not r.shared_tree:
        if r.dirty:
            out.append(f"{r.dirty} dirty")
        if r.ahead:
            out.append(f"{r.ahead} unpushed")
    if session.status == "busy" and session.tempo == "stuck":
        out.append("no update 15m+")
    if session.peer_queued:
        who = f" from {session.peer_from}" if session.peer_from else ""
        out.append(f"{session.peer_queued} peer msg queued{who}")
    return out


def attach_command(session, inside_tmux: bool) -> str:
    """The literal shell command that puts the human in front of this agent.

    Printed on every card so it also works pasted from a phone or a dead TUI.
    tmux here is 2.7, so `display-popup` (3.2+) is not an option.
    """
    if session.tmux:
        target, _, pane = session.tmux.partition(".")
        tmux_session = target.split(":")[0]
        verb = "switch-client" if inside_tmux else "attach-session"
        sel = f" \\; select-pane -t {session.tmux}" if pane else ""
        return f"tmux {verb} -t {tmux_session}{sel}"
    if not session.alive and session.session_id:
        # Only offer --resume once the pid is confirmed dead. Two concurrent
        # resumes both succeed and fork the transcript's parentUuid DAG.
        return f"claude --resume {session.session_id}"
    return "claude agents"


def decide(session, inside_tmux: bool = False):
    """Fill lane, reasons, badges and attach on a Session, in place."""
    session.tempo = tempo(session.status_age_s, session.status)
    session.lane, session.reasons = lane(session)
    session.badges = badges(session)
    session.attach = attach_command(session, inside_tmux)
    return session
