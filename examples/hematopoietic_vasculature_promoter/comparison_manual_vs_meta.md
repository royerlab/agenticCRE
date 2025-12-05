# Comparison: Manual Scripting vs Meta-Agent

## Task: Design Hematopoietic Vasculature Promoter with Delayed Activation

**Goal:** Synthetic promoter for hematopoietic vasculature, OFF until 20hpf, strongly ON at 24hpf onwards

---

## Manual Approach (~400 lines, 4-6 hours)

### Step 1: Understand Requirements (1 hour)

Developer must:
- Research hematopoietic vasculature biology
- Understand what "delayed activation" means
- Determine which markers to use
- Figure out temporal loss function approach

**Code:** None yet, just research

**Challenges:**
- Requires biology expertise
- May miss temporal complexity
- No guidance on approach

### Step 2: Find Markers (30 lines, 30 min)

```python
# Manual atlas query
import scanpy as sc

adata = sc.read_h5ad('/path/to/zebrahub.h5ad')

# Filter to timepoint
adata_24hpf = adata[adata.obs['timepoint'] == '24hpf']

# Find hematopoietic markers - but which annotation?
# Try different annotations...
markers = sc.tl.rank_genes_groups(adata_24hpf, 'celltype_annotation_v1', method='wilcoxon')
# Extract top genes for 'hematopoietic_vasculature' - if it exists!
# May need to try multiple celltype names...
```

**Challenges:**
- Which atlas file to use?
- Which celltype annotation column?
- What if 'hematopoietic_vasculature' doesn't match annotation exactly?

### Step 3: Design Temporal Loss Function (100 lines, 2 hours)

```python
# Custom loss for OFF→ON transition
class TemporalActivationLoss:
    def __init__(self, target_tasks, off_timepoints, on_timepoints,
                 lambda_temporal=1.0, lambda_spatial=0.5):
        self.target_tasks = target_tasks
        self.off_timepoints = off_timepoints  # [16hpf, 20hpf]
        self.on_timepoints = on_timepoints    # [24hpf, 36hpf]
        self.lambda_temporal = lambda_temporal
        self.lambda_spatial = lambda_spatial

    def __call__(self, predictions):
        # predictions: (num_tasks, num_timepoints)

        # Temporal component: penalize activity at off_timepoints
        off_penalty = 0
        for tp_idx in self.off_timepoints:
            off_penalty += predictions[self.target_tasks, tp_idx].mean()

        # Reward activity at on_timepoints
        on_reward = 0
        for tp_idx in self.on_timepoints:
            on_reward -= predictions[self.target_tasks, tp_idx].mean()

        # Spatial component: minimize off-targets at on_timepoints
        offtarget_penalty = 0
        for offtarget_idx in self.offtarget_tasks:
            for tp_idx in self.on_timepoints:
                offtarget_penalty += predictions[offtarget_idx, tp_idx]

        loss = (
            self.lambda_temporal * (off_penalty + on_reward) +
            self.lambda_spatial * offtarget_penalty
        )

        return loss
```

**Challenges:**
- How to balance temporal vs spatial objectives?
- What weights to use?
- How to handle multiple timepoints?
- Need to test and iterate

### Step 4: Set Up Tools (50 lines, 30 min)

```python
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# Load model
tools = ZebrafishDecimaTools(
    checkpoint_dir='/hpc/scratch/.../checkpoints',
    genome='GRCz11',
    tss_location=('4', 29480218),  # Which TSS to use?
    window_size=524288,
    tss_offset=163840,
    device='cuda'
)

# Get task indices for each timepoint
# But how are timepoints encoded in the 304 tasks?
# Need to inspect metadata...
target_16hpf = tools.filter_celltypes('hematopoietic_vasculature', '16hpf')
target_20hpf = tools.filter_celltypes('hematopoietic_vasculature', '20hpf')
target_24hpf = tools.filter_celltypes('hematopoietic_vasculature', '24hpf')
target_36hpf = tools.filter_celltypes('hematopoietic_vasculature', '36hpf')
```

**Challenges:**
- Which checkpoint to use?
- Which TSS location?
- How are timepoints encoded?
- What if celltype name doesn't match?

### Step 5: Initialize Sequence (30 lines, 30 min)

```python
# Initialize from hematopoietic gene promoter
# But which gene? runx1? gata1? spi1?
# And how to extract promoter?

from grelu.resources import get_sequence

# Extract runx1 promoter
runx1_promoter = get_sequence(
    genome='danRer11',
    chrom='chr4',
    start=????,  # Need to look up runx1 coordinates
    end=????,
    strand='+'
)

# Or just use random?
import numpy as np
start_seq = ''.join(np.random.choice(['A', 'T', 'C', 'G'], 200))
```

**Challenges:**
- Which gene's promoter to use?
- How to look up coordinates?
- Random may not work well for temporal control

### Step 6: Optimize (100 lines, 1 hour)

```python
# Multi-timepoint optimization
loss_fn = TemporalActivationLoss(
    target_tasks={
        'off': [target_16hpf, target_20hpf],
        'on': [target_24hpf, target_36hpf]
    },
    offtarget_tasks=[brain_tasks, heart_tasks],
    lambda_temporal=1.0,
    lambda_spatial=0.5
)

# Optimize
result = tools.optimize_sequence(
    start_sequence=start_seq,
    objective_fn=loss_fn,
    max_iterations=50,  # Enough? Too many?
    early_stopping_patience=10
)

# Monitor progress - is it working?
import matplotlib.pyplot as plt
plt.plot(result['history']['score'])
plt.show()

# If not working, adjust parameters and retry...
```

**Challenges:**
- Are parameters right?
- Is loss function working?
- Need to monitor and adjust manually

### Step 7: Validate (50 lines, 30 min)

```python
# Validate temporal pattern
designed_seq = result['best_sequence']

# Predict at each timepoint
pred_16 = tools.predict_activity(designed_seq)  # task for 16hpf?
pred_20 = tools.predict_activity(designed_seq)  # task for 20hpf?
pred_24 = tools.predict_activity(designed_seq)
pred_36 = tools.predict_activity(designed_seq)

# Check OFF→ON transition
print(f"16hpf: {pred_16[target_idx]:.4f} (should be low)")
print(f"20hpf: {pred_20[target_idx]:.4f} (should be low)")
print(f"24hpf: {pred_24[target_idx]:.4f} (should be high)")
print(f"36hpf: {pred_36[target_idx]:.4f} (should be high)")

# If validation fails, need to adjust and rerun...
```

**Challenges:**
- How to interpret predictions?
- What thresholds for "low" vs "high"?
- If failed, what to adjust?

### Step 8: Export and Document (40 lines, 30 min)

```python
# Export results
from pathlib import Path
output_dir = Path('results/hematopoietic_promoter')
output_dir.mkdir(parents=True, exist_ok=True)

# FASTA
with open(output_dir / 'designed_sequence.fasta', 'w') as f:
    f.write(f">hematopoietic_promoter_delayed_activation\n")
    f.write(f"{designed_seq}\n")

# Results
import json
results = {
    'sequence': designed_seq,
    'scores': {
        '16hpf': float(pred_16[target_idx]),
        '20hpf': float(pred_20[target_idx]),
        '24hpf': float(pred_24[target_idx]),
        '36hpf': float(pred_36[target_idx])
    }
}
with open(output_dir / 'results.json', 'w') as f:
    json.dump(results, f, indent=2)

# Documentation - need to write manually!
```

**Challenges:**
- What to document?
- How to explain temporal loss design?
- Will future-self understand this?

---

## Meta-Agent Approach (3 lines, 5 minutes + automatic execution)

### Complete Code

```python
from agenticcre.agents.meta_agent import MetaAgent
from pathlib import Path

# That's it!
meta = MetaAgent(organism="zebrafish")

result = meta.design(
    "Design a synthetic promoter that will drive celltype-specific "
    "expression in hematopoietic vasculature, very little to no expression "
    "until 20 hpf, then express strongly in 24hpf (1dpf), and then express "
    "strong later"
)

# Export with automatic documentation
meta.export_results(result, Path("results/hematopoietic_promoter"))
```

### What Meta-Agent Does Automatically

**1. Parses Query (10 seconds)**
- Extracts: hematopoietic_vasculature, 24hpf, delayed_activation, promoter
- Recognizes temporal complexity
- Identifies need for multi-timepoint modeling

**2. Plans Approach (20 seconds)**
- Creates 7-subtask execution plan:
  1. Atlas query for markers
  2. Temporal profiling
  3. Similarity computation
  4. Custom temporal loss design
  5. Sequence initialization from genes
  6. Multi-timepoint optimization
  7. Temporal validation
- Estimates complexity: HIGH
- Selects appropriate tools

**3. Executes Plan (2-3 hours, automatic)**
- Runs each subtask in order
- Handles failures with replanning
- Monitors progress
- Adapts parameters if needed

**4. Documents Everything (automatic)**
- Complete reasoning trace
- All decisions explained
- Tool selection rationale
- Parameter choices justified

---

## Detailed Comparison

| Aspect | Manual Approach | Meta-Agent Approach |
|--------|----------------|---------------------|
| **Code Length** | ~400 lines | 3 lines |
| **Developer Time** | 4-6 hours | 5 minutes |
| **Execution Time** | 2-3 hours | 2-3 hours (same) |
| **Expertise Required** | High (biology + ML) | None (describe goal) |
| **Documentation** | Manual, often incomplete | Automatic, comprehensive |
| **Reproducibility** | Medium | High |
| **Error Handling** | Manual debugging | Automatic replanning |
| **Transparency** | Depends on comments | Complete reasoning trace |
| **Adaptability** | Requires code changes | Natural language changes |

## Time Breakdown

### Manual Approach: 4-6 hours
- Understand requirements: 1 hour
- Find markers: 30 min
- Design temporal loss: 2 hours
- Set up tools: 30 min
- Initialize sequence: 30 min
- Optimize: 1 hour
- Validate: 30 min
- Export/document: 30 min
- **Total: 6.5 hours developer time**

### Meta-Agent Approach: 5 minutes
- Write query: 2 min
- Review plan: 2 min
- Approve execution: 1 min
- (Agent executes automatically: 2-3 hours)
- **Total: 5 minutes user time**

**Productivity Gain: 78x faster for user**

## Complexity Handling

### Manual: Developer Must Recognize

- "This needs custom temporal loss" → Developer must realize and implement
- "Need multi-timepoint predictions" → Developer must figure out how
- "Should use gene promoters for init" → Developer must know this
- "May need >50 iterations" → Developer must estimate and adjust

### Meta-Agent: Automatic Recognition

- "This is complex, not simple" → Recognized automatically
- "Standard loss won't work" → Agent designs custom loss
- "Need multi-timepoint" → Agent selects appropriate tools
- "Estimate 50+ iterations" → Agent plans accordingly

## Documentation Quality

### Manual

```python
# ... 400 lines of code ...

# Temporal loss (hopefully explained in comments)
# Tool setup (may be unclear why these parameters)
# Results (basic export)
```

**Methods section:** Must write manually based on memory

### Meta-Agent

```
Complete reasoning trace:
1. Parsed query: target=hematopoietic_vasculature, dynamics=delayed_activation
2. Assessed complexity: COMPLEX due to temporal control requirement
3. Recognized need for custom temporal loss (standard won't work)
4. Planned 7 subtasks with rationale for each
5. Selected ZebrafishDecimaTools for multi-timepoint capability
6. Estimated 50+ iterations needed
7. Designed temporal trajectory loss: penalize <20hpf, reward ≥24hpf
8. Initialized from runx1 promoter (hematopoietic marker)
9. Optimized across 4 timepoints (16, 20, 24, 36 hpf)
10. Validated OFF→ON transition at correct timepoint
```

**Methods section:** Can cite reasoning trace directly!

## Failure Handling

### Manual

```python
# Run optimization
result = optimize(...)

# Check results
if result['score'] < threshold:
    # What went wrong? Need to:
    # 1. Check loss function
    # 2. Adjust parameters
    # 3. Try different initialization
    # 4. Increase iterations
    # 5. Debug...

    # Manual adjustment and retry
    result = optimize(...)  # with new parameters
```

Developer must diagnose and fix

### Meta-Agent

```
Subtask failed: optimization_stuck
Agent reasoning:
  "Optimization not improving after 20 iterations"
  "Temporal loss may be too aggressive"
  "Will replan with:"
  "  - Reduced temporal penalty weight"
  "  - Longer optimization (100 iterations)"
  "  - MCTS instead of ISM for larger search"

Replanning... (automatic)
Retrying with adjusted plan...
```

Agent diagnoses and fixes automatically

## Adaptability

### Manual: Requires Code Changes

Want to try different celltype?
```python
# Change ~20 lines:
markers = find_markers('endothelium')  # was hematopoietic
target_tasks = filter_celltypes('endothelium', ...)
# ... update loss function ...
# ... update off-targets ...
```

Want different temporal pattern?
```python
# Redesign loss function:
class DifferentTemporalLoss:
    # ~50 lines of new code...
```

### Meta-Agent: Just Change Query

Want different celltype?
```python
result = meta.design(
    "Design promoter for endothelium, off until 20hpf, on at 24hpf"
)
# Agent adapts automatically
```

Want different temporal pattern?
```python
result = meta.design(
    "Design promoter for hematopoietic vasculature with pulse at 24hpf"
)
# Agent recognizes new pattern and adapts
```

## Learning Curve

### Manual
- Need to learn: gReLU, Decima, PyTorch, temporal loss design, atlas APIs
- Time to proficiency: Weeks to months
- Barrier: High (requires biology + ML expertise)

### Meta-Agent
- Need to learn: How to describe your goal
- Time to proficiency: Minutes
- Barrier: Low (if you can describe it, agent can do it)

## Summary

### Manual Approach
- ✅ Full control over implementation
- ✅ Can optimize every detail
- ❌ Very time-consuming
- ❌ Requires expertise
- ❌ Error-prone
- ❌ Hard to reproduce
- ❌ Documentation often incomplete

### Meta-Agent Approach
- ✅ Extremely fast
- ✅ No expertise needed
- ✅ Automatic error handling
- ✅ Complete documentation
- ✅ High reproducibility
- ✅ Easy to adapt
- ❌ Less fine-grained control (but can inspect and modify plan)

## Recommendation

**Use Meta-Agent for:**
- Exploratory designs
- Non-expert users
- When reproducibility matters
- When documentation is important
- When trying many variations

**Use Manual for:**
- Maximum control needed
- Novel methods development
- Performance-critical optimization
- When you want to understand every detail

**Best approach:** Start with Meta-Agent, inspect reasoning, then manually refine if needed!
