#!/usr/bin/env python3
"""
AgenticCRE Test V6 - Interactive Compute Node Execution.

VERSION 6: COMPREHENSIVE OUTPUT CAPTURE
=======================================
Building on v5's true agentic behavior, this version adds:
- ReasoningLogger enabled (creates session_*/ directories with traces)
- ToolCallHooks for real-time monitoring
- Working directory changed to OUTPUT_DIR before design (ISM CSV saves there)
- execution_mode="direct" for GPU node
- Comprehensive output file location printing

Outputs:
    results/agent-test-V6/
    ├── session_<timestamp>_<id>/    # ReasoningLogger outputs
    │   ├── metadata.json
    │   ├── tool_calls.jsonl
    │   ├── reasoning_trace.json
    │   ├── transcript.md
    │   └── methods_summary.md
    ├── agent_session.json
    ├── design_result.json
    ├── chain_of_thought_<ts>.log
    ├── summary.txt
    ├── optimized_sequence.txt
    └── optimization_history_*.csv   # ISM iteration data (saved in cwd)
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime

# Add src to path
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

# Output directory
OUTPUT_DIR = repo_root / "results" / "agent-test-V6"
OUTPUT_DIR.mkdir(exist_ok=True, parents=True)

# Set up logging to capture chain-of-thought
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
log_file = OUTPUT_DIR / f"chain_of_thought_{timestamp}.log"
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


def create_tool_hooks():
    """Create ToolCallHooks for real-time monitoring."""
    from agenticcre.sdk.client import ToolCallHooks
    from agenticcre.sdk.result import ReasoningStep, DeviationRecord

    def on_pre_tool_use(tool_name: str, tool_input: dict, reasoning_step):
        """Called before each tool execution."""
        logger.info(f"[HOOK] PRE-TOOL: {tool_name}")
        if reasoning_step:
            logger.info(f"  Goal: {reasoning_step.specific_goal}")
            logger.info(f"  Confidence: {reasoning_step.confidence.value}")
            if reasoning_step.alternatives_considered:
                alts = [a.tool_name for a in reasoning_step.alternatives_considered]
                logger.info(f"  Alternatives considered: {alts}")

    def on_post_tool_use(tool_name: str, tool_output: dict, success: bool, duration: float):
        """Called after each tool execution."""
        status = "SUCCESS" if success else "FAILED"
        logger.info(f"[HOOK] POST-TOOL: {tool_name} - {status} ({duration*1000:.0f}ms)")
        if not success and "error" in tool_output:
            logger.error(f"  Error: {tool_output['error']}")

    def on_reasoning_parsed(step: ReasoningStep):
        """Called when a reasoning block is parsed."""
        logger.info(f"[HOOK] REASONING: Step {step.step_number}")
        logger.info(f"  Category: {step.task_category.value}")
        logger.info(f"  Tool: {step.chosen_tool}")

    def on_deviation_detected(deviation: DeviationRecord):
        """Called when workflow deviation is detected."""
        logger.warning(f"[HOOK] DEVIATION DETECTED!")
        logger.warning(f"  Standard: {deviation.standard_step}")
        logger.warning(f"  Actual: {deviation.actual_action}")
        logger.warning(f"  Justification: {deviation.justification}")

    def on_slurm_status(job_id: str, status: str, elapsed: float):
        """Called when SLURM job status changes."""
        mins = int(elapsed // 60)
        secs = int(elapsed % 60)
        logger.info(f"[HOOK] SLURM: Job {job_id} - {status} ({mins}m {secs}s)")

    return ToolCallHooks(
        pre_tool_use=on_pre_tool_use,
        post_tool_use=on_post_tool_use,
        on_reasoning_parsed=on_reasoning_parsed,
        on_deviation_detected=on_deviation_detected,
        on_slurm_status=on_slurm_status,
    )


def run_agentic_design():
    """Run the agentic eye enhancer design with comprehensive output capture."""

    logger.info("=" * 70)
    logger.info("AGENTICCRE TEST V6 - INTERACTIVE COMPUTE NODE")
    logger.info("=" * 70)
    logger.info(f"Start time: {datetime.now().isoformat()}")
    logger.info(f"Output directory: {OUTPUT_DIR}")
    logger.info(f"Chain-of-thought log: {log_file}")
    logger.info("")
    logger.info("V6 FEATURES:")
    logger.info("  - ReasoningLogger enabled (session_*/ directories)")
    logger.info("  - ToolCallHooks for real-time monitoring")
    logger.info("  - execution_mode='direct' (GPU node)")
    logger.info("  - ISM CSV saved to output directory")
    logger.info("")

    # Import SDK client
    logger.info("Importing AgenticCREClient...")
    try:
        from agenticcre.sdk.client import AgenticCREClient, ToolCallHooks
        logger.info("[OK] AgenticCREClient imported successfully")
    except ImportError as e:
        logger.error(f"[FAIL] Failed to import AgenticCREClient: {e}")
        logger.error("Make sure anthropic package is installed: pip install anthropic")
        sys.exit(1)

    # Create tool hooks
    logger.info("Creating ToolCallHooks...")
    hooks = create_tool_hooks()

    # Initialize client with ReasoningLogger and hooks
    logger.info("\nInitializing AgenticCREClient...")
    logger.info("  Organism: zebrafish")
    logger.info("  Model: claude-opus-4-5-20251101 (Opus 4.5)")
    logger.info("  Execution mode: direct (GPU node)")
    logger.info(f"  Log directory: {OUTPUT_DIR}")

    client = AgenticCREClient(
        organism="zebrafish",
        model="claude-opus-4-5-20251101",
        verbose=True,
        max_tokens=8192,
        temperature=0.7,
        hooks=hooks,
        log_dir=OUTPUT_DIR,  # Enable ReasoningLogger
        execution_mode="direct",  # We're on a GPU node
    )

    logger.info(f"[OK] Client initialized")
    logger.info(f"  Available tools: {len(client.available_tools)}")
    for tool in sorted(client.available_tools):
        logger.info(f"    - {tool}")

    # ==========================================================================
    # DESIGN GOAL - Same as V5 (minimal, agentic)
    # ==========================================================================

    design_goal = """
Design an eye-specific enhancer for zebrafish.

Target: optic cup cells at 24 hours post fertilization (24hpf)

Success criteria:
- High specificity to optic cup
- Biologically relevant TF binding sites
- Natural sequence composition

Strategy (IMPORTANT - follow exactly):
1. Run DE analysis to identify eye-specific marker genes
2. Select ONLY the single gene with the highest log2 fold change (best specificity)
3. Extract the promoter sequence for that ONE gene only
4. Run decima_optimize with max_iterations=100 on that single sequence
5. Do NOT run multiple optimizations in parallel - this causes GPU slowdown
6. Validate the final sequence with motif analysis

Focus on thorough optimization of ONE best candidate.
"""

    logger.info("\n" + "=" * 70)
    logger.info("DESIGN GOAL:")
    logger.info("=" * 70)
    logger.info(design_goal)
    logger.info("=" * 70 + "\n")

    # Change working directory to OUTPUT_DIR so ISM CSV files are saved there
    original_cwd = os.getcwd()
    os.chdir(OUTPUT_DIR)
    logger.info(f"Changed working directory to: {os.getcwd()}")
    logger.info("(ISM optimization_history_*.csv files will be saved here)")
    logger.info("")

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
            "version": "v6_comprehensive_capture",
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
                "version": "v6_comprehensive_capture"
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
            f.write("AGENTICCRE TEST V6 - SUMMARY\n")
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
            f.write("REASONING TRACE\n")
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

        # Print all output file locations
        logger.info("\n" + "=" * 70)
        logger.info("OUTPUT FILES")
        logger.info("=" * 70)
        logger.info(f"  Chain-of-thought log:   {log_file}")
        logger.info(f"  Agent session JSON:     {session_file}")
        logger.info(f"  Design result JSON:     {result_file}")
        logger.info(f"  Summary text:           {summary_file}")
        if result.designed_sequence:
            logger.info(f"  Optimized sequence:     {OUTPUT_DIR / 'optimized_sequence.txt'}")

        # List session_* directories (ReasoningLogger outputs)
        session_dirs = list(OUTPUT_DIR.glob("session_*"))
        if session_dirs:
            logger.info("\n  ReasoningLogger session directories:")
            for sd in sorted(session_dirs):
                logger.info(f"    - {sd.name}/")
                for f in sorted(sd.glob("*")):
                    logger.info(f"        {f.name}")

        # List ISM CSV files
        csv_files = list(OUTPUT_DIR.glob("optimization_history_*.csv"))
        if csv_files:
            logger.info("\n  ISM optimization history CSVs:")
            for csv_f in sorted(csv_files):
                logger.info(f"    - {csv_f.name}")

        return result

    except Exception as e:
        logger.error(f"\n[FAIL] Design failed with error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        raise

    finally:
        # Restore original working directory
        os.chdir(original_cwd)
        logger.info(f"\nRestored working directory to: {os.getcwd()}")


if __name__ == "__main__":
    logger.info("Script started")
    logger.info(f"Python: {sys.executable}")
    logger.info(f"Working directory: {Path.cwd()}")

    result = run_agentic_design()

    logger.info("\n" + "=" * 70)
    logger.info("SCRIPT COMPLETE")
    logger.info("=" * 70)
    logger.info(f"End time: {datetime.now().isoformat()}")
