#!/usr/bin/env python3
"""
Agentic Eye Enhancer Design using Claude Agent SDK (v5 - TRUE AGENT).

VERSION 5: TRUE AGENTIC BEHAVIOR
================================
Unlike v1-v4 which used prescriptive workflows with explicit tool instructions,
this version uses a MINIMAL prompt that lets Claude:
- Discover which tools to use
- Decide on parameters autonomously
- Adapt approach based on intermediate results
- Reason genuinely about the problem

This tests whether the system exhibits true agentic behavior vs just
following a scripted workflow.

Output:
    results/eye_enhancer_24hpf_SDK_v5/
    ├── design_result.json       # Final design results
    ├── agent_session.json       # Full session with tool calls
    ├── chain_of_thought.log     # Complete reasoning trace
    └── summary.txt              # Human-readable summary
"""

import sys
import json
import logging
from pathlib import Path
from datetime import datetime

# Add src to path
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

# Output directory - v5 (true agent)
OUTPUT_DIR = repo_root / "results" / "eye_enhancer_24hpf_SDK_v5"
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

# Set up logging to capture chain-of-thought
log_file = OUTPUT_DIR / "chain_of_thought.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler(log_file, mode='w'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


def run_agentic_design():
    """Run the TRUE agentic eye enhancer design."""

    logger.info("=" * 70)
    logger.info("AGENTIC EYE ENHANCER DESIGN - SDK v5 (TRUE AGENT)")
    logger.info("=" * 70)
    logger.info(f"Start time: {datetime.now().isoformat()}")
    logger.info(f"Output directory: {OUTPUT_DIR}")
    logger.info("")
    logger.info("NOTE: This version uses a MINIMAL prompt to test true agentic behavior.")
    logger.info("      Claude must discover tools and approach autonomously.")
    logger.info("")

    # Import SDK client
    logger.info("Importing AgenticCREClient...")
    try:
        from agenticcre.sdk.client import AgenticCREClient
        logger.info("[OK] AgenticCREClient imported successfully")
    except ImportError as e:
        logger.error(f"[FAIL] Failed to import AgenticCREClient: {e}")
        logger.error("Make sure anthropic package is installed: pip install anthropic")
        sys.exit(1)

    # Initialize client
    logger.info("\nInitializing AgenticCREClient...")
    logger.info("  Organism: zebrafish")
    logger.info("  Model: claude-opus-4-5-20251101 (Opus 4.5)")

    client = AgenticCREClient(
        organism="zebrafish",
        model="claude-opus-4-5-20251101",
        verbose=True,
        max_tokens=8192,
        temperature=0.7
    )

    logger.info(f"[OK] Client initialized")
    logger.info(f"  Available tools: {len(client.available_tools)}")
    for tool in sorted(client.available_tools):
        logger.info(f"    - {tool}")

    # ==========================================================================
    # TRUE AGENTIC PROMPT - Minimal guidance, maximum autonomy
    # ==========================================================================
    #
    # Key differences from v4:
    # - NO numbered steps
    # - NO specific tool names
    # - NO hard-coded parameters
    # - Just the goal and success criteria
    # ==========================================================================

    design_goal = """
Design an eye-specific enhancer for zebrafish.

Target: optic cup cells at 24 hours post fertilization (24hpf)

Success criteria:
- The enhancer should be highly specific to optic cup (high activity in target, low in other tissues)
- It should contain biologically relevant transcription factor binding sites
- The sequence should appear natural (not obviously synthetic)

You have access to various bioinformatics tools. Explore the available tools,
decide which ones are appropriate for this task, and design your own approach.

Think carefully about:
1. What information do you need to understand the target cell type?
2. How will you generate candidate sequences?
3. How will you validate the designed sequence?

Report your reasoning at each step, including why you chose specific tools
and parameters. If something doesn't work as expected, adapt your approach.
"""

    logger.info("\n" + "=" * 70)
    logger.info("DESIGN GOAL (MINIMAL - TRUE AGENTIC):")
    logger.info("=" * 70)
    logger.info(design_goal)
    logger.info("=" * 70 + "\n")

    # Run the design
    logger.info("Starting agentic design session...")
    logger.info("(Claude will AUTONOMOUSLY discover tools and approach)")
    logger.info("")

    try:
        # Run with return_session=True to get full session data
        session = client.design(
            goal=design_goal,
            max_turns=30,
            return_session=True
        )

        # Extract result from session
        result = session.result

        logger.info("\n" + "=" * 70)
        logger.info("DESIGN SESSION COMPLETE")
        logger.info("=" * 70)

        # Log session summary
        logger.info(f"\nSession ID: {session.session_id}")
        logger.info(f"Total turns: {len(session.turns)}")
        logger.info(f"Total tokens: {session.total_tokens}")
        logger.info(f"Tool calls made: {len(session.tool_calls)}")

        # Log tool call summary
        logger.info("\nTool Call Summary:")
        for i, tc in enumerate(session.tool_calls, 1):
            status = "[OK]" if tc.success else "[FAIL]"
            logger.info(f"  {i}. {tc.tool_name}: {status}")

        # Save results
        logger.info("\nSaving results...")

        # Save session JSON
        session_data = {
            "session_id": session.session_id,
            "goal": session.goal,
            "organism": session.organism,
            "model": session.model,
            "total_tokens": session.total_tokens,
            "turns": session.turns,
            "tool_calls": [tc.__dict__ for tc in session.tool_calls],
            "result": {
                "status": result.status,
                "success": result.success,
                "designed_sequence": result.designed_sequence,
                "target_celltype": result.target_celltype,
                "timepoint": result.timepoint,
                "scores": result.scores,
                "metadata": result.metadata,
                "reasoning_trace": result.reasoning_trace,
                "tool_calls": result.tool_calls
            },
            "version": "v5_true_agent",
            "prompt_type": "minimal_agentic"
        }

        session_file = OUTPUT_DIR / "agent_session.json"
        with open(session_file, 'w') as f:
            json.dump(session_data, f, indent=2, default=str)
        logger.info(f"[OK] Session saved: {session_file}")

        # Save design result JSON
        result_file = OUTPUT_DIR / "design_result.json"
        with open(result_file, 'w') as f:
            json.dump({
                "designed_sequence": result.designed_sequence,
                "target_celltype": result.target_celltype,
                "timepoint": result.timepoint,
                "scores": result.scores,
                "status": result.status,
                "success": result.success,
                "metadata": result.metadata,
                "version": "v5_true_agent"
            }, f, indent=2, default=str)
        logger.info(f"[OK] Result saved: {result_file}")

        # Save sequence to text file
        if result.designed_sequence:
            seq_file = OUTPUT_DIR / "optimized_sequence.txt"
            with open(seq_file, 'w') as f:
                f.write(result.designed_sequence)
            logger.info(f"[OK] Sequence saved: {seq_file}")

        # Save human-readable summary
        summary_file = OUTPUT_DIR / "summary.txt"
        with open(summary_file, 'w') as f:
            f.write("=" * 70 + "\n")
            f.write("AGENTIC EYE ENHANCER DESIGN - SUMMARY (SDK v5 - TRUE AGENT)\n")
            f.write("=" * 70 + "\n\n")
            f.write("PROMPT TYPE: Minimal agentic (no prescribed steps/tools)\n\n")
            f.write(f"Date: {datetime.now().isoformat()}\n")
            f.write(f"Session ID: {session.session_id}\n")
            f.write(f"Status: {result.status}\n")
            f.write(f"Success: {result.success}\n\n")

            f.write("-" * 70 + "\n")
            f.write("DESIGNED SEQUENCE\n")
            f.write("-" * 70 + "\n")
            if result.designed_sequence:
                f.write(f"Length: {len(result.designed_sequence)} bp\n")
                f.write(f"Sequence:\n{result.designed_sequence}\n\n")
            else:
                f.write("No sequence designed\n\n")

            f.write("-" * 70 + "\n")
            f.write("SCORES\n")
            f.write("-" * 70 + "\n")
            for key, value in result.scores.items():
                f.write(f"  {key}: {value}\n")
            f.write("\n")

            f.write("-" * 70 + "\n")
            f.write("TOOL CALLS (AUTONOMOUSLY SELECTED)\n")
            f.write("-" * 70 + "\n")
            for i, tc in enumerate(session.tool_calls, 1):
                status = "[OK]" if tc.success else "[FAIL]"
                f.write(f"  {i}. {tc.tool_name}: {status}\n")
            f.write("\n")

            f.write("-" * 70 + "\n")
            f.write("REASONING TRACE (AUTONOMOUS DISCOVERY)\n")
            f.write("-" * 70 + "\n")
            for trace in result.reasoning_trace:
                f.write(f"\n{trace}\n")
                f.write("-" * 40 + "\n")

        logger.info(f"[OK] Summary saved: {summary_file}")

        # Print final summary
        logger.info("\n" + "=" * 70)
        logger.info("FINAL RESULT")
        logger.info("=" * 70)
        logger.info(result.summary())

        logger.info("\n" + "=" * 70)
        logger.info("OUTPUT FILES")
        logger.info("=" * 70)
        logger.info(f"  Chain-of-thought log: {log_file}")
        logger.info(f"  Agent session JSON:   {session_file}")
        logger.info(f"  Design result JSON:   {result_file}")
        logger.info(f"  Summary text:         {summary_file}")
        if result.designed_sequence:
            logger.info(f"  Optimized sequence:   {OUTPUT_DIR / 'optimized_sequence.txt'}")

        return result

    except Exception as e:
        logger.error(f"\n[FAIL] Design failed with error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise


if __name__ == "__main__":
    logger.info("Script started")
    logger.info(f"Python: {sys.executable}")
    logger.info(f"Working directory: {Path.cwd()}")

    result = run_agentic_design()

    logger.info("\n" + "=" * 70)
    logger.info("SCRIPT COMPLETE")
    logger.info("=" * 70)
    logger.info(f"End time: {datetime.now().isoformat()}")
