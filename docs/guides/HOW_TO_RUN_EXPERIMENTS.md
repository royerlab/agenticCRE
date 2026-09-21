# How to Design a Muscle Enhancer for 14-19 hpf

This guide shows you how to run the agent to design a synthetic muscle enhancer active at 14-19 hours post fertilization (hpf) in zebrafish.

---

## Quick Start

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
bash scripts/design/run_muscle_design.sh
```

**Expected runtime:** 5-10 minutes

---

## Two Approaches Available

AgenticCRE provides **two methods** for designing zebrafish regulatory sequences:

### Approach 1: gReLU (Fast, General Purpose) ⚡

```bash
bash scripts/design/run_muscle_design.sh
# or
python scripts/design/design_muscle_enhancer.py
```

**Best for:**
- Quick iterations and prototyping
- Methods paper and testing
- Exploring different target/off-target combinations

**Features:**
- Fast: ~5-10 minutes for 20 iterations
- Batch GPU processing (30-100x speedup)
- Simple task index-based filtering

### Approach 2: Zebrafish-Specific (Experimental Validation) 🔬

```bash
python scripts/design/design_muscle_enhancer_zebrafish.py
```

**Best for:**
- Experimental validation in zebrafish
- Cloning and injection experiments
- Designs with EBFP/GFP cargo sequences

**Features:**
- Full 524kb genomic context (more realistic)
- Cell type name filtering (e.g., "myotome")
- Cargo sequences included (ready for cloning)
- Slower: ~1-2 hours for 50 iterations

**See `ZEBRAFISH_DECIMA_OPTION.md` for detailed comparison.**

---

## What This Does (Approach 1: gReLU)

The script will:

1. **Load the Decima model** (Human_Decima_0 checkpoint)
2. **Identify muscle-related tasks** in the 14-19 hpf window:
   - **Primary target**: Myotome at 16 hpf (task index 72) - actual muscle tissue
   - **Secondary targets**: Somites and adaxial cells (muscle progenitors)
3. **Create a start sequence** (200 bp with TATA box)
4. **Optimize the sequence** using ISM (in silico mutagenesis) to:
   - Maximize activity in muscle tissues
   - Minimize activity in off-target tissues (brain, heart, neural tube, etc.)
5. **Save results**:
   - Designed sequence (FASTA format)
   - Detailed results with activity comparisons
   - Both saved to `reports/` directory

> **⚠️ Important:** Despite loading "Human_Decima_0", you are designing for **zebrafish**! 🐟
> The checkpoint name is misleading - it refers to pretraining on human data, but the model was
> fine-tuned on zebrafish and predicts zebrafish tissue activities. All 304 tasks are zebrafish-specific.
> See `ORGANISM_NAMING_CLARIFICATION.md` for full details.

---

## What This Does (Approach 2: Zebrafish-Specific)

The zebrafish-specific script will:

1. **Load zebrafish Decima model** with full genomic context capabilities
2. **Load 524kb genomic sequence** from chromosome 4 (GRCz11 genome)
3. **Filter tasks by cell type name** instead of indices:
   - **Target**: "myotome" at "16hpf"
   - **Background**: All other cell types at "16hpf"
4. **Add EBFP cargo sequence** (750 bp) for experimental validation
5. **Optimize with custom ISM**:
   - Places element in genomic background
   - Tests mutations one at a time (slower but more realistic)
   - Early stopping when converged
6. **Save experimental-ready outputs**:
   - Element sequence (200 bp)
   - Full construct (element + EBFP, ready for cloning)
   - Optimization history with specificity scores

**Key differences from Approach 1:**
- Uses full genomic context (not isolated sequence)
- Adds cargo for cloning (EBFP reporter gene)
- Filters by cell type name (more intuitive)
- Slower but more biologically realistic

---

## Task Mapping

Based on inspection of the Decima model, here's what the 304 tasks represent:

### Target Tissues (Muscle at 14-19 hpf)

| Tissue | Time | Task Index | Description |
|--------|------|------------|-------------|
| **Myotome** | 16 hpf | **72** | **Muscle tissue (PRIMARY TARGET)** |
| Adaxial cell | 16 hpf | 60 | Muscle progenitor cells |
| Somite | 16 hpf | 81 | Somite (gives rise to muscle) |
| Somite | 14 hpf | 58 | Somite at earlier stage |
| Paraxial mesoderm | 14 hpf | 48 | Mesoderm that forms somites |

### Off-Target Tissues (Same time window)

| Tissue | Time | Task Index | Why Off-Target |
|--------|------|------------|----------------|
| Brain | 16 hpf | 61 | Neural tissue |
| Heart | 16 hpf | 67 | Cardiac tissue |
| Neural tube | 16 hpf | 74 | Neural tissue |
| Neural crest | 16 hpf | 73 | Neural tissue |
| Notochord | 16 hpf | 75 | Axial structure |

---

## Understanding the Output

### Score Interpretation

```
Score improvement: +0.1234
  Baseline:  -0.0500
  Optimized: +0.0734
```

- **Positive score** = Good! Target activity > off-target activity
- **Score improvement** = How much the design improved over baseline
- **Higher is better**

### Activity Changes

```
Target tissue activities:
  Tissue                         Baseline   Optimized     Change
  ------------------------------------------------------------------
  myotome_16hpf                    0.1234     0.2456    +0.1222  ← GOOD: Increased
  somite_16hpf                     0.0987     0.1543    +0.0556  ← GOOD: Increased

Off-target tissue activities:
  Tissue                         Baseline   Optimized     Change
  ------------------------------------------------------------------
  brain_16hpf                      0.2345     0.1234    -0.1111  ← GOOD: Decreased
  heart_16hpf                      0.1876     0.0987    -0.0889  ← GOOD: Decreased
```

**Good design:**
- Target tissues: activity **increases** (positive change)
- Off-target tissues: activity **decreases** (negative change)

---

## Output Files

After running, check:

### 1. Designed Sequence
**Location:** `reports/muscle_enhancer_14_19hpf.fasta`

```
>muscle_enhancer_14-19hpf_myotome
ATCGATCG... (200 bp)

>start_sequence
ATCGATCG... (200 bp for comparison)
```

### 2. Detailed Results
**Location:** `reports/muscle_enhancer_results.txt`

Contains:
- Score metrics
- Activity values for all tissues
- Number of mutations
- Summary statistics

---

## Output Files (Approach 2: Zebrafish-Specific)

After running the zebrafish-specific script, check:

### 1. Designed Sequences
**Location:** `reports/zebrafish_muscle_enhancer_16hpf.fasta`

```
>zebrafish_muscle_enhancer_myotome_16hpf
ATCGATCG... (200 bp element)

>start_sequence
ATCGATCG... (200 bp baseline)

>full_construct_for_cloning
# Element (200 bp) + EBFP cargo (750 bp)
ATCGATCG... (950 bp total, ready for cloning)
```

**Key output:** The `full_construct_for_cloning` can be directly ordered as a gene block!

### 2. Detailed Results
**Location:** `reports/zebrafish_muscle_enhancer_results.txt`

Contains:
- Specificity scores (target - background)
- Target and background activity values
- Mutations applied during optimization
- Experimental validation protocol

### 3. Optimization History
**Location:** `reports/zebrafish_muscle_enhancer_opt_history.csv`

CSV with columns:
- `round`: Iteration number
- `position`: Mutation position
- `base`: New base at position
- `specificity`: Score after mutation
- `target_mean`: Target tissue activity
- `background_mean`: Background tissue activity
- `sequence`: Current sequence
- `converged`: Whether optimization converged

---

## Customization Options

### 1. Adjust Optimization Intensity

Edit `scripts/design_muscle_enhancer.py`:

```python
# Line ~180: Change max_iterations
max_iterations=20,  # Default (quick)
# Increase for better results:
max_iterations=50,  # Production
max_iterations=100, # High quality (longer runtime)
```

**Runtime:** ~0.5 min per iteration on GPU

### 2. Adjust Off-Target Penalty

Edit `scripts/design_muscle_enhancer.py`:

```python
# Line ~160: Change lambda_offtarget
lambda_offtarget=0.5  # Default (balanced)
# Increase to penalize off-targets more:
lambda_offtarget=1.0  # Strong penalty
# Decrease to focus more on target:
lambda_offtarget=0.2  # Weak penalty
```

### 3. Change Sequence Length

Edit `scripts/design_muscle_enhancer.py`:

```python
# Line ~130: Change start sequence length
start_sequence = create_start_sequence(length=200, seed=42)
# Options:
length=500,   # Longer enhancer
length=1000,  # Very long enhancer
```

**Note:** Longer sequences take longer to optimize.

### 4. Add More Target Tissues

Edit `scripts/design_muscle_enhancer.py`:

```python
# Line ~85: Modify target_indices
target_indices = primary_target_indices + secondary_target_indices

# Include paraxial mesoderm as well:
target_indices = primary_target_indices + secondary_target_indices + [
    task_indices['paraxial_mesoderm_14hpf'],
    task_indices['paraxial_mesoderm_16hpf'],
]
```

### 5. Use Natural Promoter as Start

Replace semi-random sequence with a natural promoter:

```python
# Instead of:
start_sequence = create_start_sequence(length=200, seed=42)

# Use a known muscle promoter sequence:
start_sequence = "ATCG..." # Your promoter sequence here
```

---

## Customization Options (Approach 2: Zebrafish-Specific)

### 1. Change Target Cell Type

Edit `scripts/design_muscle_enhancer_zebrafish.py`:

```python
# Line ~46-47: Change target cell type and timepoint
TARGET_CELLTYPE = "myotome"  # Default: muscle tissue
TIMEPOINT = "16hpf"          # Default: 16 hours

# Options for other cell types:
TARGET_CELLTYPE = "brain"    # Brain
TARGET_CELLTYPE = "heart"    # Heart
TARGET_CELLTYPE = "neural_tube"  # Neural tube

# Options for other timepoints:
TIMEPOINT = "14hpf"  # Earlier stage
TIMEPOINT = "19hpf"  # Later stage
TIMEPOINT = "24hpf"  # 1 day
```

To see available cell types, run the script once and check the output.

### 2. Change Genomic Location

Edit `scripts/design_muscle_enhancer_zebrafish.py`:

```python
# Line ~50-54: Change genomic insertion location
CHROMOSOME = "4"       # Chromosome
TSS_START = 29480218   # TSS position
TSS_OFFSET = 163840    # Where element is inserted (from window start)
WINDOW_SIZE = 524288   # Window size (keep as 524kb)

# Example: Different chromosome
CHROMOSOME = "1"
TSS_START = 12345678
```

### 3. Change Cargo Sequence

Edit `scripts/design_muscle_enhancer_zebrafish.py`:

```python
# Line ~63-65: Use different reporter

# Option 1: GFP instead of EBFP
GFP_seq = 'ATGGTGAGCAAGGGCGAGGAGCTGTTCACCGGGGTGGTGCCCATCCTGGTCGAGCTGGACGGC...'

# Option 2: mCherry
mCherry_seq = 'ATGGTGAGCAAGGGCGAGGAGGATAACATGGCCATCATCAAGGAGTTCATGCGCTTCAAGGTG...'

# Option 3: No cargo (design element only)
cargo_seq = ''
```

### 4. Adjust Optimization Parameters

Edit `scripts/design_muscle_enhancer_zebrafish.py`:

```python
# Line ~59-60: Optimization settings
MAX_ITERATIONS = 50              # Default
EARLY_STOPPING_PATIENCE = 10     # Default

# Faster (lower quality):
MAX_ITERATIONS = 20
EARLY_STOPPING_PATIENCE = 5

# Higher quality (slower):
MAX_ITERATIONS = 100
EARLY_STOPPING_PATIENCE = 15
```

### 5. Save Intermediate Results

The zebrafish-specific approach automatically saves:
- CSV with all iterations: `zebrafish_muscle_enhancer_opt_history.csv`
- You can plot convergence or analyze mutation patterns

---

## Troubleshooting

### Error: "Model not found"

**Problem:** Decima checkpoint path incorrect

**Solution:** Check the checkpoint path in `src/agenticcre/tools/grelu_tools.py`:
```python
checkpoint_paths = {
    'human': '/hpc/scratch/group.data.science/REDACTED-USER/...'
}
```

### Error: "CUDA out of memory"

**Problem:** GPU memory full

**Solution:** Use CPU instead:
```python
# In grelu_tools.py, force CPU:
device = 'cpu'
```

### Slow performance

**Problem:** Running on CPU

**Check:** Run `nvidia-smi` to verify GPU availability

**Solution:** Request GPU node:
```bash
srun --gres=gpu:1 --pty bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
bash scripts/design/run_muscle_design.sh
```

### Poor results (no improvement)

**Try:**
1. Increase `max_iterations` (50-100)
2. Try different `seed` for start sequence
3. Adjust `lambda_offtarget` penalty
4. Use a natural promoter instead of random sequence

---

## Troubleshooting (Approach 2: Zebrafish-Specific)

### Error: "No tasks found for myotome at 16hpf"

**Problem:** Cell type name or timepoint not recognized

**Solution:** Check available cell types:
```python
# Run this to see all available cell types
tools._load_model()
print(tools.task_df['zebrafish_anatomy_ontology_class_fine'].unique())
print(tools.task_df['timepoint'].unique())
```

Common cell type names: `'myotome'`, `'brain'`, `'heart'`, `'neural_tube'`, `'somite'`

### Error: "Genomic sequence loading failed"

**Problem:** Genome assembly not found or coordinates invalid

**Solution:** Verify:
1. Genome assembly is GRCz11 (zebrafish)
2. Chromosome format is correct ('4', not 'chr4')
3. Coordinates are within valid range

### Very slow optimization (>3 hours)

**Problem:** Sequential ISM is slow for long sequences

**Solutions:**
1. Reduce element length: `SEQUENCE_LENGTH = 150`
2. Reduce iterations: `MAX_ITERATIONS = 20`
3. Use gReLU approach for initial design, then refine with zebrafish-specific

### Checkpoint loading takes >2 minutes

**Problem:** Large checkpoint file or slow disk I/O

**Expected:** First load takes 60-90 seconds (normal)

**If slower:** Check disk quota and network mount speed

---

## Advanced: Understanding the Decima Model

### Task Structure

- **304 total tasks** = (cell type × time point) combinations
- Each prediction output is shape `(304,)` or `(304, n_bins)`
- Task indices are **fixed** - index 72 is always myotome_16hpf

### Time Points Available

```
10hpf, 12hpf, 14hpf, 16hpf, 19hpf, 24hpf, 2dpf, 3dpf, 5dpf, 10dpf
```

### Finding Tasks for Other Cell Types

Use the inspection script:
```bash
python scripts/inspection/find_muscle_tasks.py
```

Then check:
```bash
cat data/decima_all_tasks.csv
```

Look for your cell type of interest in the `zebrafish_anatomy_ontology_class_fine` column.

---

## Next Steps

### 1. Validate the Design

**Computational validation:**
- Plot activity across all 304 tasks
- Check for unexpected off-target activity
- Compare to known muscle enhancers

**Experimental validation (Approach 2 recommended):**
- Use zebrafish-specific approach to add EBFP cargo
- Extract full construct from `zebrafish_muscle_enhancer_16hpf.fasta`
- Order as gene block or synthesize
- Clone into expression vector (e.g., with gata2 promoter)
- Inject into zebrafish embryos (1-cell stage, 25-50 ng/μL)
- Image EBFP fluorescence at 14-19 hpf
- Quantify myotome-specific expression vs off-target

### 2. Iterate the Design

Based on results:
- Adjust penalties for specific off-targets
- Use designed sequence as new start sequence
- Add motif constraints (preserve/avoid specific TF sites)

### 3. Design for Multiple Time Windows

Extend to other developmental stages:
```python
# Target muscle at multiple stages
target_indices = [
    72,  # myotome_16hpf
    # Add from other timepoints...
]
```

### 4. Multi-Objective Optimization

Design enhancers that activate:
- Muscle at 14-19 hpf
- AND another cell type at different time
- This requires sophisticated loss functions (Priority 3.5)

---

## Citation

If you use this tool in your research, please cite:

```bibtex
@software{agenticcre2025,
  title={AgenticCRE: Autonomous Agent for Regulatory Sequence Design},
  author={Your Name},
  year={2025},
  url={https://github.com/yourusername/agenticCRE}
}
```

---

## Questions?

**Documentation:**
- `ZEBRAFISH_DECIMA_OPTION.md` - Detailed comparison of both approaches
- `MINIMAL_AGENT_COMPLETE.md` - System documentation
- `technical_details.md` - Comprehensive technical reference
- `ORGANISM_NAMING_CLARIFICATION.md` - Zebrafish vs human confusion explained
- `core_architecture_design.md` - Architecture details

**Support:**
- Open a GitHub issue for DanioDecima model questions: https://github.com/royerlab/agenticCRE/issues
- Open GitHub issue for bugs/feature requests

---

**Happy designing! 🧬🐟**
