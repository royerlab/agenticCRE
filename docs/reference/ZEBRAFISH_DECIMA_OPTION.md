# Zebrafish-Specific Decima Option

**Date:** 2025-11-19
**Purpose:** Alternative approach for zebrafish sequence design using full genomic context

---

## Overview

This document explains **two approaches** for designing zebrafish regulatory sequences:

1. **gReLU Approach** (original) - Fast, batched predictions, isolated sequences
2. **Zebrafish-Specific Approach** (new) - Genomic context, cargo sequences, custom ISM

Both approaches use the same Decima checkpoint (zebrafish-fine-tuned), but differ in implementation details.

---

## Comparison Table

| Feature | gReLU Approach | Zebrafish-Specific Approach |
|---------|----------------|----------------------------|
| **Implementation** | `GReLUTools` + gReLU's `evolve()` | `ZebrafishDecimaTools` + custom ISM |
| **Biological Context** | Isolated sequence only | Full 524kb genomic window |
| **Model Input** | One-hot encoded sequence | One-hot + mask indicating element |
| **Prediction** | Batch processing (fast) | Sequential processing (slower) |
| **Task Filtering** | Task indices | Cell type name + timepoint |
| **Cargo Sequences** | Not supported | EBFP/GFP for validation |
| **Loss Function** | SimpleLoss (target - λ × off-target) | Specificity (target - background) |
| **ISM Implementation** | gReLU's `evolve()` (GPU batching) | Custom loop (position-by-position) |
| **Early Stopping** | Fixed iterations | Convergence detection |
| **Speed** | ~30-100x faster | Slower but more realistic |
| **Use Case** | Quick design iterations | Experimental validation |

---

## When to Use Each Approach

### Use gReLU Approach When:

✅ You want **quick design iterations** for multiple sequences
✅ You're exploring different target/off-target combinations
✅ Speed is critical (methods paper, prototype testing)
✅ You don't need explicit genomic insertion coordinates
✅ You're designing short regulatory elements (100-300 bp)

**Script:** `scripts/design_muscle_enhancer.py`

### Use Zebrafish-Specific Approach When:

✅ You're preparing for **experimental validation** (injection, imaging)
✅ You need to know exact genomic insertion location
✅ You want to add cargo sequences (EBFP, GFP) for cloning
✅ You need more biologically realistic context (genomic background)
✅ You're designing complete constructs (element + reporter)

**Script:** `scripts/design_muscle_enhancer_zebrafish.py`

---

## Approach 1: gReLU (Fast Design)

### Quick Start

```bash
# Run the gReLU approach
python scripts/design/design_muscle_enhancer.py
```

### Code Example

```python
from agenticcre.agents import DesignAgent
from agenticcre.design import SimpleLoss

# Initialize agent (loads zebrafish model)
agent = DesignAgent(
    organism='human',  # Checkpoint selector (zebrafish-fine-tuned)
    model='claude-sonnet-4'
)

# Create loss function with task indices
loss_fn = SimpleLoss(
    target_task_indices=[72, 60, 81],  # Myotome, adaxial, somite
    offtarget_task_indices=[61, 67, 74, 73, 75],  # Brain, heart, neural
    lambda_offtarget=0.5
)

# Predict baseline
start_sequence = create_start_sequence(length=200)
baseline_predictions = agent.grelu_tools.predict_activity(start_sequence)
baseline_score = loss_fn(baseline_predictions)

# Optimize with ISM
result = agent.grelu_tools.optimize_sequence(
    start_sequence=start_sequence,
    objective_fn=loss_fn,
    max_iterations=20,
    verbose=True
)

print(f"Designed: {result['best_sequence']}")
print(f"Score improvement: {result['best_score'] - baseline_score:.4f}")
```

### How It Works

1. **Model Loading:** Uses gReLU's LightningModel wrapper
2. **Prediction:** Batches all 600 ISM variants (200 positions × 3 alternatives)
3. **GPU Acceleration:** Processes batch in parallel (~100x speedup)
4. **Selection:** Returns sequence with highest objective score
5. **Output:** Designed sequence + optimization history

**Key Files:**
- `src/agenticcre/tools/grelu_tools.py` - GReLUTools class
- `src/agenticcre/design/simple_loss.py` - SimpleLoss class
- `scripts/design_muscle_enhancer.py` - Demo script

---

## Approach 2: Zebrafish-Specific (Experimental Validation)

### Quick Start

```bash
# Run the zebrafish-specific approach
python scripts/design/design_muscle_enhancer_zebrafish.py
```

### Code Example

```python
from agenticcre.tools.zebrafish_decima_tools import ZebrafishDecimaTools

# EBFP cargo sequence for experimental validation
EBFP_seq = 'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCC...'  # 750 bp

# Initialize zebrafish tools with genomic coordinates
tools = ZebrafishDecimaTools(
    checkpoint_dir='/path/to/experiment',
    genome='GRCz11',
    tss_location=('4', 29480218),  # Chromosome, TSS position
    window_size=524288,  # 524kb window
    tss_offset=163840,  # Where element will be inserted
    device='cuda'
)

# Create start sequence
start_sequence = create_start_sequence(length=200)

# Predict baseline with genomic context
baseline_predictions = tools.predict_activity(
    element_sequence=start_sequence,
    cargo_seq=EBFP_seq
)

# Filter tasks by cell type name
target_tasks, background_tasks = tools.filter_celltypes(
    target_celltype='myotome',
    timepoint='16hpf'
)

baseline_target_mean = baseline_predictions[target_tasks.index].mean()
baseline_background_mean = baseline_predictions[background_tasks.index].mean()
baseline_specificity = baseline_target_mean - baseline_background_mean

# Optimize with custom ISM
result = tools.optimize_sequence(
    start_sequence=start_sequence,
    target_celltype='myotome',
    timepoint='16hpf',
    cargo_seq=EBFP_seq,
    max_iterations=50,
    early_stopping_patience=10,
    verbose=True
)

print(f"Designed: {result['best_sequence']}")
print(f"Specificity: {result['best_score']:.4f}")
print(f"Full construct: {result['best_sequence']}{EBFP_seq}")
```

### How It Works

1. **Genomic Context:** Loads full 524kb sequence from GRCz11 genome
2. **Element Placement:** Inserts designed element + cargo at tss_offset
3. **Mask Creation:** Binary mask indicates element location
4. **Model Input:** Concatenates [one-hot sequence, mask] → (5, 524288)
5. **Custom ISM:** Tests one mutation at a time (position-by-position)
6. **Specificity:** target_mean - background_mean (no lambda weighting)
7. **Early Stopping:** Converges when improvement < threshold
8. **Output:** Element + cargo ready for cloning

**Key Files:**
- `src/agenticcre/tools/zebrafish_decima_tools.py` - ZebrafishDecimaTools class
- `src/agenticcre/design/zebrafish_loss.py` - ZebrafishSpecificityLoss class
- `scripts/design_muscle_enhancer_zebrafish.py` - Demo script

---

## Technical Differences

### 1. Biological Context

**gReLU Approach:**
```python
# Isolated sequence
input = one_hot_encode(sequence)  # (4, 200)
predictions = model(input)  # (304,)
```

**Zebrafish-Specific:**
```python
# Full genomic context
genomic_seq = genome['chr4'][29316378:29840666]  # 524kb
full_seq = genomic_seq[:163840] + element + cargo + genomic_seq[163840+len(element+cargo):]
mask = create_mask(element_location)  # (1, 524288)
input = concat(one_hot_encode(full_seq), mask)  # (5, 524288)
predictions = model(input)  # (304,)
```

### 2. ISM Implementation

**gReLU Approach (Batched):**
```python
# Generate all variants at once
variants = []
for pos in range(len(seq)):
    for base in ['A', 'T', 'G', 'C']:
        variants.append(mutate(seq, pos, base))  # ~600 variants

# Batch predict (GPU parallel)
all_predictions = model.predict_on_dataset(variants)  # Fast!

# Select best
best_idx = objective_fn(all_predictions).argmax()
best_seq = variants[best_idx]
```

**Zebrafish-Specific (Sequential):**
```python
# Test one mutation at a time
current_seq = start_sequence
for iteration in range(max_iterations):
    best_mutation = None
    best_specificity = -inf

    for pos in range(len(seq)):
        for base in ['A', 'T', 'G', 'C']:
            # Predict with genomic context
            mutated = mutate(current_seq, pos, base)
            pred = model(place_in_genome(mutated + cargo))  # Slow

            specificity = target_mean(pred) - background_mean(pred)
            if specificity > best_specificity:
                best_mutation = (pos, base)
                best_specificity = specificity

    current_seq = apply_mutation(current_seq, best_mutation)

    # Check convergence
    if not improving:
        break
```

### 3. Task Filtering

**gReLU Approach:**
```python
# Use pre-defined task indices
target_indices = [72, 60, 81]  # Myotome, adaxial, somite
offtarget_indices = [61, 67, 74, 73, 75]  # Brain, heart, neural

target_mean = predictions[target_indices].mean()
offtarget_mean = predictions[offtarget_indices].mean()
score = target_mean - lambda_offtarget * offtarget_mean
```

**Zebrafish-Specific:**
```python
# Filter by cell type name + timepoint
target_tasks = task_df[
    (task_df['zebrafish_anatomy_ontology_class_fine'] == 'myotome') &
    (task_df['timepoint'] == '16hpf')
]

background_tasks = task_df[
    (task_df['zebrafish_anatomy_ontology_class_fine'] != 'myotome') &
    (task_df['timepoint'] == '16hpf')
]

target_mean = predictions[target_tasks.index].mean()
background_mean = predictions[background_tasks.index].mean()
specificity = target_mean - background_mean
```

### 4. Cargo Sequences

**gReLU Approach:**
- No cargo sequence support
- Designs only the regulatory element
- Output: Element sequence (e.g., 200 bp)

**Zebrafish-Specific:**
- Adds cargo after element
- Common cargos: EBFP (750 bp), GFP (720 bp), mCherry (711 bp)
- Output: Full construct (element + cargo)
- Ready for cloning into expression vector

**Example cargo:**
```python
# EBFP (enhanced blue fluorescent protein)
EBFP_seq = (
    'ATGGCTAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGC'
    'GACGTAAACGGCCACAAGTTCAGCGTGTCCGGCGAGGGCGAGGGCGATGCCACCTACGGCAAG'
    # ... (750 bp total)
)

# Full construct for cloning
full_construct = designed_element + EBFP_seq
print(f"Total length: {len(full_construct)} bp")
# Output: Total length: 950 bp (200 bp element + 750 bp EBFP)
```

---

## Performance Comparison

### Speed Test: 200 bp Element, 20 Iterations

| Metric | gReLU Approach | Zebrafish-Specific |
|--------|----------------|-------------------|
| Model loading | ~30 seconds | ~60 seconds |
| Single prediction | ~0.1 seconds | ~0.5 seconds |
| ISM iteration (600 variants) | ~3 seconds | ~5 minutes |
| Total time (20 iterations) | ~1-2 minutes | ~1.5 hours |
| **Speedup** | **~45x faster** | Baseline |

**Why is gReLU faster?**
1. Batch prediction: All 600 variants predicted in parallel
2. GPU optimization: gReLU's efficient batching
3. No genomic sequence loading: Works with isolated sequences

**Why is zebrafish-specific slower?**
1. Sequential prediction: One variant at a time
2. Larger input: 524kb genomic context vs 200 bp element
3. Mask computation: Additional processing step

---

## Experimental Validation Workflow

### Using Zebrafish-Specific Approach

**1. Design element with cargo:**
```bash
python scripts/design/design_muscle_enhancer_zebrafish.py
```

**Output files:**
- `zebrafish_muscle_enhancer_16hpf.fasta` - Sequences
- `zebrafish_muscle_enhancer_results.txt` - Detailed results
- `zebrafish_muscle_enhancer_opt_history.csv` - Iteration history

**2. Extract full construct:**
```bash
# From FASTA file
grep -A1 "full_construct_for_cloning" reports/zebrafish_muscle_enhancer_16hpf.fasta
```

**3. Clone into expression vector:**
```
5' - [ Promoter ] - [ Designed Element ] - [ EBFP Cargo ] - [ Terminator ] - 3'
     (e.g., gata2)   (200 bp)             (750 bp)         (e.g., SV40 polyA)
```

**4. Inject into zebrafish embryos:**
- Stage: 1-cell stage
- Concentration: 25-50 ng/μL plasmid
- Volume: 1-2 nL per embryo

**5. Image at target timepoint:**
- Timepoint: 14-19 hpf (depends on design target)
- Fluorescence: Blue channel (EBFP)
- Expected: Myotome-specific expression

**6. Quantify specificity:**
- Myotome signal: High
- Off-target signal (brain, heart): Low
- Specificity = myotome_mean - off_target_mean

---

## File Structure

### gReLU Approach Files

```
agenticCRE/
├── src/agenticcre/
│   ├── tools/
│   │   └── grelu_tools.py          # GReLUTools class
│   ├── design/
│   │   └── simple_loss.py          # SimpleLoss class
│   └── agents/
│       └── design_agent.py         # DesignAgent class
├── scripts/
│   └── design_muscle_enhancer.py   # Demo script
└── reports/
    ├── muscle_enhancer_16hpf.fasta
    └── muscle_enhancer_opt_history.csv
```

### Zebrafish-Specific Files

```
agenticCRE/
├── src/agenticcre/
│   ├── tools/
│   │   └── zebrafish_decima_tools.py   # ZebrafishDecimaTools class
│   └── design/
│       └── zebrafish_loss.py           # ZebrafishSpecificityLoss class
├── scripts/
│   └── design_muscle_enhancer_zebrafish.py  # Demo script
└── reports/
    ├── zebrafish_muscle_enhancer_16hpf.fasta
    ├── zebrafish_muscle_enhancer_results.txt
    └── zebrafish_muscle_enhancer_opt_history.csv
```

---

## Configuration Examples

### gReLU Approach Configuration

```python
# Design parameters
SEQUENCE_LENGTH = 200
MAX_ITERATIONS = 20
LAMBDA_OFFTARGET = 0.5

# Task selection (manual indices)
TARGET_TASKS = [72, 60, 81]  # Myotome, adaxial, somite
OFFTARGET_TASKS = [61, 67, 74, 73, 75]  # Brain, heart, neural

# No genomic coordinates needed
```

### Zebrafish-Specific Configuration

```python
# Checkpoint directory
CHECKPOINT_DIR = "/hpc/scratch/group.data.science/REDACTED-USER/zebrahub-decima/experiments/..."

# Genomic location
CHROMOSOME = "4"
TSS_START = 29480218
TSS_OFFSET = 163840  # Where element will be inserted
WINDOW_SIZE = 524288  # 524kb

# Task selection (by name)
TARGET_CELLTYPE = "myotome"
TIMEPOINT = "16hpf"

# Design parameters
SEQUENCE_LENGTH = 200
MAX_ITERATIONS = 50
EARLY_STOPPING_PATIENCE = 10

# Cargo sequence
EBFP_seq = 'ATGGCTAGCAAGGGC...'  # 750 bp
```

---

## Common Issues & Solutions

### Issue 1: gReLU Approach Fails to Load Model

**Error:**
```
FileNotFoundError: /hpc/scratch/.../Human_Decima_0/.../last.ckpt not found
```

**Solution:**
Check checkpoint path in `grelu_tools.py:50`:
```python
checkpoint_paths = {
    'human': '/hpc/scratch/.../Human_Decima_0/.../last.ckpt',
}
```

### Issue 2: Zebrafish-Specific Approach Slow

**Problem:** Takes >2 hours for 50 iterations

**Solutions:**
1. Reduce iterations: `max_iterations=20`
2. Increase early stopping patience: `early_stopping_patience=5`
3. Use smaller element: `SEQUENCE_LENGTH=150`
4. Skip cargo during optimization, add later

### Issue 3: No Target Tasks Found

**Error:**
```
ValueError: No tasks found for myotome at 16hpf
```

**Solution:**
Check available cell types:
```python
tools._load_model()
print(tools.task_df['zebrafish_anatomy_ontology_class_fine'].unique())
print(tools.task_df['timepoint'].unique())
```

---

## Future Improvements

### Possible Enhancements:

1. **Hybrid Approach:**
   - Use gReLU for initial design (fast)
   - Refine with zebrafish-specific (context-aware)

2. **Batch Genomic Context:**
   - Modify zebrafish-specific to support batching
   - Maintain context while gaining speed

3. **Multi-Cargo Support:**
   - Design elements compatible with multiple reporters
   - Test GFP, mCherry, EBFP simultaneously

4. **DesignAgent Integration:**
   - Add zebrafish tools to DesignAgent
   - Support both approaches via single interface

---

## Summary

### Quick Reference

**For rapid prototyping and methods paper:**
→ Use **gReLU approach** (`design_muscle_enhancer.py`)

**For experimental validation and wet lab:**
→ Use **zebrafish-specific approach** (`design_muscle_enhancer_zebrafish.py`)

### Key Takeaways

1. **Both use same Decima checkpoint** (zebrafish-fine-tuned)
2. **gReLU is ~45x faster** but lacks genomic context
3. **Zebrafish-specific adds realism** for experimental work
4. **Cargo sequences** (EBFP, GFP) enable cloning and validation
5. **Cell type name filtering** more intuitive than task indices

---

## References

- **gReLU Documentation:** https://github.com/Genentech/gReLU
- **Decima Paper:** (preprint/paper link if available)
- **Zebrafish Genome:** GRCz11 (Ensembl)
- **Colleague's Scripts:** `/hpc/projects/data.science/yangjoon.kim/step/decima-applications-main/notebooks/9_design/`

---

**Questions? See:**
- `technical_details.md` - Comprehensive technical reference
- `HOW_TO_RUN_MUSCLE_DESIGN.md` - Step-by-step guide
- `ORGANISM_NAMING_CLARIFICATION.md` - Zebrafish vs human confusion

---

**Last Updated:** 2025-11-19
**Authors:** AgenticCRE Team
