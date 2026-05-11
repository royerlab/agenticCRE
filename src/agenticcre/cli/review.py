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
    lines: List[str] = []
    lines.append(f"# Reasoning review — `{role}` sub-agent")
    if session_id:
        lines.append(f"_Session: `{session_id}`_")
    lines.append("")
    lines.append(f"Total gradable tool calls: **{len(records)}**")
    n_reasoned = sum(1 for r in records if (r.get("reasoning") or "").strip())
    lines.append(f"With reasoning attached: **{n_reasoned}/{len(records)}**")
    lines.append("")
    lines.append("## Rubric (each axis: 1=poor, 5=strong)")
    for axis, desc in RUBRIC_AXES:
        lines.append(f"- **{axis}** — {desc}")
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
        lines.append(f"### Step {step} · `{tool}` · {success} {dur_str} [{risk}]")
        lines.append("")

        reasoning = (rec.get("reasoning") or "").strip()
        if reasoning:
            lines.append("**Reasoning:**")
            lines.append("")
            lines.append("> " + reasoning.replace("\n", "\n> "))
        else:
            lines.append("**Reasoning:** _(none captured — agent skipped `record_step`)_")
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
    lines: List[str] = []
    lines.append("# Reasoning review — run summary")
    lines.append(f"_Session dir:_ `{session_dir}`")
    lines.append("")

    total_calls = sum(len(v) for v in per_role.values())
    total_reasoned = sum(
        1 for recs in per_role.values()
          for r in recs
          if (r.get("reasoning") or "").strip()
    )
    lines.append(f"**Roles inspected:** {', '.join(per_role.keys()) or '(none)'}")
    lines.append(f"**Total gradable tool calls:** {total_calls}")
    if total_calls:
        lines.append(
            f"**With reasoning attached:** "
            f"{total_reasoned}/{total_calls} "
            f"({100*total_reasoned/total_calls:.0f}%)"
        )
    if not include_file_io:
        lines.append("_(Bash / Read / Write / Edit excluded from grading; "
                     "pass `--include-bash` to keep them.)_")
    lines.append("")

    lines.append("## Per-role coverage")
    lines.append("")
    lines.append("| Role | Gradable calls | With reasoning | Coverage |")
    lines.append("|---|---:|---:|---:|")
    for role, recs in per_role.items():
        n = len(recs)
        nr = sum(1 for r in recs if (r.get("reasoning") or "").strip())
        cov = f"{100*nr/n:.0f}%" if n else "n/a"
        lines.append(f"| `{role}` | {n} | {nr} | {cov} |")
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

    # Gaps: tool calls without reasoning
    lines.append("## Gaps — gradable calls without reasoning")
    lines.append("")
    any_gaps = False
    for role, recs in per_role.items():
        gaps = [r for r in recs if not (r.get("reasoning") or "").strip()]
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
        lines.append("_None — every gradable call has reasoning attached._")
        lines.append("")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Spreadsheet (CSV) export
# ---------------------------------------------------------------------------


def write_grading_csv(
    out_path: Path,
    per_role: Dict[str, List[Dict[str, Any]]],
) -> int:
    """Write one row per gradable tool call. Returns the row count."""
    fieldnames = [
        "role", "step", "tool", "risk_tier", "success",
        "duration_s", "args_summary", "result_summary", "reasoning",
    ] + [axis for axis, _ in RUBRIC_AXES] + ["notes"]
    n = 0
    with out_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for role, recs in per_role.items():
            for r in recs:
                row = {
                    "role": role,
                    "step": r.get("step", ""),
                    "tool": r.get("tool", ""),
                    "risk_tier": r.get("risk_tier", ""),
                    "success": r.get("success", ""),
                    "duration_s": r.get("duration_s", ""),
                    "args_summary": _format_args(r.get("args_summary")),
                    "result_summary": (r.get("result_summary") or "")[:500],
                    "reasoning": (r.get("reasoning") or "").strip(),
                }
                # Empty rubric columns for the rater to fill in.
                for axis, _ in RUBRIC_AXES:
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
