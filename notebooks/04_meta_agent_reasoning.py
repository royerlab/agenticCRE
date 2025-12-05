# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.16.1
#   kernelspec:
#     display_name: Python 3 (ipykernel)
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Meta-Agent with Reasoning and Task Decomposition
#
# **Demo:** Natural language design goals → Automated planning → Designed sequences
#
# This notebook demonstrates the Meta-Agent's reasoning capabilities:
# 1. **Natural language input**: "Design myotome enhancer at 16hpf with high specificity"
# 2. **Goal parsing**: Extract structured parameters (celltype, timepoint, S/N ratio)
# 3. **Task decomposition**: Break into subtasks (atlas query, optimization, validation)
# 4. **Tool selection**: Choose appropriate tools for each subtask
# 5. **Execution**: Run workflow with adaptive replanning
# 6. **Transparency**: Full reasoning trace for methods papers
#
# **Key innovation:** User describes **what** they want, Meta-Agent figures out **how**.

# %% [markdown]
# ## Setup

# %%
import sys
from pathlib import Path

# Add src to path
repo_root = Path.cwd().parent
sys.path.insert(0, str(repo_root / "src"))

import os
import yaml
from agenticcre.agents.meta_agent import MetaAgent
from agenticcre.planning.task_planner import TaskPlanner, DesignGoal
from agenticcre.tools.tool_discovery import ToolRegistry, ToolDiscovery

# Check for API key
if "ANTHROPIC_API_KEY" not in os.environ:
    print("⚠ ANTHROPIC_API_KEY not set. Reasoning features require Claude API.")
    print("Set with: export ANTHROPIC_API_KEY=your_key")
    print()
else:
    print("✓ ANTHROPIC_API_KEY found")
    print()

# %% [markdown]
# ## Part 1: Goal Parsing
#
# Meta-Agent uses Claude to parse natural language into structured goals.

# %%
print("=" * 70)
print("PART 1: GOAL PARSING")
print("=" * 70)
print()

# Create planner
planner = TaskPlanner(model="claude-sonnet-4")

# Natural language input
goal_text = (
    "Design a muscle-specific enhancer at 16 hours post fertilization "
    "with high specificity, avoiding brain and heart"
)

print("Natural language input:")
print(f"  '{goal_text}'")
print()

# Parse goal (requires API key)
try:
    goal = planner.parse_goal(goal_text, organism="zebrafish")

    print("Parsed goal:")
    print(f"  Target celltype: {goal.target_celltype}")
    print(f"  Timepoint: {goal.timepoint}")
    print(f"  Off-target celltypes: {', '.join(goal.offtarget_celltypes)}")
    print(f"  S/N ratio: {goal.signal_to_noise}")
    print(f"  Temporal dynamics: {goal.temporal_dynamics}")
    print(f"  Element type: {goal.element_type}")
    print(f"  Organism: {goal.organism}")
    print()

except Exception as e:
    print(f"⚠ Goal parsing requires ANTHROPIC_API_KEY")
    print(f"Error: {e}")
    print()

    # Fallback: Create goal manually
    print("Creating goal manually as fallback:")
    goal = DesignGoal(
        target_celltype="myotome",
        timepoint="16hpf",
        offtarget_celltypes=["brain", "heart"],
        signal_to_noise="high",
        temporal_dynamics="sustained",
        organism="zebrafish",
        element_type="enhancer"
    )
    print(f"  Target: {goal.target_celltype} at {goal.timepoint}")
    print()

# %% [markdown]
# ## Part 2: Task Decomposition
#
# Meta-Agent uses Chain-of-Thought reasoning to break the goal into subtasks.

# %%
print("=" * 70)
print("PART 2: TASK DECOMPOSITION")
print("=" * 70)
print()

try:
    # Create execution plan
    print("Creating execution plan...")
    print("(This uses Claude API to reason about the task)")
    print()

    plan = planner.create_plan(goal)

    print(f"Estimated complexity: {plan.estimated_complexity}")
    print(f"Required tools: {', '.join(plan.required_tools)}")
    print()

    print(f"Execution plan ({len(plan.subtasks)} subtasks):")
    for i, subtask in enumerate(plan.subtasks, 1):
        print()
        print(f"{i}. {subtask.name}")
        print(f"   Tool: {subtask.tool}")
        print(f"   Description: {subtask.description}")
        print(f"   Inputs: {', '.join(subtask.inputs)}")
        print(f"   Outputs: {', '.join(subtask.outputs)}")
        print(f"   Rationale: {subtask.rationale}")

    print()
    print("=" * 70)
    print("REASONING TRACE")
    print("=" * 70)
    print(plan.reasoning_trace)
    print()

except Exception as e:
    print(f"⚠ Task decomposition requires ANTHROPIC_API_KEY")
    print(f"Error: {e}")
    print()

# %% [markdown]
# ## Part 3: Tool Discovery
#
# Explore available tools and match them to task requirements.

# %%
print("=" * 70)
print("PART 3: TOOL DISCOVERY")
print("=" * 70)
print()

# Create tool registry
registry = ToolRegistry()
registry.register_local_tools()
registry.register_external_tools()

print("Registered tools:")
for name, cap in registry.list_all_tools().items():
    print(f"  {name} ({cap.type.value})")
    print(f"    {cap.description}")
    print(f"    Organisms: {', '.join(cap.organisms)}")
    print()

# Find tools for zebrafish
print("Tools for zebrafish:")
zf_tools = registry.find_tools_by_organism("zebrafish")
for tool in zf_tools:
    print(f"  - {tool.name}: {tool.description}")
print()

# Match tools to capabilities
print("Match: 'predict activity for zebrafish muscle'")
matches = registry.match_capability("predict activity for zebrafish muscle", "zebrafish")
for i, tool in enumerate(matches[:3], 1):
    print(f"  {i}. {tool.name}")
    print(f"     {tool.description}")
print()

# %% [markdown]
# ## Part 4: LLM-Based Tool Recommendation
#
# Use Claude to intelligently recommend tools based on context.

# %%
print("=" * 70)
print("PART 4: LLM-BASED TOOL RECOMMENDATION")
print("=" * 70)
print()

discovery = ToolDiscovery(registry)

try:
    # Ask for recommendation
    rec = discovery.recommend_tool(
        task="predict activity for zebrafish muscle enhancer at 16hpf",
        context={
            "organism": "zebrafish",
            "celltype": "myotome",
            "timepoint": "16hpf",
            "element_length": 200
        }
    )

    print("Recommendation:")
    print(f"  Tool: {rec['tool_name']}")
    print(f"  Confidence: {rec['confidence']}")
    print()
    print(f"Rationale:")
    print(f"  {rec['rationale']}")
    print()
    print(f"Alternatives: {', '.join(rec['alternatives'])}")
    print()

except Exception as e:
    print(f"⚠ Tool recommendation requires ANTHROPIC_API_KEY")
    print(f"Error: {e}")
    print()

# %% [markdown]
# ## Part 5: Meta-Agent Design Workflow
#
# Complete end-to-end workflow with Meta-Agent orchestration.

# %%
print("=" * 70)
print("PART 5: META-AGENT WORKFLOW")
print("=" * 70)
print()

# Create Meta-Agent
meta = MetaAgent(
    organism="zebrafish",
    model="claude-sonnet-4",
    verbose=True
)

print("Meta-Agent initialized")
print(f"  Title: {meta.title}")
print(f"  Model: {meta.model}")
print()

# %% [markdown]
# ### Natural Language Design Request
#
# The simplest interface: just describe what you want.

# %%
# Natural language design
design_request = (
    "Design a myotome-specific enhancer at 16 hours post fertilization "
    "with high specificity, minimizing activity in brain and heart"
)

print("Design request:")
print(f"  '{design_request}'")
print()

# %% [markdown]
# **Note:** The full design execution requires:
# 1. ANTHROPIC_API_KEY for reasoning
# 2. Actual tool implementations (ZebrafishDecimaTools, etc.)
# 3. Access to models and data
#
# For this demo, we'll show the workflow structure.
# The MetaAgent will:
# 1. Parse the goal
# 2. Create a plan
# 3. Execute subtasks (currently placeholders)
# 4. Return results with reasoning trace

# %%
try:
    # Execute design
    print("Executing design workflow...")
    print("(This would call actual tools if fully configured)")
    print()

    result = meta.design(
        design_request,
        max_replanning_attempts=2
    )

    print()
    print("=" * 70)
    print("RESULTS SUMMARY")
    print("=" * 70)
    print(f"Success: {result.success}")
    if result.error_message:
        print(f"Error: {result.error_message}")
    print()

    print(f"Reasoning trace ({len(result.reasoning_trace)} steps):")
    for i, step in enumerate(result.reasoning_trace, 1):
        print(f"  {i}. {step}")
    print()

    print(f"Subtasks executed: {len(result.subtask_results)}")
    for name, res in result.subtask_results.items():
        print(f"  - {name}: {res.get('status', 'unknown')}")
    print()

    # Would have actual results if tools were fully integrated:
    # print(f"Designed sequence: {result.designed_sequence[:50]}...")
    # print(f"Score improvement: {result.scores['improvement']:.4f}")

except Exception as e:
    print(f"Design execution error: {e}")
    print()
    print("This is expected in demo mode without full tool integration.")
    print()

# %% [markdown]
# ## Part 6: Configuration-Based Design
#
# Load design parameters from configuration file.

# %%
print("=" * 70)
print("PART 6: CONFIGURATION-BASED DESIGN")
print("=" * 70)
print()

# Load configuration
config_path = repo_root / "configs" / "design_tasks.yaml"

if config_path.exists():
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    print("Loaded configuration:")
    print(f"  Reasoning model: {config['reasoning_model']}")
    print(f"  Temperature: {config['temperature']}")
    print()

    print("Task templates:")
    for name, template in config['task_templates'].items():
        print(f"  - {name}: {template['description']}")
    print()

    # Use template
    muscle_template = config['task_templates']['muscle_enhancer_zebrafish']

    print("Using template: muscle_enhancer_zebrafish")
    print(f"  Target: {muscle_template['goal']['target_celltype']}")
    print(f"  Timepoint: {muscle_template['goal']['timepoint']}")
    print(f"  Subtasks: {len(muscle_template['recommended_subtasks'])}")
    print()

    for i, subtask in enumerate(muscle_template['recommended_subtasks'], 1):
        print(f"  {i}. {subtask['name']} ({subtask['tool']})")
        print(f"     {subtask['description']}")
    print()

else:
    print(f"Configuration file not found: {config_path}")
    print()

# %% [markdown]
# ## Summary: Reasoning-Enabled Design
#
# The Meta-Agent provides:
#
# ### 1. **Natural Language Interface**
# ```python
# result = meta.design("Design muscle enhancer at 16hpf with high specificity")
# ```
#
# ### 2. **Intelligent Planning**
# - Parses goals into structured parameters
# - Decomposes into subtasks using Chain-of-Thought
# - Selects appropriate tools based on context
#
# ### 3. **Adaptive Execution**
# - Executes plan step-by-step
# - Handles failures with replanning
# - Maintains workflow state
#
# ### 4. **Full Transparency**
# - Complete reasoning traces
# - Subtask execution logs
# - Tool selection rationale
#
# ### 5. **Extensibility**
# - Tool registry for easy additions
# - Configuration-based templates
# - External API integration
#
# ## Next Steps
#
# To use in production:
# 1. Set `ANTHROPIC_API_KEY` environment variable
# 2. Integrate actual tools (ZebrafishDecimaTools, etc.)
# 3. Configure tool registry for your environment
# 4. Create custom task templates in `configs/design_tasks.yaml`
#
# ## Comparison: Before vs After
#
# ### Before (Manual Scripting)
# ```python
# # User writes ~200 lines of code:
# tools = ZebrafishDecimaTools(...)
# target_tasks = tools.filter_celltypes("myotome", "16hpf")
# loss_fn = create_similarity_weighted_loss(...)
# result = tools.optimize_sequence(...)
# # ... many more lines ...
# ```
#
# ### After (Meta-Agent)
# ```python
# # User writes 1 line:
# result = meta.design("Design myotome enhancer at 16hpf with high specificity")
#
# # Meta-Agent handles:
# # - Goal parsing
# # - Task decomposition
# # - Tool selection
# # - Execution
# # - Error handling
# # - Reasoning documentation
# ```
#
# **Key benefit:** Focus on **what** to design, not **how** to design it.

# %%
print("=" * 70)
print("NOTEBOOK COMPLETE")
print("=" * 70)
print()
print("The Meta-Agent reasoning system is ready to use!")
print()
print("Key components:")
print("  ✓ TaskPlanner - Goal parsing and decomposition")
print("  ✓ ToolDiscovery - Tool registry and matching")
print("  ✓ MetaAgent - Orchestration and execution")
print("  ✓ WorkflowCoordinator - State management")
print("  ✓ Configuration - Task templates")
print()
print("To enable full reasoning:")
print("  1. Set ANTHROPIC_API_KEY")
print("  2. Integrate actual design tools")
print("  3. Run: result = meta.design('your goal here')")
print()
