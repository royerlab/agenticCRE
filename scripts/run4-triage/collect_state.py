#!/usr/bin/env python3.12
"""Collect live state of the Run4 defect-fix fleet into one JSON blob.

Reads, with no dependency on any agent self-reporting:
  * workflow journals   -> which agents started, which returned, and their payloads
  * agent transcripts   -> role label, first/last activity, tool-call count
  * git                 -> per-workstream branch and commit list
  * gh                  -> pull-request state

Everything here is observed, never asserted by the agents themselves.

Usage: collect_state.py <workflows_root> <repo_root> <out.json>
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone


def jsonl(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        yield json.loads(line)
                    except ValueError:
                        continue
    except OSError:
        return


def parse_ts(raw):
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None


# An explicit marker is preferred; the fallbacks cover agents spawned before it existed.
MARKER = re.compile(r"\[\[AGENT:([^\]]{1,60})\]\]")
FALLBACKS = [
    (re.compile(r"owns CRE-DesignBench task ([A-Z]\d)"), "scout:{}"),
    (re.compile(r"You own defect (D\d+)"), "fix:{}"),
    (re.compile(r"verify the proposed fix for defect (D\d+)"), "refute:{}"),
    (re.compile(r"VP of Software and Data Engineering"), "VP:triage"),
    (re.compile(r"principal.{0,40}workstream ([A-Za-z0-9_-]+)"), "principal:{}"),
]


def first_text(entry):
    msg = entry.get("message") or {}
    content = msg.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(b.get("text", "") for b in content if isinstance(b, dict))
    return ""


def label_for(path):
    for i, entry in enumerate(jsonl(path)):
        if i > 4:
            break
        text = first_text(entry)
        if not text:
            continue
        hit = MARKER.search(text)
        if hit:
            return hit.group(1)
        for pattern, template in FALLBACKS:
            m = pattern.search(text)
            if m:
                return template.format(*m.groups()) if m.groups() else template
    return None


def scan_agent(path):
    """Walk one transcript once, collecting only what a viewer needs."""
    first_ts = last_ts = None
    tool_calls = 0
    last_tool = None
    for entry in jsonl(path):
        ts = parse_ts(entry.get("timestamp"))
        if ts:
            if first_ts is None:
                first_ts = ts
            last_ts = ts
        msg = entry.get("message") or {}
        content = msg.get("content")
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    tool_calls += 1
                    last_tool = block.get("name") or last_tool
    return {
        "first_ts": first_ts.isoformat() if first_ts else None,
        "last_ts": last_ts.isoformat() if last_ts else None,
        "tool_calls": tool_calls,
        "last_tool": last_tool,
        "bytes": os.path.getsize(path) if os.path.exists(path) else 0,
    }


def summarize_result(payload):
    """Pull a viewer-sized summary out of whatever schema an agent returned."""
    if not isinstance(payload, dict):
        return {"kind": "text", "text": str(payload)[:400]}
    if "findings" in payload:
        findings = payload.get("findings") or []
        sev = {}
        for f in findings:
            if isinstance(f, dict):
                sev[f.get("severity", "?")] = sev.get(f.get("severity", "?"), 0) + 1
        return {
            "kind": "scout",
            "item_id": payload.get("item_id"),
            "n_findings": len(findings),
            "severities": sev,
            "run_summary": (payload.get("run_summary") or "")[:600],
            "titles": [
                {
                    "title": (f.get("title") or "")[:200],
                    "severity": f.get("severity"),
                    "klass": f.get("klass"),
                    "policy_risk": bool(f.get("decision_policy_risk")),
                    "reviewer_visible": (f.get("reviewer_visible") or "")[:300],
                    "suspected_file": f.get("suspected_file") or "",
                    "evidence": (f.get("evidence") or "")[:400],
                }
                for f in findings
                if isinstance(f, dict)
            ],
        }
    if "defects" in payload:
        return {
            "kind": "triage",
            "n_defects": len(payload.get("defects") or []),
            "n_dropped": len(payload.get("dropped") or []),
            "scope_overlap_check": (payload.get("scope_overlap_check") or "")[:400],
            "defects": payload.get("defects") or [],
        }
    if "patch_unified_diff" in payload or "confirmed" in payload:
        diff = payload.get("patch_unified_diff") or ""
        return {
            "kind": "design",
            "defect_id": payload.get("defect_id"),
            "confirmed": payload.get("confirmed"),
            "root_cause": (payload.get("root_cause") or "")[:600],
            "diff_lines": len(diff.splitlines()),
            "touches_decision_policy": bool(payload.get("touches_decision_policy")),
            "n_callers_checked": len(payload.get("other_callers_checked") or []),
            "red_proof": (payload.get("red_proof") or "")[:400],
        }
    if "refuted" in payload:
        return {
            "kind": "refute",
            "defect_id": payload.get("defect_id"),
            "refuted": payload.get("refuted"),
            "lens": (payload.get("lens") or "")[:80],
            "reason": (payload.get("reason") or "")[:500],
        }
    if "workstream" in payload:
        return {
            "kind": "principal",
            "workstream": payload.get("workstream"),
            "branch": payload.get("branch"),
            "pr_url": payload.get("pr_url"),
            "prs": payload.get("prs") or [],
            "pr_sizing_rationale": (payload.get("pr_sizing_rationale") or "")[:400],
            "suite_green": payload.get("suite_green"),
            "policy_delta": payload.get("policy_delta") or [],
            "commits": payload.get("commits") or [],
            "accepted": payload.get("accepted") or [],
            "rejected": payload.get("rejected") or [],
            "verification": (payload.get("verification") or "")[:800],
        }
    return {"kind": "other", "keys": sorted(payload.keys())[:20]}


def collect_workflow(run_dir):
    journal = os.path.join(run_dir, "journal.jsonl")
    started, results = {}, {}
    for entry in jsonl(journal):
        agent_id = entry.get("agentId")
        if not agent_id:
            continue
        if entry.get("type") == "started":
            started[agent_id] = True
        elif entry.get("type") == "result":
            results[agent_id] = entry.get("result")

    agents = []
    for name in sorted(os.listdir(run_dir)):
        if not (name.startswith("agent-") and name.endswith(".jsonl")):
            continue
        agent_id = name[len("agent-"):-len(".jsonl")]
        path = os.path.join(run_dir, name)
        scan = scan_agent(path)
        done = agent_id in results
        agents.append({
            "agent_id": agent_id,
            "label": label_for(path) or agent_id[:10],
            "status": "done" if done else ("running" if agent_id in started else "unknown"),
            "result": summarize_result(results[agent_id]) if done else None,
            **scan,
        })
    return {
        "run_id": os.path.basename(run_dir),
        "n_started": len(started),
        "n_done": len(results),
        "agents": agents,
    }


def sh(args, cwd=None):
    try:
        out = subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=60)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def collect_git(repo_root):
    branches = [
        b.strip() for b in sh(
            ["git", "for-each-ref", "--format=%(refname:short)", "refs/heads/"], repo_root
        ).splitlines() if b.strip().startswith("fix/run4")
    ]
    base = "cre-designbench"
    streams = []
    for br in branches:
        log = sh(["git", "log", "--oneline", "--no-decorate", f"{base}..{br}"], repo_root)
        commits = [
            {"sha": ln.split(" ", 1)[0], "subject": ln.split(" ", 1)[1] if " " in ln else ""}
            for ln in log.splitlines() if ln.strip()
        ]
        files = sh(["git", "diff", "--name-only", f"{base}...{br}"], repo_root).splitlines()
        streams.append({
            "branch": br,
            "n_commits": len(commits),
            "commits": commits,
            "files_changed": [f for f in files if f.strip()],
        })
    worktrees = [
        ln.split(" ", 1)[1] for ln in sh(["git", "worktree", "list", "--porcelain"], repo_root).splitlines()
        if ln.startswith("worktree ") and "run4" in ln
    ]
    return {"base": base, "streams": streams, "worktrees": worktrees}


def collect_prs(repo_root):
    raw = sh([
        "gh", "pr", "list", "--limit", "60", "--state", "all",
        "--json", "number,title,headRefName,state,isDraft,url,statusCheckRollup,reviewDecision",
    ], repo_root)
    if not raw:
        return {"available": False, "prs": []}
    try:
        prs = json.loads(raw)
    except ValueError:
        return {"available": False, "prs": []}
    keep = []
    for pr in prs:
        if "run4" not in (pr.get("headRefName") or ""):
            continue
        checks = pr.get("statusCheckRollup") or []
        rollup = {}
        for c in checks:
            key = c.get("conclusion") or c.get("state") or "PENDING"
            rollup[key] = rollup.get(key, 0) + 1
        keep.append({
            "number": pr.get("number"),
            "title": pr.get("title"),
            "branch": pr.get("headRefName"),
            "state": pr.get("state"),
            "draft": pr.get("isDraft"),
            "url": pr.get("url"),
            "review": pr.get("reviewDecision"),
            "checks": rollup,
        })
    return {"available": True, "prs": keep}


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    wf_root, repo_root, out_path = sys.argv[1:4]
    runs = []
    if os.path.isdir(wf_root):
        for name in sorted(os.listdir(wf_root)):
            path = os.path.join(wf_root, name)
            if name.startswith("wf_") and os.path.isdir(path):
                runs.append(collect_workflow(path))
    state = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "workflows": runs,
        "git": collect_git(repo_root),
        "prs": collect_prs(repo_root),
    }
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=1)
    n_agents = sum(len(r["agents"]) for r in runs)
    n_done = sum(r["n_done"] for r in runs)
    print(f"{out_path}: {len(runs)} workflow(s), {n_agents} agents, {n_done} returned, "
          f"{len(state['git']['streams'])} branch(es), {len(state['prs']['prs'])} PR(s)")


if __name__ == "__main__":
    main()
