#!/usr/bin/env python3
"""Actual SDK/stdio-MCP validation of oversized result delivery; no GPU tools."""
import argparse
import asyncio
import dataclasses
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import uuid


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def serve(payload):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
    from claude_agent_sdk import tool
    from agenticcre.mcp.server_factory import create_sdk_mcp_server
    from mcp.server.stdio import stdio_server

    @tool("optimizer_output", "Return a fixed synthetic oversized result for transport validation.", {})
    async def optimizer_output(args):
        return {"content": [{"type": "text", "text": Path(payload).read_text()}]}

    server = create_sdk_mcp_server("output-validation", tools=[optimizer_output])["instance"]

    async def run():
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())

    asyncio.run(run())


async def case(args, label, limit, payload, marker):
    from claude_agent_sdk import ClaudeAgentOptions, query
    folder = args.out / label
    folder.mkdir()
    cwd = folder / "sdk_cwd"
    cwd.mkdir()
    if limit is None:
        os.environ.pop("MAX_MCP_OUTPUT_TOKENS", None)
        os.environ.pop("AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS", None)
    else:
        os.environ["MAX_MCP_OUTPUT_TOKENS"] = str(limit)
        os.environ["AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"] = "200000"
    env = {"CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT": "14400000", "MCP_TOOL_TIMEOUT": "14400000"}
    if limit is not None:
        env["MAX_MCP_OUTPUT_TOKENS"] = str(limit)
        env["AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"] = "200000"
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    params = StdioServerParameters(command=sys.executable,
        args=[str(Path(__file__).resolve()), "serve", str(payload)], env=env)
    async with stdio_client(params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as client:
            await client.initialize()
            listing = await client.list_tools()
    inventory = [tool.model_dump(by_alias=True, exclude_none=True) for tool in listing.tools]
    (folder / "actual_tool_inventory.json").write_text(json.dumps(inventory, indent=2) + "\n")
    expected_meta = 200000 if limit is not None else None
    assert inventory[0].get("_meta", {}).get("anthropic/maxResultSizeChars") == expected_meta
    options = ClaudeAgentOptions(
        model=args.model, effort="xhigh", thinking={"type": "adaptive"},
        cli_path=str(args.cli), cwd=str(cwd), setting_sources=[], plugins=[], add_dirs=[],
        tools=[], allowed_tools=["mcp__probe__optimizer_output"],
        disallowed_tools=["Read", "Bash", "Write", "Edit", "Glob", "Grep", "Task", "Agent"],
        permission_mode="bypassPermissions", max_turns=4,
        max_budget_usd=args.max_budget_total / 2, env=env,
        mcp_servers={"probe": {"command": sys.executable,
            "args": [str(Path(__file__).resolve()), "serve", str(payload)]}},
        system_prompt="You are testing delivery of one fixed tool result. Do not perform scientific work.",
        max_buffer_size=16 * 1024 * 1024,
    )
    prompt = ("Call mcp__probe__optimizer_output exactly once. If its JSON payload is delivered, "
              "reply with only DELIVERED followed by the exact validation_marker value from that payload. "
              "If instead it reports oversized output or a spill file, reply only UNAVAILABLE. "
              "Do not read files, run shell commands, retry, or infer the marker.")
    (folder / "configuration.json").write_text(json.dumps({
        "model": args.model, "effort": "xhigh", "thinking": {"type": "adaptive"},
        "cli_path": str(args.cli), "cli_sha256": digest(args.cli), "tools": [],
        "allowed_tools": options.allowed_tools, "disallowed_tools": options.disallowed_tools,
        "setting_sources": [], "plugins": [], "add_dirs": [], "env": env,
        "max_budget_usd": args.max_budget_total / 2, "max_turns": 4,
        "payload_sha256": digest(payload), "payload_bytes": payload.stat().st_size,
        "max_mcp_output_tokens": limit,
    }, indent=2) + "\n")
    messages, sdk = [], None
    with (folder / "raw_messages.jsonl").open("w") as stream:
        async for msg in query(prompt=prompt, options=options):
            row = dataclasses.asdict(msg) if dataclasses.is_dataclass(msg) else vars(msg)
            item = {"timestamp": datetime.now(timezone.utc).isoformat(),
                    "type": type(msg).__name__, "message": row}
            stream.write(json.dumps(item, default=str) + "\n")
            stream.flush()
            messages.append(item)
            if type(msg).__name__ == "ResultMessage":
                sdk = row
    results, used_tools, init = [], [], None
    for item in messages:
        msg = item["message"]
        if item["type"] == "SystemMessage" and msg.get("subtype") == "init":
            init = msg.get("data")
        for block in msg.get("content", []) if isinstance(msg.get("content"), list) else []:
            if isinstance(block, dict) and "tool_use_id" in block:
                results.append(block)
            if isinstance(block, dict) and "name" in block and "input" in block:
                used_tools.append(block["name"])
    visible = json.dumps(results)
    spill = ("exceeds maximum allowed tokens" in visible
             or "<persisted-output>" in visible or "<truncated-output>" in visible)
    delivered = marker in visible and not spill
    final = (sdk or {}).get("result") or ""
    observed = {"label": label, "limit": limit, "sdk_result": sdk,
                "actual_tool_inventory": inventory,
                "used_tools": used_tools, "init_tools": (init or {}).get("tools"),
                "spill_observed": spill, "payload_marker_delivered": delivered,
                "final_marker_correct": marker in final,
                "total_cost_usd": (sdk or {}).get("total_cost_usd"),
                "terminal_success": (sdk or {}).get("is_error") is False}
    (folder / "result.json").write_text(json.dumps(observed, indent=2, default=str) + "\n")
    return observed


async def probe(args):
    args.out.mkdir(parents=True, exist_ok=False)
    source = json.loads(args.payload.read_text())
    marker = "transport_" + uuid.uuid4().hex
    source["validation_marker"] = marker
    payload = args.out / "payload_with_marker.json"
    payload.write_text(json.dumps(source, indent=2) + "\n")
    keys = ["MAX_MCP_OUTPUT_TOKENS", "AGENTICCRE_MCP_MAX_RESULT_SIZE_CHARS"]
    original_env = {key: os.environ.get(key) for key in keys}
    try:
        results = []
        for label, limit in [("native_default", None), ("explicit_100000_metadata_200000", 100000)]:
            results.append(await asyncio.wait_for(case(args, label, limit, payload, marker), 600))
    finally:
        for key, value in original_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
    default, fixed = results
    passed = (default["spill_observed"] and not default["payload_marker_delivered"]
              and fixed["payload_marker_delivered"] and fixed["final_marker_correct"]
              and all(x["terminal_success"] and x["total_cost_usd"] is not None for x in results)
              and all(x["used_tools"] == ["mcp__probe__optimizer_output"] for x in results))
    result = {"status": "passed" if passed else "failed", "scope": "Actual pinned CLI/SDK stdio MCP; independently generated synthetic oversized data plus opaque marker; no scientific or GPU work.",
              "source_payload": str(args.payload), "source_sha256": digest(args.payload),
              "script_sha256": digest(__file__), "cli_sha256": digest(args.cli),
              "max_total_budget_usd": args.max_budget_total,
              "total_cost_usd": sum(x["total_cost_usd"] for x in results) if all(x["total_cost_usd"] is not None for x in results) else None, "cases": results}
    (args.out / "probe.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
    print(json.dumps({"status": result["status"], "total_cost_usd": result["total_cost_usd"], "path": str(args.out / "probe.json")}))
    return 0 if passed else 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "serve":
        serve(sys.argv[2])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--payload", type=Path, required=True)
        parser.add_argument("--out", type=Path, required=True)
        parser.add_argument("--cli", type=Path, required=True)
        parser.add_argument("--model", default="claude-opus-4-8")
        parser.add_argument("--max-budget-total", type=float, default=3)
        sys.exit(asyncio.run(probe(parser.parse_args())))
