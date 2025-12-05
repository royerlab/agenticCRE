#!/usr/bin/env python3
"""
Demo 2: Task Decomposition with Chain-of-Thought Reasoning

This script demonstrates how the Meta-Agent decomposes a complex design goal
into executable subtasks using Chain-of-Thought (CoT) reasoning.

Input: DesignGoal (from step 1)
Process: Claude API reasons about complexity and breaks into subtasks
Output: ExecutionPlan with ordered subtasks and rationale

This shows the SECOND reasoning step: planning how to achieve the goal.
"""

import sys
from pathlib import Path

repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

import json
import os
from agenticcre.planning.task_planner import TaskPlanner, DesignGoal

print("=" * 80)
print("DEMO 2: TASK DECOMPOSITION")
print("=" * 80)
print()
print("This demonstrates how the Meta-Agent uses Chain-of-Thought reasoning")
print("to decompose complex goals into executable subtasks.")
print()

# Check for API key
use_api = "ANTHROPIC_API_KEY" in os.environ

if not use_api:
    print("⚠ Note: Running without API - showing expected reasoning")
    print()

# ============================================================================
# Load Parsed Goal (from Demo 1)
# ============================================================================

print("=" * 80)
print("INPUT: PARSED GOAL")
print("=" * 80)
print()

# Create goal (would be loaded from Demo 1 output in real workflow)
goal = DesignGoal(
    target_celltype="hematopoietic_vasculature",
    timepoint="24hpf",
    offtarget_celltypes=["brain", "heart", "muscle", "endothelium"],
    signal_to_noise="high",
    temporal_dynamics="delayed_activation",  # Key: not just "sustained"!
    organism="zebrafish",
    element_type="promoter"
)

print(f"Target: {goal.target_celltype} at {goal.timepoint}")
print(f"Dynamics: {goal.temporal_dynamics}")
print(f"Element: {goal.element_type}")
print(f"Specificity: {goal.signal_to_noise}")
print()

# ============================================================================
# Task Decomposition with CoT
# ============================================================================

print("=" * 80)
print("CHAIN-OF-THOUGHT REASONING")
print("=" * 80)
print()

if use_api:
    print("Calling Claude API for task decomposition...")
    print()
    planner = TaskPlanner(model="claude-sonnet-4-5-20250929")

    try:
        plan = planner.create_plan(goal)

        print("✓ Plan created successfully!")
        print()

        print(f"Estimated complexity: {plan.estimated_complexity}")
        print(f"Required tools: {', '.join(plan.required_tools)}")
        print(f"Number of subtasks: {len(plan.subtasks)}")
        print()

        print("="  * 80)
        print("REASONING TRACE (from LLM)")
        print("=" * 80)
        print(plan.reasoning_trace)
        print()

        print("=" * 80)
        print("EXECUTION PLAN")
        print("=" * 80)
        print()

        for i, subtask in enumerate(plan.subtasks, 1):
            print(f"{i}. {subtask.name}")
            print(f"   Tool: {subtask.tool}")
            print(f"   Description: {subtask.description}")
            print(f"   Inputs: {', '.join(subtask.inputs)}")
            print(f"   Outputs: {', '.join(subtask.outputs)}")
            print(f"   Rationale: {subtask.rationale}")
            if subtask.optional:
                print(f"   [Optional]")
            print()

        # Export
        output_dir = Path(__file__).parent / "outputs"
        output_dir.mkdir(exist_ok=True)

        plan_dict = {
            "complexity": plan.estimated_complexity,
            "required_tools": plan.required_tools,
            "reasoning_trace": plan.reasoning_trace,
            "subtasks": [
                {
                    "name": st.name,
                    "tool": st.tool,
                    "description": st.description,
                    "inputs": st.inputs,
                    "outputs": st.outputs,
                    "optional": st.optional,
                    "rationale": st.rationale
                }
                for st in plan.subtasks
            ]
        }

        with open(output_dir / "execution_plan.json", 'w') as f:
            json.dump(plan_dict, f, indent=2)

        print(f"✓ Saved to: outputs/execution_plan.json")
        print()

    except Exception as e:
        print(f"✗ Error: {e}")
        use_api = False

# ============================================================================
# Expected Plan (Mock for demonstration)
# ============================================================================

if not use_api:
    print("EXPECTED PLAN (what Meta-Agent should generate):")
    print()

    print("Complexity: COMPLEX")
    print("  Reasoning: Temporal control + specialized celltype")
    print()

    expected_plan = [
        {
            "name": "atlas_query_hematopoietic",
            "tool": "AtlasAgent",
            "description": "Find hematopoietic vasculature markers at 24hpf",
            "rationale": "Specialized celltype requires atlas lookup for markers like runx1, gata1, spi1"
        },
        {
            "name": "temporal_profiling",
            "tool": "AtlasAgent",
            "description": "Get expression dynamics across 16-36 hpf for target celltype",
            "rationale": "Delayed activation pattern requires understanding natural temporal dynamics"
        },
        {
            "name": "similarity_computation",
            "tool": "SimilarityComputer",
            "description": "Compute similarities between hematopoietic vasculature and other vascular/blood types",
            "rationale": "Need to weight off-targets by similarity (e.g., arterial vs brain)"
        },
        {
            "name": "custom_temporal_loss",
            "tool": "DesignAgent",
            "description": "Design temporal trajectory loss: penalize activity <20hpf, reward >24hpf",
            "rationale": "Standard maximize/minimize won't work - need custom loss for OFF→ON transition"
        },
        {
            "name": "sequence_initialization",
            "tool": "DesignAgent",
            "description": "Initialize from hematopoietic gene promoters (runx1, gata1)",
            "rationale": "Starting from natural promoters better than random for temporal control"
        },
        {
            "name": "multi_timepoint_optimization",
            "tool": "ZebrafishDecimaTools",
            "description": "Optimize sequence across timepoints (16, 20, 24, 36 hpf)",
            "rationale": "Must model temporal trajectory, not single timepoint"
        },
        {
            "name": "temporal_validation",
            "tool": "ValidationAgent",
            "description": "Validate activation timing: OFF at 16/20hpf, ON at 24/36hpf",
            "rationale": "Verify OFF→ON transition occurs at correct timepoint"
        }
    ]

    print(f"Subtasks: {len(expected_plan)}")
    print()

    for i, st in enumerate(expected_plan, 1):
        print(f"{i}. {st['name']}")
        print(f"   Tool: {st['tool']}")
        print(f"   Description: {st['description']}")
        print(f"   Rationale: {st['rationale']}")
        print()

# ============================================================================
# Key Insights
# ============================================================================

print("=" * 80)
print("KEY INSIGHTS FROM DECOMPOSITION")
print("=" * 80)
print()

print("1. RECOGNIZED TEMPORAL COMPLEXITY")
print("   The Meta-Agent should recognize that 'delayed_activation' requires:")
print("   - Multiple timepoint predictions (not just one)")
print("   - Custom loss function (not standard maximize/minimize)")
print("   - Temporal trajectory optimization")
print()

print("2. SPECIALIZED CELLTYPE HANDLING")
print("   For 'hematopoietic vasculature', the agent should:")
print("   - Query atlas for specific markers")
print("   - Profile temporal dynamics of those markers")
print("   - Initialize from natural gene promoters")
print()

print("3. TOOL SELECTION REASONING")
print("   The agent should select:")
print("   - ZebrafishDecimaTools (has multi-timepoint predictions)")
print("   - AtlasAgent (for markers and temporal profiling)")
print("   - Custom loss designer (for temporal control)")
print()

print("4. INCREASED COMPLEXITY")
print("   Compared to simple 'muscle enhancer at 16hpf':")
print("   - More subtasks (7 vs 4)")
print("   - Custom loss required")
print("   - Multi-timepoint modeling")
print("   - Longer optimization expected")
print()

# ============================================================================
# Comparison
# ============================================================================

print("=" * 80)
print("COMPARISON: SIMPLE vs COMPLEX TASK")
print("=" * 80)
print()

print("SIMPLE TASK: 'Design muscle enhancer at 16hpf'")
print("  Subtasks:")
print("    1. Find muscle markers")
print("    2. Initialize sequence")
print("    3. Optimize (standard loss)")
print("    4. Validate")
print("  Complexity: SIMPLE")
print("  Tools: Basic (DesignAgent, ZebrafishDecimaTools)")
print()

print("THIS TASK: 'Hematopoietic promoter with delayed activation'")
print("  Subtasks:")
print("    1. Find specialized celltype markers")
print("    2. Profile temporal dynamics")
print("    3. Compute similarities")
print("    4. Design custom temporal loss")
print("    5. Initialize from gene promoters")
print("    6. Multi-timepoint optimization")
print("    7. Temporal validation")
print("  Complexity: COMPLEX")
print("  Tools: Advanced (custom loss, multi-timepoint, temporal validation)")
print()

print("=" * 80)
print("NEXT STEPS")
print("=" * 80)
print()
print("Now that we have the execution plan, next is TOOL SELECTION:")
print()
print("  Run: python 03_tool_selection_demo.py")
print()
print("This will show how the Meta-Agent recommends specific tools")
print("for each subtask based on the requirements.")
print()

print("=" * 80)
print("DEMO 2 COMPLETE")
print("=" * 80)
print()
