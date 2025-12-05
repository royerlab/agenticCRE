#!/usr/bin/env python3
"""
Demo 1: Goal Parsing with Meta-Agent

This script demonstrates how the Meta-Agent parses natural language design
goals into structured DesignGoal objects.

Input: Natural language text
Process: Claude API reasons about the query
Output: Structured DesignGoal with parsed parameters

This shows the FIRST reasoning step: understanding what the user wants.
"""

import sys
from pathlib import Path

# Add src to path
repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

import json
import os
from agenticcre.planning.task_planner import TaskPlanner

print("=" * 80)
print("DEMO 1: GOAL PARSING")
print("=" * 80)
print()
print("This demonstrates how the Meta-Agent parses natural language into")
print("structured parameters using Chain-of-Thought reasoning.")
print()

# Check for API key
if "ANTHROPIC_API_KEY" not in os.environ:
    print("⚠ WARNING: ANTHROPIC_API_KEY not set")
    print("This demo requires Claude API for reasoning.")
    print("Set with: export ANTHROPIC_API_KEY=your_key")
    print()
    print("Continuing with mock example for demonstration...")
    print()
    use_api = False
else:
    print("✓ ANTHROPIC_API_KEY found - will use Claude API for reasoning")
    print()
    use_api = True

# ============================================================================
# The Original Query
# ============================================================================

print("=" * 80)
print("ORIGINAL USER QUERY")
print("=" * 80)
print()

query = (
    "Can you design a synthetic promoter that will drive celltype-specific "
    "expression in hematopoietic vasculature, very little to no expression "
    "until 20 hpf, then express strongly in 24hpf (1dpf), and then express "
    "strong later?"
)

print(f'"{query}"')
print()

# ============================================================================
# Parse with Meta-Agent
# ============================================================================

print("=" * 80)
print("PARSING WITH TASKPLANNER")
print("=" * 80)
print()

if use_api:
    print("Calling Claude API to parse the query...")
    print("(The LLM will reason about:")
    print("  - What is the target cell type?")
    print("  - What is the temporal pattern?")
    print("  - What type of element is needed?")
    print("  - What are the off-target considerations?)")
    print()

    planner = TaskPlanner(model="claude-sonnet-4-5-20250929")

    try:
        goal = planner.parse_goal(query, organism="zebrafish")

        print("✓ Goal parsed successfully!")
        print()

        print("=" * 80)
        print("PARSED GOAL (Structured)")
        print("=" * 80)
        print()

        print(f"Target celltype:       {goal.target_celltype}")
        print(f"Timepoint:             {goal.timepoint}")
        print(f"Off-target celltypes:  {', '.join(goal.offtarget_celltypes)}")
        print(f"Signal-to-noise:       {goal.signal_to_noise}")
        print(f"Temporal dynamics:     {goal.temporal_dynamics}")
        print(f"Element type:          {goal.element_type}")
        print(f"Organism:              {goal.organism}")
        print()

        # Export to JSON
        output_dir = Path(__file__).parent / "outputs"
        output_dir.mkdir(exist_ok=True)

        goal_dict = {
            "target_celltype": goal.target_celltype,
            "timepoint": goal.timepoint,
            "offtarget_celltypes": goal.offtarget_celltypes,
            "signal_to_noise": goal.signal_to_noise,
            "temporal_dynamics": goal.temporal_dynamics,
            "element_type": goal.element_type,
            "organism": goal.organism,
            "original_query": query
        }

        output_path = output_dir / "parsed_goal.json"
        with open(output_path, 'w') as f:
            json.dump(goal_dict, f, indent=2)

        print(f"✓ Saved to: {output_path}")
        print()

    except Exception as e:
        print(f"✗ Error during parsing: {e}")
        print()
        use_api = False  # Fall back to mock

# ============================================================================
# Mock Example (if no API key)
# ============================================================================

if not use_api:
    print("MOCK PARSING (for demonstration without API key)")
    print()

    print("Expected parsing:")
    print()
    print("Target celltype:       hematopoietic_vasculature")
    print("  Reasoning: 'hematopoietic vasculature' mentioned explicitly")
    print()
    print("Timepoint:             24hpf")
    print("  Reasoning: Primary activation is at 24hpf (1dpf)")
    print()
    print("Off-target celltypes:  [brain, heart, muscle, notochord]")
    print("  Reasoning: Common off-targets for vascular tissues")
    print()
    print("Signal-to-noise:       high")
    print("  Reasoning: 'celltype-specific' implies high specificity")
    print()
    print("Temporal dynamics:     delayed_activation")
    print("  Reasoning: 'little/no until 20hpf, then strong at 24hpf'")
    print("  This is a biphasic/step-function pattern, not sustained")
    print()
    print("Element type:          promoter")
    print("  Reasoning: User explicitly asked for 'promoter'")
    print()
    print("Organism:              zebrafish")
    print("  Reasoning: 'hpf' (hours post fertilization) implies zebrafish")
    print()

# ============================================================================
# Analysis and Insights
# ============================================================================

print("=" * 80)
print("KEY INSIGHTS FROM PARSING")
print("=" * 80)
print()

print("1. COMPLEX TEMPORAL PATTERN DETECTED")
print("   The Meta-Agent should recognize that 'little to no until 20hpf,")
print("   then strong at 24hpf' is NOT a simple 'sustained' pattern.")
print("   This is a DELAYED ACTIVATION or BIPHASIC pattern:")
print()
print("   Time:     16hpf   20hpf   24hpf   36hpf")
print("   Activity:  ───     ───    ━━━━━   ━━━━━")
print("             (off)   (off)  (strong)(strong)")
print()

print("2. SPECIALIZED CELL TYPE")
print("   'Hematopoietic vasculature' is not a common target.")
print("   The Meta-Agent should recognize this requires:")
print("   - Atlas query to find markers")
print("   - Careful off-target selection (other vascular types)")
print()

print("3. ELEMENT TYPE: PROMOTER")
print("   User specified 'promoter', not 'enhancer'.")
print("   This may affect:")
print("   - Sequence length (promoters typically longer)")
print("   - Initialization strategy (from gene promoters, not enhancers)")
print("   - Genomic context requirements")
print()

print("4. MULTI-TIMEPOINT REQUIREMENT")
print("   To model 'off until 20hpf, on at 24hpf', need predictions at:")
print("   - 16 hpf (should be off)")
print("   - 20 hpf (should be off)")
print("   - 24 hpf (should be strongly on)")
print("   - 36 hpf (should remain strongly on)")
print()
print("   This means optimization must consider temporal trajectory,")
print("   not just activity at a single timepoint.")
print()

# ============================================================================
# Next Steps
# ============================================================================

print("=" * 80)
print("NEXT STEPS")
print("=" * 80)
print()

print("Now that the goal is parsed, the next step is TASK DECOMPOSITION:")
print()
print("  Run: python 02_task_decomposition_demo.py")
print()
print("This will show how the Meta-Agent breaks this complex goal into")
print("subtasks like:")
print("  1. Atlas query for hematopoietic markers")
print("  2. Temporal profiling across timepoints")
print("  3. Custom loss function design for delayed activation")
print("  4. Multi-timepoint optimization")
print("  5. Temporal validation")
print()

# ============================================================================
# Comparison
# ============================================================================

print("=" * 80)
print("MANUAL vs META-AGENT PARSING")
print("=" * 80)
print()

print("MANUAL APPROACH:")
print("  - Developer reads query")
print("  - Developer manually decides:")
print("      target = 'hematopoietic_vasculature'")
print("      timepoint = '24hpf'")
print("      dynamics = ??? (needs biology expertise)")
print("      loss_type = ??? (needs to figure out custom loss)")
print("  - Time: ~30 minutes to understand requirements")
print("  - Risk: May miss temporal complexity")
print()

print("META-AGENT APPROACH:")
print("  - LLM reasons about query automatically")
print("  - Recognizes temporal pattern")
print("  - Identifies specialized celltype")
print("  - Outputs structured goal")
print("  - Time: ~10 seconds")
print("  - Risk: Minimal, reasoning is documented")
print()

print("=" * 80)
print("DEMO 1 COMPLETE")
print("=" * 80)
print()
