# Priority 3: Minimal Agent System for Sequence Design

**Goal:** Build a minimal viable agent that designs regulatory sequences end-to-end

**Timeline:** ~2-3 days (~12 hours focused work)

**Focus:** Agent reasoning + working system, iterate on sophistication later

---

## Why This Approach?

1. **Methods paper ready:** Shows agent reasoning and tool selection
2. **Uses your Decima models:** Zebrafish, human, mouse checkpoints
3. **Quick iteration:** Start simple, add complexity incrementally
4. **End-to-end working:** User goal → designed sequence with reasoning trace

---

## What You'll Build

**4 modules (~1,200 lines total):**

1. **Complete base_agent.py** - Claude API integration for reasoning
2. **Complete grelu_tools.py** - Decima model integration
3. **Simple loss function** - Maximize target, minimize off-targets (no similarity weighting yet)
4. **Design Agent** - Orchestrates the whole workflow
5. **Demo notebook** - Shows it working end-to-end

---

## Phase 1: Complete Base Agent Infrastructure (~2 hours)

### File: `src/agenticcre/agents/base_agent.py` (UPDATE ~400 lines total)

**Current status:** Skeleton exists, needs implementation of 3 key methods

#### What to implement:

**1. `_reason_about_task()` - Claude API integration**

```python
def _reason_about_task(self, task: str) -> Dict[str, Any]:
    """Use Claude to select appropriate tool."""

    # Build prompt with agent context + task + available tools
    tools_description = "\n".join(
        f"- {name}: {info['description']}"
        for name, info in self.tools.items()
    )

    prompt = f"""You are {self.title}, with expertise in {self.expertise}.
Your goal: {self.goal}
Your role: {self.role}

Task: {task}

Available tools:
{tools_description}

Select the most appropriate tool and specify arguments.

Respond in JSON format:
{{
    "selected_tool": "tool_name",
    "arguments": {{"arg1": "value1"}},
    "reasoning_trace": "why this tool and these arguments"
}}
"""

    # Call Claude API
    response = self.anthropic_client.messages.create(
        model=self.model,
        max_tokens=2048,
        temperature=0.7,
        messages=[{"role": "user", "content": prompt}]
    )

    # Parse JSON response
    import json
    reasoning = json.loads(response.content[0].text)

    return reasoning
```

**2. `_execute_tool()` - Actually call tool functions**

```python
def _execute_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Any:
    """Execute the selected tool."""
    if tool_name not in self.tools:
        raise KeyError(
            f"Tool '{tool_name}' not found. "
            f"Available: {list(self.tools.keys())}"
        )

    func = self.tools[tool_name]["function"]

    try:
        result = func(**arguments)
        return result
    except Exception as e:
        return {
            "error": str(e),
            "tool": tool_name,
            "arguments": arguments
        }
```

**3. `_evaluate_result()` - Check if task completed**

```python
def _evaluate_result(self, result: Any, task: str) -> bool:
    """Evaluate if result successfully completes the task."""

    # Simple heuristic: success if no error key
    if isinstance(result, dict) and "error" in result:
        return False

    # Can add more sophisticated evaluation later
    return True
```

**Why these methods:**
- `_reason_about_task()`: Core of agent autonomy - uses Claude to think
- `_execute_tool()`: Actually runs the selected tool
- `_evaluate_result()`: Checks if we succeeded (simple for now)

**Estimated time:** 2 hours

---

## Phase 2: Complete gReLU Tools (~3 hours)

### File: `src/agenticcre/tools/grelu_tools.py` (UPDATE ~300 lines total)

**Current status:** Skeleton exists, all methods raise NotImplementedError

#### What to implement:

**1. `_load_model()` - Load Decima from checkpoint**

```python
def _load_model(self):
    """Load Decima model from checkpoint."""
    if self.model is None:
        try:
            from grelu.lightning import LightningModel
            import torch

            # Map organism to checkpoint path
            # USER NEEDS TO UPDATE THESE PATHS
            checkpoint_paths = {
                'human': '/path/to/decima_human.ckpt',
                'mouse': '/path/to/decima_mouse.ckpt',
                'zebrafish': '/path/to/decima_zebrafish.ckpt',
            }

            if self.organism not in checkpoint_paths:
                raise ValueError(f"No checkpoint for organism: {self.organism}")

            checkpoint_path = checkpoint_paths[self.organism]

            # Load model
            device = 'cuda' if torch.cuda.is_available() else 'cpu'
            self.model = LightningModel.load_from_checkpoint(
                checkpoint_path,
                map_location=device
            )

            print(f"✓ Loaded {self.model_name} model for {self.organism}")

        except Exception as e:
            raise RuntimeError(f"Failed to load model: {e}")
```

**2. `predict_activity()` - Run Decima predictions**

```python
def predict_activity(self, sequence: str, return_numpy: bool = True) -> np.ndarray:
    """Predict activity using Decima model."""
    self._load_model()

    from grelu.data.dataset import SeqDataset
    import torch

    # Create dataset with single sequence
    ds = SeqDataset([sequence])

    # Predict
    predictions = self.model.predict_on_dataset(
        dataset=ds,
        devices='cuda' if torch.cuda.is_available() else 'cpu',
        num_workers=1,
        batch_size=1,
    )

    if return_numpy:
        predictions = predictions.cpu().numpy()

    return predictions
```

**3. `optimize_sequence()` - Wrapper for directed evolution**

```python
def optimize_sequence(
    self,
    start_sequence: str,
    objective_fn: Callable,
    max_iterations: int = 10,
    verbose: bool = True
) -> Dict[str, Any]:
    """
    Optimize sequence using directed evolution.

    Args:
        start_sequence: Starting DNA sequence
        objective_fn: Function that takes predictions and returns score to maximize
        max_iterations: Number of evolution rounds
        verbose: Print progress

    Returns:
        Dict with:
            - best_sequence: Optimized sequence
            - best_score: Best objective score
            - history: Evolution history
    """
    self._load_model()

    from grelu.design import evolve
    import pandas as pd
    import torch

    # Create prediction transform that applies objective function
    class ObjectiveTransform(torch.nn.Module):
        def __init__(self, objective_fn):
            super().__init__()
            self.objective_fn = objective_fn

        def forward(self, predictions):
            # Apply objective to each prediction
            scores = torch.tensor([
                self.objective_fn(pred.cpu().numpy())
                for pred in predictions
            ])
            return scores

    pred_transform = ObjectiveTransform(objective_fn)

    # Run directed evolution using gReLU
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

    # Extract best sequence
    best_idx = results['prediction_score'].idxmax()
    best_row = results.loc[best_idx]

    return {
        'best_sequence': best_row['sequence'] if 'sequence' in results else start_sequence,
        'best_score': best_row['prediction_score'],
        'history': results,
        'num_iterations': max_iterations
    }
```

**Why these methods:**
- `_load_model()`: Lazy loads Decima checkpoint
- `predict_activity()`: Single sequence prediction
- `optimize_sequence()`: Full directed evolution workflow

**Estimated time:** 3 hours

---

## Phase 3: Simple Loss Function (~1 hour)

### File: `src/agenticcre/design/simple_loss.py` (NEW ~200 lines)

**Why simple:** Get agent working quickly, add sophistication later

**What it does:**
- Maximize activity in target cell type
- Minimize activity in all off-target cell types equally
- NO similarity weighting (that's Priority 3.5)
- NO temporal dynamics (that's Priority 3.5)

```python
"""
Simple loss function for sequence design.

This is a minimal version for MVP. Later we'll add:
- Similarity-weighted off-targets (using Priority 2 similarities)
- Temporal dynamics (increasing, decreasing, pulse)
- Smoothness constraints
"""

import numpy as np
from typing import Dict, List, Optional


class SimpleLoss:
    """
    Simple loss function: maximize target, minimize all off-targets equally.

    Args:
        target_celltype_idx: Index of target cell type in prediction array
        offtarget_celltype_indices: Indices of off-target cell types
        lambda_offtarget: Weight for off-target penalty (default: 0.5)

    Example:
        >>> # Predictions shape: (n_celltypes,)
        >>> loss = SimpleLoss(
        ...     target_celltype_idx=0,  # muscle
        ...     offtarget_celltype_indices=[1, 2, 3],  # neuron, blood, etc.
        ...     lambda_offtarget=0.5
        ... )
        >>> score = loss.evaluate(predictions)  # Higher is better
    """

    def __init__(
        self,
        target_celltype_idx: int,
        offtarget_celltype_indices: List[int],
        lambda_offtarget: float = 0.5
    ):
        self.target_idx = target_celltype_idx
        self.offtarget_indices = offtarget_celltype_indices
        self.lambda_offtarget = lambda_offtarget

    def evaluate(self, predictions: np.ndarray) -> float:
        """
        Compute objective score (to maximize).

        Args:
            predictions: Model predictions, shape (n_celltypes,) or (n_celltypes, n_tracks)

        Returns:
            Score (higher is better)
        """
        # Handle different prediction shapes
        if predictions.ndim > 1:
            # Average over tracks if multiple outputs
            predictions = predictions.mean(axis=-1)

        # Target activity (maximize)
        target_activity = predictions[self.target_idx]

        # Off-target activity (minimize)
        offtarget_activity = predictions[self.offtarget_indices].mean()

        # Combined score (higher is better)
        score = target_activity - self.lambda_offtarget * offtarget_activity

        return float(score)

    def __call__(self, predictions: np.ndarray) -> float:
        """Allow loss to be called like a function."""
        return self.evaluate(predictions)


def create_celltype_loss(
    target_celltype: str,
    offtarget_celltypes: List[str],
    celltype_to_idx: Dict[str, int],
    lambda_offtarget: float = 0.5
) -> SimpleLoss:
    """
    Convenience function to create loss from cell type names.

    Args:
        target_celltype: Name of target cell type
        offtarget_celltypes: Names of off-target cell types
        celltype_to_idx: Mapping from cell type names to prediction indices
        lambda_offtarget: Weight for off-target penalty

    Returns:
        SimpleLoss object

    Example:
        >>> celltype_to_idx = {'muscle': 0, 'neuron': 1, 'blood': 2}
        >>> loss = create_celltype_loss(
        ...     target_celltype='muscle',
        ...     offtarget_celltypes=['neuron', 'blood'],
        ...     celltype_to_idx=celltype_to_idx
        ... )
    """
    target_idx = celltype_to_idx[target_celltype]
    offtarget_indices = [celltype_to_idx[ct] for ct in offtarget_celltypes]

    return SimpleLoss(
        target_celltype_idx=target_idx,
        offtarget_celltype_indices=offtarget_indices,
        lambda_offtarget=lambda_offtarget
    )
```

**Why this design:**
- Simple to understand and debug
- Gets agent working quickly
- Can swap in sophisticated loss later without changing agent code

**Estimated time:** 1 hour

---

## Phase 4: Design Agent (~4 hours)

### File: `src/agenticcre/agents/design_agent.py` (NEW ~300 lines)

**Purpose:** High-level agent that orchestrates design workflow

**Capabilities:**
1. Set up loss function from user goals
2. Run optimization with monitoring
3. Validate designed sequences
4. Generate reasoning traces (critical for methods paper!)

```python
"""
Design Agent

Autonomously designs regulatory sequences by:
1. Setting up loss function based on user goal
2. Selecting optimization strategy
3. Running optimization
4. Validating results
"""

from typing import Dict, Any, Optional, List
from agenticcre.agents.base_agent import BiologicalAgent
from agenticcre.tools.grelu_tools import GReLUTools
from agenticcre.design.simple_loss import create_celltype_loss


class DesignAgent(BiologicalAgent):
    """
    Agent that designs regulatory sequences.

    Capabilities:
    - Set up loss function from user goals
    - Select optimization strategy (currently just directed evolution)
    - Run optimization with monitoring
    - Validate designed sequences

    Example:
        >>> agent = DesignAgent(organism='zebrafish')
        >>> result = agent.design_enhancer(
        ...     target_celltype='muscle',
        ...     offtarget_celltypes=['neuron', 'blood'],
        ...     start_sequence='ATCG' * 50,
        ...     celltype_to_idx={'muscle': 0, 'neuron': 1, 'blood': 2}
        ... )
    """

    def __init__(
        self,
        organism: str = 'zebrafish',
        model: str = 'claude-sonnet-4',
        **kwargs
    ):
        super().__init__(
            title="Design Specialist",
            expertise="Regulatory sequence design and optimization",
            goal="Design cell-type specific regulatory elements",
            role="Apply machine learning models and optimization algorithms",
            model=model,
            **kwargs
        )

        # Initialize gReLU tools
        self.grelu = GReLUTools(model_name='decima', organism=organism)

        # Register tools
        self.add_tool(
            name='predict_activity',
            func=self.grelu.predict_activity,
            description='Predict regulatory activity of a DNA sequence'
        )

        self.add_tool(
            name='optimize_sequence',
            func=self.grelu.optimize_sequence,
            description='Optimize sequence using directed evolution'
        )

    def design_enhancer(
        self,
        target_celltype: str,
        offtarget_celltypes: List[str],
        start_sequence: str,
        celltype_to_idx: Dict[str, int],
        max_iterations: int = 10,
        lambda_offtarget: float = 0.5
    ) -> Dict[str, Any]:
        """
        Design cell-type specific enhancer.

        Args:
            target_celltype: Target cell type name
            offtarget_celltypes: Off-target cell types to avoid
            start_sequence: Starting DNA sequence
            celltype_to_idx: Mapping from cell type names to prediction indices
            max_iterations: Number of optimization iterations
            lambda_offtarget: Weight for off-target penalty

        Returns:
            Dict containing:
                - designed_sequence: Optimized sequence
                - score: Final objective score
                - reasoning_trace: Agent's reasoning throughout process
                - optimization_history: Evolution history
        """
        reasoning_trace = []

        # 1. SETUP: Create loss function
        reasoning_trace.append({
            'step': 'setup_loss',
            'action': 'Creating loss function',
            'reasoning': f'Target: {target_celltype}, Off-targets: {offtarget_celltypes}'
        })

        loss_fn = create_celltype_loss(
            target_celltype=target_celltype,
            offtarget_celltypes=offtarget_celltypes,
            celltype_to_idx=celltype_to_idx,
            lambda_offtarget=lambda_offtarget
        )

        # 2. PREDICT: Get baseline score
        reasoning_trace.append({
            'step': 'predict_baseline',
            'action': 'Predicting activity of start sequence',
            'reasoning': 'Need baseline score to measure improvement'
        })

        baseline_pred = self.grelu.predict_activity(start_sequence)
        baseline_score = loss_fn(baseline_pred)

        reasoning_trace.append({
            'step': 'baseline_result',
            'baseline_score': float(baseline_score),
            'baseline_target_activity': float(baseline_pred[celltype_to_idx[target_celltype]])
        })

        # 3. OPTIMIZE: Run directed evolution
        reasoning_trace.append({
            'step': 'optimize',
            'action': 'Running directed evolution',
            'reasoning': f'Will iterate {max_iterations} rounds to improve score',
            'strategy': 'directed_evolution',
            'why_this_strategy': 'Good for local optimization from existing sequence'
        })

        opt_result = self.grelu.optimize_sequence(
            start_sequence=start_sequence,
            objective_fn=loss_fn,
            max_iterations=max_iterations,
            verbose=True
        )

        # 4. EVALUATE: Compare to baseline
        improvement = opt_result['best_score'] - baseline_score

        reasoning_trace.append({
            'step': 'evaluate',
            'best_score': float(opt_result['best_score']),
            'baseline_score': float(baseline_score),
            'improvement': float(improvement),
            'improvement_percent': float(improvement / abs(baseline_score) * 100) if baseline_score != 0 else 0,
            'success': improvement > 0
        })

        # 5. VALIDATE: Check biological plausibility (simple check for now)
        designed_sequence = opt_result['best_sequence']
        validation = self._validate_sequence(designed_sequence)

        reasoning_trace.append({
            'step': 'validate',
            'validation': validation
        })

        return {
            'designed_sequence': designed_sequence,
            'score': opt_result['best_score'],
            'baseline_score': baseline_score,
            'improvement': improvement,
            'reasoning_trace': reasoning_trace,
            'optimization_history': opt_result['history'],
            'validation': validation
        }

    def _validate_sequence(self, sequence: str) -> Dict[str, Any]:
        """
        Validate biological plausibility of designed sequence.

        Simple checks for MVP:
        - GC content in reasonable range
        - No homopolymer runs > 10bp
        - Contains some variation
        """
        from collections import Counter

        validation = {}

        # GC content
        gc_count = sequence.count('G') + sequence.count('C')
        gc_content = gc_count / len(sequence)
        validation['gc_content'] = gc_content
        validation['gc_content_ok'] = 0.3 <= gc_content <= 0.7

        # Homopolymer runs
        max_run = max(len(list(g)) for _, g in __import__('itertools').groupby(sequence))
        validation['max_homopolymer'] = max_run
        validation['no_long_homopolymers'] = max_run <= 10

        # Sequence diversity
        base_counts = Counter(sequence)
        min_count = min(base_counts.values())
        validation['min_base_count'] = min_count
        validation['has_diversity'] = min_count > len(sequence) * 0.1

        # Overall pass
        validation['passed'] = all([
            validation['gc_content_ok'],
            validation['no_long_homopolymers'],
            validation['has_diversity']
        ])

        return validation
```

**Why this design:**
- Generates reasoning trace at every step (critical for methods paper!)
- Validates designs with simple heuristics
- Easy to extend with more sophisticated logic later

**Estimated time:** 4 hours

---

## Phase 5: Demo Notebook (~2 hours)

### File: `notebooks/03_minimal_agent_design.py` (NEW ~300 lines)

**Purpose:** Show end-to-end workflow with reasoning traces

```python
# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
# ---

# %% [markdown]
# # Minimal Agent-Based Sequence Design
#
# Demonstrates end-to-end agent workflow:
# 1. User provides goal (target cell type, start sequence)
# 2. Agent sets up loss function
# 3. Agent runs optimization
# 4. Agent validates result
# 5. Returns designed sequence + reasoning trace
#
# **This is MVP - simple loss function, can iterate later**

# %%
import sys
from pathlib import Path
import numpy as np

project_root = Path().resolve().parent
sys.path.insert(0, str(project_root / "src"))

# %%
from agenticcre.agents.design_agent import DesignAgent

# Initialize agent for zebrafish
agent = DesignAgent(organism='zebrafish')

# %% [markdown]
# ## User Goal
# Design a muscle-specific enhancer that:
# - High activity in muscle (cell type index 0)
# - Low activity in neuron (index 1) and blood (index 2)

# %%
# User inputs
target_celltype = 'muscle'
offtarget_celltypes = ['neuron', 'blood']

# Start with a random sequence (or could use natural promoter)
start_sequence = 'ATCG' * 50  # 200bp

# Mapping (user would get this from their Decima model metadata)
celltype_to_idx = {
    'muscle': 0,
    'neuron': 1,
    'blood': 2
}

# %% [markdown]
# ## Run Agent Design

# %%
result = agent.design_enhancer(
    target_celltype=target_celltype,
    offtarget_celltypes=offtarget_celltypes,
    start_sequence=start_sequence,
    celltype_to_idx=celltype_to_idx,
    max_iterations=10,
    lambda_offtarget=0.5
)

# %% [markdown]
# ## Results

# %%
print(f"Designed Sequence: {result['designed_sequence'][:50]}...")
print(f"Score: {result['score']:.4f}")
print(f"Baseline: {result['baseline_score']:.4f}")
print(f"Improvement: {result['improvement']:.4f}")
print(f"Validation Passed: {result['validation']['passed']}")

# %% [markdown]
# ## Reasoning Trace
# This shows the agent's thought process - critical for methods paper!

# %%
import pandas as pd
reasoning_df = pd.DataFrame(result['reasoning_trace'])
print(reasoning_df)

# %% [markdown]
# ## Optimization History

# %%
import matplotlib.pyplot as plt
history = result['optimization_history']
plt.plot(history['iter'], history['prediction_score'])
plt.xlabel('Iteration')
plt.ylabel('Objective Score')
plt.title('Optimization Progress')
plt.show()

# %% [markdown]
# ## Next Steps
#
# This is a **minimal viable agent**. To add sophistication:
#
# 1. **Better loss function** (Priority 3.5):
#    - Add similarity weighting from Priority 2
#    - Add temporal dynamics
#    - Add smoothness constraints
#
# 2. **More tools** (Priority 4):
#    - ISM for local refinement
#    - MCTS for better exploration
#    - Multi-model ensemble
#
# 3. **Atlas Agent** (Priority 4):
#    - Automatically find cell type indices
#    - Validate with single-cell data
#    - Suggest related cell types
#
# 4. **Meta-Agent** (Priority 5):
#    - Coordinate multiple agents
#    - Break down complex goals
#    - Learn from design history
```

**Estimated time:** 2 hours

---

## Summary

### Total Effort
**~12 hours (~2 days focused work)**

### What You'll Have After This
- ✅ **Working end-to-end agent** that designs sequences
- ✅ **Agent reasoning traces** (critical for methods paper)
- ✅ **Integration with your Decima models** (zebrafish/human/mouse)
- ✅ **Notebook demonstrating full workflow**
- ✅ **Minimal but functional** - can iterate quickly

### What's Deliberately Simple (For Speed)
- ❌ Loss function: No similarity weighting, no temporal dynamics
- ❌ Optimization: Just directed evolution, no ISM or MCTS yet
- ❌ Validation: Basic checks, not using single-cell data yet
- ❌ No Atlas Agent or Meta-Agent yet

### Iteration Path (After This Works)
1. **Priority 3.5:** Add sophisticated loss function with similarity weighting from Priority 2
2. **Priority 4:** Add Atlas Agent to find cell type indices automatically
3. **Priority 5:** Add more optimization strategies (ISM, MCTS)
4. **Priority 6:** Add Meta-Agent for multi-agent coordination

---

## Prerequisites Before Starting

### You Need to Provide:

1. **Decima checkpoint paths** for your models:
   ```python
   # Update this in grelu_tools.py
   checkpoint_paths = {
       'human': '/your/actual/path/to/decima_human.ckpt',
       'mouse': '/your/actual/path/to/decima_mouse.ckpt',
       'zebrafish': '/your/actual/path/to/decima_zebrafish.ckpt',
   }
   ```

2. **Cell type to index mapping** for your Decima model:
   ```python
   # What does your model output?
   # e.g., predictions[0] = muscle, predictions[1] = neuron, etc.
   celltype_to_idx = {
       'muscle': 0,
       'neuron': 1,
       'blood': 2,
       # ... etc
   }
   ```

3. **Anthropic API key** (already have this ✓)

### Questions to Answer:

1. **Where are your Decima checkpoints?**
   - Full path to .ckpt files

2. **What cell types does your zebrafish Decima predict?**
   - Need the index mapping

3. **What's the expected prediction shape?**
   - e.g., (n_celltypes,) or (n_celltypes, n_tracks)?

---

## File Checklist

### To Update (Exist but incomplete):
- [ ] `src/agenticcre/agents/base_agent.py` - Add 3 methods
- [ ] `src/agenticcre/tools/grelu_tools.py` - Add 3 methods

### To Create (New files):
- [ ] `src/agenticcre/design/simple_loss.py` - New file
- [ ] `src/agenticcre/agents/design_agent.py` - New file
- [ ] `notebooks/03_minimal_agent_design.py` - New file

### To Create (Init files):
- [ ] `src/agenticcre/design/__init__.py` - Export loss functions

---

## Why This Is A Good Approach

**For methods paper:**
- Shows agent reasoning and autonomy
- Clear comparison to scripted approaches
- Extensible architecture for future sophistication

**For quick iteration:**
- Working system in 2 days
- Can test on real data immediately
- Easy to swap in better loss function later

**For your timeline:**
- Concrete progress quickly
- Each phase independently testable
- Clear path to add sophistication

---

**Ready to start?** Let's begin with Phase 1 (Complete base_agent.py)!
