"""
Quick test script for AgenticCRE SDK - observe agent reasoning with predict tool.

This uses decima_predict which is much faster than decima_optimize.
Good for testing the agent architecture without long optimization runs.
"""
import os
import sys
import json
from datetime import datetime
from pathlib import Path

# Add src to path (parent directory)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

# =============================================================================
# CACHE DIRECTORY FIX
# Create unique cache dir per run to avoid HPC environment corruption
# =============================================================================
CACHE_BASE = "/hpc/mydata/yang-joon.kim/cache/genomepy"
os.makedirs(CACHE_BASE, exist_ok=True)

run_id = datetime.now().strftime("%Y%m%d_%H%M%S")
cache_dir = os.path.join(CACHE_BASE, f"run_{run_id}")
os.makedirs(cache_dir, exist_ok=True)

os.environ["XDG_CACHE_HOME"] = cache_dir
print(f"Using cache directory: {cache_dir}")

# Set checkpoint dir if not set
if "DECIMA_CHECKPOINT_DIR" not in os.environ:
    os.environ["DECIMA_CHECKPOINT_DIR"] = "/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0"


# =============================================================================
# LOGGING FUNCTION
# =============================================================================
def save_session_log(result, session_id: str, goal: str, log_dir: str = None):
    """
    Save agent session to markdown log file.

    Args:
        result: DesignResult from client.design()
        session_id: Session identifier
        goal: Original design goal
        log_dir: Directory to save logs (default: agent_test/logs)
    """
    if log_dir is None:
        log_dir = os.path.join(os.path.dirname(__file__), 'logs')

    os.makedirs(log_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_path = os.path.join(log_dir, f"session_{session_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md")

    # Build markdown content
    lines = [
        "# AgenticCRE Session Log\n",
        f"**Session ID**: {session_id}\n",
        f"**Timestamp**: {timestamp}\n",
        f"**Goal**: {goal}\n",
        f"**Model**: {result.metadata.get('model', 'unknown')}\n",
        f"**Organism**: {result.metadata.get('organism', 'unknown')}\n",
        "\n---\n",
    ]

    # Add reasoning trace (each turn)
    if result.reasoning_trace:
        for i, reasoning in enumerate(result.reasoning_trace, 1):
            lines.append(f"\n## Turn {i}\n")
            lines.append("\n### Assistant Reasoning\n")
            lines.append(f"\n{reasoning}\n")

    # Add tool calls
    if result.tool_calls:
        lines.append("\n---\n")
        lines.append("\n## Tool Calls Summary\n")
        for i, tool_call in enumerate(result.tool_calls, 1):
            status = "Success" if tool_call.get('success', False) else "Failed"
            lines.append(f"\n### {i}. {tool_call.get('tool_name', 'unknown')}\n")
            lines.append(f"- **Status**: {status}\n")
            lines.append(f"- **Input**: `{json.dumps(tool_call.get('tool_input', {}), indent=2)}`\n")
            if tool_call.get('error'):
                lines.append(f"- **Error**: {tool_call.get('error')}\n")

    # Add final result
    lines.append("\n---\n")
    lines.append("\n## Final Result\n")
    lines.append(f"\n**Status**: {'SUCCESS' if result.success else 'FAILED'}\n")

    if result.designed_sequence:
        lines.append(f"\n**Designed Sequence** ({len(result.designed_sequence)} bp):\n")
        lines.append(f"```\n{result.designed_sequence}\n```\n")

    if result.scores:
        lines.append("\n**Scores**:\n")
        for key, value in result.scores.items():
            if value is not None:
                lines.append(f"- {key}: {value:.6f}\n")

    if result.error_message:
        lines.append(f"\n**Error Message**: {result.error_message}\n")

    # Add metadata
    if result.metadata:
        lines.append("\n---\n")
        lines.append("\n## Metadata\n")
        for key, value in result.metadata.items():
            if value is not None:
                lines.append(f"- {key}: {value}\n")

    # Write to file
    with open(log_path, 'w') as f:
        f.writelines(lines)

    print(f"\nSession log saved to: {log_path}")
    return log_path


# =============================================================================
# MAIN TEST
# =============================================================================
from agenticcre.sdk import AgenticCREClient

print("=" * 70)
print("TESTING AGENTICCRE SDK - QUICK PREDICT TEST")
print("=" * 70)
print()

# Initialize client
client = AgenticCREClient(
    organism="zebrafish",
    model="claude-sonnet-4-5-20250929",
    verbose=True  # Show all reasoning
)

print()
print("Running prediction task...")
print()

# Run a simpler task - just predict activity for a sequence
goal = """
I have a DNA sequence that I want to analyze for muscle activity at 16hpf.
First, list the available cell types at 16hpf.
Then predict the activity of this sequence: ATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCGATCG
Finally, filter tasks for myotome at 16hpf and tell me how many target and background tasks there are.
"""

result = client.design(goal, max_turns=10)

print()
print("=" * 70)
print("FINAL RESULT")
print("=" * 70)
print(result.summary())

# Save session log
session_id = result.metadata.get('session_id', 'unknown')
save_session_log(result, session_id, goal)

# Print full reasoning trace to terminal
print("\n" + "=" * 70)
print("FULL REASONING TRACE")
print("=" * 70)
for i, step in enumerate(result.reasoning_trace, 1):
    print(f"\n--- Turn {i} ---")
    print(step)
