#!/usr/bin/env python
"""
Diagnose why the Claude Agent SDK subprocess fails.

Tests:
1. CLI version vs SDK bundled version
2. CLI in subprocess/stream-json mode (what the SDK actually does)
3. SDK bundled CLI (bypassing user's CLI)
4. Minimal SDK query with no MCP servers
"""

import asyncio
import os
import sys
import subprocess
import shutil

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# Clear CLAUDECODE just in case
os.environ.pop("CLAUDECODE", None)


def find_user_cli():
    """Find the user-installed CLI."""
    cli = shutil.which("claude")
    if cli:
        return cli
    for p in [
        os.path.expanduser("~/claude-code/bin/claude"),
        "/hpc/mydata/yang-joon.kim/claude-code/bin/claude",
    ]:
        if os.path.isfile(p):
            return p
    return None


def find_sdk_bundled_cli():
    """Find the CLI bundled inside the claude-agent-sdk package."""
    try:
        import claude_agent_sdk
        pkg_dir = os.path.dirname(claude_agent_sdk.__file__)
        # The SDK bundles the CLI in its package directory
        for candidate in [
            os.path.join(pkg_dir, "claude"),
            os.path.join(pkg_dir, "bin", "claude"),
            os.path.join(pkg_dir, "_internal", "claude"),
            os.path.join(pkg_dir, "_cli", "claude"),
        ]:
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate

        # Search more broadly
        for root, dirs, files in os.walk(pkg_dir):
            if "claude" in files:
                p = os.path.join(root, "claude")
                if os.access(p, os.X_OK):
                    return p
            # Don't descend too deep
            if root.count(os.sep) - pkg_dir.count(os.sep) > 3:
                dirs.clear()
    except Exception as e:
        print(f"  Error finding bundled CLI: {e}")
    return None


def test_versions():
    """Test 1: Compare CLI versions."""
    print("=" * 60)
    print("TEST 1: CLI Versions")
    print("=" * 60)

    user_cli = find_user_cli()
    bundled_cli = find_sdk_bundled_cli()

    if user_cli:
        r = subprocess.run([user_cli, "--version"], capture_output=True, text=True, timeout=15)
        print(f"  User CLI:    {user_cli}")
        print(f"  Version:     {r.stdout.strip()}")

    if bundled_cli:
        r = subprocess.run([bundled_cli, "--version"], capture_output=True, text=True, timeout=15)
        print(f"  Bundled CLI: {bundled_cli}")
        print(f"  Version:     {r.stdout.strip()}")
    else:
        print(f"  Bundled CLI: NOT FOUND")

    import claude_agent_sdk
    print(f"  SDK version: {claude_agent_sdk.__version__ if hasattr(claude_agent_sdk, '__version__') else 'unknown'}")
    print(f"  SDK path:    {os.path.dirname(claude_agent_sdk.__file__)}")
    print()


def test_subprocess_mode():
    """Test 2: Run CLI in the mode the SDK uses."""
    print("=" * 60)
    print("TEST 2: CLI in SDK Subprocess Mode")
    print("=" * 60)

    cli = find_user_cli()
    if not cli:
        print("  SKIPPED: no CLI found\n")
        return

    # This is roughly what the SDK does: spawn with --output-format stream-json
    # and communicate via stdin/stdout
    print(f"  Testing: {cli} --output-format stream-json -p 'say hi' --max-turns 1")
    try:
        proc = subprocess.Popen(
            [cli, "--output-format", "stream-json", "-p", "say hi", "--max-turns", "1"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        # Give it a few seconds to start
        try:
            stdout, stderr = proc.communicate(timeout=20)
            print(f"  Exit code: {proc.returncode}")
            if stdout:
                # Show first 500 chars of stdout
                print(f"  Stdout ({len(stdout)} chars): {stdout[:500]}")
            if stderr:
                print(f"  Stderr ({len(stderr)} chars): {stderr[:500]}")
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout, stderr = proc.communicate()
            print(f"  Timed out after 20s (this may be OK - CLI was running)")
            if stderr:
                print(f"  Stderr: {stderr[:500]}")
    except Exception as e:
        print(f"  FAILED: {e}")
    print()


async def test_minimal_sdk_query():
    """Test 3: Minimal SDK query with NO MCP servers, NO agents."""
    print("=" * 60)
    print("TEST 3: Minimal SDK Query (no MCP, no agents)")
    print("=" * 60)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("  SKIPPED: no API key\n")
        return

    from claude_agent_sdk import ClaudeAgentOptions, query

    stderr_lines = []
    def capture_stderr(line):
        stderr_lines.append(line)

    # Absolute minimal options - no MCP servers, no agents, no hooks
    options = ClaudeAgentOptions(
        system_prompt="You are a helpful assistant. Reply briefly.",
        max_turns=1,
        permission_mode="bypassPermissions",
        env={"CLAUDECODE": ""},
        stderr=capture_stderr,
    )

    print(f"  Sending minimal query...")
    try:
        messages = []
        async for msg in query(prompt="Say 'hello world' and nothing else.", options=options):
            messages.append(msg)
            print(f"  Got message: {type(msg).__name__}")

        print(f"  Total messages: {len(messages)}")
        print("  PASSED\n")

    except Exception as e:
        print(f"  FAILED: {type(e).__name__}: {e}")
        if stderr_lines:
            print(f"  CLI stderr ({len(stderr_lines)} lines):")
            for line in stderr_lines[:20]:
                print(f"    {line.rstrip()}")
        print()


async def test_sdk_with_bundled_cli():
    """Test 4: SDK query using bundled CLI (not user's CLI)."""
    print("=" * 60)
    print("TEST 4: SDK Query with Bundled CLI")
    print("=" * 60)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("  SKIPPED: no API key\n")
        return

    from claude_agent_sdk import ClaudeAgentOptions, query

    stderr_lines = []
    def capture_stderr(line):
        stderr_lines.append(line)

    # Don't set cli_path — let SDK use its bundled CLI
    options = ClaudeAgentOptions(
        system_prompt="You are a helpful assistant. Reply briefly.",
        max_turns=1,
        permission_mode="bypassPermissions",
        env={"CLAUDECODE": ""},
        stderr=capture_stderr,
    )

    print(f"  Sending query (SDK picks its own CLI)...")
    try:
        messages = []
        async for msg in query(prompt="Say 'hello world' and nothing else.", options=options):
            messages.append(msg)
            print(f"  Got message: {type(msg).__name__}")

        print(f"  Total messages: {len(messages)}")
        print("  PASSED\n")

    except Exception as e:
        print(f"  FAILED: {type(e).__name__}: {e}")
        if stderr_lines:
            print(f"  CLI stderr ({len(stderr_lines)} lines):")
            for line in stderr_lines[:20]:
                print(f"    {line.rstrip()}")
        print()


async def main():
    print("\nClaude Agent SDK Diagnostic")
    print("=" * 60)
    print()

    test_versions()
    test_subprocess_mode()
    await test_minimal_sdk_query()
    await test_sdk_with_bundled_cli()

    print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
