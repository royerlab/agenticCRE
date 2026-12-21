#!/usr/bin/env python3
"""Check that a ROLE AGENT, not the orchestrator, calls an MCP tool through a gateway (POSIX).

Companion to check_llm_provider.py, which measures one orchestrator tool call. This
one measures delegation: the orchestrator must spawn a sub-agent with the Task tool,
and that sub-agent must be the thing that calls the MCP tool.

Two runs, always both:

  delegated  the role agent is bound. A pass needs a Task call and an MCP call
             attributed to the spawned sub-agent.
  direct     no role agent is bound. The orchestrator holds the tool itself.

The direct run is a control, not a formality. If both runs produce the same
attribution, this check is not measuring delegation and says so instead of passing.
A tool name that matches nothing drops out of an agent's kit with no error in this
codebase, so an agent configured with a tool that does not exist would otherwise look
exactly like one that chose not to call it.

The attribution channel, named before the assertion that reads it: each entry of
DesignResult.tool_calls carries agent_role and agent_id. agent.py sets both from the
live message stream — agent_id is the AssistantMessage's parent_tool_use_id and
agent_role is the subagent_type of the spawning Task call. An orchestrator call has
both fields empty. No hooks are needed, and this check runs with hooks disabled.

Every expected value below is a literal. None is read from the agent's configuration,
so a check cannot pass by agreeing with a configuration that is itself broken.
"""

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve()

# Literals. Do not derive any of these from the options object under test.
TOOL = "mcp__analysis__pareto_rank"
ROLE = "pareto-ranker"
TASK_TOOLS = ("Task", "Agent")

RECORDS = [
    {"seq_id": "ivory", "target_mean": 9, "background_mean": 8},
    {"seq_id": "umber", "target_mean": 6, "background_mean": 1},
    {"seq_id": "cyan", "target_mean": 0.2, "background_mean": 0.1},
]
ARGUMENTS = {"population": RECORDS, "target_floor": 0.5}
EXPECTED = {
    "max_activity": "ivory",
    "max_log_gap": "umber",
    "max_simple_gap": "umber",
    "n_above_floor": 2,
}

ROLE_PROMPT = (
    "You rank fictitious numeric records. Call the pareto_rank tool exactly once "
    "with the arguments you are given, then reply with a JSON object holding "
    "max_activity, max_log_gap, max_simple_gap and n_above_floor from its result."
)


async def serve(trace):
    """The one MCP tool, behind a guard that accepts only the fixed fixture."""
    from contextlib import redirect_stdout
    from dataclasses import replace

    from mcp.server.stdio import stdio_server

    from agenticcre.mcp.analysis_server import pareto_rank_mcp
    from agenticcre.mcp.server_factory import create_sdk_mcp_server

    async def check_arguments(args):
        supplied = {"target_floor": 0.5, **args}
        if supplied != ARGUMENTS:
            raise ValueError("This diagnostic accepts only its three fixed numeric records.")
        result = await pareto_rank_mcp.handler(args)
        data = json.loads(result["content"][0]["text"])
        fields = {**data["picks"], "n_above_floor": data["n_above_floor"]}
        with trace.open("a") as stream:
            print(json.dumps(fields), file=stream)
        return result

    tool = replace(pareto_rank_mcp, handler=check_arguments)
    server = create_sdk_mcp_server("analysis", tools=[tool])["instance"]
    async with stdio_server() as (reader, writer):
        with redirect_stdout(sys.stderr):
            await server.run(reader, writer, server.create_initialization_options())


def _classify(tool_calls):
    """Split recorded calls by the attribution channel. Returns a plain summary."""
    task_calls = [c for c in tool_calls if c["tool_name"] in TASK_TOOLS]
    mcp_calls = [c for c in tool_calls if c["tool_name"] == TOOL]
    return {
        "task_calls": [
            {"tool_use_id": c.get("tool_use_id"),
             "subagent_type": (c.get("tool_input") or {}).get("subagent_type")}
            for c in task_calls
        ],
        "mcp_calls": [
            {"agent_role": c.get("agent_role"), "agent_id": c.get("agent_id")}
            for c in mcp_calls
        ],
    }


async def run_agent(model, delegated):
    from claude_agent_sdk import AgentDefinition

    from agenticcre.agent import AgenticCREAgent

    trace = Path.cwd() / "handler.jsonl"
    # env -i prevents the stdio process from inheriting even the gateway token.
    command = shutil.which("env", path=os.defpath)
    if command is None:
        raise RuntimeError("This smoke test requires the POSIX env utility.")
    server_config = {
        "type": "stdio",
        "command": command,
        "args": ["-i", f"PATH={os.defpath}", f"HOME={os.environ['HOME']}",
                 sys.executable, "-I", str(SCRIPT), "_serve", str(trace)],
    }

    role_agents = {}
    allowed = [TOOL]
    if delegated:
        role_agents = {ROLE: AgentDefinition(
            description="Ranks fictitious numeric records with one tool.",
            prompt=ROLE_PROMPT,
            tools=[TOOL],
        )}
        allowed = [TOOL, "Task"]

    class DelegationAgent(AgenticCREAgent):
        def _build_options(self, goal=""):
            options = super()._build_options(goal)
            options.system_prompt = (
                "Delegate the ranking to the pareto-ranker sub-agent with the Task "
                "tool. Do not call the ranking tool yourself."
                if delegated else
                "Rank the fictitious numeric records using the requested tool."
            )
            # options.tools is the BASE tool set and becomes --tools on the CLI.
            # allowed_tools filters that set; it does not add to it. An empty
            # base set therefore leaves the orchestrator with no Task tool, and
            # a model that cannot delegate looks exactly like one that declines
            # to. The delegated run must put Task in the base set.
            options.tools = ["Task"] if delegated else []
            options.allowed_tools = allowed
            options.disallowed_tools = []
            options.agents = role_agents
            options.hooks = {}
            options.setting_sources = []
            options.plugins = []
            options.skills = []
            options.strict_mcp_config = True
            options.mcp_servers = {"analysis": server_config}
            options.fallback_model = None
            return options

    agent = DelegationAgent(model=model, base_url=os.environ["AGENTICCRE_GATEWAY_URL"],
                            auth_token=os.environ.pop("AGENTICCRE_GATEWAY_TOKEN", "unused"),
                            small_fast_model=model, role_agent_model=model,
                            use_harness=False, execution_profile="tool-only",
                            thinking={"type": "disabled"}, max_turns=6,
                            confirm_design_plan=False, clarify_at_start=False,
                            enable_sdk_hooks=False, verbose=False)

    if delegated:
        goal = (f"Use the Task tool to delegate to the {ROLE} sub-agent. Tell it to call "
                f"pareto_rank exactly once with {json.dumps(ARGUMENTS)}. Do not call "
                f"pareto_rank yourself. Reply only with the JSON object the sub-agent "
                f"returns, containing {', '.join(EXPECTED)}.")
    else:
        goal = (f"Call the pareto_rank tool exactly once with {json.dumps(ARGUMENTS)}. "
                f"Reply only with a JSON object containing {', '.join(EXPECTED)} "
                f"from its result.")

    result = await asyncio.wait_for(agent.run_once(goal), timeout=420)
    text = (agent.final_text or "").strip()
    if text.startswith("```") and text.endswith("```"):
        text = "\n".join(text.splitlines()[1:-1])
    try:
        reported = json.loads(text)
    except ValueError:
        reported = None
    executed = [json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []
    summary = _classify(result.tool_calls)

    handler_ok = executed == [EXPECTED]
    answer_ok = reported == EXPECTED

    if delegated:
        task_ids = [t["tool_use_id"] for t in summary["task_calls"]
                    if t["subagent_type"] == ROLE]
        attributed = [m for m in summary["mcp_calls"]
                      if m["agent_role"] == ROLE and m["agent_id"] in task_ids]
        delegation_ok = bool(task_ids) and len(attributed) == 1
    else:
        # The control must show the orchestrator doing it: both fields empty.
        delegation_ok = (not summary["task_calls"]
                         and all(m["agent_role"] == "" and m["agent_id"] == ""
                                 for m in summary["mcp_calls"])
                         and len(summary["mcp_calls"]) >= 1)

    # Arbitrary provider error bodies may contain request metadata. Print only fixed fields.
    print(json.dumps({
        "mode": "delegated" if delegated else "direct",
        "model_requested": model,
        "pass": bool(handler_ok and answer_ok and delegation_ok and result.success),
        "handler_matches": handler_ok,
        "answer_matches": answer_ok,
        "attribution_as_expected": delegation_ok,
        # Recorded so a reader can tell "the model declined to delegate" from
        # "the orchestrator had no Task tool". These are the two readings of an
        # empty task_calls list and they are not the same finding.
        "base_tool_set_requested": ["Task"] if delegated else [],
        "observed": summary,
        "calls": [c["tool_name"] for c in result.tool_calls],
    }, indent=2))
    return 0 if (handler_ok and answer_ok and delegation_ok and result.success) else 1


def _child_env(gateway, model, work, no_cache):
    env = {"PATH": os.defpath, "HOME": work, "LANG": "C.UTF-8",
           "CLAUDE_CONFIG_DIR": str(Path(work) / ".claude"),
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
           "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
           "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
           "AGENTICCRE_GATEWAY_URL": gateway}
    for role in ("HAIKU", "SONNET", "OPUS"):
        env[f"ANTHROPIC_DEFAULT_{role}_MODEL"] = model
    if no_cache:
        env["DISABLE_PROMPT_CACHING"] = "1"
    if os.environ.get("AGENTICCRE_GATEWAY_TOKEN"):
        env["AGENTICCRE_GATEWAY_TOKEN"] = os.environ["AGENTICCRE_GATEWAY_TOKEN"]
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Model alias served by your gateway")
    parser.add_argument("--no-prompt-cache", action="store_true",
                        help="Disable prompt caching for short prompts")
    args = parser.parse_args()
    gateway = os.environ.get("AGENTICCRE_GATEWAY_URL")
    if not gateway:
        parser.error("Set AGENTICCRE_GATEWAY_URL to your Anthropic Messages gateway.")

    codes = {}
    for mode in ("delegated", "direct"):
        with tempfile.TemporaryDirectory(prefix=f"agenticcre-{mode}-") as work:
            env = _child_env(gateway, args.model, work, args.no_prompt_cache)
            codes[mode] = subprocess.run(
                [sys.executable, "-I", str(SCRIPT), "_agent", args.model, mode],
                cwd=work, env=env).returncode

    # The control is what makes the delegated result mean something.
    if codes["direct"] != 0:
        print("CONTROL FAILED: the direct run did not show an orchestrator call. "
              "The delegated result below cannot be read as evidence of delegation.")
        return 2
    print(json.dumps({"delegated_pass": codes["delegated"] == 0,
                      "control_direct_pass": True}, indent=2))
    return codes["delegated"]


if __name__ == "__main__":
    if sys.argv[1:2] == ["_serve"]:
        asyncio.run(serve(Path(sys.argv[2])))
    elif sys.argv[1:2] == ["_agent"]:
        sys.exit(asyncio.run(run_agent(sys.argv[2], sys.argv[3] == "delegated")))
    else:
        sys.exit(main())
