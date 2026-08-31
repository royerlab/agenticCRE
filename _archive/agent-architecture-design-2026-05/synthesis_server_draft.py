"""
MCP server for synthesis subagents.

Adapted from SpatialAgent's `tool/subagent.py` (see
`docs/architecture/SpatialAgent_architecture.md` §6) but specialized for
CRE design artifacts: observation_log.jsonl, trajectory CSVs, and motif
analysis outputs.

Tools (2):
  - report_subagent: Multi-pass synthesis of a design run into a
    publication-ready markdown report. Reads observation_log.jsonl,
    summarises tool calls, picks up trajectory CSVs and motif tables,
    optionally vision-interprets PNGs.
  - verification_subagent: Adversarial check of stated conclusions
    against the same artifacts. Returns a scored verification report
    with ACCEPT / REVISE / MAJOR REVISION verdict.

Both tools are *self-contained MCP tools* — they re-read artifacts from
disk rather than depending on in-memory state, so they work even when
called from a fresh agent turn or via `query()` one-shot mode.

The vision-LLM path uses Anthropic's vision API directly (not the SDK's
sub-agent surface) to keep this module decoupled from agent.py and
runnable from any MCP context.
"""

from __future__ import annotations

import asyncio
import base64
import glob
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from claude_agent_sdk import create_sdk_mcp_server, tool

from agenticcre.mcp.schema_utils import enrich_description


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _read_observation_log(session_dir: Path) -> List[Dict[str, Any]]:
    path = session_dir / "observation_log.jsonl"
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _glob_artifacts(session_dir: Path) -> Dict[str, List[Path]]:
    """Find figures, CSVs, JSONs, sequence FASTAs in the session dir."""
    figures: List[Path] = []
    for ext in ("png", "jpg", "jpeg", "svg", "pdf"):
        figures.extend(session_dir.rglob(f"*.{ext}"))
    csvs = list(session_dir.rglob("*.csv"))
    jsons = [
        p for p in session_dir.rglob("*.json")
        if p.name not in {"observation_log.json", "metadata.json"}
        and not p.name.endswith(".jsonl")
    ]
    fastas = list(session_dir.rglob("*.fa")) + list(session_dir.rglob("*.fasta"))
    return {
        "figures": sorted(figures),
        "csvs": sorted(csvs),
        "jsons": sorted(jsons),
        "fastas": sorted(fastas),
    }


def _summarize_csv(path: Path, max_rows: int = 3) -> str:
    """Lightweight CSV summary — no pandas dep enforced (uses if available)."""
    try:
        import pandas as pd  # type: ignore

        df = pd.read_csv(path)
        rows, cols = df.shape
        lines = [f"**{path.name}** — {rows} rows × {cols} cols"]
        col_preview = ", ".join(map(str, df.columns[:8]))
        if len(df.columns) > 8:
            col_preview += f", … (+{len(df.columns)-8} more)"
        lines.append(f"Columns: {col_preview}")

        numeric = df.select_dtypes(include="number").columns[:4]
        for col in numeric:
            try:
                lines.append(
                    f"- {col}: mean={df[col].mean():.4g}, "
                    f"min={df[col].min():.4g}, max={df[col].max():.4g}"
                )
            except Exception:
                pass
        try:
            lines.append("```")
            lines.append(df.head(max_rows).to_string(index=False))
            lines.append("```")
        except Exception:
            pass
        return "\n".join(lines)
    except Exception as exc:
        return f"**{path.name}** — could not summarize: {exc}"


def _summarize_json(path: Path, max_chars: int = 2000) -> str:
    try:
        with open(path) as f:
            content = json.load(f)
        text = json.dumps(content, indent=2, default=str)
        if len(text) > max_chars:
            text = text[:max_chars] + "\n…(truncated)"
        return f"**{path.name}**\n```json\n{text}\n```"
    except Exception as exc:
        return f"**{path.name}** — could not parse: {exc}"


def _format_observation_history(rows: List[Dict[str, Any]], limit: int = 30) -> str:
    if not rows:
        return "_(no observations recorded)_"
    rendered: List[str] = []
    for row in rows[:limit]:
        step = row.get("step", "?")
        tool = row.get("tool", row.get("tool_full", "unknown"))
        ok = "✓" if row.get("success", True) else "✗"
        args = row.get("args")
        result = row.get("result_summary", "")
        if isinstance(args, dict):
            args_text = ", ".join(f"{k}={_short(v)}" for k, v in list(args.items())[:5])
        else:
            args_text = _short(args)
        result_text = result[:300] + ("…" if len(result) > 300 else "")
        rendered.append(
            f"**Step {step}** {ok} `{tool}({args_text})`\n  → {result_text}"
        )
    return "\n\n".join(rendered)


def _short(value: Any, n: int = 80) -> str:
    text = str(value) if value is not None else ""
    return text[:n] + ("…" if len(text) > n else "")


async def _vision_interpret(
    figure_paths: List[Path],
    context: str,
    model: str,
    max_figures: int = 8,
) -> Dict[str, str]:
    """Call Anthropic vision on up to N figures. Returns {filename: interpretation}.

    Skips silently if no API key is configured. The agent runs fine without
    figure interpretation; it just produces a less rich report.
    """
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return {}
    try:
        from anthropic import Anthropic  # type: ignore
    except ImportError:
        return {}

    client = Anthropic()
    interpretations: Dict[str, str] = {}

    for fig in figure_paths[:max_figures]:
        if fig.suffix.lower() in (".pdf", ".svg"):
            # Skip non-raster formats — Claude vision wants PNG/JPEG/WEBP/GIF.
            continue
        try:
            data = fig.read_bytes()
            if len(data) > 4_500_000:
                # Anthropic per-image limit is 5MB; resize via PIL if available.
                try:
                    from PIL import Image  # type: ignore
                    import io
                    import math

                    img = Image.open(fig)
                    scale = math.sqrt(4_500_000 / len(data))
                    new_size = (
                        max(int(img.width * scale), 200),
                        max(int(img.height * scale), 200),
                    )
                    buf = io.BytesIO()
                    img.resize(new_size, Image.Resampling.LANCZOS).save(buf, format="PNG")
                    data = buf.getvalue()
                except Exception:
                    continue

            mime = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
                ".gif": "image/gif",
            }.get(fig.suffix.lower(), "image/png")

            b64 = base64.standard_b64encode(data).decode()

            response = await asyncio.to_thread(
                client.messages.create,
                model=model,
                max_tokens=600,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image",
                                "source": {
                                    "type": "base64",
                                    "media_type": mime,
                                    "data": b64,
                                },
                            },
                            {
                                "type": "text",
                                "text": (
                                    f"Analyze this figure from a CRE-design run.\n"
                                    f"Filename: {fig.name}\n"
                                    f"Context: {context[:500]}\n\n"
                                    "In 150-250 words, describe (1) what the plot shows "
                                    "(axes, traces), (2) the key pattern or trajectory, "
                                    "(3) what it implies for the design goal. Be concrete."
                                ),
                            },
                        ],
                    }
                ],
            )
            text = "".join(b.text for b in response.content if b.type == "text")
            interpretations[fig.name] = text
        except Exception as exc:
            interpretations[fig.name] = f"_(vision interpretation failed: {exc})_"
    return interpretations


def _build_report_markdown(
    *,
    goal: str,
    organism: str,
    session_dir: Path,
    observations: List[Dict[str, Any]],
    artifacts: Dict[str, List[Path]],
    figure_interpretations: Dict[str, str],
) -> str:
    """Format the report. Self-contained — no extra LLM call.

    The SpatialAgent version uses an LLM to write a narrative; we keep this
    deterministic so the artifact is reproducible from the same inputs and
    the user can see exactly what was synthesised. Future work can layer
    an LLM polish on top via a separate Claude call.
    """
    lines: List[str] = []
    lines.append(f"# Design Report — {goal or '(unspecified goal)'}\n")
    lines.append(f"**Session:** `{session_dir.name}`  ")
    lines.append(f"**Organism:** {organism}  ")
    lines.append(f"**Total tool calls:** {len(observations)}")
    success_count = sum(1 for r in observations if r.get("success", True))
    if observations:
        lines.append(
            f"  ({success_count}/{len(observations)} successful, "
            f"{len(observations) - success_count} failures)"
        )
    lines.append("")

    # Artifact inventory
    lines.append("## Artifact inventory\n")
    lines.append(f"- **Figures:** {len(artifacts['figures'])}")
    lines.append(f"- **CSVs:** {len(artifacts['csvs'])}")
    lines.append(f"- **JSON sidecars:** {len(artifacts['jsons'])}")
    lines.append(f"- **FASTA outputs:** {len(artifacts['fastas'])}\n")

    # Tool-call breakdown
    counts: Dict[str, int] = {}
    for r in observations:
        counts[r.get("tool", "unknown")] = counts.get(r.get("tool", "unknown"), 0) + 1
    if counts:
        lines.append("## Tools used\n")
        for tool_name, count in sorted(counts.items(), key=lambda x: -x[1]):
            lines.append(f"- `{tool_name}`: {count}×")
        lines.append("")

    # Observation history
    lines.append("## Observation history (first 30 steps)\n")
    lines.append(_format_observation_history(observations, limit=30))
    lines.append("")

    # CSV summaries
    if artifacts["csvs"]:
        lines.append("## Data tables\n")
        for path in artifacts["csvs"][:8]:
            lines.append(_summarize_csv(path))
            lines.append("")

    # JSON summaries
    if artifacts["jsons"]:
        lines.append("## JSON outputs\n")
        for path in artifacts["jsons"][:5]:
            lines.append(_summarize_json(path))
            lines.append("")

    # FASTA outputs (sequences)
    if artifacts["fastas"]:
        lines.append("## Designed sequences\n")
        for path in artifacts["fastas"][:5]:
            try:
                content = path.read_text()
                preview = content[:1500]
                lines.append(f"**{path.name}**")
                lines.append("```")
                lines.append(preview)
                if len(content) > 1500:
                    lines.append("…(truncated)")
                lines.append("```\n")
            except Exception as exc:
                lines.append(f"**{path.name}** — could not read: {exc}\n")

    # Figure interpretations
    if figure_interpretations:
        lines.append("## Figure interpretations\n")
        for name, text in figure_interpretations.items():
            lines.append(f"### {name}\n")
            lines.append(text)
            lines.append("")

    # Figure gallery (relative paths)
    if artifacts["figures"]:
        lines.append("## Figure gallery\n")
        for fig in artifacts["figures"][:30]:
            try:
                rel = fig.relative_to(session_dir)
            except ValueError:
                rel = fig
            lines.append(f"- `{rel}`")
        lines.append("")

    return "\n".join(lines)


def _build_verification_markdown(
    *,
    goal: str,
    conclusions: str,
    observations: List[Dict[str, Any]],
    artifacts: Dict[str, List[Path]],
) -> str:
    """Deterministic verification scaffold.

    Like the report, this is a structured artifact rather than an LLM
    narrative. The agent / user can layer an adversarial LLM pass on top.
    """
    lines: List[str] = []
    lines.append("# Verification Report\n")
    lines.append(f"**Goal:** {goal}\n")
    lines.append(f"**Stated conclusions:**\n\n> {conclusions.strip()}\n")

    success_count = sum(1 for r in observations if r.get("success", True))
    failure_count = len(observations) - success_count
    lines.append("## Evidence base\n")
    lines.append(
        f"- **Tool calls:** {len(observations)} "
        f"({success_count} successful, {failure_count} failed)"
    )
    lines.append(f"- **Figures:** {len(artifacts['figures'])}")
    lines.append(f"- **Data tables:** {len(artifacts['csvs'])}")
    lines.append(f"- **JSON outputs:** {len(artifacts['jsons'])}")
    lines.append(f"- **FASTA outputs:** {len(artifacts['fastas'])}\n")

    # Heuristic alignment checks
    lines.append("## Heuristic alignment checks\n")
    goal_lower = goal.lower()
    cl_lower = conclusions.lower()
    used_tools = {r.get("tool", "") for r in observations}
    checks: List[str] = []

    def _yes(reason: str) -> str:
        return f"✅ {reason}"

    def _no(reason: str) -> str:
        return f"❌ {reason}"

    def _mb(reason: str) -> str:
        return f"⚠️ {reason}"

    if "optim" in goal_lower or "optim" in cl_lower:
        if any("optimize" in t for t in used_tools):
            checks.append(_yes("Optimization tool was invoked, matching goal"))
        else:
            checks.append(
                _no("Goal/conclusions mention optimization but no optimize* tool ran")
            )

    if "motif" in cl_lower:
        if any(t in {"jaspar_scan", "tfmodisco_discover"} for t in used_tools):
            checks.append(_yes("Motif analysis tool was invoked"))
        else:
            checks.append(
                _no("Conclusions mention motifs but no motif tool ran in this session")
            )

    if "specificity" in cl_lower or "specific" in cl_lower:
        if artifacts["csvs"]:
            checks.append(_yes("Trajectory CSVs are present (specificity verifiable)"))
        else:
            checks.append(_mb("Specificity claimed but no CSV trajectories saved"))

    if not checks:
        checks.append(_mb("No automated checks fired — conclusions are too generic"))

    lines.extend(checks)
    lines.append("")

    # Failure surface
    failures = [r for r in observations if not r.get("success", True)]
    lines.append("## Failures encountered\n")
    if not failures:
        lines.append("_(no tool failures)_\n")
    else:
        for r in failures[:10]:
            lines.append(
                f"- Step {r.get('step', '?')} `{r.get('tool', '?')}` failed: "
                f"{(r.get('error') or '?')[:200]}"
            )
        lines.append("")

    # Recommendation
    lines.append("## Recommendation\n")
    if any(c.startswith("❌") for c in checks):
        lines.append("**MAJOR REVISION** — automated checks contradict claims.\n")
    elif any(c.startswith("⚠️") for c in checks) or failure_count:
        lines.append("**REVISE** — supporting artifacts incomplete or some tools failed.\n")
    else:
        lines.append("**ACCEPT** — automated checks consistent with conclusions.\n")

    lines.append(
        "_Note: this is a deterministic scaffold based on tool-call patterns. "
        "For a critical adversarial review, ask the orchestrator to run "
        "an LLM verification pass over the same artifacts._"
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Bare implementations (also unit-testable without the SDK transport layer)
# ---------------------------------------------------------------------------


async def run_report_subagent(args: Dict[str, Any]) -> Dict[str, Any]:
    """Implementation of `report_subagent`.

    Kept as a free function so unit tests can call it without the SDK
    `@tool` wrapper, which produces a non-callable `SdkMcpTool` object.
    """
    session_dir = Path(args["session_dir"]).expanduser().resolve()
    if not session_dir.exists():
        msg = f"Session directory not found: {session_dir}"
        return {"content": [{"type": "text", "text": msg}], "isError": True}

    goal = args.get("goal", "")
    organism = args.get("organism", "zebrafish")
    interpret = args.get("interpret_figures", True)
    vision_model = args.get("vision_model", "claude-sonnet-4-5")

    observations = _read_observation_log(session_dir)
    artifacts = _glob_artifacts(session_dir)

    interpretations: Dict[str, str] = {}
    if interpret and artifacts["figures"]:
        interpretations = await _vision_interpret(
            artifacts["figures"],
            context=f"Goal: {goal}. Organism: {organism}. Session: {session_dir.name}.",
            model=vision_model,
        )

    report = _build_report_markdown(
        goal=goal,
        organism=organism,
        session_dir=session_dir,
        observations=observations,
        artifacts=artifacts,
        figure_interpretations=interpretations,
    )

    out = session_dir / "design_report.md"
    out.write_text(report)

    summary = (
        f"Wrote design report to {out}.\n"
        f"- Observations: {len(observations)}\n"
        f"- Figures: {len(artifacts['figures'])} "
        f"({len(interpretations)} vision-interpreted)\n"
        f"- CSVs: {len(artifacts['csvs'])}\n"
        f"- JSONs: {len(artifacts['jsons'])}\n"
        f"- FASTAs: {len(artifacts['fastas'])}"
    )
    return {"content": [{"type": "text", "text": summary}]}


async def run_verification_subagent(args: Dict[str, Any]) -> Dict[str, Any]:
    """Implementation of `verification_subagent` (testable without SDK)."""
    session_dir = Path(args["session_dir"]).expanduser().resolve()
    if not session_dir.exists():
        msg = f"Session directory not found: {session_dir}"
        return {"content": [{"type": "text", "text": msg}], "isError": True}

    goal = args.get("goal", "")
    conclusions = args.get("conclusions", "")

    observations = _read_observation_log(session_dir)
    artifacts = _glob_artifacts(session_dir)

    report = _build_verification_markdown(
        goal=goal,
        conclusions=conclusions,
        observations=observations,
        artifacts=artifacts,
    )

    out = session_dir / "verification.md"
    out.write_text(report)

    return {"content": [{"type": "text", "text": report}]}


# ---------------------------------------------------------------------------
# MCP tools (thin wrappers around the bare implementations)
# ---------------------------------------------------------------------------


@tool(
    "report_subagent",
    enrich_description(
        "Multi-pass synthesis of a completed design session into a "
        "publication-ready markdown report. Reads observation_log.jsonl, "
        "summarises tool calls and trajectories, picks up CSVs / FASTAs / "
        "JSONs, and (if ANTHROPIC_API_KEY is available) calls Claude vision "
        "on figures for interpretation. Writes design_report.md to the "
        "session directory.",
        "report_subagent",
        when_to_use=(
            "Call after a design run completes (e.g., after "
            "decima_optimize_seeds_wait) when the user wants a paper-ready "
            "summary of what was done and what was found."
        ),
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "session_dir": {
                "type": "string",
                "description": (
                    "Absolute path to the session directory containing "
                    "observation_log.jsonl + figures/CSVs (e.g., "
                    "logs/session_20260501_..._abc12345)."
                ),
            },
            "goal": {
                "type": "string",
                "description": "Original design goal (header text for the report).",
                "default": "",
            },
            "organism": {
                "type": "string",
                "description": "Organism for context (e.g., zebrafish).",
                "default": "zebrafish",
            },
            "interpret_figures": {
                "type": "boolean",
                "description": (
                    "Whether to call Claude vision on figures. Requires "
                    "ANTHROPIC_API_KEY. Adds ~2-5K tokens per figure."
                ),
                "default": True,
            },
            "vision_model": {
                "type": "string",
                "description": "Claude model id for figure interpretation.",
                "default": "claude-sonnet-4-5",
            },
        },
        "required": ["session_dir"],
    },
)
async def report_subagent_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    return await run_report_subagent(args)


@tool(
    "verification_subagent",
    enrich_description(
        "Adversarial check of stated conclusions against the same artifacts "
        "report_subagent reads. Runs heuristic alignment checks (was the "
        "claimed tool actually used? do CSV trajectories exist for claimed "
        "specificity? did anything fail?). Writes verification.md to the "
        "session directory and returns a verdict: ACCEPT / REVISE / MAJOR "
        "REVISION.",
        "verification_subagent",
        when_to_use=(
            "Call after stating conclusions to QC them against the actual "
            "tool-call history before reporting to the user."
        ),
        risk_tier="LOW",
    ),
    {
        "type": "object",
        "properties": {
            "session_dir": {
                "type": "string",
                "description": "Absolute path to the session directory.",
            },
            "goal": {
                "type": "string",
                "description": "Original design goal.",
                "default": "",
            },
            "conclusions": {
                "type": "string",
                "description": (
                    "Plain-text conclusions to verify, "
                    "e.g. '1) Specificity 0.15. 2) ETV2 motif present.'"
                ),
            },
        },
        "required": ["session_dir", "conclusions"],
    },
)
async def verification_subagent_mcp(args: Dict[str, Any]) -> Dict[str, Any]:
    return await run_verification_subagent(args)


# ---------------------------------------------------------------------------
# Server factory
# ---------------------------------------------------------------------------


def create_synthesis_server():
    """Create the synthesis MCP server with report + verification subagents."""
    return create_sdk_mcp_server(
        "synthesis",
        version="1.0.0",
        tools=[report_subagent_mcp, verification_subagent_mcp],
    )
