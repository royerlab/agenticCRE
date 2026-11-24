"""Golden tests for the work-item stage rules.

The board in test_rules.py answers "what is each agent doing". This one answers
"where is each piece of work", which is the axis Loic Royer's luxar board is
built around. Same discipline: a pure function, fixtures taken from states
measured on royerlab/agenticCRE and royerlab/luxar on 2026-08-25.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from nightwatch import pipeline as P            # noqa: E402
from nightwatch.pipeline import WorkItem        # noqa: E402


def item(**kw) -> WorkItem:
    w = WorkItem(**kw)
    w.on_hold = bool(P.HOLD_LABELS & set(w.labels))
    return w


# --------------------------------------------------------------------------
# stages
# --------------------------------------------------------------------------

def test_an_open_clean_pr_is_the_humans_move():
    w = item(key="pr#280", pr=280, pr_state="OPEN", checks="PASSING")
    stage, why = P.stage(w)
    assert stage == "NEEDS REVIEW"
    assert "awaiting_review" in why


def test_an_approved_pr_still_needs_the_human_to_merge():
    w = item(pr=1, pr_state="OPEN", review="APPROVED", checks="PASSING")
    stage, why = P.stage(w)
    assert stage == "NEEDS REVIEW"
    assert "approved" in why


def test_failing_checks_send_it_back_to_the_agent():
    """Measured: pr#280 is OPEN with claude-review failing. The next move is
    the agent's, not the human's, so it must not sit in NEEDS REVIEW."""
    w = item(pr=280, pr_state="OPEN", checks="FAILING",
             failing_check="claude-review")
    assert P.stage(w)[0] == "IN FLIGHT"


def test_changes_requested_sends_it_back_too():
    w = item(pr=1, pr_state="OPEN", review="CHANGES_REQUESTED", checks="PASSING")
    assert P.stage(w) == ("IN FLIGHT", ["changes_requested"])


def test_a_draft_is_never_the_humans_move():
    w = item(pr=1, pr_state="OPEN", draft=True, checks="PASSING")
    assert P.stage(w) == ("IN FLIGHT", ["draft"])


def test_merged_lands_and_closed_drops():
    assert P.stage(item(pr=1, pr_state="MERGED"))[0] == "LANDED"
    assert P.stage(item(pr=1, pr_state="CLOSED"))[0] == "DROPPED"


def test_an_issue_with_a_live_session_is_claimed_not_queued():
    w = item(key="issue#98", issue=98, session_id="abc", agent="mhb")
    assert P.stage(w) == ("CLAIMED", ["session_attached"])


def test_a_bare_issue_is_queued():
    w = item(key="issue#98", issue=98)
    assert P.stage(w) == ("QUEUED", ["no_pr"])


def test_a_human_hold_is_recorded_in_every_stage():
    """luxar's on-hold means 'the issue agent must not touch this'. It is an
    annotation on whatever stage the item is in, never a stage of its own --
    otherwise held work vanishes from the column it actually sits in."""
    for kw, expect in [
        (dict(pr=1, pr_state="OPEN", checks="PASSING"), "NEEDS REVIEW"),
        (dict(pr=1, pr_state="MERGED"), "LANDED"),
        (dict(issue=9), "QUEUED"),
    ]:
        w = item(labels=["on-hold"], **kw)
        stage, why = P.stage(w)
        assert stage == expect
        assert why[0] == "human_hold"


def test_blocked_counts_as_a_hold():
    w = item(issue=9, labels=["blocked", "p1"])
    assert w.on_hold is True
    assert "human_hold" in P.stage(w)[1]


def test_an_ordinary_label_is_not_a_hold():
    w = item(issue=9, labels=["p1", "engineering", "scientific"])
    assert w.on_hold is False


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------

def test_checks_name_the_failing_one():
    """A bare FAILING on every row trains you to ignore the column. This repo
    has claude-review failing repo-wide and documented as ignorable."""
    verdict, name = P._checks([
        {"name": "test (3.11)", "conclusion": "SUCCESS"},
        {"name": "claude-review", "conclusion": "FAILURE"},
    ])
    assert verdict == "FAILING"
    assert name == "claude-review"


def test_all_green_is_passing_and_empty_is_blank():
    assert P._checks([{"conclusion": "SUCCESS"}, {"conclusion": "SKIPPED"}])[0] == "PASSING"
    assert P._checks([])[0] == ""
    assert P._checks([{"state": "PENDING"}])[0] == "PENDING"


# --------------------------------------------------------------------------
# coverage — the numbers that stop an empty column being misread
# --------------------------------------------------------------------------

def test_coverage_reports_the_sampling_window():
    """`gh pr list --limit N` returns the N NEWEST PRs, so an attribution
    percentage off a recent sample reads far higher than repo-wide truth.
    Measured: 100% of the newest 40, 22% of all 249."""
    prs = [{"number": n, "closingIssuesReferences": [], "reviewDecision": None}
           for n in range(238, 281)]
    links = {n: "sess" for n in range(215, 281)}
    cov = P.coverage(prs, links)
    assert cov["sample_pr_range"] == [238, 280]
    assert cov["prlink_pr_range"] == [215, 280]
    assert cov["attributed_to_a_session_pct"] == 100
    assert cov["prlink_total"] == 66


def test_coverage_counts_the_two_missing_legs():
    prs = [
        {"number": 1, "closingIssuesReferences": [{"number": 9}], "reviewDecision": "APPROVED"},
        {"number": 2, "closingIssuesReferences": [], "reviewDecision": None},
        {"number": 3, "closingIssuesReferences": [], "reviewDecision": None},
        {"number": 4, "closingIssuesReferences": [], "reviewDecision": None},
    ]
    cov = P.coverage(prs, {})
    assert cov["declare_closing_issue"] == 1
    assert cov["declare_closing_issue_pct"] == 25
    assert cov["carry_a_review"] == 1
    assert cov["attributed_to_a_session"] == 0
