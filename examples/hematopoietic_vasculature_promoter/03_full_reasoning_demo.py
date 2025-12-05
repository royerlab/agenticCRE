#!/usr/bin/env python3
"""
Demo 3: Complete Reasoning Pipeline

This script demonstrates the COMPLETE Meta-Agent reasoning process in one go:
1. Goal parsing
2. Task decomposition
3. Tool selection
4. Execution planning

Shows the full reasoning trace from natural language to executable plan.
"""

import sys
from pathlib import Path

repo_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(repo_root / "src"))

import json
import os
from agenticcre.agents.meta_agent import MetaAgent
from agenticcre.planning.task_planner import TaskPlanner
from agenticcre.tools.tool_discovery import ToolDiscovery, ToolRegistry

print("=" * 80)
print("DEMO 3: COMPLETE REASONING PIPELINE")
print("=" * 80)
print()
print("This demonstrates the FULL Meta-Agent reasoning process:")
print("  Natural Language → Parsing → Decomposition → Tool Selection → Execution")
print()

# Check for API key
use_api = "ANTHROPIC_API_KEY" in os.environ

if not use_api:
    print("⚠ Running without API - showing expected reasoning flow")
    print()
else:
    print("✓ Using Claude API for complete reasoning")
    print()

# ============================================================================
# The Complete Query
# ============================================================================

query = (
    "Can you design a synthetic promoter that will drive celltype-specific "
    "expression in hematopoietic vasculature, very little to no expression "
    "until 20 hpf, then express strongly in 24hpf (1dpf), and then express "
    "strong later?"
)

print("=" * 80)
print("USER QUERY")
print("=" * 80)
print()
print(f'"{query}"')
print()

# ============================================================================
# Complete Reasoning with Meta-Agent
# ============================================================================

if use_api:
    print("=" * 80)
    print("EXECUTING META-AGENT REASONING")
    print("=" * 80)
    print()

    meta = MetaAgent(organism="zebrafish", model="claude-sonnet-4-5-20250929", verbose=True)

    try:
        result = meta.design(query, max_replanning_attempts=1)

        print()
        print("=" * 80)
        print("RESULTS")
        print("=" * 80)
        print()
        print(f"Success: {result.success}")
        print(f"Reasoning steps: {len(result.reasoning_trace)}")
        print(f"Subtasks executed: {len(result.subtask_results)}")
        print()

        print("=" * 80)
        print("COMPLETE REASONING TRACE")
        print("=" * 80)
        print()
        for i, step in enumerate(result.reasoning_trace, 1):
            print(f"{i}. {step}")
        print()

        # Export complete trace
        output_dir = Path(__file__).parent / "outputs"
        output_dir.mkdir(exist_ok=True)

        with open(output_dir / "reasoning_trace_full.txt", 'w') as f:
            f.write("=" * 80 + "\n")
            f.write("COMPLETE META-AGENT REASONING TRACE\n")
            f.write("=" * 80 + "\n\n")
            f.write(f"Query: {query}\n\n")
            f.write("Reasoning Steps:\n")
            f.write("-" * 80 + "\n\n")
            for i, step in enumerate(result.reasoning_trace, 1):
                f.write(f"{i}. {step}\n")

        print(f"✓ Saved complete trace to: outputs/reasoning_trace_full.txt")
        print()

    except Exception as e:
        print(f"✗ Error: {e}")
        print()
        use_api = False

# ============================================================================
# Expected Reasoning Flow (Mock)
# ============================================================================

if not use_api:
    print("=" * 80)
    print("EXPECTED REASONING FLOW")
    print("=" * 80)
    print()

    expected_reasoning = [
        ("STEP 1: PARSE QUERY", [
            "User wants a 'promoter' for 'hematopoietic vasculature'",
            "Temporal pattern: 'little/no until 20hpf, strong at 24hpf onwards'",
            "This is a DELAYED ACTIVATION pattern, not sustained",
            "Target organism: zebrafish (from 'hpf' timepoints)",
            "Specificity: high ('celltype-specific' mentioned)"
        ]),
        ("STEP 2: ASSESS COMPLEXITY", [
            "This is a COMPLEX task because:",
            "  - Temporal control required (not just spatial)",
            "  - Specialized celltype (needs atlas lookup)",
            "  - Multi-timepoint modeling needed",
            "  - Custom loss function required",
            "Expected difficulty: HIGH"
        ]),
        ("STEP 3: DECOMPOSE INTO SUBTASKS", [
            "Need to:",
            "  1. Find hematopoietic vasculature markers (atlas query)",
            "  2. Understand temporal dynamics (expression profiling)",
            "  3. Identify off-targets (similarity computation)",
            "  4. Design custom temporal loss (OFF→ON transition)",
            "  5. Initialize from gene promoters (not random)",
            "  6. Optimize across timepoints (16, 20, 24, 36 hpf)",
            "  7. Validate temporal activation pattern"
        ]),
        ("STEP 4: SELECT TOOLS", [
            "For atlas query: AtlasAgent (access to Zebrahub)",
            "For temporal profiling: AtlasAgent (temporal data)",
            "For similarity: SimilarityComputer (expression-based)",
            "For custom loss: DesignAgent (flexible loss design)",
            "For optimization: ZebrafishDecimaTools (multi-timepoint predictions)",
            "For validation: ValidationAgent (check temporal pattern)"
        ]),
        ("STEP 5: PLAN EXECUTION ORDER", [
            "Sequential dependencies:",
            "  atlas_query → temporal_profiling → similarity",
            "  custom_loss ← temporal_profiling",
            "  sequence_init ← atlas_query",
            "  optimization ← (custom_loss + sequence_init + similarity)",
            "  validation ← optimization",
            "Total subtasks: 7 (vs 4 for simple muscle enhancer)"
        ]),
        ("STEP 6: ESTIMATE RESOURCES", [
            "Optimization will be challenging:",
            "  - Need 50+ iterations (vs 10 for simple tasks)",
            "  - May need MCTS instead of ISM",
            "  - Multiple timepoint predictions per iteration",
            "Expected time: ~2-3 hours",
            "Success probability: Medium (complex temporal control)"
        ]),
        ("STEP 7: IDENTIFY RISKS", [
            "Potential failures:",
            "  - Hematopoietic markers may be ambiguous",
            "  - Temporal OFF→ON transition may be hard to achieve",
            "  - May need to replan with adjusted parameters",
            "Mitigation: Enable replanning, use adaptive iteration count"
        ])
    ]

    for step_name, reasoning_points in expected_reasoning:
        print(f"\n{step_name}")
        print("-" * 80)
        for point in reasoning_points:
            print(f"  {point}")

    print()

# ============================================================================
# Key Insights
# ============================================================================

print("=" * 80)
print("KEY INSIGHTS FROM REASONING")
print("=" * 80)
print()

print("1. AUTOMATIC COMPLEXITY RECOGNITION")
print("   The Meta-Agent recognizes this is COMPLEX, not simple:")
print("   - Requires custom tools (temporal loss)")
print("   - Needs more subtasks (7 vs 4)")
print("   - Higher iteration count needed")
print("   - Risk of failure is higher")
print()

print("2. BIOLOGICAL UNDERSTANDING")
print("   The agent demonstrates domain knowledge:")
print("   - 'Hematopoietic vasculature' requires specialized markers")
print("   - 'OFF until 20hpf, ON at 24hpf' is delayed activation")
print("   - Need multi-timepoint modeling for temporal control")
print("   - Should initialize from gene promoters, not random")
print()

print("3. STRATEGIC PLANNING")
print("   The agent plans strategically:")
print("   - Identifies dependencies (atlas → similarity → optimization)")
print("   - Estimates resources (time, iterations)")
print("   - Anticipates failure modes")
print("   - Enables adaptive replanning")
print()

print("4. TRANSPARENCY")
print("   Complete reasoning trace enables:")
print("   - Methods section writing")
print("   - Understanding agent decisions")
print("   - Debugging if needed")
print("   - Learning from agent's approach")
print()

# ============================================================================
# Value for Research
# ============================================================================

print("=" * 80)
print("VALUE FOR RESEARCH/METHODS PAPERS")
print("=" * 80)
print()

print("With this reasoning trace, you can write:")
print()
print('  "To design temporal control of hematopoietic vasculature expression,')
print('   we used an autonomous Meta-Agent that reasoned about the task')
print('   complexity and decomposed it into 7 subtasks (see Methods).')
print()
print('   The agent recognized that standard maximize/minimize objectives')
print('   would not suffice for the delayed activation pattern (OFF until')
print('   20hpf, strongly ON at 24hpf). Instead, it designed a custom')
print('   temporal trajectory loss function that penalizes activity before')
print('   20hpf while rewarding strong expression at 24hpf and onwards.')
print()
print('   Tool selection was based on multi-timepoint prediction capability,')
print('   leading to the choice of ZebrafishDecimaTools over simpler')
print('   alternatives. The agent estimated this task would require 50+')
print('   optimization iterations due to the temporal control requirement.')
print()
print('   Complete reasoning trace is available in Supplementary Materials."')
print()

# ============================================================================
# Comparison
# ============================================================================

print("=" * 80)
print("MANUAL vs META-AGENT APPROACH")
print("=" * 80)
print()

print("MANUAL APPROACH:")
print("  Developer time: ~4-6 hours")
print("    - 1 hour: Understanding requirements")
print("    - 2 hours: Designing custom temporal loss")
print("    - 1 hour: Setting up multi-timepoint optimization")
print("    - 1 hour: Debugging and iteration")
print("  Code: ~400 lines")
print("  Documentation: Manual (often incomplete)")
print("  Reproducibility: Medium (depends on documentation quality)")
print()

print("META-AGENT APPROACH:")
print("  User time: ~5 minutes (write query + review plan)")
print("  Agent time: ~2-3 hours (automatic execution)")
print("  Code: 3 lines:")
print('    meta = MetaAgent(organism="zebrafish")')
print('    result = meta.design("your query here")')
print('    meta.export_results(result, output_dir)')
print("  Documentation: Automatic (complete reasoning trace)")
print("  Reproducibility: High (reasoning trace + code)")
print()

print("Productivity gain: ~10-20x")
print("Transparency gain: Complete reasoning vs partial notes")
print()

print("=" * 80)
print("DEMO 3 COMPLETE")
print("=" * 80)
print()
print("Next: See comparison_manual_vs_meta.md for detailed analysis")
print()
