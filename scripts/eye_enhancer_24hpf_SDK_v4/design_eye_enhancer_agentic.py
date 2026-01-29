#!/usr/bin/env python3
"""
Agentic Eye Enhancer Design using Claude Agent SDK (v4 - Fixed Tools).

This script uses the AgenticCREClient to orchestrate eye-specific enhancer
design through LLM reasoning and tool calling.

VERSION 2 IMPROVEMENTS:
- Fixed de_tools.py atlas path (Zebrahub now loads correctly)
- Fixed motif_validate_tools.py with optic cup markers
- Enhanced design goal with explicit tool usage

Unlike the procedural scripts, this version:
- Lets Claude decide which tools to call and in what order
- Analyzes DE genes before optimization
- Validates TF binding sites after optimization
- Scores naturalness with Polygraph
- Logs the full chain-of-thought process

Output:
    results/eye_enhancer_24hpf_SDK_v4/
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

# Output directory - v2
OUTPUT_DIR = repo_root / "results" / "eye_enhancer_24hpf_SDK_v4"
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

# =============================================================================
# Custom verbose handler to capture all reasoning
# =============================================================================

class ChainOfThoughtCapture:
    """Capture all agent reasoning and tool calls for logging."""

    def __init__(self, log_file: Path):
        self.log_file = log_file
        self.turns = []
        self.tool_calls = []
        self.reasoning_trace = []

    def log_turn(self, turn_num: int, max_turns: int):
        """Log turn header."""
        msg = f"\n{'='*70}\n[Turn {turn_num}/{max_turns}]\n{'='*70}"
        logger.info(msg)

    def log_reasoning(self, text: str):
        """Log assistant reasoning."""
        logger.info(f"\n[ASSISTANT REASONING]:\n{text}")
        self.reasoning_trace.append({
            "timestamp": datetime.now().isoformat(),
            "type": "reasoning",
            "content": text
        })

    def log_tool_call(self, tool_name: str, tool_input: dict):
        """Log tool call."""
        logger.info(f"\n[TOOL CALL]: {tool_name}")
        logger.info(f"   Input: {json.dumps(tool_input, indent=2)[:500]}...")
        self.tool_calls.append({
            "timestamp": datetime.now().isoformat(),
            "tool_name": tool_name,
            "input": tool_input
        })

    def log_tool_result(self, tool_name: str, success: bool, result: dict):
        """Log tool result."""
        status = "[SUCCESS]" if success else "[FAILED]"
        logger.info(f"   {status}")
        if not success:
            logger.info(f"   Error: {result.get('error', 'Unknown error')}")
        else:
            # Log key results (truncated)
            result_str = json.dumps(result, indent=2)
            if len(result_str) > 1000:
                result_str = result_str[:1000] + "\n   ... (truncated)"
            logger.info(f"   Result preview:\n{result_str}")

    def save_session(self, session_data: dict, output_dir: Path):
        """Save full session data."""
        session_file = output_dir / "agent_session.json"
        with open(session_file, 'w') as f:
            json.dump(session_data, f, indent=2, default=str)
        logger.info(f"\n[OK] Session saved to: {session_file}")


# =============================================================================
# Main Design Function
# =============================================================================

def run_agentic_design():
    """Run the agentic eye enhancer design."""

    logger.info("=" * 70)
    logger.info("AGENTIC EYE ENHANCER DESIGN - SDK v4 (Fixed Tools)")
    logger.info("=" * 70)
    logger.info(f"Start time: {datetime.now().isoformat()}")
    logger.info(f"Output directory: {OUTPUT_DIR}")
    logger.info("")

    # Initialize chain-of-thought capture
    cot_capture = ChainOfThoughtCapture(log_file)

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
    # Using Claude Opus for orchestration - it can delegate to Sonnet/Haiku if needed
    logger.info("\nInitializing AgenticCREClient...")
    logger.info("  Organism: zebrafish")
    logger.info("  Model: claude-opus-4-5-20251101 (Opus 4.5)")

    client = AgenticCREClient(
        organism="zebrafish",
        model="claude-opus-4-5-20251101",  # Opus 4.5 for better reasoning
        verbose=True,  # Print to stdout
        max_tokens=8192,  # More tokens for detailed reasoning
        temperature=0.7
    )

    logger.info(f"[OK] Client initialized")
    logger.info(f"  Available tools: {len(client.available_tools)}")
    for tool in sorted(client.available_tools):
        logger.info(f"    - {tool}")

    # Define the design goal - v2 enhanced with fixed tools
    design_goal = """
Design an eye-specific enhancer for optic cup at 24hpf zebrafish development.

WORKFLOW (follow these steps):

1. UNDERSTAND THE TARGET
   - Use `de_analysis` to find differentially expressed genes for "optic cup" at 24hpf
     (Note: The celltype should be "optic cup" with a space, not underscore)
   - Identify the top 5-10 marker genes and note key TFs
   - Use `get_known_markers` with target_celltype="optic cup" to see expected eye TFs
   - Expected eye TFs include: PAX6, SOX2, RAX, SIX3, OTX2, VSX2

2. OPTIMIZE THE SEQUENCE
   - Use `similarity_optimize` with these parameters:
     - target_celltype: "optic cup"
     - timepoint: "24hpf"
     - similarity_power: 2.0 (penalize dissimilar tissues more)
     - max_iterations: 50
   - This will generate an optimized 200bp enhancer sequence

3. VALIDATE TF BINDING SITES
   - Use `jaspar_scan` on the optimized sequence
   - Check if expected eye TFs (PAX6, SOX2, RAX, SIX3) have binding sites
   - Report the p-values and positions of found motifs

4. VALIDATE MOTIFS AGAINST KNOWN MARKERS
   - Use `validate_motifs` with the JASPAR scan results
   - Set target_celltype="optic cup" (should now find markers)
   - Check which TFs are known eye markers vs unexpected

5. SCORE NATURALNESS
   - Use `polygraph_score` to check if the sequence looks natural
   - Compare to reference zebrafish promoters

6. SYNTHESIZE FINAL REPORT
   - Summarize the designed sequence
   - Report specificity score and contrast ratio
   - List TF binding sites found with p-values
   - Report which TFs are validated eye markers
   - Report naturalness score
   - Suggest experimental validation steps

Return a comprehensive design report with the optimized sequence and all analysis results.
"""

    logger.info("\n" + "=" * 70)
    logger.info("DESIGN GOAL:")
    logger.info("=" * 70)
    logger.info(design_goal)
    logger.info("=" * 70 + "\n")

    # Run the design
    logger.info("Starting agentic design session...")
    logger.info("(Claude will orchestrate tool calls based on the goal)")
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
            }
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
                "metadata": result.metadata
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
            f.write("AGENTIC EYE ENHANCER DESIGN - SUMMARY (SDK v4)\n")
            f.write("=" * 70 + "\n\n")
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
            f.write("TOOL CALLS\n")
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
