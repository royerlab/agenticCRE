#!/usr/bin/env python3
"""Run one fixed AgenticCRE MCP round trip through an Anthropic Messages gateway (POSIX)."""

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
TOOL = "mcp__analysis__pareto_rank"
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


async def serve(trace):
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


async def run_agent(model):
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

    class SmokeAgent(AgenticCREAgent):
        def _build_options(self, goal=""):
            options = super()._build_options(goal)
            options.system_prompt = "Rank the fictitious numeric records using the requested tool."
            options.tools = []
            options.allowed_tools = [TOOL]
            options.disallowed_tools = []
            options.agents = {}
            options.hooks = {}
            options.setting_sources = []
            options.plugins = []
            options.skills = []
            options.strict_mcp_config = True
            options.mcp_servers = {"analysis": server_config}
            options.fallback_model = None
            return options

    agent = SmokeAgent(model=model, base_url=os.environ["AGENTICCRE_GATEWAY_URL"],
                       auth_token=os.environ.pop("AGENTICCRE_GATEWAY_TOKEN", "unused"),
                       small_fast_model=model, role_agent_model=model, use_harness=False,
                       execution_profile="tool-only", thinking={"type": "disabled"},
                       max_turns=3, confirm_design_plan=False, clarify_at_start=False,
                       enable_sdk_hooks=False, verbose=False)
    goal = (f"Call the pareto_rank tool exactly once with {json.dumps(ARGUMENTS)}. "
            f"Reply only with a JSON object containing {', '.join(EXPECTED)} from its result.")
    result = await asyncio.wait_for(agent.run_once(goal), timeout=180)
    text = (agent.final_text or "").strip()
    if text.startswith("```") and text.endswith("```"):
        text = "\n".join(text.splitlines()[1:-1])
    try:
        reported = json.loads(text)
    except ValueError:
        reported = None
    executed = [json.loads(line) for line in trace.read_text().splitlines()] if trace.exists() else []
    calls = [call["tool_name"] for call in result.tool_calls]
    passed = calls == [TOOL] and executed == [EXPECTED] and reported == EXPECTED and result.success
    # Arbitrary provider error bodies may contain request metadata. Print only the fixed result.
    print(json.dumps({"model_requested": model, "pass": bool(passed), "calls": calls,
                      "handler_matches": executed == [EXPECTED], "answer_matches": reported == EXPECTED,
                      "turns": result.metadata.get("num_turns")}, indent=2))
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Model alias served by your gateway")
    parser.add_argument("--no-prompt-cache", action="store_true",
                        help="Disable prompt caching for short prompts (used for Gemini)")
    args = parser.parse_args()
    gateway = os.environ.get("AGENTICCRE_GATEWAY_URL")
    if not gateway:
        parser.error("Set AGENTICCRE_GATEWAY_URL to your Anthropic Messages gateway.")
    with tempfile.TemporaryDirectory(prefix="agenticcre-provider-") as work:
        # Start without the caller's provider keys, SDK settings, or login cache.
        env = {"PATH": os.defpath, "HOME": work, "LANG": "C.UTF-8",
               "CLAUDE_CONFIG_DIR": str(Path(work) / ".claude"),
               "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
               "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
               "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
               "AGENTICCRE_GATEWAY_URL": gateway}
        for role in ("HAIKU", "SONNET", "OPUS"):
            env[f"ANTHROPIC_DEFAULT_{role}_MODEL"] = args.model
        if args.no_prompt_cache:
            env["DISABLE_PROMPT_CACHING"] = "1"
        if os.environ.get("AGENTICCRE_GATEWAY_TOKEN"):
            env["AGENTICCRE_GATEWAY_TOKEN"] = os.environ["AGENTICCRE_GATEWAY_TOKEN"]
        return subprocess.run([sys.executable, "-I", str(SCRIPT), "_agent", args.model],
                              cwd=work, env=env).returncode


if __name__ == "__main__":
    if sys.argv[1:2] == ["_serve"]:
        asyncio.run(serve(Path(sys.argv[2])))
    elif sys.argv[1:2] == ["_agent"]:
        sys.exit(asyncio.run(run_agent(sys.argv[2])))
    else:
        sys.exit(main())
