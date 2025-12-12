# Quick Start: Meta-Agent Reasoning System

**🎯 Goal:** Design regulatory elements using natural language - no manual scripting needed!

## Installation (Already Done!)

The reasoning system is already installed in your project. All new modules are in:
- `src/agenticcre/planning/`
- `src/agenticcre/tools/tool_discovery.py`
- `src/agenticcre/agents/meta_agent.py`
- `src/agenticcre/agents/coordinator.py`

## Setup (5 minutes)

### 1. Set API Key

```bash
export ANTHROPIC_API_KEY=your_key_here
```

### 2. Test Installation

```python
from agenticcre.agents.meta_agent import MetaAgent

# Should work without errors
meta = MetaAgent(organism="zebrafish")
print("✓ Meta-Agent ready!")
```

## Basic Usage

### Option 1: Natural Language (Simplest)

```python
from agenticcre.agents.meta_agent import MetaAgent

meta = MetaAgent(organism="zebrafish")

result = meta.design(
    "Design myotome enhancer at 16hpf with high specificity"
)

print(f"Success: {result.success}")
print(f"Reasoning steps: {len(result.reasoning_trace)}")
```

### Option 2: Structured Goal

```python
from agenticcre.agents.meta_agent import MetaAgent
from agenticcre.planning.task_planner import DesignGoal

goal = DesignGoal(
    target_celltype="myotome",
    timepoint="16hpf",
    offtarget_celltypes=["brain", "heart"],
    signal_to_noise="high",
    organism="zebrafish"
)

meta = MetaAgent(organism="zebrafish")
result = meta.design(goal)
```

### Option 3: Configuration Template

```python
import yaml
from agenticcre.agents.meta_agent import MetaAgent

# Load template
with open("configs/design_tasks.yaml") as f:
    config = yaml.safe_load(f)

template = config['task_templates']['muscle_enhancer_zebrafish']

# Use goal from template
goal = DesignGoal(**template['goal'])

meta = MetaAgent(organism="zebrafish")
result = meta.design(goal)
```

## What You Get

```python
result = meta.design("...")

# Results
result.success                  # True/False
result.designed_sequence        # Final sequence
result.baseline_sequence        # Starting sequence
result.scores                   # {'baseline': X, 'optimized': Y, 'improvement': Z}

# Transparency
result.reasoning_trace          # Complete step-by-step reasoning
result.plan.subtasks            # What subtasks were executed
result.subtask_results          # Results from each step

# Export
meta.export_results(result, Path("outputs/my_design"))
# Creates: designed_sequence.fasta, results.json, reasoning_trace.txt, scores.csv
```

## Demo Notebook

```bash
cd notebooks
jupytext --execute 04_meta_agent_reasoning.py
```

Or open in Jupyter:
```bash
jupytext --sync 04_meta_agent_reasoning.py
jupyter notebook 04_meta_agent_reasoning.ipynb
```

## Key Features

### 1. Task Decomposition

The Meta-Agent automatically breaks your goal into subtasks:

```
"Design myotome enhancer at 16hpf"
    ↓
1. Query atlas for muscle markers
2. Compute cell-type similarities
3. Initialize sequence
4. Optimize with similarity-weighted loss
5. Validate predictions
```

### 2. Tool Selection

Automatically selects appropriate tools:

```python
# Meta-Agent chooses:
# - ZebrafishDecimaTools (for zebrafish predictions)
# - SimilarityComputer (for cell-type similarities)
# - DesignAgent (for optimization)
```

### 3. Failure Recovery

Automatically replans if subtasks fail:

```python
result = meta.design(goal, max_replanning_attempts=2)

# If optimization fails:
# 1. Meta-Agent analyzes failure
# 2. Creates alternative plan
# 3. Retries with different strategy
```

### 4. Reasoning Traces

Complete transparency for methods papers:

```python
for step in result.reasoning_trace:
    print(step)

# Output:
# 1. Meta-Agent initialized for zebrafish
# 2. Goal: Design enhancer for myotome at 16hpf
# 3. Plan created: 5 subtasks
# 4. Executing subtask 1/5: atlas_query
# 5. Completed atlas_query
# ...
```

## Configuration

Edit `configs/design_tasks.yaml` to:
- Add custom task templates
- Set tool preferences
- Configure replanning strategies
- Adjust model parameters

## Examples

### Design for Multiple Cell Types

```python
meta = MetaAgent(organism="zebrafish")

for celltype in ["myotome", "neuron", "heart"]:
    result = meta.design(
        f"Design {celltype} enhancer at 16hpf with high specificity"
    )
    print(f"{celltype}: {result.success}")
```

### Different Temporal Dynamics

```python
patterns = ["sustained", "increasing", "decreasing", "pulse"]

for pattern in patterns:
    goal = DesignGoal(
        target_celltype="myotome",
        timepoint="16hpf",
        temporal_dynamics=pattern
    )
    result = meta.design(goal)
```

### Batch Processing

```python
goals = [
    "Design myotome enhancer at 16hpf",
    "Design neuron enhancer at 12hpf",
    "Design heart enhancer at 24hpf"
]

results = {}
for goal_text in goals:
    result = meta.design(goal_text)
    results[goal_text] = result

# Export all
for goal, result in results.items():
    safe_name = goal.replace(" ", "_")[:50]
    meta.export_results(result, Path(f"outputs/{safe_name}"))
```

## Integration with Existing Code

The Meta-Agent works alongside your existing scripts:

### Keep Using Your Scripts

```python
# Your existing script still works!
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

tools = ZebrafishDecimaTools(...)
result = tools.optimize_sequence(...)
```

### Or Use Meta-Agent

```python
# Or use Meta-Agent for new projects
from agenticcre.agents.meta_agent import MetaAgent

meta = MetaAgent(organism="zebrafish")
result = meta.design("Design myotome enhancer at 16hpf")
```

### Mix and Match

```python
# Use Meta-Agent for planning, then customize execution
from agenticcre.planning.task_planner import TaskPlanner

planner = TaskPlanner()
goal = planner.parse_goal("Design myotome enhancer at 16hpf")
plan = planner.create_plan(goal)

# Inspect plan, modify if needed
for subtask in plan.subtasks:
    print(f"{subtask.name}: {subtask.tool}")

# Execute manually with your own code
# ... your custom execution logic ...
```

## Troubleshooting

### Q: "ANTHROPIC_API_KEY not set"
**A:** Set the environment variable:
```bash
export ANTHROPIC_API_KEY=your_key
```

### Q: "Tool not found"
**A:** The Meta-Agent uses placeholder implementations. To connect real tools, update `MetaAgent._execute_subtask()`.

### Q: Design fails
**A:** Check reasoning trace:
```python
result = meta.design(goal)
if not result.success:
    print("Error:", result.error_message)
    print("\nReasoning trace:")
    for step in result.reasoning_trace:
        print(f"  {step}")
```

### Q: How to add my own tools?
**A:** Register them in ToolRegistry:
```python
from agenticcre.tools.tool_discovery import ToolRegistry, ToolCapability

registry = ToolRegistry()
registry.register_tool(
    capability=ToolCapability(...),
    instance=your_tool,
    callable_method="your_method"
)
```

## Next Steps

1. **Try the demo notebook**: `notebooks/04_meta_agent_reasoning.py`
2. **Read the full guide**: `REASONING_SYSTEM_GUIDE.md`
3. **Customize config**: `configs/design_tasks.yaml`
4. **Integrate tools**: Update `MetaAgent._execute_subtask()`

## Summary

**Before:**
```python
# 200 lines of manual scripting
tools = ZebrafishDecimaTools(...)
# ... many lines ...
```

**After:**
```python
# 2 lines with Meta-Agent
meta = MetaAgent(organism="zebrafish")
result = meta.design("Design myotome enhancer at 16hpf with high specificity")
```

**🎉 You're ready to use the Meta-Agent!**

Try it now:
```python
from agenticcre.agents.meta_agent import MetaAgent

meta = MetaAgent(organism="zebrafish")
result = meta.design("Design myotome enhancer at 16hpf with high specificity")

print(f"Success: {result.success}")
print(f"Plan: {len(result.plan.subtasks)} subtasks")
print(f"Reasoning: {len(result.reasoning_trace)} steps")
```
