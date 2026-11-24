"""The work-item axis: issue -> PR -> review -> merged, and who is driving it.

The board in `board.py` has one row per LIVE SESSION. That answers "what is each
agent doing right now". It does not answer "where is each piece of work", which
is the question Loic Royer's luxar board appears to be built around: GitHub is
the control plane, labels are the state machine, and a work item walks a
pipeline whose last stage is a human.

This module builds that second axis and joins it back to the sessions, so a
card can say both "PR #264 is waiting on review" and "the agent that opened it
is idle in tmux pane agent-eval".

HOW THE JOIN WORKS, and where it breaks.

  issue  <- gh issue list, plus the labels that act as the state machine
  PR     <- gh pr list, with closingIssuesReferences giving the issue link
  agent  <- `pr-link` records the harness already writes into every transcript:
            {"type":"pr-link","sessionId":...,"prNumber":...,"prRepository":...}
            Measured: 977 such records for royalab/agenticCRE across 10
            sessions, resolving to 58 distinct (session, PR) pairs. This is
            luxar's unreachable `state/agent-prs.jsonl`, except the harness
            already writes it for you.
  status <- the live registry, via board.sweep()

The weak link is issue->PR, and it is weak HERE specifically. Measured
2026-08-25: luxar declares a closing issue on 178 of 250 sampled PRs (71%);
agenticCRE on 3 of 249 (1%), and no agenticCRE PR has ever carried a
reviewDecision. So this axis renders an almost-empty pipeline on this repo
today. That emptiness is the finding, not a bug in the renderer -- the loop has
to exist before a board over it means anything. `coverage()` reports it rather
than hiding it.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass, field, asdict
from pathlib import Path

CLAUDE_HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude"))

# Where a work item sits. Ordered; `stage()` is first-match-wins.
STAGES = ("NEEDS REVIEW", "IN FLIGHT", "CLAIMED", "QUEUED", "LANDED", "DROPPED")

# Labels that mean "a human deliberately excluded this from the fleet". Luxar's
# `on-hold` is the model: "Human opt-out: issue agent must not touch this".
HOLD_LABELS = {"on-hold", "hold", "blocked", "wontfix"}


@dataclass
class WorkItem:
    key: str = ""                 # "issue#98" or "pr#264"
    title: str = ""
    issue: int | None = None
    pr: int | None = None
    url: str = ""
    labels: list[str] = field(default_factory=list)
    pr_state: str = ""            # OPEN | MERGED | CLOSED
    draft: bool = False
    review: str = ""              # APPROVED | CHANGES_REQUESTED | REVIEW_REQUIRED | ""
    checks: str = ""              # PASSING | FAILING | PENDING | ""
    failing_check: str = ""       # which one, so repo-wide noise is identifiable
    updated: str = ""
    # the join back to a live agent
    session_id: str = ""
    agent: str = ""
    agent_lane: str = ""
    on_hold: bool = False
    stage: str = ""
    why: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _gh(args: list[str], timeout: float = 20.0):
    """Run gh and parse JSON. Returns None on any failure, never raises.

    stdin=DEVNULL: gh blocking on an auth prompt would otherwise eat the
    caller's keystrokes and look like a hang.
    """
    try:
        p = subprocess.run(["gh", *args], capture_output=True, text=True,
                           timeout=timeout, check=False, stdin=subprocess.DEVNULL)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if p.returncode != 0 or not p.stdout.strip():
        return None
    try:
        return json.loads(p.stdout)
    except ValueError:
        return None


def read_pr_links(repo: str) -> dict[int, str]:
    """PR number -> the sessionId that opened it, newest wins.

    The harness writes a `pr-link` record into the transcript whenever a
    session creates a PR. Nobody has to instrument anything for this to work.
    """
    out: dict[int, tuple[str, str]] = {}
    root = CLAUDE_HOME / "projects"
    if not root.is_dir():
        return {}
    for f in root.glob("*/*.jsonl"):
        try:
            fh = f.open(errors="replace")
        except OSError:
            continue
        with fh:
            for line in fh:
                if '"pr-link"' not in line:
                    continue
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                if d.get("type") != "pr-link" or d.get("prRepository") != repo:
                    continue
                n, sid, ts = d.get("prNumber"), d.get("sessionId"), d.get("timestamp") or ""
                if not isinstance(n, int) or not sid:
                    continue
                if n not in out or ts > out[n][1]:
                    out[n] = (sid, ts)
    return {n: sid for n, (sid, _) in out.items()}


def read_teams() -> list[dict]:
    """Every agent team the harness has on disk, with unread inbox counts.

    ~/.claude/teams/<team>/config.json holds the roster; inboxes/<name>.json
    holds messages with a `read` flag, so an unanswered hand-off is visible.
    """
    root = CLAUDE_HOME / "teams"
    if not root.is_dir():
        return []
    teams = []
    for d in sorted(root.iterdir()):
        cfg = d / "config.json"
        if not cfg.is_file():
            continue
        try:
            c = json.loads(cfg.read_text())
        except (OSError, ValueError):
            continue
        members = []
        for m in c.get("members") or []:
            name = m.get("name") or ""
            unread = 0
            inbox = d / "inboxes" / f"{name}.json"
            if inbox.is_file():
                try:
                    msgs = json.loads(inbox.read_text())
                    unread = sum(1 for x in msgs if isinstance(x, dict)
                                 and not x.get("read"))
                except (OSError, ValueError):
                    unread = 0
            members.append({
                "name": name,
                "agent_type": m.get("agentType") or "",
                "model": m.get("model") or "",
                "backend": m.get("backendType") or "",
                "pane": m.get("tmuxPaneId") or "",
                "cwd": m.get("cwd") or "",
                "unread": unread,
            })
        teams.append({
            "team": d.name,
            "created": c.get("createdAt") or "",
            "lead": c.get("leadAgentId") or "",
            "lead_session": c.get("leadSessionId") or "",
            "members": members,
        })
    return teams


def _checks(rollup) -> tuple[str, str]:
    """(verdict, the name of the first failing check).

    Naming the check matters here: `claude-code-review` fails repo-wide on this
    repo and is documented as ignorable, so a bare "FAILING" on every row is
    noise that trains you to ignore the column. The name lets you tell that
    apart from a real CI break.
    """
    states, failing = set(), []
    for c in rollup or []:
        st = c.get("conclusion") or c.get("state") or ""
        states.add(st)
        if st in ("FAILURE", "ERROR", "TIMED_OUT", "CANCELLED"):
            failing.append(c.get("name") or c.get("context") or "?")
    if failing:
        return "FAILING", failing[0]
    if states and states <= {"SUCCESS", "NEUTRAL", "SKIPPED", "COMPLETED"}:
        return "PASSING", ""
    return ("PENDING", "") if states else ("", "")


def stage(w: WorkItem) -> tuple[str, list[str]]:
    """Where this item sits. Ordered, first match wins; each rule is an iff."""
    why: list[str] = []
    if w.on_hold:
        why.append("human_hold")
    if w.pr_state == "MERGED":
        return "LANDED", why + ["merged"]
    if w.pr_state == "CLOSED":
        return "DROPPED", why + ["pr_closed"]
    if w.pr_state == "OPEN":
        if w.draft:
            return "IN FLIGHT", why + ["draft"]
        if w.review == "CHANGES_REQUESTED":
            return "IN FLIGHT", why + ["changes_requested"]
        if w.checks == "FAILING":
            return "IN FLIGHT", why + ["checks_failing"]
        # Open, not draft, checks not failing: the next move is a human's.
        return "NEEDS REVIEW", why + (["approved"] if w.review == "APPROVED"
                                      else ["awaiting_review"])
    if w.session_id:
        return "CLAIMED", why + ["session_attached"]
    return "QUEUED", why + (["no_pr"] if w.issue else ["unknown"])


def collect(repo: str, limit: int = 60, sessions: list | None = None) -> dict:
    """Build the work-item board. One gh call for issues, one for PRs."""
    issues = _gh(["issue", "list", "-R", repo, "--state", "open",
                  "--limit", str(limit),
                  "--json", "number,title,labels,url,updatedAt"]) or []
    prs = _gh(["pr", "list", "-R", repo, "--state", "all",
               "--limit", str(limit),
               "--json", "number,title,state,isDraft,url,updatedAt,"
                         "reviewDecision,statusCheckRollup,"
                         "closingIssuesReferences,labels"]) or []
    links = read_pr_links(repo)

    by_session = {}
    for s in sessions or []:
        sid = s.get("session_id") if isinstance(s, dict) else getattr(s, "session_id", "")
        if sid:
            by_session[sid] = s

    items: list[WorkItem] = []
    claimed_issues: set[int] = set()

    for p in prs:
        closing = [c.get("number") for c in (p.get("closingIssuesReferences") or [])]
        issue_no = closing[0] if closing else None
        if issue_no:
            claimed_issues.add(issue_no)
        labels = [l.get("name") for l in (p.get("labels") or []) if l.get("name")]
        state = p.get("state") or ""
        # Checks on a merged or closed PR are history. Reporting them puts
        # FAILING on every landed row and makes the column meaningless.
        verdict, failing = _checks(p.get("statusCheckRollup")) if state == "OPEN" else ("", "")
        sid = links.get(p.get("number"), "")
        sess = by_session.get(sid)
        w = WorkItem(
            key=f"pr#{p.get('number')}",
            title=p.get("title") or "",
            issue=issue_no,
            pr=p.get("number"),
            url=p.get("url") or "",
            labels=labels,
            pr_state=state,
            draft=bool(p.get("isDraft")),
            review=p.get("reviewDecision") or "",
            checks=verdict,
            failing_check=failing,
            updated=p.get("updatedAt") or "",
            session_id=sid,
            agent=(sess.get("name") if isinstance(sess, dict)
                   else getattr(sess, "name", "")) if sess else "",
            agent_lane=(sess.get("lane") if isinstance(sess, dict)
                        else getattr(sess, "lane", "")) if sess else "",
            on_hold=bool(HOLD_LABELS & set(labels)),
        )
        w.stage, w.why = stage(w)
        items.append(w)

    for i in issues:
        if i.get("number") in claimed_issues:
            continue
        labels = [l.get("name") for l in (i.get("labels") or []) if l.get("name")]
        w = WorkItem(
            key=f"issue#{i.get('number')}",
            title=i.get("title") or "",
            issue=i.get("number"),
            url=i.get("url") or "",
            labels=labels,
            updated=i.get("updatedAt") or "",
            on_hold=bool(HOLD_LABELS & set(labels)),
        )
        w.stage, w.why = stage(w)
        items.append(w)

    order = {s: n for n, s in enumerate(STAGES)}
    items.sort(key=lambda w: (order.get(w.stage, 99), -(w.pr or w.issue or 0)))

    return {
        "repo": repo,
        "stages": list(STAGES),
        "counts": {s: sum(1 for w in items if w.stage == s) for s in STAGES},
        "items": [w.to_dict() for w in items],
        "teams": read_teams(),
        "coverage": coverage(prs, links),
    }


def coverage(prs: list, links: dict) -> dict:
    """How much of the loop actually exists. Report it; never hide it.

    A pipeline board over a repo that does not declare issue links or record
    reviews renders three empty columns, and a reader will read that as "no
    work" rather than "no instrumentation". These three numbers say which.
    """
    n = len(prs) or 1
    linked = sum(1 for p in prs if p.get("closingIssuesReferences"))
    reviewed = sum(1 for p in prs if p.get("reviewDecision"))
    attributed = sum(1 for p in prs if links.get(p.get("number")))
    # `gh pr list --limit N` returns the N NEWEST PRs, and the harness only
    # began writing pr-link records partway through this repo's life. Reporting
    # a bare attribution percentage off a recent sample therefore reads far
    # higher than the repo-wide truth (measured: 100% of the newest 40, 22% of
    # all 249). Carry the window so the number cannot be misread.
    nums = [x for x in (p.get("number") for p in prs) if isinstance(x, int)]
    linked_nums = sorted(links)
    return {
        "prs_sampled": len(prs),
        "sample_pr_range": [min(nums), max(nums)] if nums else [],
        "prlink_pr_range": [linked_nums[0], linked_nums[-1]] if linked_nums else [],
        "prlink_total": len(links),
        "declare_closing_issue": linked,
        "declare_closing_issue_pct": round(100 * linked / n),
        "carry_a_review": reviewed,
        "carry_a_review_pct": round(100 * reviewed / n),
        "attributed_to_a_session": attributed,
        "attributed_to_a_session_pct": round(100 * attributed / n),
        # Measured on royerlab/luxar 2026-08-25, for contrast.
        "reference_luxar_declare_pct": 71,
    }
