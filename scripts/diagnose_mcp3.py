#!/usr/bin/env python
"""Raw subprocess test: spawn CLI with MCP config and see what happens."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile

os.environ.pop("CLAUDECODE", None)

BUNDLED_CLI = "/home/yang-joon.kim/.conda/envs/gReLu/lib/python3.10/site-packages/claude_agent_sdk/_bundled/claude"
USER_CLI = "/hpc/mydata/yang-joon.kim/claude-code/bin/claude"


def test_raw_subprocess(cli_path, with_mcp=False):
    """Spawn CLI like the SDK does and capture all output."""
    label = os.path.basename(os.path.dirname(cli_path)) + " " + ("with MCP" if with_mcp else "no MCP")
    print(f"\n--- {label} ---")
    print(f"  CLI: {cli_path}")

    cmd = [
        cli_path,
        "--output-format", "stream-json",
        "--verbose",
        "--max-turns", "1",
        "-p", "Say hello",
        "--allowedTools", "[]",
    ]

    if with_mcp:
        # Write a minimal MCP server config that the CLI can parse
        # The SDK normally passes this via --mcp-servers or stdin
        # Let's try the --print form first to see what the CLI outputs
        pass

    print(f"  cmd: {' '.join(cmd[:6])}...")

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=30,
            env={**os.environ, "CLAUDECODE": ""},
        )
        print(f"  exit code: {proc.returncode}")
        if proc.stdout:
            lines = proc.stdout.strip().split("\n")
            print(f"  stdout ({len(lines)} lines):")
            for line in lines[:10]:
                print(f"    {line[:200]}")
            if len(lines) > 10:
                print(f"    ... and {len(lines) - 10} more")
        if proc.stderr:
            lines = proc.stderr.strip().split("\n")
            print(f"  stderr ({len(lines)} lines):")
            for line in lines[:20]:
                print(f"    {line[:200]}")
    except subprocess.TimeoutExpired:
        print("  Timed out (30s) - this might be OK if it was running")
    except Exception as e:
        print(f"  Error: {e}")


def test_sdk_mcp_internal():
    """Look at how the SDK actually passes MCP config to the CLI."""
    print("\n--- SDK internals: how MCP is passed ---")
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

    from claude_agent_sdk import tool, create_sdk_mcp_server, ClaudeAgentOptions

    @tool("test_tool", "A test", {"x": str})
    async def t(args):
        return {"content": [{"type": "text", "text": "ok"}]}

    server = create_sdk_mcp_server("mytest", tools=[t])

    opts = ClaudeAgentOptions(
        system_prompt="test",
        max_turns=1,
        permission_mode="bypassPermissions",
        mcp_servers={"mytest": server},
    )

    print(f"  mcp_servers type: {type(opts.mcp_servers)}")
    print(f"  mcp_servers keys: {list(opts.mcp_servers.keys()) if isinstance(opts.mcp_servers, dict) else 'N/A'}")
    for k, v in opts.mcp_servers.items():
        print(f"  server '{k}': type={type(v)}, value={v}")

    # Check what the SDK transport does with MCP servers
    try:
        from claude_agent_sdk._internal.transport.subprocess_cli import ProcessTransport
        # See what args it builds
        import inspect
        src = inspect.getsource(ProcessTransport.__init__)
        # Look for mcp-related logic
        mcp_lines = [l.strip() for l in src.split("\n") if "mcp" in l.lower()]
        if mcp_lines:
            print(f"  ProcessTransport MCP handling ({len(mcp_lines)} lines):")
            for line in mcp_lines[:10]:
                print(f"    {line}")
    except Exception as e:
        print(f"  Could not inspect ProcessTransport: {e}")


def main():
    print("Raw CLI Subprocess Diagnostic")
    print("=" * 60)

    # Test 1: Bundled CLI without MCP (should work)
    test_raw_subprocess(BUNDLED_CLI, with_mcp=False)

    # Test 2: User CLI without MCP (should work)
    test_raw_subprocess(USER_CLI, with_mcp=False)

    # Test 3: How SDK passes MCP config
    test_sdk_mcp_internal()


if __name__ == "__main__":
    main()
