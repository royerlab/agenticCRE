"""Golden tests for the lane rules.

Every fixture below is a state measured on login-02 on 2026-08-24, not a state
imagined. Mutate any one of them and the matching assertion must go red — a
NEEDS YOU rule that cannot fail is not a detector.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nightwatch import rules                                  # noqa: E402
from nightwatch.model import Repo, Session, SlurmJob          # noqa: E402

MIN = 60.0
HOUR = 3600.0


def sess(**kw) -> Session:
    base = dict(name="x", pid=1, session_id="s", cwd="/w", tmux="win:@1.%1",
                status="idle", alive=True, status_age_s=10.0)
    base.update(kw)
    s = Session(**base)
    s.tempo = rules.tempo(s.status_age_s, s.status)
    return s


# --------------------------------------------------------------------------
# tempo — the harness's own 3/15-minute bands, x5 when the session is not busy
# --------------------------------------------------------------------------

@pytest.mark.parametrize("age,status,want", [
    (10.0, "busy", "flowing"),
    (2 * MIN + 59, "busy", "flowing"),
    (3 * MIN + 1, "busy", "slowing"),
    (14 * MIN, "busy", "slowing"),
    (16 * MIN, "busy", "stuck"),
    # inactive gets the 5x bands: flowing under 15 min, slowing under 75
    (14 * MIN, "idle", "flowing"),
    (16 * MIN, "idle", "slowing"),
    (74 * MIN, "idle", "slowing"),
    (76 * MIN, "idle", "stuck"),
])
def test_tempo_bands(age, status, want):
    assert rules.tempo(age, status) == want


# --------------------------------------------------------------------------
# lanes — the three states measured live, plus the edges around them
# --------------------------------------------------------------------------

def test_registry_waiting_with_no_peer_backlog_is_the_alarm():
    s = sess(status="waiting", waiting_for="input needed", status_age_s=19 * HOUR)
    lane, reasons = rules.lane(s)
    assert lane == "NEEDS YOU"
    assert "registry_waiting" in reasons
    assert "input_needed" in reasons


def test_a_peer_message_stall_is_not_an_alarm():
    """THE FALSE POSITIVE. Measured 2026-08-24 on notochord-design-v1: the only
    session of eleven reporting status=waiting was wedged on a cross-session
    message from SI-figures -- one `queue-operation` enqueue with no dequeue,
    3.6s before the flag flipped, its last human answer 37s earlier. Every
    other session had enqueue == dequeue. Alarming on that wakes someone at
    3am for a queue stall between two of their own agents."""
    s = sess(name="notochord-design-v1", status="waiting",
             waiting_for="input needed", status_age_s=19 * HOUR,
             peer_queued=1, peer_from="SI-figures")
    lane, reasons = rules.lane(s)
    assert lane == "STALLED"
    assert "unconsumed_peer_message" in reasons
    assert "from_SI-figures" in reasons
    assert lane not in rules_alarm_lanes()


def test_a_prose_question_from_an_idle_agent_is_an_alarm():
    """THE FALSE NEGATIVE. An agent that asks in prose and ends its turn goes
    status=idle, indistinguishable from one that finished. Measured: three of
    the seven sessions this board called PARKED had written an explicit
    blocking ask, and the board reported nobody needed anything."""
    s = sess(status="idle", status_age_s=3 * 86400,
             pane_question="Still needing you: which tube is arm 8?")
    assert rules.lane(s) == ("NEEDS YOU", ["prose_question"])


def test_a_prose_question_does_not_fire_mid_turn():
    """A question rendered while Claude is still typing is not a block."""
    s = sess(status="busy", status_age_s=30,
             pane_question="Should I use the pIGLET scaffold?")
    assert rules.lane(s)[0] == "WORKING"


def test_a_stale_open_ask_does_not_outrank_a_live_busy_status():
    """The spine leaks: ESC fires PostToolUseFailure, and a session that dies
    mid-question fires nothing. A leaked record must not beat live evidence."""
    s = sess(status="busy", status_age_s=20,
             open_asks=[{"question": "orphan", "tool_use_id": "t"}])
    assert rules.lane(s)[0] == "WORKING"


def test_several_open_asks_are_counted():
    s = sess(status="idle", open_asks=[{"question": "new"}, {"question": "old"}])
    lane, reasons = rules.lane(s)
    assert lane == "NEEDS YOU"
    assert "2_open_asks" in reasons


def rules_alarm_lanes():
    from nightwatch.model import ALARM_LANES
    return ALARM_LANES


def test_waiting_beats_a_running_gpu_job():
    """A session at a prompt is not running anything in-band. A detached job
    is no reason to stay quiet about a question."""
    s = sess(status="waiting", waiting_for="input needed",
             jobs=[SlurmJob(job_id="1", state="RUNNING")])
    assert rules.lane(s)[0] == "NEEDS YOU"


def test_a_compute_job_does_not_silence_a_prose_question():
    s = sess(status="idle", status_age_s=2 * HOUR,
             pane_question="Want me to run the sweep?",
             jobs=[SlurmJob(job_id="1", state="RUNNING")])
    assert rules.lane(s)[0] == "NEEDS YOU"


def test_open_ask_outranks_everything_but_death():
    s = sess(status="idle", status_age_s=5 * 86400,
             open_asks=[{"question": "AT1 or AT2?", "tool_use_id": "t1"}])
    lane, reasons = rules.lane(s)
    assert lane == "NEEDS YOU"
    assert reasons == ["open_ask"]


def test_dead_pid_outranks_an_open_ask():
    """status never expires, so a dead session goes on advertising its last
    state. Liveness has to be checked before anything reads status."""
    s = sess(alive=False, status="waiting", waiting_for="input needed",
             open_asks=[{"question": "?", "tool_use_id": "t"}])
    assert rules.lane(s) == ("GONE", ["pid_dead"])


def test_busy_and_fresh_is_working():
    s = sess(name="agenticcre-71", status="busy", status_age_s=2 * MIN)
    assert rules.lane(s) == ("WORKING", ["busy"])


def test_busy_but_stale_is_still_working_and_says_so():
    """A session claiming busy with no update in 15 minutes is an anomaly, but
    it is not a question. It must not steal the alarm lane."""
    s = sess(status="busy", status_age_s=40 * MIN)
    lane, reasons = rules.lane(s)
    assert lane == "WORKING"
    assert reasons == ["busy_but_stale"]
    assert "no update 15m+" in rules.badges(s)


def test_idle_with_a_live_job_is_on_compute():
    s = sess(status="idle", status_age_s=2 * HOUR,
             jobs=[SlurmJob(job_id="1", state="RUNNING"),
                   SlurmJob(job_id="2", state="PENDING")])
    assert rules.lane(s) == ("ON COMPUTE", ["2_live_jobs"])


def test_a_finished_job_does_not_hold_a_card_on_compute():
    s = sess(status="idle", status_age_s=2 * HOUR,
             jobs=[SlurmJob(job_id="1", state="COMPLETED")])
    assert rules.lane(s)[0] == "PARKED"


def test_idle_and_recent_is_idle_not_parked():
    s = sess(status="idle", status_age_s=20 * MIN)
    assert rules.lane(s) == ("IDLE", ["idle_recent"])


def test_idle_and_old_is_parked():
    """mhb, measured: idle on a 5.2-day-old timestamp, pid alive. It must not
    render as healthy-idle."""
    s = sess(name="mhb", status="idle", status_age_s=5.2 * 86400)
    assert rules.lane(s) == ("PARKED", ["idle_stale"])


# --------------------------------------------------------------------------
# badges
# --------------------------------------------------------------------------

def test_a_shared_checkout_does_not_badge_its_dirt_onto_one_agent():
    """Ten sessions in one worktree all showed "7 dirty". True of the tree,
    false of the agent."""
    s = sess(repo=Repo(dirty=7, ahead=2, shared_tree=True))
    b = rules.badges(s)
    assert "7 dirty" not in b and "2 unpushed" not in b


def test_a_peer_stall_is_badged_so_the_card_explains_itself():
    s = sess(status="waiting", peer_queued=2, peer_from="SI-figures")
    assert "2 peer msg queued from SI-figures" in rules.badges(s)


def test_badges_report_jobs_prs_and_dirt():
    s = sess(jobs=[SlurmJob(job_id="1", state="RUNNING"),
                   SlurmJob(job_id="2", state="PENDING")],
             repo=Repo(pr_number=42, pr_state="OPEN", pr_checks="FAILING",
                       dirty=3, ahead=2))
    b = rules.badges(s)
    assert "1 running" in b and "1 queued" in b
    assert "PR #42" in b and "checks failing" in b
    assert "3 dirty" in b and "2 unpushed" in b


def test_no_badges_on_a_clean_quiet_session():
    assert rules.badges(sess()) == []


# --------------------------------------------------------------------------
# attach
# --------------------------------------------------------------------------

def test_attach_switches_inside_tmux_and_attaches_outside():
    s = sess(tmux="agent-notochord:@58.%58")
    assert rules.attach_command(s, inside_tmux=True).startswith(
        "tmux switch-client -t agent-notochord")
    assert rules.attach_command(s, inside_tmux=False).startswith(
        "tmux attach-session -t agent-notochord")
    assert "select-pane -t agent-notochord:@58.%58" in \
        rules.attach_command(s, inside_tmux=True)


def test_resume_is_offered_only_for_a_dead_session():
    """Two concurrent --resume processes both succeed and fork the transcript's
    parentUuid DAG. Never offer it while the pid is alive."""
    dead = sess(tmux="", alive=False, session_id="abc123")
    assert rules.attach_command(dead, inside_tmux=False) == "claude --resume abc123"
    live = sess(tmux="", alive=True, session_id="abc123")
    assert "--resume" not in rules.attach_command(live, inside_tmux=False)


def test_a_session_with_no_pane_falls_back_to_the_builtin_board():
    s = sess(tmux="", alive=True, session_id="")
    assert rules.attach_command(s, inside_tmux=False) == "claude agents"


# --------------------------------------------------------------------------
# decide() writes every derived field
# --------------------------------------------------------------------------

def test_decide_fills_the_card():
    s = sess(status="waiting", waiting_for="input needed", status_age_s=90 * MIN)
    rules.decide(s, inside_tmux=False)
    assert s.lane == "NEEDS YOU"
    assert s.tempo == "stuck"
    assert s.attach.startswith("tmux attach-session")
    assert isinstance(s.badges, list)
