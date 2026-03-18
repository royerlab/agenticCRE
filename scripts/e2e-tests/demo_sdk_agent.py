#!/usr/bin/env python
"""
Demo script for AgenticCREAgent (Claude Agent SDK migration).

Run this on a GPU node (interactive or SLURM) to test the full pipeline:

    srun --partition=gpu --gres=gpu:1 --mem=32G --time=1:00:00 --pty bash
    cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
    module load anaconda && module load data.science && conda activate gReLu
    python scripts/demo_sdk_agent.py

Tests 3 levels:
1. Construction + options validation (no API call)
2. Simple query via SDK (requires API key)
3. Full design workflow (requires API key + GPU)
"""

import asyncio
import sys
import os

# Clear CLAUDECODE env var — inherited from parent Claude Code sessions
# via srun/ssh, causes "nested session" crash in the CLI subprocess
if "CLAUDECODE" in os.environ:
    print(f"  [setup] Clearing inherited CLAUDECODE={os.environ['CLAUDECODE']}")
    del os.environ["CLAUDECODE"]

# Ensure we're using the worktree version
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# Log dir on shared filesystem so results survive the job
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
LOG_DIR = os.path.join(_REPO_ROOT, "logs", "agent_sessions")


def test_cli_health():
    """Test 0: Check that the Claude CLI can actually run."""
    print("=" * 60)
    print("TEST 0: Claude CLI Health Check")
    print("=" * 60)

    import subprocess
    import shutil

    # Find the CLI
    cli_path = shutil.which("claude")
    if not cli_path:
        for candidate in [
            os.path.expanduser("~/claude-code/bin/claude"),
            "/hpc/mydata/yang-joon.kim/claude-code/bin/claude",
        ]:
            if os.path.isfile(candidate):
                cli_path = candidate
                break

    if not cli_path:
        print("  FAILED: Claude CLI not found on PATH or known locations")
        return False

    print(f"  CLI path: {cli_path}")

    # Check version
    try:
        result = subprocess.run(
            [cli_path, "--version"],
            capture_output=True, text=True, timeout=15,
        )
        print(f"  Version stdout: {result.stdout.strip()}")
        if result.stderr.strip():
            print(f"  Version stderr: {result.stderr.strip()[:300]}")
        print(f"  Exit code: {result.returncode}")
    except Exception as e:
        print(f"  FAILED running --version: {e}")
        return False

    # Check env vars
    print(f"  ANTHROPIC_API_KEY: {'set' if os.environ.get('ANTHROPIC_API_KEY') else 'NOT SET'}")
    print(f"  CLAUDECODE: {os.environ.get('CLAUDECODE', 'not set')}")
    print(f"  HOME: {os.environ.get('HOME')}")
    print(f"  PATH has claude dir: {os.path.dirname(cli_path) in os.environ.get('PATH', '')}")

    # Quick non-interactive test: just print help
    try:
        result = subprocess.run(
            [cli_path, "--help"],
            capture_output=True, text=True, timeout=15,
        )
        print(f"  --help exit code: {result.returncode}")
        if result.returncode != 0 and result.stderr:
            print(f"  --help stderr: {result.stderr[:500]}")
    except Exception as e:
        print(f"  --help failed: {e}")

    print("  PASSED\n")
    return True


def test_construction():
    """Test 1: Agent construction and options (no API needed)."""
    print("=" * 60)
    print("TEST 1: Construction + Options")
    print("=" * 60)

    from agenticcre.agent import AgenticCREAgent

    agent = AgenticCREAgent(
        organism="zebrafish",
        model="claude-sonnet-4-5",
        log_dir=LOG_DIR,
    )

    options = agent._build_options("Demo test goal")

    print(f"  Organism: {agent.organism}")
    print(f"  Model: {agent.model}")
    print(f"  MCP servers: {list(options.mcp_servers.keys())}")
    print(f"  Specialists: {list(options.agents.keys())}")
    print(f"  Hooks: {list(options.hooks.keys())}")
    print(f"  System prompt: {len(options.system_prompt)} chars")
    print(f"  Log dir: {agent.log_dir}")
    print("  PASSED\n")


async def test_simple_query():
    """Test 2: Simple query through the SDK (requires API key)."""
    print("=" * 60)
    print("TEST 2: Simple Query (API key required)")
    print("=" * 60)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("  SKIPPED: ANTHROPIC_API_KEY not set\n")
        return False

    from agenticcre.agent import AgenticCREAgent

    try:
        result = await AgenticCREAgent.run(
            "List the available cell types at 16hpf. Just call decima_list_celltypes and report the count.",
            organism="zebrafish",
            model="claude-sonnet-4-5",
            max_turns=5,
            log_dir=LOG_DIR,
        )

        print(f"  Status: {result.status}")
        print(f"  Tool calls: {len(result.tool_calls)}")
        if result.tool_calls:
            for tc in result.tool_calls:
                print(f"    - {tc.get('tool_name', 'unknown')}")
        print(f"  Reasoning steps: {len(result.reasoning.steps) if result.reasoning else 0}")
        if result.metadata.get("total_cost_usd"):
            print(f"  Cost: ${result.metadata['total_cost_usd']:.4f}")
        print("  PASSED\n")
        return True

    except Exception as e:
        print(f"  FAILED: {type(e).__name__}: {e}\n")
        return False


async def test_design_workflow():
    """Test 3: Full design workflow (requires API key + GPU)."""
    print("=" * 60)
    print("TEST 3: Design Workflow (API key + GPU required)")
    print("=" * 60)

    import torch
    if not torch.cuda.is_available():
        print("  SKIPPED: No GPU available\n")
        return False

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("  SKIPPED: ANTHROPIC_API_KEY not set\n")
        return False

    from agenticcre.agent import AgenticCREAgent

    try:
        result = await AgenticCREAgent.run(
            "Design a muscle-specific enhancer at 16hpf targeting myotome. "
            "Use decima_optimize with max_iterations=10 for a quick test.",
            organism="zebrafish",
            model="claude-sonnet-4-5",
            max_turns=15,
            log_dir=LOG_DIR,
        )

        print(f"  Status: {result.status}")
        print(f"  Tool calls: {len(result.tool_calls)}")
        if result.designed_sequence:
            print(f"  Designed sequence: {result.designed_sequence[:50]}...")
            print(f"  Sequence length: {len(result.designed_sequence)} bp")
        if result.scores:
            print(f"  Scores: {result.scores}")
        if result.reasoning:
            print(f"  Reasoning steps: {len(result.reasoning.steps)}")
            print(f"\n  Reasoning summary:\n{result.reasoning.summary()}")
        if result.metadata.get("total_cost_usd"):
            print(f"  Cost: ${result.metadata['total_cost_usd']:.4f}")
        print("  PASSED\n")
        return True

    except Exception as e:
        print(f"  FAILED: {type(e).__name__}: {e}\n")
        import traceback
        traceback.print_exc()
        return False


async def main():
    print("\nAgenticCREAgent SDK Migration Demo")
    print("=" * 60)
    print()

    # Test 0: CLI health check (diagnose subprocess issues)
    t0 = test_cli_health()
    if not t0:
        print("CLI health check failed — Tests 2 and 3 will likely fail too.\n")

    # Test 1: Always runs
    test_construction()

    # Test 2: Needs API key + working CLI
    t2 = await test_simple_query()

    # Test 3: Needs API key + GPU + working CLI
    t3 = await test_design_workflow()

    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"  Test 0 (CLI health):     {'PASSED' if t0 else 'FAILED'}")
    print(f"  Test 1 (construction):   PASSED")
    print(f"  Test 2 (simple query):   {'PASSED' if t2 else 'SKIPPED/FAILED'}")
    print(f"  Test 3 (design workflow):{'PASSED' if t3 else 'SKIPPED/FAILED'}")
    print()

    # Check log output
    log_dir = LOG_DIR
    if os.path.exists(log_dir):
        sessions = [d for d in os.listdir(log_dir) if d.startswith("session_")]
        if sessions:
            latest = sorted(sessions)[-1]
            session_path = os.path.join(log_dir, latest)
            print(f"  Log files at: {session_path}")
            for f in sorted(os.listdir(session_path)):
                size = os.path.getsize(os.path.join(session_path, f))
                print(f"    {f} ({size} bytes)")


if __name__ == "__main__":
    asyncio.run(main())
