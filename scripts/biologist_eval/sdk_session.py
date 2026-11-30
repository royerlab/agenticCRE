"""Production SDK session restricted to the two roles and observational RNA analysis."""
import asyncio
import os
from tempfile import TemporaryDirectory

from claude_agent_sdk import HookMatcher

from agenticcre.agent import AgenticCREAgent
from agenticcre.sdk.execution_profile import SESSION_REPORT_TOOLS
from agenticcre.tool_results import tool_call_outcome
from .assessment import assess, live_status


DELEGATES = {"Agent", "Task"}
TOOLS = {
    "ToolSearch",
    "mcp__discovery__zebrahub_list_datasets", "mcp__discovery__zebrahub_list_celltypes",
    "mcp__discovery__zebrahub_de_genes", "mcp__synthesis__record_step", *SESSION_REPORT_TOOLS,
}


def restrict_tools(event, allowed):
    name = event.get("tool_name")
    if name in allowed or (
        name in DELEGATES and (event.get("tool_input") or {}).get("subagent_type") == "biologist-agent"
    ):
        return {}
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": "This evaluation measures public single-cell expression with the Biologist.",
    }}


async def restrict_expression_tools(event, tool_use_id, context):
    return restrict_tools(event, TOOLS)


class ExpressionSession(AgenticCREAgent):
    evaluation_tools = TOOLS
    servers = ("discovery", "synthesis")
    builtins = ("Task", "ToolSearch")
    tool_guard = staticmethod(restrict_expression_tools)

    def _build_options(self, goal=""):
        options = super()._build_options(goal)
        biologist = options.agents["biologist-agent"]
        # Preserve the production role prompt, session routing, and SDK hooks.
        biologist.tools = sorted(self.evaluation_tools)
        options.agents = {"biologist-agent": biologist}
        options.mcp_servers = {k: options.mcp_servers[k] for k in self.servers}
        options.tools = list(self.builtins)
        options.allowed_tools = sorted(self.evaluation_tools | DELEGATES)
        options.hooks.setdefault("PreToolUse", []).insert(0, HookMatcher(hooks=[self.tool_guard]))
        options.max_budget_usd = self.session_budget_usd
        return options


def clean_handback(text):
    """Extract the specialist's public report from a Claude SDK hand-back frame."""
    if not text.startswith("[Subagent hand-back]"):
        return text
    _, marker, body = text.partition("The report follows:\n")
    if not marker:
        return text
    # Inside the frame each report line has two extra spaces. The SDK's
    # unindented agentId and usage footer are outside the report.
    body = body.partition("\nagentId:")[0]
    return "\n".join(line.removeprefix("  ") for line in body.splitlines()).strip()


def _handback(calls):
    reports = []
    for call in calls:
        if (call.get("tool_name") not in DELEGATES or call.get("agent_id")
                or (call.get("tool_input") or {}).get("subagent_type") != "biologist-agent"
                or tool_call_outcome(call) != "success"):
            continue
        out = call.get("tool_output")
        if isinstance(out, dict):
            out = out.get("content")
        if isinstance(out, list):
            out = "\n".join(b.get("text", "") for b in out if isinstance(b, dict) and b.get("type") == "text")
        if isinstance(out, str) and out:
            reports.append(clean_handback(out))
    return "\n\n".join(reports)


def _exception_summary(exc):
    # AnyIO can wrap the underlying CLI/transport exception in nested task groups.
    messages = []
    while exc is not None and len(messages) < 4:
        messages.append(f"{type(exc).__name__}: {str(exc)[:350]}")
        children = getattr(exc, "exceptions", ())
        exc = children[0] if children else exc.__cause__
    return " | ".join(messages)


def execute_public_session(session_type, organism, prompt, model, effort, session_budget_usd,
                           headless_auto_answer=True):
    """Run the real SDK and retain public calls and completion fields after the temporary workspace closes."""
    # Cold-starting MCP processes on shared storage can exceed the SDK's 60s default.
    os.environ.setdefault("CLAUDE_CODE_STREAM_CLOSE_TIMEOUT", "240000")
    # Native SDK logs can contain internal reasoning. Keep only the observable evaluation record.
    with TemporaryDirectory(prefix="agenticcre-expression-") as directory:
        overrides = {k: v for k, v in (("model", model), ("effort", effort)) if v is not None}
        agent = session_type(
            organism=organism, verbose=False, log_dir=directory, max_turns=18,
            headless_auto_answer=headless_auto_answer, **overrides,
            confirm_design_plan=False, clarify_at_start=False, enable_sdk_hooks=False,
            execution_profile="tool-only",
        )
        agent.session_budget_usd = session_budget_usd
        sdk_exception = None
        try:
            result = asyncio.run(agent.run_once(prompt))
        except Exception as exc:
            # The stream populates this result incrementally. Running full design
            # assembly again can repeat the same failure that ended the session.
            result = agent._result
            sdk_exception = _exception_summary(exc)
        calls = result.tool_calls
        sdk_success = result.success and sdk_exception is None
        config = result.metadata.get("run_config", {})
        cost = result.metadata.get("cost_breakdown", {}).get("total_cost_usd")
        record = {
            "error": sdk_exception or (result.error_message if not sdk_success else None),
            "sdk_session_id": result.metadata.get("session_id"),
            "sdk_success": sdk_success, "sdk_status": "exception" if sdk_exception else result.status,
            "sdk_subtype": result.metadata.get("sdk_result", {}).get("subtype"),
            "run_config": {key: config[key] for key in
                           ("model", "role_agent_model", "effort", "cli_version", "thinking") if key in config},
            "cost_usd": result.metadata.get("total_cost_usd", cost),
            "biologist_response": _handback(calls), "final_response": agent.final_text,
        }
        return record, calls, result.metadata.get("sdk_result") or {}, sdk_exception


def run_session(case, arm, prompt, settings):
    record, calls, _, _ = execute_public_session(
        ExpressionSession, "zebrafish", prompt, settings["model"], settings["effort"],
        settings["session_budget_usd"],
    )
    assessment = assess(calls, case, settings["max_cells"], case["prior"] if arm == "prior" else None)
    return {**record, "status": live_status(assessment, settings["routing"], record["sdk_success"]),
            "assessment": assessment}
