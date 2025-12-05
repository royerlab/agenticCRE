# Example: Hematopoietic Vasculature Promoter Design

**Demonstrating Meta-Agent reasoning for complex temporal control**

## Overview

This example demonstrates the Meta-Agent's reasoning capabilities on a challenging design task:

> "Design a synthetic promoter that drives cell-type-specific expression in hematopoietic vasculature, with very little to no expression until 20 hpf, then strong expression at 24hpf (1dpf) and afterwards."

This task is complex because it requires:
1. **Temporal control**: Delayed activation (OFF → ON transition), not just high expression
2. **Specialized cell type**: Hematopoietic vasculature (not a common target)
3. **Multi-timepoint modeling**: Track activity across developmental stages
4. **Custom loss function**: Standard approaches won't work

## What This Example Shows

### The Reasoning Process

This example breaks down the Meta-Agent's reasoning into discrete steps:

1. **Goal Parsing** (`01_goal_parsing_demo.py`)
   - How natural language is parsed into structured parameters
   - Extracting temporal dynamics, cell type, specificity requirements
   - Recognizing complexity level

2. **Task Decomposition** (`02_task_decomposition_demo.py`)
   - Breaking the goal into subtasks
   - Chain-of-Thought reasoning about what's needed
   - Recognizing need for temporal trajectory modeling

3. **Tool Selection** (`03_tool_selection_demo.py`)
   - Choosing appropriate tools for each subtask
   - Reasoning about tool capabilities and limitations
   - Selecting alternatives when needed

4. **Full Workflow** (`04_full_workflow_demo.py`)
   - Complete execution with Meta-Agent
   - Real-time reasoning trace
   - Handling failures and replanning

5. **Reasoning Analysis** (`05_reasoning_analysis.py`)
   - Extracting key decisions from trace
   - Annotating reasoning steps
   - Creating visualizations

## Design Challenge: Temporal Dynamics

The key challenge is the **delayed activation** pattern:

```
Time:      16hpf    20hpf    24hpf    36hpf
Activity:   ───      ───     ━━━━━    ━━━━━
           (off)    (off)   (strong) (strong)
```

This requires a custom loss function that:
- Penalizes high activity before 20 hpf
- Rewards strong activity at 24 hpf onwards
- Models temporal trajectory, not just single timepoints

The Meta-Agent should reason:
- "Standard maximize/minimize won't work"
- "Need temporal gradient or step function"
- "Must predict at multiple timepoints"

## Files in This Example

### Core Demos
- `00_design_prompt.txt` - Original user query with analysis
- `01_goal_parsing_demo.py` - Parse natural language → DesignGoal
- `02_task_decomposition_demo.py` - DesignGoal → ExecutionPlan
- `03_tool_selection_demo.py` - ExecutionPlan → Tool recommendations
- `04_full_workflow_demo.py` - Complete Meta-Agent execution
- `05_reasoning_analysis.py` - Analyze and visualize reasoning

### Documentation
- `README.md` - This file
- `comparison_manual_vs_meta.md` - Manual scripting vs Meta-Agent

### Configuration
- `config_hematopoietic.yaml` - Task-specific config overrides

### Outputs
- `outputs/parsed_goal.json` - Structured goal from natural language
- `outputs/execution_plan.json` - Decomposed subtasks with rationale
- `outputs/tool_recommendations.json` - Tool selection reasoning
- `outputs/reasoning_trace_full.txt` - Complete step-by-step trace
- `outputs/reasoning_trace_annotated.txt` - Annotated with explanations
- `outputs/visualization/` - Visual diagrams of reasoning

## Running the Example

### Requirements

```bash
# Set API key for reasoning
export ANTHROPIC_API_KEY=your_key

# Ensure agenticCRE is installed
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
pip install -e .
```

### Run Individual Steps

```bash
cd examples/hematopoietic_vasculature_promoter

# Step 1: Goal parsing
python 01_goal_parsing_demo.py

# Step 2: Task decomposition
python 02_task_decomposition_demo.py

# Step 3: Tool selection
python 03_tool_selection_demo.py

# Step 4: Full workflow
python 04_full_workflow_demo.py

# Step 5: Analyze reasoning
python 05_reasoning_analysis.py
```

### Run All Steps

```bash
bash run_all.sh
```

## Expected Reasoning Flow

### Step 1: Goal Parsing

**Input:**
```
"Design promoter for hematopoietic vasculature, off until 20hpf,
 strong at 24hpf onwards"
```

**Expected Reasoning:**
```
- Target celltype: "hematopoietic vasculature"
- Timepoint: "24hpf" (primary activation time)
- Temporal dynamics: "delayed_activation" or "biphasic"
- Specificity: High (cell-type specific mentioned)
- Element type: "promoter"
```

### Step 2: Task Decomposition

**Expected Subtasks:**

1. **Atlas Query**
   - Find hematopoietic vasculature markers
   - Rationale: "Specialized celltype, need markers from atlas"

2. **Temporal Profiling**
   - Get expression dynamics across 16-36 hpf
   - Rationale: "Need to understand natural temporal patterns"

3. **Similarity Computation**
   - Identify related vascular/blood celltypes
   - Rationale: "Off-target penalty should consider similarity"

4. **Custom Loss Design**
   - Create temporal trajectory loss
   - Rationale: "Delayed activation requires custom loss, not standard"

5. **Sequence Initialization**
   - From hematopoietic gene promoters
   - Rationale: "Use natural promoters as starting point"

6. **Multi-Timepoint Optimization**
   - Optimize with temporal constraints
   - Rationale: "Must model 20hpf (off) vs 24hpf (on) transition"

7. **Temporal Validation**
   - Validate activation timing
   - Rationale: "Verify OFF→ON transition at correct timepoint"

### Step 3: Tool Selection

**Expected Recommendations:**

- **ZebrafishDecimaTools**: Primary predictor (has temporal tasks)
- **AtlasAgent**: Query Zebrahub for hematopoietic markers
- **CustomLossDesigner**: Create temporal trajectory loss
- **TemporalOptimizer**: Optimize across multiple timepoints

### Step 4: Execution

The Meta-Agent should:
1. Execute each subtask in order
2. Adapt if atlas query finds unexpected markers
3. Replan if optimization struggles with temporal constraints
4. Generate complete reasoning trace

### Step 5: Analysis

Extract key decisions:
- "Recognized need for temporal control at line 15"
- "Chose biphasic loss function at line 42"
- "Adapted sequence length based on promoter requirements at line 58"

## Key Insights

### What Makes This Hard

1. **Temporal Complexity**: Not just "high at X", but "OFF until X, then ON"
2. **Multi-Timepoint**: Need predictions at 16, 20, 24, 36 hpf
3. **Specialized Target**: Hematopoietic vasculature needs atlas lookup
4. **Custom Methods**: Standard tools may not suffice

### What Meta-Agent Should Recognize

1. "This is more complex than typical designs"
2. "Need custom loss for temporal control"
3. "Should use longer optimization (more iterations)"
4. "May need MCTS instead of ISM for larger search space"

### Value of Reasoning Traces

For a methods paper, you can cite:
- "The Meta-Agent recognized the need for temporal control (reasoning trace line 23)"
- "Based on the complexity, the agent selected MCTS optimization (line 45)"
- "When initial optimization failed, the agent replanned with adjusted parameters (line 78)"

## Comparison: Manual vs Meta-Agent

### Manual Approach (Estimated ~400 lines)

```python
# 1. Look up hematopoietic markers manually (~50 lines)
markers = load_markers("hematopoietic_vasculature", "24hpf")

# 2. Design custom temporal loss (~100 lines)
class TemporalActivationLoss:
    def __init__(self, off_timepoints, on_timepoints):
        # ... complex implementation ...
        pass

# 3. Set up tools (~50 lines)
tools = ZebrafishDecimaTools(...)
tasks_16hpf = tools.filter_celltypes(...)
tasks_20hpf = tools.filter_celltypes(...)
# ... for each timepoint ...

# 4. Initialize sequence (~30 lines)
# ... get promoters, choose one ...

# 5. Optimize (~50 lines)
# ... run optimization with custom loss ...

# 6. Validate (~50 lines)
# ... check each timepoint ...

# 7. Export and analyze (~70 lines)
# ... save results, plot trajectories ...
```

Total: **~400 lines, requires expertise in temporal modeling**

### Meta-Agent Approach (3 lines)

```python
meta = MetaAgent(organism="zebrafish")
result = meta.design(
    "Design promoter for hematopoietic vasculature, "
    "off until 20hpf, strong at 24hpf onwards"
)
# Meta-Agent figures out temporal control automatically
```

**Savings:** 99% less code, automatic reasoning about complexity

## Next Steps

After running this example:

1. **Examine outputs/** - See parsed goal, execution plan, reasoning trace
2. **Read comparison_manual_vs_meta.md** - See detailed comparison
3. **Modify prompt** - Try variations (different celltypes, timepoints)
4. **Analyze reasoning** - See how Meta-Agent adapts to complexity

## Questions This Example Answers

- ✅ Can Meta-Agent handle complex temporal dynamics?
- ✅ Does it recognize when standard methods won't work?
- ✅ Can it decompose complex requirements into subtasks?
- ✅ Does it select appropriate tools for specialized tasks?
- ✅ Can it adapt/replan when initial approach fails?
- ✅ Are reasoning traces detailed enough for methods papers?

## Learn More

- Main reasoning system guide: `../../REASONING_SYSTEM_GUIDE.md`
- Quick start: `../../QUICK_START_REASONING.md`
- Task planner docs: `../../src/agenticcre/planning/task_planner.py`
- Meta-Agent docs: `../../src/agenticcre/agents/meta_agent.py`
