# AgenticCRE: Technical Details & Architecture

**Autonomous Agent for Regulatory Sequence Design**

**Author:** Yangjoon Kim
**Date:** 2025-11-19
**Version:** 1.0 (Minimal Agent Complete)

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Quick Start](#quick-start)
3. [Architecture](#architecture)
4. [Agent System Explained](#agent-system-explained)
5. [gReLU Integration Deep Dive](#grelu-integration-deep-dive)
6. [Decima Model Details](#decima-model-details)
7. [Loss Functions & Optimization](#loss-functions--optimization)
8. [Code Flow & Data Pipeline](#code-flow--data-pipeline)
9. [File Structure](#file-structure)
10. [Technical Specifications](#technical-specifications)
11. [Design Workflow Example](#design-workflow-example)
12. [Troubleshooting](#troubleshooting)
13. [References](#references)

---

## System Overview

### What is AgenticCRE?

AgenticCRE is an autonomous agent system for designing regulatory sequences (enhancers, promoters) with precise spatiotemporal control. It combines:

- **LLM reasoning** (Claude) for high-level decision making
- **Genomic foundation models** (Decima via gReLU) for sequence predictions
- **Optimization algorithms** (ISM, evolutionary methods) for sequence design
- **Transparent reasoning traces** for reproducibility

**Key innovation:** The agent autonomously selects tools and optimizes sequences while maintaining complete transparency through reasoning traces.

### Core Capabilities

- ✅ Design tissue-specific enhancers (e.g., muscle, brain, heart)
- ✅ Temporal control (activate at specific developmental stages)
- ✅ Multi-objective optimization (activate targets, suppress off-targets)
- ✅ Complete reasoning traces for methods papers
- ✅ Integration with state-of-the-art genomic models

### Current Status

**Minimal Agent System (v1.0)** - Complete and functional:
- Single target tissue design
- ISM-based optimization
- Simple loss functions
- Zebrafish-specific (Human_Decima_0 model)

**Future (Priority 3.5):**
- Sophisticated spatiotemporal loss functions
- Multi-tissue targeting
- MCTS optimization
- Motif interpretation

---

## Quick Start

### Design a Muscle Enhancer (5-10 minutes)

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
bash scripts/design/run_muscle_design.sh
```

**What this does:**
1. Loads Decima model (zebrafish)
2. Creates 200 bp start sequence
3. Optimizes for myotome (muscle) at 16 hpf
4. Minimizes brain, heart, neural activity
5. Saves designed sequence to `reports/muscle_enhancer_14_19hpf.fasta`

**Expected output:**
```
✓ Agent initialized
  Checkpoint: Human_Decima_0 (zebrafish-fine-tuned)
  Target organism: Zebrafish (Danio rerio)
  Output tasks: 304 zebrafish tissues at developmental stages

Score improvement: +0.15
  Baseline:  -0.03
  Optimized: +0.12

Mutations: 45 / 200 bp (22.5%)
```

### Verify Installation

```bash
# Check gReLU
python -c "import grelu; print(grelu.__version__)"

# Check Anthropic
python -c "import anthropic; print('OK')"

# Check Decima checkpoint
ls -lh /hpc/scratch/.../Human_Decima_0/.../last.ckpt
```

---

## Architecture

### High-Level System Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                         USER                                 │
│  "Design muscle enhancer for 14-19 hpf zebrafish"          │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│                    DesignAgent                               │
│  - Task understanding (Claude API for reasoning)            │
│  - Tool selection and orchestration                          │
│  - Reasoning trace generation                                │
└────────────────────┬────────────────────────────────────────┘
                     │
        ┌────────────┴────────────┐
        ▼                         ▼
┌──────────────────┐    ┌──────────────────┐
│  GReLUTools      │    │  SimpleLoss      │
│  (Decima Model)  │    │  (Objective Fn)  │
└────────┬─────────┘    └─────────┬────────┘
         │                        │
         ▼                        │
┌──────────────────┐              │
│  gReLU Library   │              │
│  - evolve()      │◄─────────────┘
│  - SeqDataset    │
│  - Model.predict │
└────────┬─────────┘
         │
         ▼
┌──────────────────┐
│  Decima CNN      │
│  304 outputs     │
│  GPU accelerated │
└──────────────────┘
```

### Component Layers

| Layer | Components | Purpose |
|-------|------------|---------|
| **User Interface** | Scripts, notebooks | Task specification |
| **Agent Layer** | DesignAgent, BiologicalAgent | Reasoning, tool orchestration |
| **Tool Layer** | GReLUTools, SimpleLoss | Domain-specific functions |
| **Library Layer** | gReLU, PyTorch | Optimization algorithms |
| **Model Layer** | Decima CNN | Sequence → activity predictions |
| **Hardware Layer** | GPU, CUDA | Acceleration |

---

## Agent System Explained

### BiologicalAgent (Base Class)

**Location:** `src/agenticcre/agents/base_agent.py`

**What it provides:**
- Tool registration system
- Claude API integration for reasoning
- Tool execution with error handling
- Result evaluation

**Key methods:**

```python
class BiologicalAgent:
    def __init__(self, title, expertise, goal, role, model='claude-sonnet-4'):
        """Initialize agent with metadata and tools dict."""

    def add_tool(self, name: str, func: Callable, description: str):
        """Register a tool the agent can use."""

    def reason_and_act(self, task: str) -> Dict:
        """
        Main agentic loop:
        1. THINK: Use Claude to reason about task
        2. ACT: Execute selected tool
        3. REFLECT: Evaluate result
        """

    def _reason_about_task(self, task: str) -> Dict:
        """Call Claude API to select appropriate tool."""

    def _execute_tool(self, tool_name: str, arguments: Dict) -> Any:
        """Execute tool with error handling."""

    def _evaluate_result(self, result: Any, task: str) -> bool:
        """Check if result satisfies task requirements."""
```

**When reasoning is used:**
- High-level `agent.design_enhancer()` method
- Unclear design goals
- Multiple tool options
- Need for transparency/audit trail

**When reasoning is bypassed:**
- Direct tool access (current muscle design script)
- Known optimization parameters
- Quick iteration/testing
- Cost-sensitive applications

### DesignAgent (Specialized Agent)

**Location:** `src/agenticcre/agents/design_agent.py`

**What it adds:**
- Pre-configured gReLU tools
- Complete design workflow
- Input validation
- Result reporting

**Key methods:**

```python
class DesignAgent(BiologicalAgent):
    def __init__(self, organism='human', model='claude-sonnet-4'):
        """
        Initialize with gReLU tools.
        Organism='human' loads zebrafish model (see organism clarification).
        """

    def design_enhancer(
        self,
        target_task_names: List[str],
        offtarget_task_names: List[str],
        task_name_to_idx: Dict,
        start_sequence: str,
        max_iterations: int = 10
    ) -> Dict:
        """
        Complete design workflow:
        1. Validate inputs
        2. Create objective function
        3. Predict baseline
        4. Optimize
        5. Validate result
        6. Return comprehensive results + reasoning
        """
```

**Registered tools:**

| Tool Name | Function | Description |
|-----------|----------|-------------|
| `predict_activity` | `grelu_tools.predict_activity()` | Predict regulatory activity of sequence |
| `optimize_sequence` | `grelu_tools.optimize_sequence()` | Optimize sequence using ISM |

### Two Usage Patterns

#### Pattern A: Full Agent Workflow

```python
# High-level API with reasoning traces
result = agent.design_enhancer(
    target_task_names=['myotome_16hpf'],
    offtarget_task_names=['brain_16hpf', 'heart_16hpf'],
    task_name_to_idx={'myotome_16hpf': 72, ...},
    start_sequence='ATCG' * 50,
    max_iterations=20
)

# Access reasoning trace
for step in result['reasoning_trace']:
    print(step)
```

**Use when:** Publishing research, need transparency, exploring design space

#### Pattern B: Direct Tool Access

```python
# Direct control, no reasoning overhead
loss_fn = SimpleLoss(target_task_indices=[72], ...)
baseline = agent.grelu_tools.predict_activity(start_seq)
result = agent.grelu_tools.optimize_sequence(start_seq, loss_fn, 20)
```

**Use when:** Known parameters, rapid iteration, cost-sensitive

**Current muscle design script uses Pattern B** for speed and control.

---

## gReLU Integration Deep Dive

### What is gReLU?

**gReLU** (Genomic Regulatory Element Learning Utility) is a Python library for:
- Training genomic foundation models (CNN, Transformer)
- Predicting regulatory activity from sequence
- Designing sequences with desired properties
- Interpreting model predictions (attribution, motifs)

**Repository:** https://github.com/Genentech/gReLU

### How We Use gReLU

We use three main components:

#### 1. Model Loading

```python
# src/agenticcre/tools/grelu_tools.py
from grelu.lightning import LightningModel

self.model = LightningModel.load_from_checkpoint(
    checkpoint_path='/hpc/.../Human_Decima_0/.../last.ckpt',
    map_location='cuda'  # or 'cpu'
)
```

**What this loads:**
- Decima model architecture (CNN + Transformer)
- Pretrained weights
- Task-specific output heads (304 outputs)

#### 2. Data Handling

```python
from grelu.data.dataset import SeqDataset

# Create dataset from DNA sequences
dataset = SeqDataset(['ATCG...', 'GGCA...', ...])

# Predict
predictions = model.predict_on_dataset(
    dataset=dataset,
    batch_size=32,
    devices='cuda'
)
```

**What SeqDataset does:**
- Converts DNA strings to one-hot encodings
- Handles batching for GPU efficiency
- Manages sequence padding if needed

#### 3. Design Algorithm

```python
from grelu.design import evolve

results = evolve(
    seqs=[start_sequence],
    model=model,
    method='ism',  # In silico mutagenesis
    prediction_transform=objective_fn,
    max_iter=20,
    verbose=True
)
```

**What evolve() provides:**
- ISM implementation (and other methods)
- Efficient variant generation
- Batch prediction
- History tracking
- Convergence detection

### ISM Algorithm: Under the Hood

**ISM** (In Silico Mutagenesis) is a local optimization method:

#### Algorithm Overview

```python
def ism_iteration(current_sequence, model, objective_fn):
    """One iteration of ISM optimization."""

    # Step 1: Generate all single-nucleotide variants
    variants = []
    for position in range(len(current_sequence)):
        for nucleotide in ['A', 'T', 'C', 'G']:
            if current_sequence[position] != nucleotide:
                variant = mutate(current_sequence, position, nucleotide)
                variants.append(variant)

    # Result: 200 positions × 3 alternatives = 600 variants

    # Step 2: Batch predict all variants (GPU accelerated)
    predictions = model.predict_batch(variants)
    # Shape: (600, 304) - 600 variants, 304 tasks each

    # Step 3: Score each variant
    scores = [objective_fn(pred) for pred in predictions]

    # Step 4: Select best variant
    best_idx = argmax(scores)
    best_variant = variants[best_idx]
    best_score = scores[best_idx]

    return best_variant, best_score
```

#### Detailed Walkthrough

**Given:** Start sequence of 200 bp: `"ATCGATCG..."`

**Iteration 1:**

1. **Generate variants (600 total):**
   ```
   Position 0 (currently 'A'):
     - Variant 0: "TTCGATCG..." (A→T)
     - Variant 1: "CTCGATCG..." (A→C)
     - Variant 2: "GTCGATCG..." (A→G)

   Position 1 (currently 'T'):
     - Variant 3: "AACGATCG..." (T→A)
     - Variant 4: "ACCGATCG..." (T→C)
     - Variant 5: "AGCGATCG..." (T→G)

   ... continue for all 200 positions
   ```

2. **Batch prediction:**
   ```python
   # Convert to one-hot encodings
   variants_onehot = [one_hot_encode(v) for v in variants]
   # Shape: (600, 200, 4)

   # Predict in batches of 32 on GPU
   predictions = []
   for batch in batches(variants_onehot, batch_size=32):
       batch_preds = model(batch.to('cuda'))  # (32, 304)
       predictions.append(batch_preds)

   predictions = torch.cat(predictions)  # (600, 304)
   ```

3. **Score each variant:**
   ```python
   # Our SimpleLoss function
   scores = []
   for pred in predictions:
       # Extract target activities (myotome, somite, adaxial)
       target_acts = pred[[72, 60, 81]]
       # Extract off-target activities (brain, heart, neural)
       offtarget_acts = pred[[61, 67, 74, 73, 75]]

       # Compute score
       score = target_acts.mean() - 0.5 * offtarget_acts.mean()
       scores.append(score)

   # Example scores:
   # Variant 0: -0.034 (no improvement)
   # Variant 1: -0.029 (slight improvement)
   # ...
   # Variant 157: +0.012 (BEST!)
   ```

4. **Select best:**
   ```python
   best_idx = 157  # Highest score
   best_variant = variants[157]  # Position 52, T→A
   best_score = 0.012

   print(f"Iteration 1: Position 52 (T→A), score {best_score:.4f}")
   ```

5. **Update current:**
   ```python
   current_sequence = best_variant
   ```

**Iteration 2:**
- Repeat with new current_sequence
- Generate 600 new variants from the improved sequence
- Continue until max_iterations or convergence

#### Performance Characteristics

**Computational cost per iteration:**

| Operation | CPU Time | GPU Time | Optimization |
|-----------|----------|----------|--------------|
| Generate 600 variants | ~0.1 sec | ~0.1 sec | Tensor indexing |
| One-hot encoding | ~0.5 sec | ~0.1 sec | Vectorized ops |
| Batch prediction | 5-8 min | 30-40 sec | Parallel matrix ops |
| Score 600 variants | ~0.1 sec | ~0.1 sec | NumPy vectorization |
| **Total per iteration** | **5-8 min** | **30-40 sec** | **~10x speedup** |

**For 20 iterations:**
- CPU: ~2-3 hours
- GPU: ~10-15 minutes

**Convergence:**
- Typical convergence: 10-30 iterations
- Diminishing returns after 50 iterations
- Can plot score vs iteration to check

### Decima Model: Neural Network Architecture

#### Forward Pass Details

```python
def decima_forward(sequence):
    """
    Decima model forward pass.

    Input: DNA sequence "ATCGATCG..."
    Output: (304,) regulatory activity predictions
    """

    # 1. One-hot encoding
    # "ATCG" → [[1,0,0,0], [0,1,0,0], [0,0,1,0], [0,0,0,1]]
    x = one_hot_encode(sequence)  # Shape: (seq_length, 4)

    # 2. Stem convolution (capture local motifs)
    # Filter size ~15 bp (typical TF binding site)
    x = conv1d(x, kernel_size=15, filters=256)  # (seq_length, 256)
    x = relu(x)

    # 3. Convolutional tower (multi-scale features)
    for layer in conv_tower:
        # Dilated convolutions with increasing receptive field
        x = dilated_conv(x, dilation=2**i)
        x = batchnorm(x)
        x = relu(x)
        x = dropout(x, p=0.1)
    # Output: (seq_length, 512)

    # 4. Transformer blocks (long-range interactions)
    # Capture enhancer-promoter interactions, chromatin loops
    x = transformer_encoder(x, num_layers=8, num_heads=8)
    # Output: (seq_length, 512)

    # 5. Pooling (aggregate across sequence)
    # Different pooling for different regions
    x = adaptive_pooling(x)  # (1, 512)

    # 6. Output head (task-specific predictions)
    # 304 separate output heads, one per task
    outputs = []
    for task_head in task_heads:
        task_pred = linear(x, out_features=1)  # (1, 1)
        outputs.append(task_pred)

    predictions = torch.cat(outputs)  # (304,)

    return predictions
```

#### What Each Layer Learns

| Layer Type | Receptive Field | What It Learns | Example |
|------------|-----------------|----------------|---------|
| Stem Conv | ~15 bp | TF binding motifs | TATA box, E-box |
| Conv Tower | ~100-500 bp | Motif combinations | MEF2 + GATA cluster |
| Transformer | Full sequence | Long-range interactions | Enhancer-promoter loops |
| Output Head | Integrated | Task-specific activity | Myotome activity at 16 hpf |

#### Prediction Interpretation

```python
# Example prediction output
predictions = model.predict("ATCGATCG..." * 25)  # 200 bp sequence

print(predictions.shape)  # (304,)

# Each value = predicted regulatory activity for one task
predictions[72]  # 0.2456 = Myotome at 16 hpf activity
predictions[61]  # 0.1234 = Brain at 16 hpf activity
predictions[67]  # 0.0987 = Heart at 16 hpf activity

# Higher value = stronger predicted regulatory activity
# Range typically: 0.0 to 1.0 (logit-transformed)
```

### gReLU Performance Optimizations

#### 1. Batch Prediction

**Without batching:**
```python
# Slow: predict one at a time
predictions = []
for variant in variants:  # 600 variants
    pred = model.predict(variant)  # ~1-2 sec each
    predictions.append(pred)
# Total: 600 × 1.5 sec = 15 minutes
```

**With batching:**
```python
# Fast: predict in batches
predictions = model.predict_on_dataset(
    dataset=SeqDataset(variants),
    batch_size=32,  # Process 32 at once
    devices='cuda'
)
# Total: (600 / 32) × 1 sec = ~20 seconds
```

**Speedup:** ~45x faster!

#### 2. GPU Acceleration

**Matrix operations parallelized:**
```python
# On CPU: sequential
for i in range(batch_size):
    for j in range(num_filters):
        output[i, j] = conv_operation(input[i], filter[j])

# On GPU: all operations in parallel
output = cuda_conv(input, filters)  # ~100x faster
```

**Memory management:**
```python
# Tensors moved to GPU once
model = model.to('cuda')
inputs = inputs.to('cuda')

# All operations stay on GPU (no CPU↔GPU transfers)
outputs = model(inputs)
```

#### 3. Efficient Variant Generation

**Smart tensor indexing instead of copying:**
```python
# Naive: copy full sequence for each variant
base = torch.tensor(sequence)
for pos in range(200):
    for nuc in ['A', 'T', 'C', 'G']:
        variant = base.clone()  # Copy entire sequence
        variant[pos] = nuc

# Optimized: index directly
base_expanded = base.unsqueeze(0).repeat(600, 1, 1)  # (600, 200, 4)
mutations = create_mutation_tensor()  # (600, 200, 4) with single changes
variants = base_expanded + mutations  # Efficient element-wise operation
```

---

## Zebrafish-Specific Approach Deep Dive

### Alternative Design Method: Genomic Context + Custom ISM

In addition to the gReLU approach, AgenticCRE now supports a **zebrafish-specific approach** that uses full genomic context for more realistic sequence design.

**Motivation:** The colleague's approach (from `/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/`) demonstrated successful experimental validation using:
1. Full genomic background sequences (524kb windows)
2. Explicit mask indicating designed element location
3. Custom ISM implementation with early stopping
4. Cell type name filtering (more intuitive than indices)
5. Cargo sequences (EBFP, GFP) for cloning

### Key Differences from gReLU Approach

| Feature | gReLU Approach | Zebrafish-Specific |
|---------|----------------|-------------------|
| **Sequence Context** | Isolated element | Full 524kb genomic window |
| **Model Input** | One-hot (4, seq_len) | One-hot + mask (5, 524288) |
| **ISM Implementation** | gReLU's `evolve()` (batched) | Custom loop (sequential) |
| **Task Filtering** | Indices (e.g., [72, 60, 81]) | Names (e.g., "myotome", "16hpf") |
| **Cargo Support** | None | EBFP/GFP sequences |
| **Speed** | ~10 min (20 iterations) | ~1.5 hours (50 iterations) |
| **Use Case** | Rapid prototyping | Experimental validation |

### Implementation: ZebrafishDecimaTools

**Location:** `src/agenticcre/tools/zebrafish_decima_tools.py`

```python
class ZebrafishDecimaTools:
    """
    Wrapper for zebrafish Decima with genomic context support.

    Unlike GReLUTools which uses gReLU's high-level API, this class:
    - Directly loads Decima checkpoint
    - Manages full genomic sequences
    - Implements custom ISM with biological context
    """

    def __init__(
        self,
        checkpoint_dir: str,
        genome: str = 'GRCz11',
        tss_location: Tuple[str, int] = ('4', 29480218),
        window_size: int = 524288,
        tss_offset: int = 163840
    ):
        """Initialize with genomic coordinates."""
```

### Genomic Context: How It Works

#### 1. Loading Full Genomic Sequence

```python
from grelu.sequence.format import intervals_to_strings

# Define genomic region
sequence_start = tss_start - tss_offset  # 29316378
sequence_end = sequence_start + window_size  # 29840666

# Load 524kb from zebrafish genome (GRCz11)
full_sequence = intervals_to_strings(
    pd.DataFrame([[chrom, sequence_start, sequence_end]],
                 columns=['chrom', 'start', 'end']),
    genome='GRCz11'
)[0]

print(f"Loaded {len(full_sequence)} bp from chr{chrom}")
# Output: Loaded 524288 bp from chr4
```

**Why 524kb?**
- Large enough to capture long-range regulatory interactions
- Fits in model's receptive field
- Matches training data format

#### 2. Placing Designed Element

```python
def _place_sequence(element_seq: str, cargo_seq: str) -> str:
    """
    Insert designed element + cargo into genomic background.

    Before:
    [----------- 524kb genomic background -----------]
                 ↑
                 tss_offset (163840)

    After:
    [---- background ----][element][cargo][---- background ----]
                         ↑                ↑
                         163840           163840 + element_len + cargo_len
    """
    full_element = element_seq + cargo_seq
    return (
        full_sequence[:tss_offset] +
        full_element +
        full_sequence[tss_offset + len(full_element):]
    )
```

**Biological realism:**
- Element is placed in actual genomic context
- Surrounding chromatin structure preserved
- More realistic than isolated sequence

#### 3. Mask-Based Prediction

```python
def predict_activity(element_seq: str, cargo_seq: str):
    """
    Predict with mask indicating designed element location.

    Model input: [one-hot sequence, mask]
    Shape: (5, 524288) instead of (4, 200)
    """

    # Place in genomic context
    full_inserted = _place_sequence(element_seq, cargo_seq)

    # Create binary mask
    mask = np.zeros(524288)
    element_start = tss_offset
    element_end = tss_offset + len(element_seq) + len(cargo_seq)
    mask[element_start:element_end] = 1

    # One-hot encode sequence: (4, 524288)
    seq_one_hot = strings_to_one_hot(full_inserted, add_batch_axis=False)

    # Add mask as 5th channel: (1, 524288)
    mask_tensor = torch.tensor(mask.reshape(1, -1))

    # Concatenate: (5, 524288)
    input_tensor = torch.cat((seq_one_hot, mask_tensor), dim=0).float()

    # Predict
    with torch.no_grad():
        predictions = model.forward(input_tensor).detach()

    return predictions.squeeze()  # (304,)
```

**Why use a mask?**
- Tells model which region is the designed element
- Distinguishes element from background
- Matches how model was trained

### Custom ISM Implementation

Unlike gReLU's batched ISM, the zebrafish-specific approach uses **sequential ISM**:

```python
def optimize_sequence(
    start_sequence: str,
    target_celltype: str,
    timepoint: str,
    cargo_seq: str,
    max_iterations: int = 50
):
    """
    Custom ISM with genomic context.

    Key difference: Tests one mutation at a time (slower but context-aware).
    """

    # Place initial sequence in genomic context
    current_sequence = _place_sequence(start_sequence, cargo_seq)

    for iteration in range(max_iterations):
        best_mutation = {'specificity': float('-inf')}

        # Test all single mutations
        for position in range(tss_offset, tss_offset + len(start_sequence)):
            current_base = current_sequence[position]

            for new_base in ['A', 'T', 'G', 'C']:
                if new_base == current_base:
                    continue

                # Mutate in place (genomic context preserved)
                mutated_seq = mutate(current_sequence, allele=new_base, pos=position)

                # Extract just the element for prediction
                element = mutated_seq[tss_offset:tss_offset + len(start_sequence)]

                # Predict with full genomic context + cargo
                predictions = predict_activity(element, cargo_seq)

                # Calculate specificity
                target_mean = predictions[target_indices].mean()
                background_mean = predictions[background_indices].mean()
                specificity = target_mean - background_mean

                # Track best mutation
                if specificity > best_mutation['specificity']:
                    best_mutation = {
                        'position': position,
                        'base': new_base,
                        'specificity': specificity
                    }

        # Apply best mutation
        current_sequence = mutate(
            current_sequence,
            best_mutation['base'],
            best_mutation['position']
        )

        # Early stopping check
        if converged:
            break

    return {
        'best_sequence': current_sequence[tss_offset:tss_offset + len(start_sequence)],
        'best_score': best_mutation['specificity']
    }
```

**Why sequential instead of batched?**
- Each variant needs different genomic background placement
- Mask must be updated for each variant
- More complex than simple sequence variants
- Trade speed for biological realism

### Cell Type Name Filtering

Instead of manually mapping task indices, use intuitive cell type names:

```python
def filter_celltypes(target_celltype: str, timepoint: str):
    """
    Filter tasks by cell type name and timepoint.

    More intuitive than remembering task indices!
    """

    # Load task metadata from checkpoint
    task_df = pd.DataFrame(data_params['tasks'])

    # Filter for target
    target_tasks = task_df[
        (task_df['zebrafish_anatomy_ontology_class_fine'] == target_celltype) &
        (task_df['timepoint'] == timepoint)
    ]

    # Filter for background (all others at same timepoint)
    background_tasks = task_df[
        (task_df['zebrafish_anatomy_ontology_class_fine'] != target_celltype) &
        (task_df['timepoint'] == timepoint)
    ]

    return target_tasks, background_tasks

# Usage
target_tasks, background_tasks = tools.filter_celltypes('myotome', '16hpf')
print(f"Target: {len(target_tasks)} tasks")
print(f"Background: {len(background_tasks)} tasks")
```

**Available cell types:**
- `'myotome'` - Muscle tissue
- `'brain'` - Brain
- `'heart'` - Heart
- `'neural_tube'` - Neural tube
- `'somite'` - Somite
- `'notochord'` - Notochord
- Many more (check `task_df` for complete list)

### Cargo Sequences for Experimental Validation

The zebrafish-specific approach supports adding reporter genes:

```python
# EBFP (Enhanced Blue Fluorescent Protein) - 750 bp
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGC'
    'GACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAG'
    # ... (full 750 bp sequence)
)

# Design with cargo
result = tools.optimize_sequence(
    start_sequence='ATCG' * 50,
    target_celltype='myotome',
    timepoint='16hpf',
    cargo_seq=EBFP_seq,  # Add reporter
    max_iterations=50
)

# Output includes full construct
full_construct = result['best_sequence'] + EBFP_seq
print(f"Full construct: {len(full_construct)} bp")
# Output: Full construct: 950 bp (200 element + 750 EBFP)

# Ready for cloning!
```

**Experimental workflow:**
1. Extract `full_construct` from output
2. Order as gene block or synthesize
3. Clone into expression vector
4. Inject into zebrafish embryos (1-cell stage)
5. Image EBFP fluorescence at target timepoint
6. Quantify tissue-specific expression

### Performance Comparison

**Test case:** 200 bp element, 50 iterations

| Metric | gReLU Approach | Zebrafish-Specific |
|--------|----------------|-------------------|
| **Model loading** | 30 sec | 60 sec (+ genome loading) |
| **Single prediction** | 0.1 sec (batched) | 0.5 sec (with context) |
| **ISM iteration** | 30 sec (600 variants batched) | 5 min (600 variants sequential) |
| **Total time** | ~10 min (20 iterations) | ~1.5 hours (50 iterations) |
| **Memory usage** | ~2 GB GPU | ~4 GB GPU (larger context) |
| **Disk I/O** | Checkpoint only | Checkpoint + genome |

**When is the extra time worth it?**
- Designing for experimental validation
- Need cargo sequences for cloning
- Want most biologically realistic predictions
- Exploring impact of genomic context

### Early Stopping & Convergence

The zebrafish-specific approach includes built-in early stopping:

```python
# Track recent specificity scores
specificity_history = deque(maxlen=early_stopping_patience * 2)

for iteration in range(max_iterations):
    # ... optimize ...

    specificity_history.append(current_specificity)

    # Check if converged
    if len(specificity_history) >= early_stopping_patience:
        recent_avg = np.mean(list(specificity_history)[-patience//2:])
        older_avg = np.mean(list(specificity_history)[-patience:-patience//2])
        improvement = recent_avg - older_avg

        if improvement < min_improvement:
            print(f"Converged at iteration {iteration}")
            break
```

**Typical convergence:**
- Fast convergence: 10-20 iterations (~50-100 min)
- Slow convergence: 30-50 iterations (~2.5-4 hours)
- Rare: Requires full max_iterations

### Complete Example: Muscle Enhancer Design

```python
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# Initialize with genomic coordinates
tools = ZebrafishDecimaTools(
    checkpoint_dir='/hpc/.../decima_experiments_20250618_111138/.../version_0',
    genome='GRCz11',
    tss_location=('4', 29480218),  # Chromosome 4, TSS position
    window_size=524288,  # 524kb
    tss_offset=163840,  # Element placement offset
    device='cuda'
)

# EBFP cargo
EBFP_seq = 'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGC...'

# Create start sequence
start_sequence = create_start_sequence(length=200, seed=42)

# Predict baseline
baseline_predictions = tools.predict_activity(
    element_sequence=start_sequence,
    cargo_seq=EBFP_seq
)

# Filter tasks
target_tasks, background_tasks = tools.filter_celltypes('myotome', '16hpf')

baseline_target = baseline_predictions[target_tasks.index].mean()
baseline_background = baseline_predictions[background_tasks.index].mean()
baseline_specificity = baseline_target - baseline_background

print(f"Baseline specificity: {baseline_specificity:.4f}")

# Optimize
result = tools.optimize_sequence(
    start_sequence=start_sequence,
    target_celltype='myotome',
    timepoint='16hpf',
    cargo_seq=EBFP_seq,
    max_iterations=50,
    early_stopping_patience=10,
    min_improvement=0.001,
    verbose=True
)

print(f"Optimized specificity: {result['best_score']:.4f}")
print(f"Improvement: {result['best_score'] - baseline_specificity:+.4f}")
print(f"Iterations: {result['num_iterations']}")

# Save full construct
full_construct = result['best_sequence'] + EBFP_seq
with open('muscle_enhancer_construct.txt', 'w') as f:
    f.write(f">muscle_enhancer_myotome_16hpf_with_EBFP\n")
    f.write(f"{full_construct}\n")

print(f"Full construct: {len(full_construct)} bp")
print("Ready for cloning and injection!")
```

---

## Decima Model Details

### Model Specifications

| Property | Value |
|----------|-------|
| **Name** | Human_Decima_0 (misleading - see below) |
| **Target organism** | **Zebrafish** (Danio rerio) 🐟 |
| **Architecture** | CNN + Transformer (Enformer-style) |
| **Input** | DNA sequence (variable length, typically 200-1000 bp) |
| **Output** | 304 task predictions (activity values) |
| **Training data** | Zebrafish single-cell atlas |
| **Pretraining** | Human genomics data (transfer learning) |
| **Fine-tuning** | Zebrafish developmental data |

### The 304 Tasks

Each prediction output represents activity for one (cell type, developmental stage) combination:

**Structure:** `(cell_type, timepoint)` pairs

**Example tasks:**
- Task 72: Myotome at 16 hpf (muscle tissue)
- Task 60: Adaxial cell at 16 hpf (muscle progenitor)
- Task 61: Brain at 16 hpf
- Task 67: Heart at 16 hpf

**Timepoints available:**
```
10hpf, 12hpf, 14hpf, 16hpf, 19hpf, 24hpf, 2dpf, 3dpf, 5dpf, 10dpf
```

**Cell types:** Myotome, brain, heart, neural crest, notochord, somite, epidermis, etc.

**Complete mapping:** See `data/decima_all_tasks.csv`

### Organism Naming Clarification ⚠️

**IMPORTANT:** Despite the name "Human_Decima_0", this model predicts **zebrafish** regulatory activity!

**Why the confusing name?**
- **Pretraining source:** Human genomics data (Decima-human)
- **Fine-tuning:** Zebrafish single-cell atlas
- **Output:** Zebrafish tissue predictions

**Transfer learning workflow:**
1. Train on large human dataset → learn general regulatory grammar
2. Fine-tune on zebrafish data → adapt to zebrafish-specific features
3. Result: Model that predicts zebrafish activity

**Evidence it's zebrafish:**
- All 304 tasks are zebrafish tissues
- Timepoints are zebrafish developmental stages (hpf, dpf)
- Task names include "zebrafish_anatomy_ontology_class_fine"
- Training data from zebrafish single-cell atlas

**What this means for you:**
- ✅ Design sequences for zebrafish
- ✅ Validate in zebrafish embryos
- ❌ Don't expect designed sequences to work in human cells

**See** `ORGANISM_NAMING_CLARIFICATION.md` for full details.

### Checkpoint Location

```bash
/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/checkpoints/last.ckpt
```

**Model files:**
- `last.ckpt` - PyTorch Lightning checkpoint (model weights + config)
- `hparams.yaml` - Hyperparameters (304 tasks, learning rate, etc.)
- `data_out_*.h5ad` - Training/validation data (AnnData format)

---

## Loss Functions & Optimization

### SimpleLoss

**Location:** `src/agenticcre/design/simple_loss.py`

**Purpose:** Define what makes a "good" sequence for optimization

#### Mathematical Formulation

```python
score = mean(target_activities) - λ * mean(offtarget_activities)
```

Where:
- `target_activities` = predictions at target task indices
- `offtarget_activities` = predictions at off-target task indices
- `λ` (lambda) = penalty weight for off-targets (default: 0.5)

**Higher score = better sequence**

#### Example Calculation

```python
# Predictions from Decima
predictions = model.predict(sequence)  # Shape: (304,)

# Extract activities
target_acts = predictions[[72, 60, 81]]  # Myotome, adaxial, somite
# = [0.25, 0.18, 0.20]

offtarget_acts = predictions[[61, 67, 74]]  # Brain, heart, neural
# = [0.15, 0.12, 0.13]

# Compute score
score = np.mean(target_acts) - 0.5 * np.mean(offtarget_acts)
score = 0.21 - 0.5 * 0.13
score = 0.21 - 0.065
score = 0.145  # Positive = good!
```

#### Usage

```python
from agenticcre.design import SimpleLoss

# Create loss function
loss_fn = SimpleLoss(
    target_task_indices=[72, 60, 81],      # What to maximize
    offtarget_task_indices=[61, 67, 74],   # What to minimize
    lambda_offtarget=0.5                    # Off-target penalty weight
)

# Score a sequence
predictions = model.predict(sequence)
score = loss_fn(predictions)  # Returns float
```

#### Tuning Lambda

**Lambda = 0.5 (balanced, default):**
- Equal weighting of target and off-target
- Good starting point

**Lambda < 0.5 (focus on target):**
- Prioritizes activating target tissue
- May allow some off-target activity
- Use when: Target activation is most important

**Lambda > 0.5 (strong off-target suppression):**
- Aggressively minimizes off-targets
- May sacrifice some target activity
- Use when: Off-target activation is dangerous

**Lambda = 1.0 (equal weight):**
- Treats target increase and off-target decrease equally

**Example tuning:**
```python
# Test different lambdas
for lambda_val in [0.2, 0.5, 0.8, 1.0]:
    loss_fn = SimpleLoss(..., lambda_offtarget=lambda_val)
    result = optimize_sequence(..., objective_fn=loss_fn)
    print(f"Lambda {lambda_val}: Score {result['best_score']:.4f}")
```

### Future Loss Functions (Priority 3.5)

**SpatiotemporalLoss:**
- Weight tasks by similarity to target
- Penalize activity at wrong developmental stages
- Incorporate cell lineage relationships

**MotifConstrainedLoss:**
- Preserve specific motifs (e.g., TATA box)
- Avoid creating unwanted motifs
- Balance activity and motif presence

**MultiObjectiveLoss:**
- Multiple targets at different stages
- Pareto optimization
- Trade-off curves

---

## Code Flow & Data Pipeline

### Complete Flow Diagram

```
User Script (design_muscle_enhancer.py)
    │
    ├─ Create DesignAgent(organism='human')
    │   └─ Initialize GReLUTools(organism='human')
    │       └─ Load Decima checkpoint → model in memory
    │
    ├─ Create SimpleLoss(target_indices=[72,60,81], ...)
    │   └─ Loss function ready to score predictions
    │
    ├─ Predict baseline
    │   └─ agent.grelu_tools.predict_activity(start_seq)
    │       └─ gReLU's model.predict_on_dataset()
    │           ├─ One-hot encode: "ATCG..." → (200, 4) tensor
    │           ├─ Move to GPU
    │           ├─ Forward pass through Decima CNN
    │           └─ Return (304,) predictions
    │
    └─ Optimize sequence
        └─ agent.grelu_tools.optimize_sequence(start_seq, loss_fn, 20)
            └─ gReLU's evolve(method='ism', ...)
                │
                └─ For each iteration (20 times):
                    │
                    ├─ Generate 600 variants
                    │   └─ Mutate each position (200 × 3)
                    │
                    ├─ Batch predict all variants
                    │   └─ model.predict_on_dataset(variants)
                    │       ├─ One-hot encode 600 sequences
                    │       ├─ Batch into groups of 32
                    │       ├─ For each batch:
                    │       │   ├─ Move to GPU
                    │       │   ├─ CNN forward pass (parallel)
                    │       │   └─ Get (32, 304) predictions
                    │       └─ Concatenate → (600, 304)
                    │
                    ├─ Score all variants
                    │   └─ For each of 600 predictions:
                    │       └─ loss_fn(pred) → score
                    │
                    ├─ Select best variant
                    │   └─ argmax(scores) → best_idx
                    │
                    └─ Update current sequence
                        └─ current_seq = variants[best_idx]
```

### Data Transformations

#### 1. DNA String → One-Hot Encoding

```python
# Input
sequence = "ATCG"

# One-hot encoding
# A → [1, 0, 0, 0]
# T → [0, 1, 0, 0]
# C → [0, 0, 1, 0]
# G → [0, 0, 0, 1]

one_hot = torch.tensor([
    [1, 0, 0, 0],  # A
    [0, 1, 0, 0],  # T
    [0, 0, 1, 0],  # C
    [0, 0, 0, 1],  # G
])
# Shape: (4, 4) for this example
# For 200 bp: (200, 4)
```

#### 2. One-Hot → CNN Features

```python
# Input: (batch, length, 4)
x = one_hot_batch  # (32, 200, 4)

# After stem conv
x = conv1d(x)  # (32, 200, 256)

# After conv tower
x = conv_tower(x)  # (32, 200, 512)

# After transformer
x = transformer(x)  # (32, 200, 512)

# After pooling
x = pooling(x)  # (32, 512)

# After output heads
predictions = output_heads(x)  # (32, 304)
```

#### 3. Predictions → Scores

```python
# Input: (304,) predictions
predictions = np.array([0.12, 0.08, ..., 0.25, ...])

# Extract relevant tasks
target_preds = predictions[[72, 60, 81]]      # [0.25, 0.18, 0.20]
offtarget_preds = predictions[[61, 67, 74]]   # [0.15, 0.12, 0.13]

# Compute score
target_mean = 0.21
offtarget_mean = 0.13
score = 0.21 - 0.5 * 0.13 = 0.145

# Output: single float score
```

### Memory Usage

**Per sequence prediction:**
- One-hot: 200 bp × 4 nucleotides × 4 bytes = 3.2 KB
- Intermediate features: ~10 MB (varies by layer)
- Output: 304 tasks × 4 bytes = 1.2 KB

**For ISM iteration (600 variants):**
- Input: 600 × 3.2 KB = 1.9 MB
- GPU activations: 600 × 10 MB = 6 GB (why batching is crucial!)
- With batching (32 at a time): 32 × 10 MB = 320 MB (manageable)

**Model size:**
- Decima checkpoint: ~2 GB
- Loaded in GPU memory: ~2.5 GB

**Typical GPU usage:**
- Model: 2.5 GB
- Batch of 32: 320 MB
- Total: ~3 GB
- Works on GPUs with 8+ GB memory

---

## File Structure

```
agenticCRE/
├── src/agenticcre/              # Main source code
│   ├── agents/
│   │   ├── __init__.py          # Exports BiologicalAgent, DesignAgent
│   │   ├── base_agent.py        # Base agent with tool calling
│   │   └── design_agent.py      # Sequence design specialist
│   ├── design/
│   │   ├── __init__.py          # Exports SimpleLoss
│   │   └── simple_loss.py       # Loss functions
│   └── tools/
│       └── grelu_tools.py       # gReLU/Decima integration
│
├── scripts/                      # Executable scripts
│   ├── design_muscle_enhancer.py    # Main design script
│   ├── find_muscle_tasks.py         # Task discovery
│   └── inspect_decima_tasks.py      # Model inspection
│
├── notebooks/                    # Jupyter notebooks
│   └── 03_minimal_agent_design.py   # Demo notebook
│
├── data/                         # Data and mappings
│   ├── decima_all_tasks.csv         # Complete task mapping (304 tasks)
│   └── decima_task_mapping.csv      # Gene-level mapping
│
├── reports/                      # Output directory
│   ├── muscle_enhancer_14_19hpf.fasta   # Designed sequences
│   └── muscle_enhancer_results.txt      # Detailed results
│
├── docs/                         # Documentation
│   ├── technical_details.md          # THIS FILE
│   ├── MINIMAL_AGENT_COMPLETE.md     # Implementation summary
│   ├── HOW_TO_RUN_MUSCLE_DESIGN.md   # User guide
│   ├── pilot_design_synthetic_promoter.md  # Pilot plan
│   ├── plan_design_muscle_promoter.md      # Script explanation
│   ├── ORGANISM_NAMING_CLARIFICATION.md    # Organism confusion
│   └── core_architecture_design.md         # System design
│
├── run_muscle_design.sh         # Wrapper script
├── pyproject.toml               # Package configuration
└── README.md                    # Quick start guide
```

### Key Files Explained

| File | Purpose | When to Use |
|------|---------|-------------|
| `design_muscle_enhancer.py` | Main design script | Run to design muscle enhancer |
| `base_agent.py` | Agent foundation | Extend for new agent types |
| `design_agent.py` | Design specialist | Use for sequence design tasks |
| `grelu_tools.py` | Model integration | Modify for new models |
| `simple_loss.py` | Loss functions | Create custom objectives |
| `decima_all_tasks.csv` | Task mapping | Find task indices |
| `technical_details.md` | Technical reference | Understand internals |

---

## Technical Specifications

### Hardware Requirements

**Minimum:**
- CPU: 4+ cores
- RAM: 16 GB
- GPU: Not required (but slow)
- Disk: 10 GB

**Recommended:**
- CPU: 8+ cores (for data loading)
- RAM: 32 GB
- GPU: 8+ GB VRAM (Tesla V100, A100, RTX 3080+)
- Disk: 50 GB (for data and checkpoints)

**HPC Setup (Current):**
- Platform: Linux 4.18.0
- CPUs: Available
- GPUs: Tesla V100 (16 GB VRAM)
- Storage: `/hpc/scratch` for models, `/hpc/projects` for code

### Software Dependencies

**Core:**
- Python 3.8+
- PyTorch 2.0+ (with CUDA 11.8+)
- gReLU (from /hpc/projects/.../gReLU)
- Anthropic SDK (for Claude API)

**Scientific:**
- NumPy, Pandas, SciPy
- AnnData (for h5ad files)
- Matplotlib, Seaborn (visualization)

**Environment:**
```bash
conda activate sc_rapids  # Current environment
# Contains all required packages
```

### Performance Benchmarks

**Model loading:**
- First time: 30-60 seconds
- Cached: <5 seconds

**Single prediction:**
- GPU: 1-2 seconds
- CPU: 10-20 seconds

**ISM iteration (600 variants):**
- GPU: 30-40 seconds
- CPU: 5-8 minutes

**Complete design (20 iterations):**
- GPU: 10-15 minutes
- CPU: 2-3 hours

**Scaling:**
- Linear with sequence length
- Linear with number of iterations
- Batch size limited by GPU memory

### API Costs

**Claude Sonnet 4:**
- Input: ~$3 per 1M tokens
- Output: ~$15 per 1M tokens

**Typical agent reasoning:**
- Input: ~2K tokens (agent context + task)
- Output: ~500 tokens (reasoning + tool selection)
- Cost: ~$0.01-0.02 per design

**Cost-saving tip:**
- Use direct tool access (Pattern B) to avoid API calls
- Only use full agent workflow when you need reasoning traces

---

## Design Workflow Example

### Scenario: Design Muscle Enhancer for 14-19 hpf

**Goal:** Create 200 bp enhancer that activates myotome at 16 hpf while minimizing brain/heart activity.

#### Step 1: Define Tasks

```python
# Target: Muscle tissues at 14-19 hpf
target_indices = [
    72,  # Myotome at 16 hpf (primary target)
    60,  # Adaxial cell at 16 hpf
    81,  # Somite at 16 hpf
]

# Off-targets: Other tissues at same stage
offtarget_indices = [
    61,  # Brain at 16 hpf
    67,  # Heart at 16 hpf
    74,  # Neural tube at 16 hpf
]
```

#### Step 2: Create Start Sequence

```python
def create_start_sequence(length=200, seed=42):
    """Semi-random sequence with TATA box."""
    np.random.seed(seed)
    seq = list(np.random.choice(['A','T','C','G'], size=length))

    # Insert TATA box at position 30
    seq[30:36] = list('TATAAA')

    return ''.join(seq)

start_seq = create_start_sequence()
```

#### Step 3: Initialize Agent

```python
from agenticcre.agents import DesignAgent

agent = DesignAgent(organism='human')  # Loads zebrafish model
```

#### Step 4: Create Loss Function

```python
from agenticcre.design import SimpleLoss

loss_fn = SimpleLoss(
    target_task_indices=target_indices,
    offtarget_task_indices=offtarget_indices,
    lambda_offtarget=0.5
)
```

#### Step 5: Predict Baseline

```python
baseline_preds = agent.grelu_tools.predict_activity(start_seq)
baseline_score = loss_fn(baseline_preds)

print(f"Baseline score: {baseline_score:.4f}")
# Example: -0.0342 (negative = off-targets currently higher)
```

#### Step 6: Optimize

```python
result = agent.grelu_tools.optimize_sequence(
    start_sequence=start_seq,
    objective_fn=loss_fn,
    max_iterations=20,
    verbose=True
)

designed_seq = result['best_sequence']
optimized_score = result['best_score']

print(f"Optimized score: {optimized_score:.4f}")
# Example: +0.1234 (positive = targets now higher than off-targets)
```

#### Step 7: Validate

```python
# Predict designed sequence
final_preds = agent.grelu_tools.predict_activity(designed_seq)

# Check target increase
for idx in target_indices:
    baseline = baseline_preds[idx]
    final = final_preds[idx]
    print(f"Task {idx}: {baseline:.4f} → {final:.4f} ({final-baseline:+.4f})")

# Check off-target decrease
for idx in offtarget_indices:
    baseline = baseline_preds[idx]
    final = final_preds[idx]
    print(f"Task {idx}: {baseline:.4f} → {final:.4f} ({final-baseline:+.4f})")
```

#### Step 8: Save Results

```python
# Save FASTA
with open('reports/designed_enhancer.fasta', 'w') as f:
    f.write('>designed_muscle_enhancer_16hpf\n')
    f.write(f'{designed_seq}\n')

# Save metrics
with open('reports/design_metrics.txt', 'w') as f:
    f.write(f"Baseline score: {baseline_score:.4f}\n")
    f.write(f"Optimized score: {optimized_score:.4f}\n")
    f.write(f"Improvement: {optimized_score - baseline_score:.4f}\n")
```

---

## Troubleshooting

### Common Issues

#### 1. Model Checkpoint Not Found

**Error:**
```
FileNotFoundError: /hpc/.../last.ckpt not found
```

**Solution:**
```bash
# Verify checkpoint exists
ls -lh /hpc/scratch/.../Human_Decima_0/.../last.ckpt

# Check path in grelu_tools.py line 51
```

#### 2. CUDA Out of Memory

**Error:**
```
RuntimeError: CUDA out of memory
```

**Solutions:**
- Reduce batch size in prediction
- Use CPU instead: Edit `grelu_tools.py`, set `device='cpu'`
- Request GPU with more memory: `srun --gres=gpu:1 --mem=32G`

#### 3. gReLU Import Error

**Error:**
```
ModuleNotFoundError: No module named 'grelu'
```

**Solution:**
```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/gReLU
pip install -e .
```

#### 4. Poor Optimization Results

**Symptoms:**
- Score doesn't improve
- Improvement < 0.05

**Debugging:**
1. Check baseline score:
   - Already very high? Hard to improve
   - Already very low? Wrong target/off-target indices?

2. Try different parameters:
   ```python
   # More iterations
   max_iterations=50

   # Different lambda
   lambda_offtarget=0.3  # or 0.8

   # Different start sequence
   start_seq = create_start_sequence(seed=123)
   ```

3. Visualize optimization:
   ```python
   import matplotlib.pyplot as plt

   history = result['history']
   plt.plot(history.index, history['prediction_score'])
   plt.xlabel('Iteration')
   plt.ylabel('Score')
   plt.show()
   ```

#### 5. Slow Performance

**Symptoms:**
- Each iteration takes >2 minutes

**Diagnosis:**
```bash
# Check if using GPU
nvidia-smi  # Should show Python process using GPU
```

**Solutions:**
- Request GPU node: `srun --gres=gpu:1 --pty bash`
- Reduce sequence length
- Reduce number of variants (modify gReLU code)

---

## References

### Documentation

- **Technical Details** (this file): Complete technical reference
- **HOW_TO_RUN_MUSCLE_DESIGN.md**: User guide for muscle enhancer design
- **pilot_design_synthetic_promoter.md**: Complete pilot project plan
- **plan_design_muscle_promoter.md**: Script structure explanation
- **ORGANISM_NAMING_CLARIFICATION.md**: Zebrafish vs human confusion
- **MINIMAL_AGENT_COMPLETE.md**: Implementation completion summary

### Key Data Files

- **`data/decima_all_tasks.csv`**: Complete 304 task mapping
- **`data/decima_task_mapping.csv`**: Gene-level annotations

### Source Code

- **`src/agenticcre/agents/base_agent.py`**: Agent foundation (182 lines)
- **`src/agenticcre/agents/design_agent.py`**: Design specialist (350 lines)
- **`src/agenticcre/tools/grelu_tools.py`**: Decima integration (318 lines)
- **`src/agenticcre/design/simple_loss.py`**: Loss functions (240 lines)

### External Resources

- **gReLU**: https://github.com/Genentech/gReLU
- **Decima paper**: (Ask Mathias for reference)
- **Anthropic Claude**: https://anthropic.com/claude

### Contact

- **Developer**: Yangjoon Kim
- **Model**: Mathias Voges (Decima checkpoints)
- **Repository**: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE`

---

## Appendix: Quick Reference

### Command Cheat Sheet

```bash
# Activate environment
module load anaconda data.science
conda activate sc_rapids

# Design muscle enhancer
bash scripts/design/run_muscle_design.sh

# Inspect tasks
python scripts/inspect_decima_tasks.py

# Find specific tissue
python scripts/inspection/find_muscle_tasks.py

# Check GPU
nvidia-smi

# View results
cat reports/muscle_enhancer_results.txt
```

### Python API Quick Reference

```python
# Import
from agenticcre.agents import DesignAgent
from agenticcre.design import SimpleLoss

# Initialize agent
agent = DesignAgent(organism='human')

# Create loss
loss = SimpleLoss(
    target_task_indices=[72, 60, 81],
    offtarget_task_indices=[61, 67, 74],
    lambda_offtarget=0.5
)

# Predict
preds = agent.grelu_tools.predict_activity(sequence)

# Optimize
result = agent.grelu_tools.optimize_sequence(
    start_sequence=seq,
    objective_fn=loss,
    max_iterations=20
)
```

### Task Index Quick Lookup

| Index | Tissue | Timepoint | Use Case |
|-------|--------|-----------|----------|
| 72 | Myotome | 16 hpf | Muscle target |
| 60 | Adaxial cell | 16 hpf | Muscle progenitor |
| 81 | Somite | 16 hpf | Muscle precursor |
| 61 | Brain | 16 hpf | Off-target |
| 67 | Heart | 16 hpf | Off-target |
| 74 | Neural tube | 16 hpf | Off-target |

**Full list:** `data/decima_all_tasks.csv`

---

**Last updated:** 2025-11-19
**Version:** 1.0 (Minimal Agent Complete)
**Status:** Production-ready for pilot studies

**Next major update (Priority 3.5):**
- Sophisticated loss functions
- MCTS optimization
- Multi-agent system
- Motif interpretation tools
