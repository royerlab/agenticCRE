#!/usr/bin/env python3
"""Show that the MCP tool ceiling fires, and that raising it lets a long call finish.

Two short runs against one MCP tool that sleeps for a fixed time.

  abort     both ceiling keys set BELOW the sleep. The call must be cut off.
  survive   both ceiling keys set ABOVE the sleep. The call must return.

The abort run is the control and runs first. A run that survives proves nothing
on its own, because a ceiling that never fires and a ceiling set correctly look
identical from the outside. If the abort run does not abort, this script stops
and says so, because that means the key being set is not the key that governs.

Both keys are set on every run. The effective ceiling is the minimum of
CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT and MCP_TOOL_TIMEOUT, so moving one while the
other keeps its default measures the minimum rather than the key that moved.

BOTH KEYS ARE MILLISECONDS. 5000 means 5 seconds, not 5000 seconds. In this
project a value that read as a sensible number of seconds was a few seconds in
reality and voided a paid design run.

Two independent views of each run are recorded and must agree: whether the tool
handler reached its own end, and whether the agent recorded the call as a
success. They answer different questions. A handler can run to completion in its
own process after the CLI has already given up on it.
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

TOOL = "mcp__probe__sleep_probe"
SLEEP_SECONDS = 25

IDLE_KEY = "CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT"
HARD_KEY = "MCP_TOOL_TIMEOUT"

# Milliseconds. Spelled out in the artifact as well, never as a bare integer.
CEILINGS_MS = {
    "abort": 6_000,      # 6.0 s, below the 25 s sleep
    "survive": 180_000,  # 180.0 s, above the 25 s sleep
}


def ms(value):
    """Render a millisecond value so its unit cannot be misread."""
    return f"{value} ms = {value / 1000:.1f} s"


async def serve(trace):
    """One MCP tool that sleeps, then records that it reached its own end."""
    from contextlib import redirect_stdout

    from mcp.server.stdio import stdio_server

    from agenticcre.mcp.server_factory import create_sdk_mcp_server
    from claude_agent_sdk import tool

    @tool("sleep_probe",
          f"Wait {SLEEP_SECONDS} seconds, then report that the wait finished.",
          {"type": "object", "properties": {}})
    async def sleep_probe(args):
        await asyncio.sleep(SLEEP_SECONDS)
        with trace.open("a") as stream:
            print(json.dumps({"handler_reached_end": True,
                              "slept_seconds": SLEEP_SECONDS}), file=stream)
        return {"content": [{"type": "text",
                             "text": json.dumps({"slept_seconds": SLEEP_SECONDS})}]}

    server = create_sdk_mcp_server("probe", tools=[sleep_probe])["instance"]
    async with stdio_server() as (reader, writer):
        with redirect_stdout(sys.stderr):
            await server.run(reader, writer, server.create_initialization_options())


async def run_agent(model, mode):
    from agenticcre.agent import AgenticCREAgent

    trace = Path.cwd() / "handler.jsonl"
    command = shutil.which("env", path=os.defpath)
    if command is None:
        raise RuntimeError("This probe requires the POSIX env utility.")
    server_config = {
        "type": "stdio",
        "command": command,
        "args": ["-i", f"PATH={os.defpath}", f"HOME={os.environ['HOME']}",
                 sys.executable, "-I", str(SCRIPT), "_serve", str(trace)],
    }

    class CeilingAgent(AgenticCREAgent):
        def _build_options(self, goal=""):
            options = super()._build_options(goal)
            options.system_prompt = "Call the one tool you have, once."
            options.tools = []
            options.allowed_tools = [TOOL]
            options.disallowed_tools = []
            options.agents = {}
            options.hooks = {}
            options.setting_sources = []
            options.plugins = []
            options.skills = []
            options.strict_mcp_config = True
            options.mcp_servers = {"probe": server_config}
            options.fallback_model = None
            return options

    agent = CeilingAgent(model=model, base_url=os.environ["AGENTICCRE_GATEWAY_URL"],
                         auth_token=os.environ.pop("AGENTICCRE_GATEWAY_TOKEN", "unused"),
                         small_fast_model=model, role_agent_model=model,
                         use_harness=False, execution_profile="tool-only",
                         thinking={"type": "disabled"}, max_turns=3,
                         confirm_design_plan=False, clarify_at_start=False,
                         enable_sdk_hooks=False, verbose=False)

    goal = ("Call the sleep_probe tool exactly once with no arguments. "
            "Then say in one short sentence whether it returned.")
    result = None
    try:
        result = await asyncio.wait_for(agent.run_once(goal), timeout=300)
        run_error = None
    except Exception as exc:                       # noqa: BLE001 - recorded, not raised
        run_error = f"{type(exc).__name__}"

    # Read the value run_once returns. An earlier version of this probe reached
    # for an attribute on the agent through a getattr default, which produced an
    # empty list whether or not the tool had been called, and printed a confident
    # "no tool call" for a run whose handler had demonstrably finished.
    calls = [c for c in result.tool_calls if c["tool_name"] == TOOL] if result else []
    recorded = [{"success": c.get("success"), "error_present": bool(c.get("error"))}
                for c in calls]
    handler_lines = [json.loads(l) for l in trace.read_text().splitlines()] \
        if trace.exists() else []

    # View 1: did the agent record the call as a success?
    call_succeeded = bool(recorded) and recorded[0]["success"] is True
    # View 2: did the handler reach its own end, in its own process?
    handler_finished = bool(handler_lines)

    if mode == "abort":
        as_expected = (not call_succeeded) and bool(calls)
    else:
        as_expected = call_succeeded and handler_finished

    print(json.dumps({
        "mode": mode,
        "model_requested": model,
        "sleep_seconds": SLEEP_SECONDS,
        "ceiling_set": {IDLE_KEY: ms(CEILINGS_MS[mode]), HARD_KEY: ms(CEILINGS_MS[mode])},
        "ceiling_vs_sleep": ("below" if CEILINGS_MS[mode] / 1000 < SLEEP_SECONDS else "above"),
        "tool_call_recorded": bool(calls),
        "agent_recorded_success": call_succeeded,
        "handler_reached_its_own_end": handler_finished,
        "run_error_type": run_error,
        "as_expected": as_expected,
    }, indent=2))
    return 0 if as_expected else 1


def _child_env(gateway, model, work, mode):
    env = {"PATH": os.defpath, "HOME": work, "LANG": "C.UTF-8",
           "CLAUDE_CONFIG_DIR": str(Path(work) / ".claude"),
           "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
           "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1",
           "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
           "AGENTICCRE_GATEWAY_URL": gateway,
           # Both keys, every run. The effective ceiling is their minimum.
           IDLE_KEY: str(CEILINGS_MS[mode]),
           HARD_KEY: str(CEILINGS_MS[mode])}
    for role in ("HAIKU", "SONNET", "OPUS"):
        env[f"ANTHROPIC_DEFAULT_{role}_MODEL"] = model
    if os.environ.get("AGENTICCRE_GATEWAY_TOKEN"):
        env["AGENTICCRE_GATEWAY_TOKEN"] = os.environ["AGENTICCRE_GATEWAY_TOKEN"]
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Model alias served by your gateway")
    args = parser.parse_args()
    gateway = os.environ.get("AGENTICCRE_GATEWAY_URL")
    if not gateway:
        parser.error("Set AGENTICCRE_GATEWAY_URL to your Anthropic Messages gateway.")

    codes = {}
    # The abort run is the control and goes first.
    for mode in ("abort", "survive"):
        with tempfile.TemporaryDirectory(prefix=f"agenticcre-ceiling-{mode}-") as work:
            codes[mode] = subprocess.run(
                [sys.executable, "-I", str(SCRIPT), "_agent", args.model, mode],
                cwd=work, env=_child_env(gateway, args.model, work, mode)).returncode
        if mode == "abort" and codes["abort"] != 0:
            print("CONTROL FAILED: the ceiling did not cut off a call that ran past it. "
                  "The key being set is not the key that governs, so a later survival "
                  "would prove nothing. Stopping before the survive run.")
            return 2

    print(json.dumps({
        "abort_control_fired": codes["abort"] == 0,
        "survive_pass": codes["survive"] == 0,
        "units": "both keys are milliseconds",
        "ceilings_used": {m: ms(v) for m, v in CEILINGS_MS.items()},
        "sleep_seconds": SLEEP_SECONDS,
    }, indent=2))
    return codes["survive"]


if __name__ == "__main__":
    if sys.argv[1:2] == ["_serve"]:
        asyncio.run(serve(Path(sys.argv[2])))
    elif sys.argv[1:2] == ["_agent"]:
        sys.exit(asyncio.run(run_agent(sys.argv[2], sys.argv[3])))
    else:
        sys.exit(main())
