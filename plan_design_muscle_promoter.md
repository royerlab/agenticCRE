# Understanding design_muscle_enhancer.py Script

**Purpose:** Explain how the muscle enhancer design script works and why it's structured the way it is.

**Date:** 2025-11-19

---

## Table of Contents

1. [Overview](#overview)
2. [Code Walkthrough](#code-walkthrough)
3. [Why This Structure?](#why-this-structure)
4. [ISM Optimization Details](#ism-optimization-details)
5. [Hybrid Approach](#hybrid-approach)
6. [When to Use Each Approach](#when-to-use-each-approach)
7. [Adding Full Agent Reasoning](#adding-full-agent-reasoning)
8. [Summary](#summary)

---

## Overview

The `design_muscle_enhancer.py` script uses a **hybrid approach**:
- Creates a `DesignAgent` to access tools
- Manually controls the optimization workflow
- Bypasses the high-level `agent.design_enhancer()` method

**Why?** This gives us direct control for rapid iteration while still benefiting from the agent's infrastructure.

---

## Code Walkthrough

### Part 1: Agent Initialization

```python
agent = DesignAgent(
    organism='human',  # Using Human_Decima_0 model
    model='claude-sonnet-4'
)
```

**What this does:**

1. Creates a `DesignAgent` instance
2. `organism='human'` → loads the Human_Decima_0 checkpoint from:
   ```
   /hpc/scratch/.../pretrained_decima-human_rep0_lr3e-05_seed42/version_0/checkpoints/last.ckpt
   ```
3. `model='claude-sonnet-4'` → specifies which LLM to use for reasoning (if we call agent methods that need reasoning)

**What happens under the hood:**

```python
# In DesignAgent.__init__()
def __init__(self, organism='human', model='claude-sonnet-4', ...):
    # 1. Initialize parent class (BiologicalAgent)
    super().__init__(title, expertise, goal, role, model)

    # 2. Create gReLU tools wrapper
    self.grelu_tools = GReLUTools(model_name='decima', organism=organism)

    # 3. Register tools with agent
    self._register_tools()  # Adds predict_activity, optimize_sequence
```

**Tools registered:**

| Tool Name | Function | Description |
|-----------|----------|-------------|
| `predict_activity` | `grelu_tools.predict_activity()` | Predict regulatory activity for a sequence |
| `optimize_sequence` | `grelu_tools.optimize_sequence()` | Optimize sequence using ISM |

**Key point:** The agent is created, but we're **not calling `agent.design_enhancer()`** yet!

---

### Part 2: Manual Loss Function Creation

```python
from agenticcre.design import SimpleLoss

print("Creating loss function...")
loss_fn = SimpleLoss(
    target_task_indices=target_indices,      # [72, 60, 81]
    offtarget_task_indices=offtarget_indices, # [61, 67, 74, 73, 75]
    lambda_offtarget=0.5  # Weight for off-target penalty
)

print(f"✓ Loss function: {loss_fn}")
```

**What this does:**

Creates a `SimpleLoss` object that computes:

```python
score = mean(target_activities) - lambda_offtarget * mean(offtarget_activities)
```

Where:
- `target_activities` = predictions at indices [72, 60, 81] (myotome, adaxial, somite)
- `offtarget_activities` = predictions at indices [61, 67, 74, 73, 75] (brain, heart, neural)
- `lambda_offtarget = 0.5` (balanced penalty)

**Example computation:**

```python
# Say Decima predicts these activities:
predictions = np.array([...304 values...])

# Extract target activities
target_activities = predictions[[72, 60, 81]]
# = [0.25, 0.18, 0.20]

# Extract off-target activities
offtarget_activities = predictions[[61, 67, 74, 73, 75]]
# = [0.15, 0.12, 0.13, 0.14, 0.11]

# Compute score
score = np.mean(target_activities) - 0.5 * np.mean(offtarget_activities)
score = 0.21 - 0.5 * 0.13
score = 0.21 - 0.065
score = 0.145  # Positive is good!
```

**Why bypass `agent.design_enhancer()`?**

The high-level method expects **task names** (strings):

```python
# What agent.design_enhancer() expects:
result = agent.design_enhancer(
    target_task_names=['muscle', 'somite'],        # STRING NAMES
    offtarget_task_names=['brain', 'heart'],       # STRING NAMES
    task_name_to_idx={'muscle': 72, 'brain': 61, ...},  # MAPPING REQUIRED
    start_sequence=...,
    max_iterations=20
)
```

But we have **raw indices** (72, 60, 81, ...) and creating artificial names is extra boilerplate:

```python
# Would need to create this:
task_name_to_idx = {
    'myotome_16hpf': 72,
    'adaxial_cell_16hpf': 60,
    'somite_16hpf': 81,
    'brain_16hpf': 61,
    'heart_16hpf': 67,
    'neural_tube_16hpf': 74,
    'neural_crest_16hpf': 73,
    'notochord_16hpf': 75,
}
```

Instead, we use `SimpleLoss` directly with indices → simpler and faster!

---

### Part 3: Baseline Prediction

```python
print("Predicting baseline activity...")
baseline_predictions = agent.grelu_tools.predict_activity(start_sequence)
baseline_score = loss_fn(baseline_predictions)

print(f"✓ Baseline score: {baseline_score:.4f}")
print(f"  Target activities:")
for idx in target_indices:
    val = baseline_predictions[idx] if baseline_predictions.ndim == 1 else baseline_predictions[idx].mean()
    print(f"    Task {idx}: {val:.4f}")
```

**What this does:**

1. **Predict activity:**
   ```python
   baseline_predictions = agent.grelu_tools.predict_activity(start_sequence)
   ```
   - Input: DNA sequence string (e.g., 200 bp: `"ATCGATCG..."`)
   - Calls Decima model via gReLU
   - Output: numpy array of shape `(304,)` - activity for all 304 tasks

   Example output:
   ```python
   baseline_predictions = np.array([
       0.0123,  # Task 0
       0.0456,  # Task 1
       ...
       0.2500,  # Task 72 (myotome_16hpf) ← TARGET
       ...
       0.1200,  # Task 61 (brain_16hpf) ← OFF-TARGET
       ...
   ])
   ```

2. **Score baseline:**
   ```python
   baseline_score = loss_fn(baseline_predictions)
   ```
   - Calls `SimpleLoss.__call__()` which calls `evaluate()`
   - Extracts target activities: `predictions[[72, 60, 81]]`
   - Extracts off-target activities: `predictions[[61, 67, 74, 73, 75]]`
   - Computes score: `mean(targets) - 0.5 * mean(off_targets)`

3. **Display results:**
   ```
   ✓ Baseline score: -0.0342
     Target activities:
       Task 72: 0.1234
       Task 60: 0.0987
       Task 81: 0.1123
   ```

**Why compute baseline?**

1. **Establish starting point** - Know where we begin
2. **Measure improvement** - Compare designed sequence to baseline
3. **Debugging** - If baseline is already very high/low, tells us something about the start sequence
4. **Validation** - Ensure model and loss function work correctly

**Interpreting baseline score:**
- **Negative score** (e.g., -0.05): Off-targets currently higher than targets → need optimization
- **Positive score** (e.g., +0.10): Targets already higher than off-targets → start is good, but can improve
- **Very negative** (e.g., -0.50): Very poor start sequence
- **Very positive** (e.g., +0.50): Already excellent sequence, hard to improve further

---

### Part 4: Starting Optimization

```python
print("=" * 70)
print("STARTING OPTIMIZATION")
print("=" * 70)

print("Parameters:")
print(f"  Max iterations: 20")
print(f"  Method: ISM (in silico mutagenesis)")
print(f"  Off-target penalty: 0.5")

optimization_result = agent.grelu_tools.optimize_sequence(
    start_sequence=start_sequence,
    objective_fn=loss_fn,
    max_iterations=20,
    verbose=True
)

designed_sequence = optimization_result['best_sequence']
optimized_score = optimization_result['best_score']
```

**What this does:**

1. **Calls the optimize_sequence tool:**
   - This is one of the tools registered with the agent
   - Directly calls `grelu_tools.optimize_sequence()`
   - No Claude API reasoning needed

2. **Returns optimization result:**
   ```python
   optimization_result = {
       'best_sequence': 'ATCGATCG...',  # 200 bp designed sequence
       'best_score': 0.1234,             # Best objective score achieved
       'history': DataFrame(...),        # Iteration-by-iteration results
       'num_iterations': 20
   }
   ```

**What happens inside `optimize_sequence()`:**

```python
# From src/agenticcre/tools/grelu_tools.py
def optimize_sequence(self, start_sequence, objective_fn, max_iterations, verbose):
    # 1. Load model if not already loaded
    self._load_model()

    # 2. Wrap objective function for gReLU
    class ObjectiveTransform(torch.nn.Module):
        def __init__(self, objective_fn):
            super().__init__()
            self.objective_fn = objective_fn

        def forward(self, predictions):
            """Apply objective to each prediction in batch."""
            scores = []
            for pred in predictions:
                # Convert tensor to numpy for objective function
                pred_np = pred.cpu().numpy() if torch.is_tensor(pred) else pred
                score = self.objective_fn(pred_np)  # Calls SimpleLoss
                scores.append(score)
            return torch.tensor(scores, dtype=torch.float32)

    pred_transform = ObjectiveTransform(objective_fn)

    # 3. Call gReLU's evolve() function
    from grelu.design import evolve

    results = evolve(
        seqs=[start_sequence],
        model=self.model,
        method='ism',  # In silico mutagenesis
        prediction_transform=pred_transform,
        max_iter=max_iterations,
        verbose=verbose,
        return_seqs='all',
        return_preds=True
    )

    # 4. Extract best sequence from results
    best_idx = results['prediction_score'].idxmax()
    best_row = results.loc[best_idx]

    return {
        'best_sequence': best_row.get('sequence', start_sequence),
        'best_score': float(best_row['prediction_score']),
        'history': results,
        'num_iterations': max_iterations
    }
```

---

## ISM Optimization Details

### What is ISM (In Silico Mutagenesis)?

ISM is a **local optimization** method that:
1. Takes current sequence
2. Generates all single-nucleotide variants
3. Evaluates all variants
4. Selects best variant
5. Repeats with best variant as new current

### Detailed Process (Each Iteration)

**Given:** Current sequence of length L (e.g., 200 bp)

**Step 1: Generate all single mutations**

```python
# Current sequence (200 bp)
current = "ATCGATCG...TGCA"

# For each position i (0 to 199):
#   For each alternative nucleotide (3 options):
#     Create variant with mutation at position i

# Example mutations at position 0:
variants = [
    "TTCGATCG...TGCA",  # A→T
    "CTCGATCG...TGCA",  # A→C
    "GTCGATCG...TGCA",  # A→G
    # Skip A→A (no change)
]

# Example mutations at position 1:
variants += [
    "AACGATCG...TGCA",  # T→A
    "ACCGATCG...TGCA",  # T→C
    "AGCGATCG...TGCA",  # T→G
    # Skip T→T (no change)
]

# ... continue for all 200 positions
# Total variants = 200 positions × 3 alternatives = 600 variants
```

**Step 2: Batch prediction**

```python
# Predict activity for all 600 variants at once (GPU batch)
predictions = model.predict_on_dataset(
    dataset=SeqDataset(variants),  # 600 sequences
    batch_size=32,
    devices='cuda'
)
# Output shape: (600, 304) - each variant gets 304 task predictions
```

**Step 3: Score all variants**

```python
scores = []
for pred in predictions:  # For each of 600 variants
    score = loss_fn(pred)  # SimpleLoss computes score
    scores.append(score)

# Example scores:
# Variant 0 (A→T at pos 0): -0.0342 (no improvement)
# Variant 1 (A→C at pos 0): -0.0298 (slight improvement)
# Variant 2 (A→G at pos 0): -0.0401 (worse)
# ...
# Variant 157 (T→A at pos 52): +0.0123 (BEST!)
```

**Step 4: Select best variant**

```python
best_idx = np.argmax(scores)
best_variant = variants[best_idx]
best_score = scores[best_idx]

print(f"Iteration 1: Best mutation = position 52 (T→A), score = +0.0123")

# Update current sequence
current = best_variant
```

**Step 5: Repeat for max_iterations**

```python
for iteration in range(max_iterations):
    # Generate 600 variants from current
    # Predict all variants
    # Score all variants
    # Select best
    # Update current
```

### ISM Performance

**Computational cost per iteration:**
- Generate variants: ~instant
- Predict 600 variants: ~30-40 sec on GPU, ~5-8 min on CPU
- Score variants: ~instant
- **Total: ~30-40 sec per iteration on GPU**

**For 20 iterations:**
- GPU: ~10-15 min
- CPU: ~2-3 hours

**Convergence:**
- Typically converges in 10-30 iterations
- Diminishing returns after 50 iterations
- Can check convergence by plotting score vs iteration

---

## Why This Structure?

### Option A: Full Agent Workflow (NOT used in script)

```python
# High-level approach - agent makes decisions
result = agent.design_enhancer(
    target_task_names=['myotome_16hpf'],
    offtarget_task_names=['brain_16hpf', 'heart_16hpf'],
    task_name_to_idx={
        'myotome_16hpf': 72,
        'brain_16hpf': 61,
        'heart_16hpf': 67,
        # ... need to define all
    },
    start_sequence=start_sequence,
    max_iterations=20
)
```

**What happens with this approach:**

1. **Agent reasoning** (uses Claude API):
   - "I need to create a loss function for this task"
   - "Target is myotome_16hpf (index 72)"
   - "Off-targets are brain_16hpf (index 61), ..."

2. **Create loss function internally:**
   ```python
   loss_fn = create_task_loss(
       target_task_names=['myotome_16hpf'],
       offtarget_task_names=['brain_16hpf', 'heart_16hpf'],
       task_name_to_idx=task_name_to_idx,
       lambda_offtarget=0.5
   )
   ```

3. **Predict baseline** (same as manual)

4. **Optimize** (same as manual)

5. **Record reasoning trace:**
   ```python
   result['reasoning_trace'] = [
       "Validating inputs and start sequence",
       "Creating objective function: maximize ['myotome_16hpf'], minimize ['brain_16hpf', 'heart_16hpf']",
       "Predicting baseline activity of start sequence",
       "Baseline score: -0.0342",
       "Starting optimization using ISM with 20 iterations",
       "Optimization complete. Best score: 0.1234 (improvement: 0.1576)",
       ...
   ]
   ```

**Pros:**
- ✅ Clean, high-level API
- ✅ Reasoning trace for transparency
- ✅ Everything automated
- ✅ Good for methods paper (shows agent thinking)

**Cons:**
- ❌ Requires creating task_name_to_idx mapping (extra boilerplate)
- ❌ Claude API calls add ~10-20 seconds overhead
- ❌ Claude API costs ~$0.01-0.02 per design
- ❌ Less direct control over process

---

### Option B: Direct Tool Access (CURRENT script)

```python
# Direct approach - we make decisions
loss_fn = SimpleLoss(target_task_indices=[72, 60, 81], ...)
baseline_predictions = agent.grelu_tools.predict_activity(start_sequence)
optimization_result = agent.grelu_tools.optimize_sequence(
    start_sequence, loss_fn, max_iterations=20
)
```

**What happens with this approach:**

1. **No agent reasoning** - we directly specify what to do
2. **Manual loss function creation** - we create SimpleLoss with indices
3. **Manual baseline prediction** - we call predict_activity
4. **Manual optimization** - we call optimize_sequence
5. **Manual result processing** - we extract and display results

**Pros:**
- ✅ Direct control over parameters
- ✅ No Claude API calls (faster, cheaper)
- ✅ Can inspect intermediate results
- ✅ Simpler for straightforward optimization
- ✅ No need for task_name_to_idx mapping

**Cons:**
- ❌ No reasoning trace
- ❌ Manual workflow management
- ❌ Less "agentic"
- ❌ More code to write

---

## When to Use Each Approach

### Use `agent.design_enhancer()` (Option A) when:

1. **You want reasoning traces**
   - Publishing research
   - Need audit trail
   - Want to analyze agent's decision-making
   - Methods paper requires transparency

2. **Exploring unclear design space**
   - Don't know which tissues to target
   - Want agent to suggest strategies
   - Need help with parameter selection

3. **You have task names defined**
   - Task mapping already exists
   - Task names are meaningful (e.g., "muscle_16hpf")
   - Want clean API

4. **Not cost-sensitive**
   - Claude API calls acceptable
   - Willing to pay for reasoning

**Example use case:** "Design an enhancer for a cell type I'm not familiar with, and I want the agent to explain its reasoning for the methods section of my paper."

---

### Use direct tools (Option B) when:

1. **You know exactly what you want**
   - Clear target/off-target tissues
   - Know task indices
   - Understand optimization parameters

2. **Rapid iteration/testing**
   - Testing different lambda values
   - Testing different start sequences
   - Quick prototyping

3. **Maximum control**
   - Want to inspect intermediate predictions
   - Want to customize loss function
   - Want to try different scoring schemes

4. **Cost-sensitive**
   - Running many designs
   - Avoiding API costs
   - Running on limited budget

5. **Working with raw task indices**
   - Task mapping not well-defined
   - Indices are clearer than names
   - Don't want to create artificial names

**Example use case:** "I know I want to target myotome (task 72) and minimize brain (task 61). I want to quickly test different penalty weights and see results immediately."

---

## Hybrid Approach

The current script is **hybrid** because it:

1. **Uses DesignAgent** → gets access to:
   - Decima model loading
   - Tool abstractions
   - Error handling
   - GPU/CPU detection

2. **Bypasses high-level workflow** → gains:
   - Direct control
   - No API overhead
   - Flexibility
   - Speed

3. **Still benefits from agent infrastructure:**
   - Model management
   - Tool interfaces
   - Prediction batching
   - Result formatting

This is like using a **library** (take what you need) vs. a **framework** (follow the prescribed workflow).

**Analogy:**
- **Full agent workflow**: Like using a GPS - you tell it where to go, it figures out the route and guides you
- **Direct tools**: Like using a map - you plan the route yourself, but the map gives you the tools to navigate
- **Hybrid (current)**: Like using a GPS but overriding specific turns - you get navigation tools but make key decisions

---

## Adding Full Agent Reasoning

If you want the full agent experience with reasoning traces, modify the script:

```python
# Create task name mapping
task_name_to_idx = {
    # Targets
    'myotome_16hpf': 72,
    'adaxial_cell_16hpf': 60,
    'somite_16hpf': 81,

    # Off-targets
    'brain_16hpf': 61,
    'heart_16hpf': 67,
    'neural_tube_16hpf': 74,
    'neural_crest_16hpf': 73,
    'notochord_16hpf': 75,
}

# Use full agent workflow
result = agent.design_enhancer(
    target_task_names=['myotome_16hpf', 'adaxial_cell_16hpf', 'somite_16hpf'],
    offtarget_task_names=['brain_16hpf', 'heart_16hpf', 'neural_tube_16hpf'],
    task_name_to_idx=task_name_to_idx,
    start_sequence=start_sequence,
    max_iterations=20,
    lambda_offtarget=0.5,
    verbose=True
)

# Access results (same as before)
designed_sequence = result['designed_sequence']
optimized_score = result['optimized_score']
baseline_score = result['baseline_score']

# NEW: Access reasoning trace
print("\nAgent Reasoning Trace:")
print("=" * 70)
for i, step in enumerate(result['reasoning_trace'], 1):
    print(f"{i:2d}. {step}")

# NEW: Save reasoning trace
output_dir = Path("reports")
reasoning_path = output_dir / "agent_reasoning_trace.txt"
with open(reasoning_path, 'w') as f:
    f.write("AGENT REASONING TRACE\n")
    f.write("=" * 70 + "\n\n")
    for i, step in enumerate(result['reasoning_trace'], 1):
        f.write(f"{i:2d}. {step}\n")

print(f"\n✓ Reasoning trace saved to: {reasoning_path}")
```

**What you gain:**
```
Agent Reasoning Trace:
======================================================================
 1. Validating inputs and start sequence
 2. Creating objective function: maximize ['myotome_16hpf', 'adaxial_cell_16hpf', 'somite_16hpf'], minimize ['brain_16hpf', 'heart_16hpf', 'neural_tube_16hpf'] with lambda=0.5
 3. Predicting baseline activity of start sequence
 4. Baseline score: -0.0342 (target activity: 0.1234)
 5. Starting optimization using ISM with 20 iterations
 6. Optimization complete. Best score: 0.1234 (improvement: 0.1576)
 7. Validating designed sequence with final prediction
 8. Verified designed sequence score: 0.1234 (matches optimization: True)
 9. Sequence validation: {'is_valid': True, 'errors': [], 'warnings': [], 'length': 200}
10. Design complete! Final sequence is 200 bp with score improvement of 0.1576
```

**Cost:** +10-20 seconds for Claude API call (no additional predictions, just reasoning)

---

## Summary

### What's Happening in the Script

1. **Agent created** → Loads Decima model and registers tools
2. **Loss function created manually** → Defines optimization objective with raw indices
3. **Baseline predicted** → Establishes starting point
4. **Optimization runs** → ISM with 20 iterations
5. **Results processed** → Extract best sequence, score, history

### Why This Structure

**Design choice:** Use agent infrastructure but manual workflow

**Benefits:**
- ✅ Speed (no Claude API overhead)
- ✅ Control (direct parameter specification)
- ✅ Simplicity (no task name mapping needed)
- ✅ Cost (no API charges)

**Trade-offs:**
- ❌ No reasoning trace (less transparent)
- ❌ More manual code (less automated)
- ❌ Less "agentic" (we make all decisions)

### When to Use Each

| Scenario | Use Full Agent | Use Direct Tools |
|----------|----------------|------------------|
| Publishing research | ✅ Yes | ❌ No |
| Rapid prototyping | ❌ No | ✅ Yes |
| Exploring unknown space | ✅ Yes | ❌ No |
| Known target/off-targets | ❌ No | ✅ Yes |
| Need reasoning trace | ✅ Yes | ❌ No |
| Cost-sensitive | ❌ No | ✅ Yes |
| Maximum control | ❌ No | ✅ Yes |

### Key Insight

The script demonstrates that **agent infrastructure is modular**:
- Can use high-level API for automation
- Can use low-level tools for control
- Can mix and match as needed

This flexibility is a feature, not a bug!

---

## Further Reading

- **`src/agenticcre/agents/design_agent.py`** - Full agent implementation
- **`src/agenticcre/tools/grelu_tools.py`** - Tool implementations
- **`src/agenticcre/design/simple_loss.py`** - Loss function details
- **`HOW_TO_RUN_MUSCLE_DESIGN.md`** - Usage guide
- **`pilot_design_synthetic_promoter.md`** - Complete pilot plan

---

**Questions?** Check the documentation or open an issue on GitHub!
