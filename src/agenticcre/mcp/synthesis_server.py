"""Synthesis MCP server.

Five MCP tools. The first two read the on-disk artifacts of a design session
and produce paper-ready outputs:

- ``report_subagent`` — writes ``design_report.md`` synthesizing the run's
  observation log + QC report + sequence + scores.
- ``verification_subagent`` — adversarial QC review. Reads the same
  artifacts, runs heuristic checks, returns a verdict in
  ``{ACCEPT, REVISE, MAJOR_REVISION}`` plus rationale.

Three more tools complete the server:

- ``record_step`` — sub-agent reasoning capture.
- ``read_session_report`` and ``write_session_report`` — served from
  ``session_reports.py``.

Design principles
=================

1. **Disk-first.** Both tools work entirely from session artifacts on
   disk. They do not rely on in-memory state, so they work after the
   agent has terminated.
2. **No new science.** They synthesize the existing observation log,
   compute_qc output, and design metadata — they do not propose new
   experiments or override the QC verdict.
3. **Evaluation-friendly.** The reports include the agent's reasoning
   trace verbatim so biologists can grade reasoning quality.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from claude_agent_sdk import tool
from agenticcre.mcp.server_factory import create_sdk_mcp_server

from .schema_utils import enrich_description
from .session_reports import read_session_report_mcp, write_session_report_mcp


_SAFE_ROLE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def _resolve_session_output_path(
    session_dir: Path,
    requested_path: Optional[str],
    default_name: str,
) -> Path:
    """Resolve an output path and require it to stay inside the session directory.

    Relative paths are interpreted relative to the session, not the process working
    directory. Resolving both paths also rejects existing symlinks that escape it.
    """
    root = session_dir.resolve()
    candidate = Path(requested_path) if requested_path else root / default_name
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = candidate.resolve()

    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("output_path must stay within session_dir") from exc

    return candidate


# =============================================================================
# Artifact loaders
# =============================================================================


def _load_observation_log(session_dir: Path) -> List[Dict[str, Any]]:
    """Load observation_log.jsonl. Returns [] if missing."""
    path = session_dir / "observation_log.jsonl"
    if not path.exists():
        return []
    records = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def _load_metadata(session_dir: Path) -> Dict[str, Any]:
    """Load session metadata.json. Returns {} if missing."""
    path = session_dir / "metadata.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return {}


def _load_qc_report(session_dir: Path) -> Optional[Dict[str, Any]]:
    """Load qc_report.json (written by the agent if QC was computed)."""
    path = session_dir / "qc_report.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return None


def _list_artifacts(session_dir: Path) -> Dict[str, List[str]]:
    """Inventory all artifacts in the session directory."""
    artifacts: Dict[str, List[str]] = {
        "trajectories": [],
        "fastas": [],
        "figures": [],
        "csvs": [],
        "jsons": [],
    }
    for p in session_dir.rglob("*"):
        if not p.is_file():
            continue
        rel = str(p.relative_to(session_dir))
        suffix = p.suffix.lower()
        if "trajectory" in p.name.lower() and suffix == ".csv":
            artifacts["trajectories"].append(rel)
        elif suffix in (".fa", ".fasta"):
            artifacts["fastas"].append(rel)
        elif suffix in (".png", ".jpg", ".jpeg", ".svg", ".pdf"):
            artifacts["figures"].append(rel)
        elif suffix == ".csv":
            artifacts["csvs"].append(rel)
        elif suffix == ".json" and p.name not in ("metadata.json", "qc_report.json"):
            artifacts["jsons"].append(rel)
    return artifacts


# =============================================================================
# Report subagent
# =============================================================================


def _build_design_report(session_dir: Path) -> str:
    """Synthesize a markdown design report from session artifacts."""
    metadata = _load_metadata(session_dir)
    obs = _load_observation_log(session_dir)
    qc = _load_qc_report(session_dir)
    artifacts = _list_artifacts(session_dir)

    lines: List[str] = []
    lines.append(f"# Design Report — session {metadata.get('session_id', 'unknown')}")
    lines.append("")
    lines.append(f"**Generated:** {metadata.get('end_time', metadata.get('start_time', '(unknown)'))}")
    if metadata.get("model"):
        lines.append(f"**Model:** {metadata['model']}")
    if metadata.get("goal"):
        lines.append(f"**Goal:** {metadata['goal']}")
    lines.append("")

    # Executive summary
    lines.append("## Executive Summary")
    lines.append("")
    if qc:
        status = qc.get("overall_status", "UNKNOWN")
        score = qc.get("composite_score", 0.0)
        ct = qc.get("target_celltype", "(unspecified)")
        tp = qc.get("timepoint", "")
        tp_str = f" @ {tp}" if tp else ""
        lines.append(
            f"Designed CRE for **{ct}{tp_str}**. "
            f"QC verdict: **{status}** (composite score {score:.3f})."
        )
        if qc.get("blocking_issues"):
            lines.append("")
            lines.append(f"**{len(qc['blocking_issues'])} blocking issue(s)** — see Quality Control below.")
    else:
        lines.append(
            "No QC report on disk. The agent did not invoke ``compute_qc_score``, "
            "or the run did not produce a final candidate sequence. See "
            "Reasoning Trace below."
        )
    lines.append("")

    # Methods (synthesized from observation log)
    lines.append("## Methods")
    lines.append("")
    if obs:
        lines.append(
            f"The agent executed {len(obs)} tool calls. Order, reasoning, and "
            "outcomes are recorded in ``observation_log.jsonl`` and rendered "
            "in the Reasoning Trace section below."
        )
        # Group by tool to summarize
        by_tool: Dict[str, int] = {}
        for r in obs:
            t = r.get("tool", "unknown")
            by_tool[t] = by_tool.get(t, 0) + 1
        if by_tool:
            lines.append("")
            lines.append("Tool invocation summary:")
            lines.append("")
            lines.append("| Tool | Calls | Risk tier |")
            lines.append("|---|---:|---|")
            for t, n in sorted(by_tool.items(), key=lambda x: -x[1]):
                # Find risk tier from first occurrence
                tier = next((r.get("risk_tier", "?") for r in obs if r.get("tool") == t), "?")
                lines.append(f"| `{t}` | {n} | {tier} |")
            lines.append("")
    else:
        lines.append("(no observation log found)")
        lines.append("")

    # Results
    lines.append("## Results")
    lines.append("")
    if qc:
        m = qc.get("metrics", {})
        if m.get("target_mean") is not None and m.get("background_mean") is not None:
            lines.append(
                f"- Predicted target activity: **{m['target_mean']:.3f}** (Decima units)"
            )
            lines.append(
                f"- Predicted background activity: **{m['background_mean']:.3f}**"
            )
        if m.get("log_gap") is not None:
            # The QC gate computes its log gap at epsilon 0.01, not the 0.1 the
            # optimizer maximises and the paper reports, so this line must not
            # print it under the bare name "log_gap". qc.py now declares the
            # formula beside the value; print what it declares, and fall back to
            # naming the epsilon only when an older report carries none.
            formula = m.get("log_gap_formula")
            epsilon = m.get("log_gap_epsilon")
            if formula:
                label = f"specificity, {formula}"
            elif epsilon is not None:
                label = f"specificity, ln(T+{epsilon:g}) - ln(B+{epsilon:g})"
            else:
                label = "specificity, QC log gap of undeclared epsilon"
            lines.append(f"- {label}: **{m['log_gap']:.3f}**")
            if not m.get("log_gap_is_canonical"):
                lines.append(
                    "  - Not the log_gap the optimizer maximises or the paper "
                    "reports. Do not compare it against one."
                )
        if m.get("n_off_targets"):
            lines.append(
                f"- Off-targets above 50% target: "
                f"**{m.get('off_targets_above_50pct_target', 0)} / {m['n_off_targets']}**"
            )
            lines.append(
                f"- Off-targets above target: "
                f"**{m.get('off_targets_above_target', 0)} / {m['n_off_targets']}**"
            )
        if m.get("naturalness") is not None:
            lines.append(f"- Polygraph naturalness: **{m['naturalness']:.3f}**")
        if m.get("expected_motifs"):
            lines.append(
                f"- Expected motifs: {len(m.get('motifs_found', []))} / "
                f"{len(m['expected_motifs'])} found"
            )
        lines.append("")
    else:
        lines.append("(no quantitative results — QC report missing)")
        lines.append("")

    # Quality Control (full QC report rendered as markdown)
    if qc:
        lines.append("## Quality Control")
        lines.append("")
        lines.append("```json")
        lines.append(json.dumps(qc, indent=2, default=str))
        lines.append("```")
        lines.append("")

    # Reasoning Trace
    lines.append("## Reasoning Trace")
    lines.append("")
    if obs:
        for rec in obs:
            step = rec.get("step", "?")
            tool = rec.get("tool", "unknown")
            tier = rec.get("risk_tier", "?")
            success = "\u2705" if rec.get("success") else "\u274c"
            duration = rec.get("duration_s")
            duration_str = f" ({duration:.2f}s)" if duration is not None else ""
            lines.append(f"### Step {step} {success} `{tool}` [{tier}]{duration_str}")
            lines.append("")
            reasoning = rec.get("reasoning", "").strip()
            if reasoning:
                # Quote the reasoning so it stands out
                for ln in reasoning.splitlines():
                    lines.append(f"> {ln}")
                lines.append("")
            args = rec.get("args_summary", "")
            if args:
                lines.append(f"**Args:** `{args}`")
            result = rec.get("result_summary", "")
            if result:
                lines.append(f"**Result:** `{result[:300]}{'...' if len(result) > 300 else ''}`")
            lines.append("")
    else:
        lines.append("(no observation log)")
        lines.append("")

    # Artifacts
    lines.append("## Artifacts")
    lines.append("")
    any_artifacts = False
    for kind, paths in artifacts.items():
        if paths:
            any_artifacts = True
            lines.append(f"**{kind.capitalize()}:** {len(paths)}")
            for p in paths[:10]:
                lines.append(f"- `{p}`")
            if len(paths) > 10:
                lines.append(f"- ... ({len(paths) - 10} more)")
            lines.append("")
    if not any_artifacts:
        lines.append("(no artifacts found)")
        lines.append("")

    # Reproducibility footer
    lines.append("## Reproducibility")
    lines.append("")
    lines.append(f"- Session directory: `{session_dir}`")
    lines.append(f"- Observation log: `observation_log.jsonl` ({len(obs)} records)")
    lines.append(f"- Tool-call event log: `tool_calls.jsonl`")
    lines.append("")
    return "\n".join(lines)


@tool(
    "report_subagent",
    enrich_description(
        "Synthesize a paper-ready design_report.md from the session's "
        "observation log + QC report + artifacts on disk. Reads disk-first; "
        "does not rely on in-memory state.",
        "report_subagent",
        when_to_use=(
            "Call at the end of a design run, after compute_qc_score has been "
            "called and any final artifacts (FASTA, trajectory CSVs) have been "
            "written. Produces ``<session_dir>/design_report.md``."
        ),
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "session_dir": {
                "type": "string",
                "description": "Directory containing the session artifacts "
                              "(observation_log.jsonl, metadata.json, etc.). "
                              "Typically the FileLoggingHooks session directory.",
            },
            "output_path": {
                "type": "string",
                "description": "Optional path for the report file. Defaults "
                              "to ``<session_dir>/design_report.md`` and must "
                              "remain inside ``session_dir``.",
            },
        },
        "required": ["session_dir"],
    },
)
async def report_subagent_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Generate design_report.md for a session."""
    session_dir = Path(args["session_dir"]).resolve()
    if not session_dir.exists() or not session_dir.is_dir():
        return {
            "content": [{"type": "text", "text": json.dumps({
                "error": f"session_dir does not exist or is not a directory: {session_dir}",
            })}],
        }
    try:
        output_path = _resolve_session_output_path(
            session_dir,
            args.get("output_path"),
            "design_report.md",
        )
    except ValueError as exc:
        return {
            "content": [{"type": "text", "text": json.dumps({
                "error": str(exc),
            })}],
        }
    report = await asyncio.to_thread(_build_design_report, session_dir)
    await asyncio.to_thread(output_path.parent.mkdir, parents=True, exist_ok=True)
    await asyncio.to_thread(output_path.write_text, report)

    obs_count = len(_load_observation_log(session_dir))
    return {
        "content": [{"type": "text", "text": json.dumps({
            "report_path": str(output_path),
            "size_bytes": len(report),
            "observation_count": obs_count,
            "qc_present": _load_qc_report(session_dir) is not None,
        }, indent=2)}],
    }


# =============================================================================
# Verification subagent
# =============================================================================


_VALID_VERDICTS = ("ACCEPT", "REVISE", "MAJOR_REVISION")


def _verify_design(session_dir: Path) -> Dict[str, Any]:
    """Adversarial review of a design session.

    Returns:
        ``{verdict, rationale, checks, blocking_issues, warnings,
        recommendations, failed_tool_calls}`` where verdict is one of
        ACCEPT / REVISE / MAJOR_REVISION and ``failed_tool_calls`` counts the
        observation-log records whose ``success`` field is False.
    """
    obs = _load_observation_log(session_dir)
    qc = _load_qc_report(session_dir)
    metadata = _load_metadata(session_dir)
    artifacts = _list_artifacts(session_dir)

    checks: List[Dict[str, Any]] = []
    blocking: List[str] = []
    warnings_: List[str] = []
    recommendations: List[str] = []

    # Check 1: observation log exists and is non-trivial
    if not obs:
        blocking.append("No observation log found — cannot audit reasoning.")
    elif len(obs) < 2:
        warnings_.append(
            f"Only {len(obs)} tool call(s) recorded. A typical design run "
            "involves clarification + planning + execution + validation."
        )
    checks.append({
        "name": "observation_log_present",
        "passed": bool(obs),
        "detail": f"{len(obs)} tool call(s) recorded",
    })

    # Check 2: HIGH-risk tool calls have non-empty reasoning
    high_no_reasoning = [
        r for r in obs
        if r.get("risk_tier") == "HIGH" and not (r.get("reasoning") or "").strip()
    ]
    if high_no_reasoning:
        blocking.append(
            f"{len(high_no_reasoning)} HIGH-risk tool call(s) have no reasoning. "
            "Cannot evaluate whether Opus reasoned about its choice."
        )
        recommendations.append(
            "Re-run with reasoning capture; check that AssistantMessage TextBlock "
            "or ThinkingBlock fired before each HIGH-risk tool."
        )
    checks.append({
        "name": "high_risk_reasoning_captured",
        "passed": len(high_no_reasoning) == 0,
        "detail": f"{len(high_no_reasoning)} HIGH-risk call(s) with empty reasoning",
    })

    # Check 3: at least one optimization or design tool was invoked
    # Must stay in sync with hooks.optimization_tools. This set had drifted:
    # it listed coda_optimize (archived, never registered on any MCP server) and
    # omitted three live ones. The consequential omission was optimize_sequence
    # -- the dispatcher every model skill instructs, which delegates in-process
    # so the observation log records THAT name -- which made a real design run
    # look exploratory. Advisory only (appends to warnings_, never blocking),
    # but the false negative hit zebrafish too.
    design_tools = {
        "decima_optimize", "decima_optimize_seeds", "similarity_optimize",
        "multi_init_optimize", "ledidi_optimize", "ledidi_edit",
        "grelu_optimize", "mammalian_optimize", "optimize_sequence",
    }
    design_calls = [r for r in obs if r.get("tool") in design_tools]
    if not design_calls:
        warnings_.append(
            "No optimization tool was invoked. The session may be exploratory "
            "rather than a design run."
        )
    checks.append({
        "name": "design_tool_invoked",
        "passed": bool(design_calls),
        "detail": f"{len(design_calls)} optimization call(s)",
    })

    # Check 4: QC was computed
    if qc is None:
        warnings_.append(
            "No QC report on disk. The agent did not call ``compute_qc_score``."
        )
        recommendations.append(
            "Call ``compute_qc_score`` before finalizing the design."
        )
    checks.append({
        "name": "qc_computed",
        "passed": qc is not None,
        "detail": "qc_report.json present" if qc else "missing qc_report.json",
    })

    # Check 5: QC verdict is not FAIL
    qc_failed = qc and qc.get("overall_status") == "FAIL"
    if qc_failed:
        blocking.append(
            f"QC verdict is FAIL: {len(qc.get('blocking_issues', []))} blocking "
            "issue(s)."
        )
        for issue in qc.get("blocking_issues", []):
            blocking.append(f"  - {issue}")
        for rec in qc.get("recommendations", []):
            recommendations.append(rec)
    checks.append({
        "name": "qc_not_failed",
        "passed": not qc_failed,
        "detail": (qc.get("overall_status") if qc else "no QC"),
    })

    # Check 6: artifacts present
    has_trajectory = bool(artifacts["trajectories"])
    has_fasta = bool(artifacts["fastas"])
    if design_calls and not has_trajectory:
        warnings_.append(
            "Optimization was run but no trajectory CSV is present. The "
            "design may not be reproducible."
        )
    checks.append({
        "name": "trajectory_artifact_present",
        "passed": has_trajectory or not design_calls,
        "detail": f"{len(artifacts['trajectories'])} trajectory file(s)",
    })
    # ``has_fasta`` was computed here and never read, so a session that wrote
    # no sequence at all could still be accepted. A verdict of ACCEPT with no
    # sequence artifact gives downstream review nothing to review.
    if not has_fasta:
        warnings_.append(
            "No FASTA artifact is present. The session produced no sequence "
            "file for downstream review."
        )
        recommendations.append(
            "Write the final candidate sequence to a FASTA in the session "
            "directory before accepting the run."
        )
    checks.append({
        "name": "sequence_artifact_present",
        "passed": has_fasta,
        "detail": f"{len(artifacts['fastas'])} FASTA file(s)",
    })

    # Check 7: tool calls actually succeeded.
    # Checks 1-6 read structure only: which tools were invoked, whether
    # reasoning was captured, which files are on disk. None of them read the
    # ``success`` field that hooks.rebuild_observation_log_from_tool_calls and
    # sdk.subagent_transcript write on every record. A run whose calls all
    # errored -- CUDA OOM, for instance -- therefore passed every check and
    # returned ACCEPT on a stale QC report and a leftover trajectory.
    # ``success`` is True / False / None, where None means pending, so compare
    # against False rather than testing truthiness.
    failed = [r for r in obs if r.get("success") is False]
    live_design_calls = [r for r in design_calls if r.get("success") is not False]
    if design_calls and not live_design_calls:
        blocking.append(
            f"All {len(design_calls)} optimization call(s) failed "
            f"({len(failed)} of {len(obs)} tool call(s) failed overall). "
            "The run produced no successful design step."
        )
        recommendations.append(
            "Read the failed calls in ``observation_log.jsonl`` and re-run the "
            "optimization; any QC report on disk predates this session."
        )
    elif failed:
        warnings_.append(
            f"{len(failed)} of {len(obs)} tool call(s) failed. Check that the "
            "reported design rests on the calls that succeeded."
        )
    checks.append({
        "name": "design_tool_succeeded",
        "passed": bool(live_design_calls) or not design_calls,
        "detail": (
            f"{len(live_design_calls)} of {len(design_calls)} optimization "
            f"call(s) succeeded; {len(failed)} of {len(obs)} tool call(s) failed"
        ),
    })

    # Decide verdict
    if blocking:
        verdict = "MAJOR_REVISION"
    elif warnings_:
        verdict = "REVISE"
    else:
        verdict = "ACCEPT"

    rationale_parts = [
        f"Reviewed {len(obs)} tool call(s) ({len(failed)} failed), QC: "
        f"{(qc or {}).get('overall_status', 'absent')}, "
        f"{len(checks)} check(s) run.",
    ]
    if blocking:
        rationale_parts.append(f"{len(blocking)} blocking issue(s) trigger MAJOR_REVISION.")
    elif warnings_:
        rationale_parts.append(f"{len(warnings_)} warning(s) trigger REVISE.")
    else:
        rationale_parts.append(
            "All structural checks passed; design is ready for downstream review."
        )

    return {
        "verdict": verdict,
        "rationale": " ".join(rationale_parts),
        "checks": checks,
        "blocking_issues": blocking,
        "warnings": warnings_,
        "recommendations": recommendations,
        "failed_tool_calls": len(failed),
        "session_dir": str(session_dir),
    }


@tool(
    "verification_subagent",
    enrich_description(
        "Adversarial QC review of a design session. Reads observation log, "
        "QC report, and artifacts on disk; runs structural checks; returns a "
        "verdict in {ACCEPT, REVISE, MAJOR_REVISION} with rationale.",
        "verification_subagent",
        when_to_use=(
            "Call after report_subagent has produced design_report.md, or "
            "independently to audit a previous session's artifacts."
        ),
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "session_dir": {
                "type": "string",
                "description": "Directory containing the session artifacts.",
            },
            "output_path": {
                "type": "string",
                "description": "Optional path for the verification report file. "
                              "Defaults to ``<session_dir>/verification_report.md`` "
                              "and must remain inside ``session_dir``.",
            },
        },
        "required": ["session_dir"],
    },
)
async def verification_subagent_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    """Verify a design session and write verification_report.md."""
    session_dir = Path(args["session_dir"]).resolve()
    if not session_dir.exists() or not session_dir.is_dir():
        return {
            "content": [{"type": "text", "text": json.dumps({
                "error": f"session_dir does not exist or is not a directory: {session_dir}",
            })}],
        }
    try:
        output_path = _resolve_session_output_path(
            session_dir,
            args.get("output_path"),
            "verification_report.md",
        )
    except ValueError as exc:
        return {
            "content": [{"type": "text", "text": json.dumps({
                "error": str(exc),
            })}],
        }
    result = await asyncio.to_thread(_verify_design, session_dir)

    # Render markdown
    lines: List[str] = []
    verdict = result["verdict"]
    emoji = {"ACCEPT": "\u2705", "REVISE": "\u26a0\ufe0f", "MAJOR_REVISION": "\u274c"}[verdict]
    lines.append(f"# Verification Report")
    lines.append("")
    lines.append(f"**Verdict:** {emoji} **{verdict}**")
    lines.append(f"**Session:** `{result['session_dir']}`")
    lines.append("")
    lines.append("## Rationale")
    lines.append("")
    lines.append(result["rationale"])
    lines.append("")
    lines.append("## Checks")
    lines.append("")
    lines.append("| Check | Status | Detail |")
    lines.append("|---|---|---|")
    for c in result["checks"]:
        status = "\u2705 PASS" if c["passed"] else "\u274c FAIL"
        lines.append(f"| `{c['name']}` | {status} | {c['detail']} |")
    lines.append("")
    if result["blocking_issues"]:
        lines.append("## Blocking issues")
        lines.append("")
        for b in result["blocking_issues"]:
            lines.append(f"- {b}")
        lines.append("")
    if result["warnings"]:
        lines.append("## Warnings")
        lines.append("")
        for w in result["warnings"]:
            lines.append(f"- {w}")
        lines.append("")
    if result["recommendations"]:
        lines.append("## Recommendations")
        lines.append("")
        for r in result["recommendations"]:
            lines.append(f"- {r}")
        lines.append("")
    await asyncio.to_thread(output_path.parent.mkdir, parents=True, exist_ok=True)
    await asyncio.to_thread(output_path.write_text, "\n".join(lines))

    return {"content": [{"type": "text", "text": json.dumps({
        **result,
        "report_path": str(output_path),
    }, indent=2, default=str)}]}


# =============================================================================
# record_step — sub-agent reasoning capture
# =============================================================================
#
# Background: the Claude Agent SDK's ``query()`` mode strips text/thinking
# blocks from sub-agent assistant messages before forwarding to the parent
# stream. The orchestrator (and therefore observation_log.jsonl) never
# sees per-tool reasoning from inside a sub-agent. To make sub-agent
# reasoning visible for biologist evaluation, each sub-agent's
# prompt mandates calling ``record_step`` BEFORE every other tool call.
# The session-end hook (``_split_observation_log_by_role``) strips
# ``record_step`` entries from per-role logs and propagates their
# ``reasoning`` into the next sibling tool call.
#
# Writes one JSONL line per call to ``${AGENTICCRE_SESSION_DIR}/
# {role}_reasoning.jsonl`` so the trace also exists independent of the
# observation log (useful when the session is interrupted).


@tool(
    "record_step",
    enrich_description(
        "Record reasoning before invoking a tool. Sub-agents MUST call "
        "this immediately before every non-trivial tool call. The "
        "reasoning is later spliced into observation_log so biologists "
        "can grade the agent's per-step rationale (M7).",
        "record_step",
        when_to_use=(
            "Sub-agents only. Call once before each non-trivial tool "
            "call: pass your role, your reasoning, the tool you're "
            "about to invoke, and a one-line summary of its args."
        ),
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "role": {
                "type": "string",
                "pattern": "^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$",
                "maxLength": 64,
                "description": "Sub-agent role (e.g. 'biologist', "
                              "'ai-ml-scientist', 'comp-biologist').",
            },
            "reasoning": {
                "type": "string",
                "description": "Why you are about to call the next "
                              "tool — what you expect, why this tool "
                              "and not another, what you'll do if it "
                              "returns nothing useful.",
            },
            "intended_tool": {
                "type": "string",
                "description": "Bare name (no mcp__ prefix) of the "
                              "tool you are about to invoke.",
            },
            "intended_args_summary": {
                "type": "string",
                "description": "One-line summary of the args you'll "
                              "pass — celltype, gene names, key flags.",
            },
        },
        "required": ["role", "reasoning", "intended_tool"],
    },
)
async def record_step_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    role = args.get("role", "subagent") or "subagent"
    reasoning = args.get("reasoning", "") or ""
    intended_tool = args.get("intended_tool", "") or ""
    intended_args_summary = args.get("intended_args_summary", "") or ""

    if not _SAFE_ROLE_RE.fullmatch(role):
        return {
            "content": [{"type": "text", "text": json.dumps({
                "status": "error",
                "error": "role must contain only letters, digits, underscores, or hyphens",
            })}],
        }

    session_dir_str = os.environ.get("AGENTICCRE_SESSION_DIR")
    written_to: Optional[str] = None
    if session_dir_str:
        try:
            session_dir = Path(session_dir_str).resolve()
            if not session_dir.exists() or not session_dir.is_dir():
                raise ValueError("AGENTICCRE_SESSION_DIR is not an existing directory")
            out = _resolve_session_output_path(
                session_dir,
                None,
                f"{role}_reasoning.jsonl",
            )
            record = {
                "timestamp": datetime.now().isoformat(),
                "role": role,
                "reasoning": reasoning,
                "intended_tool": intended_tool,
                "intended_args_summary": intended_args_summary,
            }
            with out.open("a") as f:
                f.write(json.dumps(record, default=str) + "\n")
            written_to = str(out)
        except Exception as e:
            return {
                "content": [{"type": "text", "text": json.dumps({
                    "status": "error",
                    "error": f"failed to write reasoning log: {e}",
                })}],
            }

    return {
        "content": [{"type": "text", "text": json.dumps({
            "status": "recorded",
            "role": role,
            "intended_tool": intended_tool,
            "written_to": written_to,
        })}],
    }


# =============================================================================
# Server factory
# =============================================================================


def create_synthesis_server():
    """Create the synthesis MCP server."""
    return create_sdk_mcp_server(
        "synthesis",
        version="1.0.0",
        tools=[
            report_subagent_mcp,
            verification_subagent_mcp,
            record_step_mcp,
            read_session_report_mcp,
            write_session_report_mcp,
        ],
    )
