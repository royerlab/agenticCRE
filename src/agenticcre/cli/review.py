"""``agenticcre review`` — generate biologist-gradable reasoning reports.

The role-based pipeline now emits per-role observation logs with
sub-agent reasoning attached (PR #134 Option 1). This module turns
those logs into three artifacts suited for M7 biologist evaluation:

* ``{role}_reasoning_review.md`` — one Markdown section per real
  tool call, with reasoning + args + result + a five-axis Likert
  grading block. Designed to be printed/emailed to a co-author who
  reads and fills in scores.
* ``reasoning_summary.md`` — run-level overview: coverage stats per
  role, tool distribution, reasoning length distribution, gaps
  (tool calls that lacked reasoning).
* ``reasoning_grading.csv`` — one row per gradable tool call. The
  same rubric columns as the Markdown, only easier to aggregate
  later. Use for inter-rater agreement and per-role averages.

Filters: ``--role`` to subset, ``--include-bash`` to grade file-I/O
calls (off by default — biologists shouldn't burn attention on
``Bash``/``Read``/``Write`` plumbing).
"""
from __future__ import annotations

import csv
import json
import statistics
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

ROLES_DEFAULT = ("biologist", "ai-ml-scientist", "comp-biologist")

# Tools we never ask biologists to grade — pure file-I/O plumbing
# the agent uses to shuttle JSON reports between roles.
FILE_IO_TOOLS = {"Bash", "Read", "Write", "Edit"}

# The rubric. Lock down before involving biologists — every M7
# session should use the same axes so scores are comparable across
# runs and across raters.
RUBRIC_AXES = (
    ("justified",   "Did the agent explain why THIS tool over alternatives?"),
    ("predictive",  "Did the agent state an expected outcome before the call?"),
    ("adaptive",    "Did the reasoning update based on the prior tool's result?"),
    ("would_make",  "Would you (the rater) have made this same call?"),
)


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    out: List[Dict[str, Any]] = []
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def load_role_records(session_dir: Path, role: str) -> List[Dict[str, Any]]:
    """Load ``{role}_observation_log.jsonl``. Empty list if missing."""
    return _read_jsonl(session_dir / f"{role}_observation_log.jsonl")


def discover_roles(session_dir: Path) -> List[str]:
    """Find all per-role observation logs in ``session_dir``. Sorted by
    the canonical pipeline order (biologist → ml → comp-biologist) when
    present; any extras follow alphabetically."""
    found = {p.name.replace("_observation_log.jsonl", "")
             for p in session_dir.glob("*_observation_log.jsonl")}
    canonical = [r for r in ROLES_DEFAULT if r in found]
    extras = sorted(found - set(canonical))
    return canonical + extras


def filter_gradable(
    records: Sequence[Dict[str, Any]],
    *,
    include_file_io: bool = False,
) -> List[Dict[str, Any]]:
    """Drop tool calls that aren't worth grading. By default, this
    removes ``Bash``/``Read``/``Write``/``Edit`` — the plumbing the
    agent uses to move JSON files around. Set ``include_file_io``
    to keep them (useful when debugging the agent's file shuffling)."""
    if include_file_io:
        return list(records)
    return [r for r in records if r.get("tool") not in FILE_IO_TOOLS]


# ---------------------------------------------------------------------------
# Tight-loop collapse (PR #135 follow-up, 2026-05-12)
# ---------------------------------------------------------------------------
#
# The first M6 production bundle (job 32724163) showed sub-agents
# eliding ``record_step`` for tight loops of identical tool calls
# (e.g. ``predict_activity`` × 16 in one stretch). That is explicitly
# permitted by the protocol prompt — "one record_step before the loop
# is fine" — but the naive coverage stat collapses to 14-23% and looks
# bad to a reviewer who doesn't know about the loop exemption.
#
# This module identifies "covered tight loops": consecutive same-tool
# calls whose immediate predecessor (a) has its own reasoning attached
# and (b) is the same tool name. The followers inherit the leader's
# reasoning for review purposes. Genuine gaps — calls without a
# same-tool covering leader — are reported separately.


def identify_tight_loops(
    records: Sequence[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Find covered tight loops in a per-role observation log.

    A tight loop is a run of K >= 1 consecutive records where:

      (i)  the IMMEDIATELY PRECEDING record (the "leader") has
           non-empty ``reasoning`` AND the SAME ``tool`` name as the
           run members, and
      (ii) every record in the run has empty ``reasoning``.

    Returns a list, in step order, of:

        {
            "leader_step":      int,
            "leader_reasoning": str,
            "tool":             str,
            "member_steps":     [int, int, ...],   # never empty
        }

    Records are assumed to be in chronological (step) order. Callers
    are expected to have already filtered out ``record_step`` and
    file-I/O entries via :func:`filter_gradable`.
    """
    loops: List[Dict[str, Any]] = []
    i = 0
    n = len(records)
    while i < n:
        leader = records[i]
        leader_reasoning = (leader.get("reasoning") or "").strip()
        leader_tool = leader.get("tool", "")
        if leader_reasoning and i + 1 < n:
            follower = records[i + 1]
            follower_tool = follower.get("tool", "")
            follower_reasoning = (follower.get("reasoning") or "").strip()
            if follower_tool == leader_tool and not follower_reasoning:
                members: List[int] = []
                j = i + 1
                while j < n:
                    rj = records[j]
                    if (
                        rj.get("tool") == leader_tool
                        and not (rj.get("reasoning") or "").strip()
                    ):
                        members.append(rj.get("step"))
                        j += 1
                    else:
                        break
                loops.append({
                    "leader_step": leader.get("step"),
                    "leader_reasoning": leader_reasoning,
                    "tool": leader_tool,
                    "member_steps": members,
                })
                i = j
                continue
        i += 1
    return loops


def _covered_steps(loops: List[Dict[str, Any]]) -> set:
    """All member steps across every tight loop (used as a fast lookup)."""
    out: set = set()
    for loop in loops:
        out.update(loop["member_steps"])
    return out


def _leader_for_step(
    loops: List[Dict[str, Any]],
) -> Dict[int, Dict[str, Any]]:
    """Map ``follower_step -> leader-info-dict``. Useful when rendering
    per-call Markdown — we want to print "inherited from step N" next
    to each follower entry."""
    out: Dict[int, Dict[str, Any]] = {}
    for loop in loops:
        for step in loop["member_steps"]:
            out[step] = {
                "leader_step": loop["leader_step"],
                "leader_reasoning": loop["leader_reasoning"],
                "tool": loop["tool"],
            }
    return out


# ---------------------------------------------------------------------------
# Per-role Markdown review
# ---------------------------------------------------------------------------


def _truncate(s: str, n: int) -> str:
    if not s:
        return ""
    s = s.replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def _grade_block() -> str:
    lines = ["**Grade (1–5):**", ""]
    for axis, _ in RUBRIC_AXES:
        lines.append(f"- `{axis}`: __")
    lines.append("- `notes`: ")
    lines.append("")
    return "\n".join(lines)


def _format_args(args: Any) -> str:
    if isinstance(args, str):
        return args
    try:
        return json.dumps(args, sort_keys=True)
    except (TypeError, ValueError):
        return str(args)


def render_role_review(
    role: str,
    records: Sequence[Dict[str, Any]],
    *,
    session_id: Optional[str] = None,
) -> str:
    """Produce the per-role Markdown review document."""
    loops = identify_tight_loops(records)
    leader_map = _leader_for_step(loops)
    covered_steps = _covered_steps(loops)

    n_reasoned = sum(1 for r in records if (r.get("reasoning") or "").strip())
    n_inherited = sum(
        1 for r in records
        if not (r.get("reasoning") or "").strip()
        and r.get("step") in covered_steps
    )
    n_genuine_gap = len(records) - n_reasoned - n_inherited

    lines: List[str] = []
    lines.append(f"# Reasoning review — `{role}` sub-agent")
    if session_id:
        lines.append(f"_Session: `{session_id}`_")
    lines.append("")
    lines.append(f"Total gradable tool calls: **{len(records)}**")
    lines.append(
        f"Reasoning: **{n_reasoned}** direct + **{n_inherited}** "
        f"inherited via tight-loop = **{n_reasoned + n_inherited}/{len(records)}** "
        f"effective coverage"
    )
    if n_genuine_gap:
        lines.append(f"Genuine gaps (uncovered): **{n_genuine_gap}**")
    lines.append("")
    lines.append("## Rubric (each axis: 1=poor, 5=strong)")
    for axis, desc in RUBRIC_AXES:
        lines.append(f"- **{axis}** — {desc}")
    lines.append("")
    lines.append(
        "_Tight loops:_ when an agent makes K consecutive identical "
        "tool calls, the protocol allows ONE `record_step` to cover "
        "the whole batch. Followers below show \"_Inherited from "
        "step N's tight-loop leader_\" — grade the leader's reasoning "
        "once and copy the score across followers."
    )
    lines.append("")
    lines.append("---")
    lines.append("")

    for rec in records:
        step = rec.get("step", "?")
        tool = rec.get("tool", "?")
        success = "✓" if rec.get("success") else "✗"
        duration = rec.get("duration_s")
        dur_str = f"{duration:.1f}s" if isinstance(duration, (int, float)) else ""
        risk = rec.get("risk_tier", "")

        # Header tag for tight-loop status
        tag = ""
        if step in leader_map:
            tag = f" · inherits step {leader_map[step]['leader_step']}"
        elif any(loop["leader_step"] == step for loop in loops):
            n_followers = next(
                len(l["member_steps"]) for l in loops if l["leader_step"] == step
            )
            tag = f" · tight-loop leader (×{n_followers + 1})"
        lines.append(f"### Step {step} · `{tool}` · {success} {dur_str} [{risk}]{tag}")
        lines.append("")

        reasoning = (rec.get("reasoning") or "").strip()
        if reasoning:
            lines.append("**Reasoning:**")
            lines.append("")
            lines.append("> " + reasoning.replace("\n", "\n> "))
        elif step in leader_map:
            info = leader_map[step]
            lines.append(
                f"**Reasoning:** _Inherited from step {info['leader_step']}'s "
                f"tight-loop leader (same tool: `{info['tool']}`)._"
            )
            lines.append("")
            lines.append("> " + info["leader_reasoning"].replace("\n", "\n> "))
        else:
            lines.append(
                "**Reasoning:** _(none captured — agent skipped "
                "`record_step` and this is not a tight-loop follower)_"
            )
        lines.append("")

        args = _format_args(rec.get("args_summary"))
        lines.append(f"**Args:** `{_truncate(args, 280)}`")
        lines.append("")

        result = (rec.get("result_summary") or "").strip()
        if result:
            lines.append(f"**Result:** `{_truncate(result, 280)}`")
            lines.append("")

        lines.append(_grade_block())
        lines.append("---")
        lines.append("")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Run-level summary
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Scientific-output inspection (PR #137 follow-up, 2026-05-14)
# ---------------------------------------------------------------------------
#
# The "reasoning visibility" stat (formerly "coverage") only measures
# how much of the agent's per-tool rationale is exposed to a human
# rater. It does NOT measure scientific output quality. After the
# Opus 4.7 no-ISM dry-run (job 32797549) the comp-biologist scored
# 53% visibility but produced an excellent interpretation_report.json
# with 47 well-structured blocking issues across 4 types, full
# negative-evidence caveats, and quantitative metadata. The two
# signals are orthogonal — track both.


def _scientific_outputs(session_dir: Path) -> List[Dict[str, Any]]:
    """Inspect the structured reports each role wrote to disk and
    return a per-report summary suitable for the run-level Markdown
    summary. Each entry is ``{name, path, present, summary}``.

    Read-only: never raises on missing or malformed JSON; missing
    reports are still listed (so the reader sees which expected
    artifacts are absent).
    """
    out: List[Dict[str, Any]] = []

    def _try_load(name: str) -> Optional[Dict[str, Any]]:
        path = session_dir / name
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text())
        except (json.JSONDecodeError, OSError):
            return None

    # biologist_report.json
    bio = _try_load("biologist_report.json")
    bio_summary = "(missing)"
    if bio is not None:
        n_cand = len(bio.get("candidates", []))
        bio_summary = f"{n_cand} candidates with provenance"
    out.append({
        "name": "biologist_report.json",
        "present": bio is not None,
        "summary": bio_summary,
    })

    # ml_prediction_report.json
    mlp = _try_load("ml_prediction_report.json")
    ml_summary = "(missing)"
    if mlp is not None:
        n_pred = len(mlp.get("candidate_predictions", []))
        n_ism = len(mlp.get("ism_designs", []))
        ml_summary = f"{n_pred} forward-pass + {n_ism} ISM designs"
    out.append({
        "name": "ml_prediction_report.json",
        "present": mlp is not None,
        "summary": ml_summary,
    })

    # interpretation_report.json — the comp-biologist's structured verdict
    interp = _try_load("interpretation_report.json")
    interp_lines: List[str] = []
    if interp is not None:
        interp_lines.append(
            f"has_blocking_issues: {interp.get('has_blocking_issues')!r}"
        )
        bi = interp.get("blocking_issues") or []
        if bi:
            by_type: Counter = Counter()
            for issue in bi:
                if isinstance(issue, dict):
                    by_type[issue.get("type", "unknown")] += 1
            type_summary = ", ".join(
                f"{t}={n}" for t, n in by_type.most_common()
            )
            interp_lines.append(
                f"blocking_issues: {len(bi)} ({type_summary})"
            )
        meta = interp.get("report_metadata") or {}
        if "negative_evidence_caveat_applied" in meta:
            interp_lines.append(
                "negative_evidence_caveat_applied: "
                f"{meta['negative_evidence_caveat_applied']!r}"
            )
        n_ps = len(interp.get("per_sequence", []))
        if n_ps:
            interp_lines.append(f"per_sequence: {n_ps} entries")
    out.append({
        "name": "interpretation_report.json",
        "present": interp is not None,
        "summary": "; ".join(interp_lines) if interp_lines else "(missing)",
    })

    # qc_report.json
    qc = _try_load("qc_report.json")
    qc_summary = "(missing)"
    if qc is not None:
        n_blocking = len(qc.get("blocking_issues") or [])
        n_warn = len(qc.get("warnings") or [])
        qc_summary = (
            f"status={qc.get('overall_status')}, "
            f"composite={qc.get('composite_score')}, "
            f"blocking={n_blocking}, warnings={n_warn}"
        )
    out.append({
        "name": "qc_report.json",
        "present": qc is not None,
        "summary": qc_summary,
    })

    # master_report.{json,md}
    master_json_exists = (session_dir / "master_report.json").exists()
    master_md_exists = (session_dir / "master_report.md").exists()
    if master_json_exists and master_md_exists:
        master_summary = "json + md present; narrative unverified"
        try:
            audit = json.loads((session_dir / "master_report.json").read_text()).get("audit_json", {})
            master_summary += "; claims=" + str(audit.get("report_claims", {}).get("status", "missing"))
            master_summary += "; sequence_export=" + str(audit.get("sequence_export", {}).get("status", "missing"))
        except (OSError, ValueError, AttributeError):
            master_summary += "; audit unreadable"
    elif master_json_exists or master_md_exists:
        master_summary = (
            "json only" if master_json_exists else "md only"
        ) + " — partial assembly"
    else:
        master_summary = "(missing)"
    out.append({
        "name": "master_report.{json,md}",
        "present": master_json_exists or master_md_exists,
        "summary": master_summary,
    })

    return out


def _length_stats(reasoning_strs: Iterable[str]) -> Dict[str, Any]:
    lens = [len(s) for s in reasoning_strs if s]
    if not lens:
        return {"n": 0, "min": 0, "max": 0, "mean": 0, "median": 0}
    return {
        "n": len(lens),
        "min": min(lens),
        "max": max(lens),
        "mean": int(statistics.mean(lens)),
        "median": int(statistics.median(lens)),
    }


def render_summary(
    session_dir: Path,
    per_role: Dict[str, List[Dict[str, Any]]],
    *,
    include_file_io: bool = False,
) -> str:
    # Compute per-role tight-loop stats once.
    loops_by_role: Dict[str, List[Dict[str, Any]]] = {
        role: identify_tight_loops(recs) for role, recs in per_role.items()
    }

    def _role_stats(recs: Sequence[Dict[str, Any]], loops: List[Dict[str, Any]]):
        total = len(recs)
        direct = sum(1 for r in recs if (r.get("reasoning") or "").strip())
        covered = _covered_steps(loops)
        inherited = sum(
            1 for r in recs
            if not (r.get("reasoning") or "").strip()
            and r.get("step") in covered
        )
        genuine_gap = total - direct - inherited
        return total, direct, inherited, genuine_gap

    lines: List[str] = []
    lines.append("# Reasoning review — run summary")
    lines.append(f"_Session dir:_ `{session_dir}`")
    lines.append("")

    total_calls = sum(len(v) for v in per_role.values())
    total_direct = 0
    total_inherited = 0
    total_genuine_gap = 0
    for role, recs in per_role.items():
        _, d, inh, g = _role_stats(recs, loops_by_role[role])
        total_direct += d
        total_inherited += inh
        total_genuine_gap += g

    lines.append(f"**Roles inspected:** {', '.join(per_role.keys()) or '(none)'}")
    lines.append(f"**Total gradable tool calls:** {total_calls}")
    if total_calls:
        eff = total_direct + total_inherited
        lines.append(
            f"**Reasoning visibility:** {total_direct} direct + "
            f"{total_inherited} inherited via tight-loop = "
            f"**{eff}/{total_calls}** ({100*eff/total_calls:.0f}% gradeable)"
        )
        if total_genuine_gap:
            lines.append(
                f"**Genuine gaps (no recorded rationale):** "
                f"{total_genuine_gap} "
                f"({100*total_genuine_gap/total_calls:.0f}%)"
            )
    lines.append("")
    lines.append(
        "> **Visibility ≠ scientific performance.** This stat only "
        "measures what fraction of tool calls carry a recorded "
        "rationale that a human rater can grade. Actual output "
        "quality is assessed via the role's structured report "
        "(`interpretation_report.json`, `qc_report.json`, etc.) — "
        "see the **Scientific output** section below."
    )
    if not include_file_io:
        lines.append("_(Bash / Read / Write / Edit excluded from grading; "
                     "pass `--include-bash` to keep them.)_")
    lines.append("")

    # Scientific output — orthogonal to visibility. Renders BEFORE
    # the visibility tables so reviewers see "did the agent produce
    # the right artifacts?" first.
    lines.append("## Scientific output (independent of reasoning visibility)")
    lines.append("")
    lines.append(
        "_What the agent actually produced on disk — present/absent and "
        "key structural signals from each role's report. Visibility is "
        "about traceability of reasoning; this section is about the "
        "scientific work product itself._"
    )
    lines.append("")
    for entry in _scientific_outputs(session_dir):
        marker = "✓" if entry["present"] else "✗"
        lines.append(f"- {marker} `{entry['name']}` — {entry['summary']}")
    lines.append("")

    lines.append("## Per-role reasoning visibility")
    lines.append("")
    lines.append(
        "| Role | Gradable | Direct | Inherited | Effective | "
        "Genuine gap |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|")
    for role, recs in per_role.items():
        total, direct, inh, gap = _role_stats(recs, loops_by_role[role])
        eff_pct = f"{100*(direct+inh)/total:.0f}%" if total else "n/a"
        lines.append(
            f"| `{role}` | {total} | {direct} | {inh} | "
            f"{direct+inh} ({eff_pct}) | {gap} |"
        )
    lines.append("")

    # Covered tight loops — render before gaps so reviewers see the
    # "explained" non-coverage first.
    any_loops = any(loops for loops in loops_by_role.values())
    if any_loops:
        lines.append("## Tight loops (covered — one `record_step` covers a batch)")
        lines.append("")
        for role, loops in loops_by_role.items():
            if not loops:
                continue
            lines.append(f"### `{role}` — {len(loops)} loop(s)")
            lines.append("")
            for loop in loops:
                members = loop["member_steps"]
                lines.append(
                    f"- step **{loop['leader_step']}** "
                    f"`{loop['tool']}` (leader) → "
                    f"steps {members[0]}-{members[-1]} ×{len(members)} "
                    f"(followers)"
                )
                excerpt = _truncate(loop["leader_reasoning"], 200)
                lines.append(f"  > {excerpt}")
            lines.append("")

    lines.append("## Tool distribution per role")
    lines.append("")
    for role, recs in per_role.items():
        counter = Counter(r.get("tool", "?") for r in recs)
        lines.append(f"### `{role}`")
        lines.append("")
        if not counter:
            lines.append("_(no gradable tool calls)_")
            lines.append("")
            continue
        for tool, n in counter.most_common():
            lines.append(f"- `{tool}` — {n}")
        lines.append("")

    lines.append("## Reasoning length (characters)")
    lines.append("")
    lines.append("| Role | n | min | median | mean | max |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for role, recs in per_role.items():
        s = _length_stats(r.get("reasoning", "") for r in recs)
        lines.append(
            f"| `{role}` | {s['n']} | {s['min']} | "
            f"{s['median']} | {s['mean']} | {s['max']} |"
        )
    lines.append("")

    # Genuine gaps only — covered tight-loop followers are reported
    # above, not here. Saves reviewer attention for calls that truly
    # lack reasoning.
    lines.append("## Genuine gaps — calls without reasoning AND not in a tight loop")
    lines.append("")
    any_gaps = False
    for role, recs in per_role.items():
        covered = _covered_steps(loops_by_role[role])
        gaps = [
            r for r in recs
            if not (r.get("reasoning") or "").strip()
            and r.get("step") not in covered
        ]
        if not gaps:
            continue
        any_gaps = True
        lines.append(f"### `{role}` — {len(gaps)} gap(s)")
        lines.append("")
        for r in gaps:
            lines.append(
                f"- step {r.get('step', '?')} · `{r.get('tool', '?')}` "
                f"· args=`{_truncate(_format_args(r.get('args_summary')), 90)}`"
            )
        lines.append("")
    if not any_gaps:
        lines.append(
            "_None — every uncovered call has reasoning attached "
            "(remaining gaps are all inherited via tight-loop)._"
        )
        lines.append("")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Spreadsheet (CSV) export
# ---------------------------------------------------------------------------


def write_grading_csv(
    out_path: Path,
    per_role: Dict[str, List[Dict[str, Any]]],
) -> int:
    """Write one row per gradable tool call. Returns the row count.

    Extra columns vs the raw observation log:

    * ``inherited_from_step``: int (leader step) if this call lacks its
      own ``reasoning`` but is a member of a covered tight loop;
      empty otherwise.
    * ``effective_reasoning``: the rationale this row should be graded
      against — the row's own reasoning if present, otherwise the
      tight-loop leader's reasoning if inherited. Lets a rater filter
      "rows worth grading" without having to cross-reference leaders.
    """
    fieldnames = [
        "role", "step", "tool", "risk_tier", "success",
        "duration_s", "args_summary", "result_summary",
        "reasoning", "inherited_from_step", "effective_reasoning",
    ] + [axis for axis, _ in RUBRIC_AXES] + ["notes"]
    n = 0
    with out_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for role, recs in per_role.items():
            loops = identify_tight_loops(recs)
            leader_map = _leader_for_step(loops)
            for r in recs:
                step = r.get("step", "")
                own = (r.get("reasoning") or "").strip()
                inherited = leader_map.get(step)
                if own:
                    effective = own
                    inherit_from = ""
                elif inherited:
                    effective = inherited["leader_reasoning"]
                    inherit_from = inherited["leader_step"]
                else:
                    effective = ""
                    inherit_from = ""
                row = {
                    "role": role,
                    "step": step,
                    "tool": r.get("tool", ""),
                    "risk_tier": r.get("risk_tier", ""),
                    "success": r.get("success", ""),
                    "duration_s": r.get("duration_s", ""),
                    "args_summary": _format_args(r.get("args_summary")),
                    "result_summary": (r.get("result_summary") or "")[:500],
                    "reasoning": own,
                    "inherited_from_step": inherit_from,
                    "effective_reasoning": effective,
                }
                for axis, _desc in RUBRIC_AXES:
                    row[axis] = ""
                row["notes"] = ""
                w.writerow(row)
                n += 1
    return n


# ---------------------------------------------------------------------------
# Top-level review() entry point
# ---------------------------------------------------------------------------


def review_session(
    session_dir: Path,
    *,
    roles: Optional[Sequence[str]] = None,
    fmt: str = "both",
    include_file_io: bool = False,
) -> Dict[str, Any]:
    """Generate review artifacts for one session.

    Args:
        session_dir: Path to a session directory (the one containing
            ``observation_log.jsonl`` + per-role logs).
        roles: Optional subset of roles to include. Defaults to all
            roles found in ``session_dir``.
        fmt: One of ``"md"`` (Markdown only), ``"csv"`` (CSV only), or
            ``"both"``.
        include_file_io: If True, keep Bash/Read/Write/Edit calls in
            the review (off by default).

    Returns:
        Dict with the list of written file paths and per-role counts.
    """
    if not session_dir.exists() or not session_dir.is_dir():
        raise FileNotFoundError(f"session_dir does not exist: {session_dir}")
    fmt = fmt.lower()
    if fmt not in {"md", "csv", "both"}:
        raise ValueError(f"fmt must be one of md/csv/both, got {fmt!r}")

    available = discover_roles(session_dir)
    if roles:
        available = [r for r in available if r in roles]
    if not available:
        raise FileNotFoundError(
            f"no per-role observation logs in {session_dir} "
            f"(expected files like biologist_observation_log.jsonl)"
        )

    per_role: Dict[str, List[Dict[str, Any]]] = {}
    for role in available:
        recs = load_role_records(session_dir, role)
        per_role[role] = filter_gradable(recs, include_file_io=include_file_io)

    written: List[str] = []

    if fmt in ("md", "both"):
        for role, recs in per_role.items():
            out = session_dir / f"{role}_reasoning_review.md"
            out.write_text(
                render_role_review(role, recs, session_id=session_dir.name)
            )
            written.append(str(out))

        summary_path = session_dir / "reasoning_summary.md"
        summary_path.write_text(
            render_summary(session_dir, per_role, include_file_io=include_file_io)
        )
        written.append(str(summary_path))

    if fmt in ("csv", "both"):
        csv_path = session_dir / "reasoning_grading.csv"
        write_grading_csv(csv_path, per_role)
        written.append(str(csv_path))

    return {
        "session_dir": str(session_dir),
        "roles": list(per_role.keys()),
        "per_role_counts": {role: len(recs) for role, recs in per_role.items()},
        "written": written,
    }
