# Missing Files Checklist for Minimal Agent System

**Goal:** Complete a minimal working agent that designs regulatory sequences

**Timeline:** ~2-3 days (~12 hours)

---

## Current Status

### ✅ What EXISTS (Complete):
- `src/agenticcre/agents/base_agent.py` - Skeleton exists, **needs 3 methods implemented**
- `src/agenticcre/tools/grelu_tools.py` - Skeleton exists, **needs 3 methods implemented**
- `src/agenticcre/design/__init__.py` - Empty, ready for exports
- `src/agenticcre/agents/__init__.py` - Empty, ready for exports

### ❌ What's MISSING (To Create):
1. `src/agenticcre/design/simple_loss.py` - **NEW FILE** (~200 lines)
2. `src/agenticcre/agents/design_agent.py` - **NEW FILE** (~300 lines)
3. `notebooks/03_minimal_agent_design.py` - **NEW FILE** (~300 lines)

---

## Phase-by-Phase Implementation

### Phase 1: Complete Base Agent (~2 hours)

**File:** `src/agenticcre/agents/base_agent.py`

**Status:** ⚠️ **EXISTS BUT INCOMPLETE**

**What exists:**
- Class structure ✅
- `__init__()` method ✅
- `add_tool()` method ✅
- `get_available_tools()` method ✅
- `reason_and_act()` method skeleton ✅
- `anthropic_client` property ✅

**What needs implementation:**
1. ❌ `_reason_about_task(task: str)` - Currently raises NotImplementedError
   - Call Claude API with agent context + task + tools
   - Parse JSON response with selected tool + arguments
   - Return reasoning dict
   - **~50 lines**

2. ❌ `_execute_tool(tool_name: str, arguments: Dict)` - Currently raises NotImplementedError
   - Look up tool in self.tools
   - Call function with arguments
   - Handle errors gracefully
   - **~15 lines**

3. ❌ `_evaluate_result(result: Any, task: str)` - Currently raises NotImplementedError
   - Simple heuristic: check for error key
   - Return True/False
   - **~10 lines**

**Total to add:** ~75 lines

**Test after:** Can you call `agent.reason_and_act("predict activity of ATCG")`?

---

### Phase 2: Complete gReLU Tools (~3 hours)

**File:** `src/agenticcre/tools/grelu_tools.py`

**Status:** ⚠️ **EXISTS BUT INCOMPLETE**

**What exists:**
- Class structure ✅
- `__init__()` method ✅
- Method signatures ✅

**What needs implementation:**
1. ❌ `_load_model()` - Currently raises NotImplementedError
   - Map organism to checkpoint path (USER NEEDS TO PROVIDE PATHS)
   - Load LightningModel from checkpoint
   - Handle CUDA/CPU device
   - **~30 lines**

2. ❌ `predict_activity(sequence: str)` - Currently raises NotImplementedError
   - Create SeqDataset with single sequence
   - Call model.predict_on_dataset()
   - Return numpy array
   - **~20 lines**

3. ❌ `optimize_sequence(start_sequence, objective_fn, max_iterations)` - Currently raises NotImplementedError
   - Create ObjectiveTransform wrapper
   - Call grelu.design.evolve()
   - Extract best sequence from results
   - Return dict with best_sequence, best_score, history
   - **~60 lines**

**Total to add:** ~110 lines

**Critical prerequisite:**
- **USER MUST PROVIDE:** Decima checkpoint paths
  ```python
  checkpoint_paths = {
      'human': '/path/to/your/decima_human.ckpt',
      'mouse': '/path/to/your/decima_mouse.ckpt',
      'zebrafish': '/path/to/your/decima_zebrafish.ckpt',
  }
  ```

**Test after:** Can you call `grelu.predict_activity("ATCGATCG")`?

---

### Phase 3: Create Simple Loss Function (~1 hour)

**File:** `src/agenticcre/design/simple_loss.py`

**Status:** ❌ **DOES NOT EXIST - MUST CREATE**

**What to create:**
1. ❌ `SimpleLoss` class
   - `__init__(target_celltype_idx, offtarget_celltype_indices, lambda_offtarget)`
   - `evaluate(predictions)` - Compute score
   - `__call__(predictions)` - Allow function call syntax
   - **~80 lines with docstrings**

2. ❌ `create_celltype_loss()` convenience function
   - Takes cell type names instead of indices
   - Returns SimpleLoss object
   - **~30 lines with docstrings**

3. ❌ Module docstring and imports
   - **~20 lines**

**Total to create:** ~130 lines (with comprehensive docstrings)

**Test after:** Can you call `loss_fn(predictions)` and get a score?

---

### Phase 4: Create Design Agent (~4 hours)

**File:** `src/agenticcre/agents/design_agent.py`

**Status:** ❌ **DOES NOT EXIST - MUST CREATE**

**What to create:**
1. ❌ `DesignAgent` class extending `BiologicalAgent`
   - `__init__(organism, model)` - Set up tools
   - `design_enhancer(...)` - Main workflow method
   - `_validate_sequence(sequence)` - Simple validation
   - **~250 lines with comprehensive docstrings**

2. ❌ Module docstring and imports
   - **~20 lines**

**Key features:**
- Generates reasoning trace at every step
- Runs baseline prediction
- Runs optimization
- Validates result
- Returns dict with all results + reasoning

**Total to create:** ~270 lines

**Critical prerequisite:**
- **USER MUST PROVIDE:** Cell type to index mapping
  ```python
  celltype_to_idx = {
      'muscle': 0,
      'neuron': 1,
      'blood': 2,
      # ... etc
  }
  ```

**Test after:** Can you call `agent.design_enhancer(...)` and get a designed sequence?

---

### Phase 5: Create Demo Notebook (~2 hours)

**File:** `notebooks/03_minimal_agent_design.py`

**Status:** ❌ **DOES NOT EXIST - MUST CREATE**

**What to create:**
1. ❌ Setup cells (imports, paths)
   - **~20 lines**

2. ❌ Initialize agent
   - **~10 lines**

3. ❌ Define user goal and inputs
   - **~30 lines**

4. ❌ Run agent design
   - **~10 lines**

5. ❌ Display results
   - **~30 lines**

6. ❌ Show reasoning trace
   - **~20 lines**

7. ❌ Plot optimization history
   - **~30 lines**

8. ❌ Next steps section
   - **~30 lines**

9. ❌ Markdown cells with explanations
   - **~120 lines**

**Total to create:** ~300 lines (including markdown)

**Test after:** Can you run the notebook end-to-end and see a designed sequence?

---

## Update Init Files

### Update `src/agenticcre/design/__init__.py`

**Status:** ⚠️ **EXISTS BUT EMPTY**

**What to add:**
```python
"""
Design Module

Loss functions and optimization for regulatory sequence design.
"""

from .simple_loss import SimpleLoss, create_celltype_loss

__all__ = [
    "SimpleLoss",
    "create_celltype_loss",
]
```

**Lines:** ~15

---

### Update `src/agenticcre/agents/__init__.py`

**Status:** ⚠️ **EXISTS BUT EMPTY**

**What to add:**
```python
"""
Agents Module

Autonomous biological agents for sequence design and data analysis.
"""

from .base_agent import BiologicalAgent
from .design_agent import DesignAgent

__all__ = [
    "BiologicalAgent",
    "DesignAgent",
]
```

**Lines:** ~15

---

## Summary of Missing Work

### Files to UPDATE:
1. ✏️ `src/agenticcre/agents/base_agent.py` - Add ~75 lines (3 methods)
2. ✏️ `src/agenticcre/tools/grelu_tools.py` - Add ~110 lines (3 methods)
3. ✏️ `src/agenticcre/design/__init__.py` - Add ~15 lines (exports)
4. ✏️ `src/agenticcre/agents/__init__.py` - Add ~15 lines (exports)

### Files to CREATE:
5. ➕ `src/agenticcre/design/simple_loss.py` - Create ~130 lines (NEW)
6. ➕ `src/agenticcre/agents/design_agent.py` - Create ~270 lines (NEW)
7. ➕ `notebooks/03_minimal_agent_design.py` - Create ~300 lines (NEW)

### Total New Code:
- **Updates:** ~215 lines
- **New files:** ~700 lines
- **Grand total:** ~915 lines

### Time Estimate:
- Phase 1 (base_agent): 2 hours
- Phase 2 (grelu_tools): 3 hours
- Phase 3 (simple_loss): 1 hour
- Phase 4 (design_agent): 4 hours
- Phase 5 (notebook): 2 hours
- **Total: ~12 hours (1.5-2 days focused work)**

---

## Critical Prerequisites

Before starting, YOU NEED:

### 1. Decima Checkpoint Paths
```bash
# Where are your .ckpt files?
# Update in grelu_tools.py:
checkpoint_paths = {
    'zebrafish': '/hpc/projects/.../decima_zebrafish.ckpt',
    'human': '/hpc/projects/.../decima_human.ckpt',
    'mouse': '/hpc/projects/.../decima_mouse.ckpt',
}
```

### 2. Cell Type to Index Mapping
```python
# What does your Decima model output?
# Need this for notebook and testing:
celltype_to_idx = {
    'muscle': 0,  # predictions[0] = muscle activity
    'neuron': 1,  # predictions[1] = neuron activity
    'blood': 2,   # predictions[2] = blood activity
    # ... what else?
}
```

### 3. Expected Prediction Shape
- What shape does Decima return?
- `(n_celltypes,)` or `(n_celltypes, n_tracks)` or something else?
- Need this for loss function handling

### 4. Anthropic API Key
- Already set up ✅
- Just verify: `echo $ANTHROPIC_API_KEY`

---

## Testing Strategy

After each phase, test:

### After Phase 1:
```python
from agenticcre.agents.base_agent import BiologicalAgent

agent = BiologicalAgent(
    title="Test Agent",
    expertise="Testing",
    goal="Test tool calling",
    role="Tester"
)

def dummy_tool(text: str):
    return f"Processed: {text}"

agent.add_tool('test', dummy_tool, 'A test tool')

result = agent.reason_and_act("Test the tool with 'hello'")
print(result)
```

### After Phase 2:
```python
from agenticcre.tools.grelu_tools import GReLUTools

grelu = GReLUTools(model_name='decima', organism='zebrafish')

# Test prediction
pred = grelu.predict_activity('ATCGATCG' * 20)
print(f"Prediction shape: {pred.shape}")
print(f"Prediction values: {pred}")
```

### After Phase 3:
```python
from agenticcre.design.simple_loss import create_celltype_loss
import numpy as np

# Create loss
loss = create_celltype_loss(
    target_celltype='muscle',
    offtarget_celltypes=['neuron', 'blood'],
    celltype_to_idx={'muscle': 0, 'neuron': 1, 'blood': 2}
)

# Test with dummy predictions
preds = np.array([0.8, 0.2, 0.1])  # muscle high, others low
score = loss(preds)
print(f"Score: {score}")  # Should be positive
```

### After Phase 4:
```python
from agenticcre.agents.design_agent import DesignAgent

agent = DesignAgent(organism='zebrafish')

result = agent.design_enhancer(
    target_celltype='muscle',
    offtarget_celltypes=['neuron', 'blood'],
    start_sequence='ATCG' * 50,
    celltype_to_idx={'muscle': 0, 'neuron': 1, 'blood': 2},
    max_iterations=3  # Short test
)

print(f"Designed: {result['designed_sequence'][:50]}...")
print(f"Score: {result['score']:.4f}")
print(f"Reasoning steps: {len(result['reasoning_trace'])}")
```

### After Phase 5:
```bash
# Run the notebook
jupytext --execute notebooks/03_minimal_agent_design.py

# Or convert to .ipynb and run in Jupyter
jupytext --sync notebooks/03_minimal_agent_design.py
jupyter notebook notebooks/03_minimal_agent_design.ipynb
```

---

## Order of Implementation

**Recommended order (dependencies):**

1. **Phase 1** → `base_agent.py` (3 methods)
   - No dependencies
   - Can test immediately with dummy tools

2. **Phase 2** → `grelu_tools.py` (3 methods)
   - Requires: Decima checkpoint paths
   - Can test immediately with real model

3. **Phase 3** → `simple_loss.py` (new file)
   - No dependencies on other phases
   - Can test with dummy predictions

4. **Phase 4** → `design_agent.py` (new file)
   - **Requires:** Phases 1, 2, 3 complete
   - Can test immediately

5. **Phase 5** → Notebook (new file)
   - **Requires:** All phases complete
   - Final integration test

**Alternative: Parallel work**
- Can do Phase 1 + 3 in parallel (independent)
- Must do Phase 2 before 4
- Must do 4 before 5

---

## Success Criteria

**Minimal working agent achieved when:**
- ✅ Can run notebook end-to-end without errors
- ✅ Agent generates reasoning trace
- ✅ Designed sequence is different from start sequence
- ✅ Objective score improves from baseline
- ✅ Validation passes for designed sequence

**Ready for methods paper when:**
- ✅ Reasoning trace shows agent decision-making
- ✅ Can compare to scripted baseline (manually run optimization)
- ✅ Can demonstrate on multiple cell types
- ✅ Can explain why agent made each decision

---

## Questions to Answer Before Starting

1. **Where are your Decima checkpoints?**
   - Full paths to .ckpt files
   - Which organisms do you have?

2. **What cell types does your zebrafish Decima predict?**
   - Need complete list for celltype_to_idx
   - What order in prediction array?

3. **What's the Decima output shape?**
   - (n_celltypes,)?
   - (n_celltypes, n_tracks)?
   - (batch, n_celltypes, n_positions)?

4. **Do you have a natural promoter sequence to use as start_sequence?**
   - Or should we use random sequence?
   - How long should sequences be? (200bp? 500bp?)

5. **Which cell type should we use for the demo?**
   - Muscle? Neuron? Something else?
   - Need at least 3 cell types for demo (1 target, 2 off-targets)

---

**Once you answer these questions, we can start implementing! Ready to begin?**
