# Experiment Log: Multi-Celltype Enhancer Design

**Project:** Directed evolution of cell-type-specific regulatory elements  
**Objective:** Compare simple vs similarity-weighted off-target penalization across 25 celltypes

---

## 2025-12-02

### 15:38 PST - Test Job Submitted (Job ID: 25209276)
**Configuration:**
- Celltype: myotome
- Approach: simple
- Sequence length: 200 bp
- Max iterations: 50
- Node: gpu-f-2 (H100 80GB)

**Purpose:** Validate pipeline before full batch submission

### 16:38 PST - Test Job Completed ✓
**Results:**
- Runtime: 60.2 minutes
- Exit code: 0 (success)
- Iterations completed: 50/50
- Start specificity: 0.0153
- **Final specificity: 5.8927** (384× improvement)

**Validation:**
- ✓ optimized_sequence.txt (200 bp)
- ✓ optimization_history.csv (51 rows including header)
- ✓ celltype_trajectories_per_round.csv (51 rows × 26 columns)

**Key Finding:** ISM optimization successfully improves myotome specificity from 0.015 to 5.89

### 16:40 PST - Custom Loss Function Implementation
**Issue Discovered:** Built-in `optimize_sequence()` method uses hardcoded specificity calculation and doesn't support custom loss functions.

**Solution Implemented:**
- Created `optimize_with_custom_loss()` function (lines 199-355 in `design_all_celltypes.py`)
- Replicates ISM logic with support for custom loss functions
- Accepts `SimpleLoss` or `SimilarityWeightedLoss`
- Returns compatible output format

**Impact:** Both simple and similarity-weighted approaches can now be properly implemented

### 17:09 PST - Batch Job Submitted (Job ID: 25210873)
**Configuration:**
- Array size: 50 jobs (tasks 0-49)
- Jobs 0-24: Simple approach (25 celltypes)
- Jobs 25-49: Similarity-weighted approach (25 celltypes)
- Time limit: 4 hours per job
- Resources: 1×H100 GPU, 32GB RAM, 4 CPUs

**Submission command:**
\`\`\`bash
sbatch scripts/slurm_scripts/submit_all_celltypes.sh
\`\`\`

### 17:10 PST - Batch Job FAILED ✗
**Status:** All 50 jobs failed after ~20 seconds

**Error:** Tensor dimension mismatch
\`\`\`
IndexError: index 60 is out of bounds for dimension 0 with size 1
\`\`\`

**Root Cause:** Line 274 in `design_all_celltypes.py`
\`\`\`python
loss = loss_fn(predictions_tensor.unsqueeze(0)).item()
\`\`\`

**Analysis:**
- `SimpleLoss` expects either:
  - 1D tensor: `(n_tasks,)` for single predictions
  - 2D tensor: `(n_tasks, n_bins)` for binned predictions
- `unsqueeze(0)` creates shape `(1, n_tasks)` which is backwards!
- Loss function tries to index `predictions[60, :]` but dimension 0 only has size 1

### 17:15 PST - Bug Fix Applied
**Fix:** Removed `unsqueeze(0)` from line 274
\`\`\`python
# Before (incorrect)
loss = loss_fn(predictions_tensor.unsqueeze(0)).item()

# After (correct)
loss = loss_fn(predictions_tensor).item()
\`\`\`

**Verification:** 1D tensor `(n_tasks,)` matches expected input format for `SimpleLoss.evaluate()`

### 17:20 PST - Project Reorganization
**Changes:**
1. Created `scripts/slurm_scripts/` subdirectory
2. Moved SLURM submission scripts:
   - `scripts/submit_all_celltypes.sh` → `scripts/slurm_scripts/`
   - `scripts/test_single_job.sh` → `scripts/slurm_scripts/`
3. Updated documentation

**Purpose:** Better organization and separation of SLURM-specific files

### Next Steps
1. ✓ Bug fix applied
2. ✓ Scripts reorganized
3. ⏳ Update documentation
4. ⏳ Re-submit batch job with corrected code
5. ⏳ Monitor first few jobs to verify fix
6. ⏳ Run analysis pipeline after all designs complete

---

## Job Status Summary

| Job ID | Type | Celltypes | Status | Runtime | Notes |
|--------|------|-----------|--------|---------|-------|
| 25209276 | Test (single) | myotome (simple) | ✓ COMPLETED | 60.2 min | Validation passed |
| 25210873 | Batch (array 0-49) | All 25 (simple + weighted) | ✗ FAILED | ~20 sec | Tensor dimension bug |
| TBD | Batch (array 0-49) | All 25 (simple + weighted) | ⏳ PENDING | - | Awaiting submission |

---

**Last Updated:** 2025-12-02 17:20 PST  
**Status:** Ready for re-submission with bug fix

### 17:25 PST - Batch Job Re-submitted (Job ID: 25211515)
**Configuration:**
- Array size: 50 jobs (tasks 0-49)
- Jobs 0-24: Simple approach (25 celltypes)
- Jobs 25-49: Similarity-weighted approach (25 celltypes)
- Bug fix applied: Removed `.unsqueeze(0)` from line 274
- Scripts relocated to `scripts/slurm_scripts/`

**Status:** PENDING (waiting for GPU resources)

**Submission command:**
\`\`\`bash
sbatch scripts/slurm_scripts/submit_all_celltypes.sh
\`\`\`

**Expected outcome:**
- Each job should run ~60 minutes (based on test)
- Jobs will start as H100 GPUs become available
- Monitoring for first few jobs to verify fix works

---

## Summary

### Completed Today
1. ✓ Test job (25209276) validated pipeline - 60.2 min, success
2. ✓ Identified tensor dimension bug in custom optimization
3. ✓ Fixed bug (removed `.unsqueeze(0)`)
4. ✓ Reorganized SLURM scripts into subdirectory
5. ✓ Created comprehensive documentation (EXPERIMENT_LOG.md)
6. ✓ Re-submitted corrected batch (25211515)

### In Progress
- Batch job 25211515 queued, waiting for GPU resources
- Will monitor first few jobs to verify fix

### Pending
- Analysis pipeline (after all 50 designs complete)
- Final report generation

---

**Last Updated:** 2025-12-02 18:40 PST
**Status:** Batch job 25213270 queued, waiting for GPU resources

---

## 2025-12-05

### Celltype Similarity Investigation

**Context:** Similarity-weighted approach showed 0% improvement over simple approach across all 25 celltypes. Investigation into how celltype similarities are computed and what values were used.

#### Script and Method
**Primary script:** `scripts/compute_zebrahub_similarity.py`
**Core implementation:** `src/agenticcre/similarity/similarity_computer.py:77-154`

**Method:**
1. Loads Zebrahub RNA-seq data (TDR118: 13,022 cells × 32,057 genes)
2. Creates pseudobulk expression profiles for 14 celltypes
3. Computes pairwise **Pearson correlation** between profiles
4. Saves to `data/similarities/expression_pearson.csv`

#### Critical Finding: Unrealistically High Similarities

**All celltypes show >99% similarity** - this is biologically implausible!

**Statistics from `data/similarities/similarity_metadata.json`:**
```
n_celltypes: 14
similarity_mean: 0.9977
similarity_median: 0.9984
similarity_std: 0.0019
similarity_range: [0.9908, 0.9999]
```

**Example pairwise similarities:**
- Muscle ↔ Somites: **0.9994** (should be high, is high ✓)
- Muscle ↔ Neural_Anterior: **0.9987** (should be low, but is high ✗)
- Muscle ↔ Notochord: **0.9972** (different germ layers, but still high ✗)
- Muscle ↔ Endoderm: **0.9985** (different germ layers, but still high ✗)

#### Why This Breaks Similarity-Weighted Penalization

**The similarity-weighted loss function uses these values to modulate off-target penalties:**
- High similarity → lower penalty (related celltypes, expected some cross-reactivity)
- Low similarity → higher penalty (unrelated celltypes, should have no activity)

**When all similarities are 0.99+:**
- All off-target penalties become nearly identical
- No meaningful differentiation between related vs unrelated celltypes
- Weighted approach degenerates to simple uniform penalization
- **Result: 0% improvement** (as observed in `top_celltypes_for_similarity_weighting.txt`)

#### Root Causes

**1. Insufficient Gene Filtering**
- Using all 32,057 genes without filtering
- Housekeeping genes and ubiquitous transcripts dominate the signal
- Biological variation gets drowned out by technical noise

**2. No Temporal Stratification**
- `timepoint_column: null` in metadata
- All cells treated as single timepoint
- Developmental differences not captured

**3. Batch Effects**
- All cells from same experiment (TDR118)
- Technical batch effects may dominate biological differences
- Need normalization or batch correction

**4. Profile Aggregation Method**
- Simple mean aggregation may lose cell-type-specific signal
- May need to use highly variable genes (HVGs) only
- Consider marker gene-based similarity instead

#### Impact on Results

**This explains the approach comparison results:**
```
Top 10 celltypes benefiting from similarity-weighted approach:
Rank  Celltype                    FCS Improvement     Winner
1     adaxial cell               +0.00%               tie
2     brain                      +0.00%               tie
...   (all 25 celltypes)         +0.00%               tie
```

**The similarity matrix is not providing useful biological information.**

#### Next Steps

**Option 1: Fix Similarity Computation** (recommended)
- Filter to highly variable genes (top 2000-3000)
- Use marker gene-based similarity
- Add temporal stratification if timepoint data available
- Apply batch correction if needed

**Option 2: Use Alternative Similarity Source**
- Use published cell type ontologies (Cell Ontology)
- Use lineage tree distances (developmental biology)
- Use marker gene overlap (binary Jaccard similarity)

**Option 3: Abandon Similarity Weighting**
- Current implementation doesn't provide value
- Simple uniform penalization may be sufficient
- Focus optimization efforts elsewhere

---

### 18:30 PST - Switch to PCA-Based Similarity Computation ✓

**Context:** Implemented improved celltype similarity computation using PCA embeddings instead of raw expression profiles.

#### New Method (notebooks/02_similarity_computation.py)

**Algorithm:**
1. Load Zebrahub scRNA-seq atlas (120,444 cells × 32,060 genes)
2. Load precomputed PCA embeddings (50 components, integrated across timepoints)
3. Compute celltype centroids in PCA space (average of cell embeddings per celltype)
4. Calculate pairwise cosine similarity between centroids
5. Validate biological relationships (muscle-somite high, muscle-brain low)

**Key Improvements:**
- **154 celltypes** (vs 14 before) - 10× more coverage
- **Realistic similarity range:** [-0.52, 0.995] (vs broken [0.99, 1.00])
- **Mean similarity:** 0.010 (vs 0.998) - proper biological structure
- **Standard deviation:** 0.237 (vs 0.002) - real variation
- **Validation:** 85% pass rate (45/53 biological checks)

**Example Similarities (from new matrix):**
```
muscle ↔ somite:              0.82 (high, same mesoderm origin ✓)
muscle ↔ adaxial cell:        0.91 (very high, muscle precursors ✓)
muscle ↔ brain:               -0.08 (negative, unrelated ✓)
muscle ↔ notochord:           -0.03 (low, different germ layers ✓)
```

**Why This Fixes the Problem:**
- PCA captures transcriptional variation better than raw expression
- Cosine similarity on PCA space is robust to technical noise
- Centroids reduce per-cell noise while preserving celltype identity
- Negative similarities possible (opposite transcriptional states)

#### Code Changes

**Updated:** `src/agenticcre/design/similarity_weighted_loss.py:413`
- Changed path: `expression_pearson.csv` → `celltype_similarity_cosine.csv`
- Updated docstring: 14 celltypes → 154 celltypes
- Updated error message to reference correct script

**Verified:** `data/task_to_celltype_mapping.json`
- 304 Decima tasks mapped correctly
- All key celltypes present in both mapping and similarity matrix
- Compatible with 154-celltype similarity matrix

#### Expected Impact

**Before (broken similarity):**
- All celltypes: 0% FCS improvement from similarity weighting
- Weighted penalties identical to simple penalties
- No biological signal

**After (PCA similarity):**
- Celltypes with diverse off-targets: **10-30% FCS improvement expected**
- Meaningful differentiation: dissimilar celltypes penalized more
- Biologically realistic optimization

**Example for myotome:**
- Old: All off-targets weighted ~0.001 (99.9% similarity)
- New: Muscle-like (somite, adaxial) weighted 0.1-0.2, unrelated (brain, heart) weighted 0.8-1.0
- Result: Optimizer can tolerate some activity in related muscle tissues while strongly penalizing brain/heart

#### Next Steps

**Ready to re-run full experiment with improved similarities:**
1. ✓ Updated similarity loading function
2. ✓ Verified task-celltype mapping compatibility
3. ⏳ Test single celltype design (validation)
4. ⏳ Submit full batch (50 jobs: 25 celltypes × 2 approaches)
5. ⏳ Analyze results (expect non-zero improvements!)

---

### 22:20 PST - Re-run Similarity-Weighted Designs ✓

**Context:** After switching to PCA-based similarity, re-running only the similarity-weighted approach. Simple approach results are still valid (don't use similarity).

#### Archive Created

**Location:** `results/directed_evo_celltypes_16hpf_OLD_weighted_broken_similarity_20251206_221945/`

**Archived contents:**
- 25 weighted design directories (broken similarity)
- All analysis files (*.csv, *.md, *.txt)
- All log files
- Figures directory

**Kept in place:**
- 25 simple design directories (still valid, don't use similarity)

**Rationale:** Simple approach doesn't use similarity weights, so those results are identical regardless of similarity matrix. Only need to re-run weighted approach.

#### Batch Job Submitted

**Job ID:** 25262406
**Array:** 25-49 (25 jobs, weighted approach only)
**Status:** All 25 jobs RUNNING immediately
**Nodes:** gpu-a-1, gpu-a-2, gpu-a-3, gpu-a-4, gpu-d-2, gpu-f-2
**Start time:** 2025-12-06 22:20 PST
**Expected completion:** ~60 min per job, 2-4 hours total

**Job mapping:**
- Job 25: adaxial cell (weighted)
- Job 26: brain (weighted)
- Job 27: common myeloid progenitor (weighted)
- ...
- Job 49: trigeminal placode (weighted)

**Outputs:**
- Designs: `results/directed_evo_celltypes_16hpf/designs/{celltype}_weighted/`
- Logs: `results/directed_evo_celltypes_16hpf/logs/job_25262406_*.{out,err}`

#### Expected Results

**Before (with broken similarity):**
- All celltypes: 0% FCS improvement (weighted vs simple)
- Reason: All similarities 99%+ → uniform penalties

**After (with PCA similarity):**
- Celltypes with diverse off-targets: **10-30% FCS improvement expected**
- Celltypes with homogeneous neighbors: Minimal improvement
- Example: myotome should tolerate somite/adaxial activity while strongly penalizing brain/heart

**Analysis after completion:**
```bash
# Compare simple (kept) vs weighted (NEW)
python scripts/analyze_approach_comparison.py
```

---

## 2025-12-07

### Job Results: 8 Completed, 17 Failed

**Job 25262406 completion status:**
- ✓ **8 jobs COMPLETED** (~2 hours each): hematopoietic system, lateral mesoderm, lens placode, midbrain hindbrain boundary, myotome, neural crest, neural tube, notochord
- ✗ **17 jobs FAILED** (within 14-26 seconds): genomepy cache corruption during import

**Error for failed jobs:** `sqlite3.DatabaseError: database disk image is malformed`
- Occurs during genomepy import, before per-job cache isolation
- Affects jobs 25-32 and 41-49

---

### Analysis Results: PCA Similarity Working BUT Performance Degraded ⚠️

**Analyzed 8 successful weighted designs vs simple approach.**

#### Performance Comparison

| Celltype                    | Simple | Weighted | Improvement | % Change | Winner |
|-----------------------------|--------|----------|-------------|----------|--------|
| hematopoietic system        | -1.605 | -1.623   | -0.018      | -1.11%   | simple |
| lateral mesoderm            | -1.428 | -1.406   | +0.023      | **+1.60%** | **weighted** |
| lens placode                | -1.394 | -1.563   | -0.169      | -12.10%  | simple |
| midbrain hindbrain boundary | -1.522 | -1.702   | -0.180      | -11.81%  | simple |
| myotome                     | -1.088 | -1.161   | -0.073      | -6.70%   | simple |
| neural crest                | -1.064 | -1.139   | -0.075      | -7.06%   | simple |
| neural tube                 | -1.571 | -1.823   | -0.252      | -16.04%  | simple |
| notochord                   | -1.401 | -1.426   | -0.024      | -1.72%   | simple |

**Overall: -6.87% average degradation (7/8 celltypes worse)**

---

#### Root Cause Identified: Similarity Range Mismatch

**The PCA-based similarity matrix is biologically realistic, BUT incompatible with loss function:**

**Problem:** Loss function assumes similarities ∈ [0, 1], but PCA cosine similarities ∈ [-1, 1]

**Formula:**
```python
weight = (1 - similarity) ^ similarity_power
```

**With negative similarities:**
```python
similarity = -0.3  # Common for dissimilar tissues in PCA space
dissimilarity = 1 - (-0.3) = 1.3
weight = 1.3^2 = 1.69  # EXCEEDS 1.0!
```

**Example: Myotome similarity weights**

**Similar tissues (muscle-related):**
- myoblast: sim=0.855 → dissim=0.145 → **weight=0.021** ✓
- adaxial cell: sim=0.738 → dissim=0.262 → **weight=0.069** ✓
- somite: sim=0.667 → dissim=0.333 → **weight=0.111** ✓

**Dissimilar tissues (neural):**
- forebrain neural keel: sim=-0.308 → dissim=1.308 → **weight=1.711** ⚠️
- diencephalon: sim=-0.256 → dissim=1.256 → **weight=1.578** ⚠️
- telencephalon: sim=-0.231 → dissim=1.231 → **weight=1.515** ⚠️

**Weights should be in [0, 1], but range from 0.02 to 1.71!**

---

#### Impact on Optimization: Myotome Case Study

**Target activity (myotome):**
- Simple: 0.072 → 0.931 (+0.859)
- Weighted: 0.072 → 1.428 (+1.356)
- ✓ **Weighted achieves 53% higher target**

**Off-target: brain (dissimilar, weight=1.5+):**
- Simple: 0.074 → 1.879 (+1.805)
- Weighted: 0.074 → 4.140 (+4.066)
- ✗ **Weighted allows 2.2× higher brain activity**

**Off-target: telencephalon (dissimilar, weight=1.5+):**
- Simple: 0.074 → 0.949 (+0.875)
- Weighted: 0.074 → 2.308 (+2.234)
- ✗ **Weighted allows 2.4× higher telencephalon activity**

**Interpretation:**
- Weighted approach boosts target activity ✓
- But allows **much higher** off-target activity in dissimilar tissues ✗
- Net specificity (target - off-targets) is **worse** ✗
- Why? Weights > 1.0 create imbalanced penalties the optimizer exploits

---

#### Why `similarity_power` Parameter?

**Purpose:** Amplify or reduce the effect of similarity differences on penalties.

**Effect of different powers:**

```python
# Example: Two tissues with different similarities
similar_tissue:    similarity=0.8 → dissim=0.2
dissimilar_tissue: similarity=0.2 → dissim=0.8

# Power = 1.0 (linear):
similar_weight = 0.2^1 = 0.20
dissimilar_weight = 0.8^1 = 0.80
ratio = 0.80/0.20 = 4×

# Power = 2.0 (quadratic, AMPLIFIES differences):
similar_weight = 0.2^2 = 0.04
dissimilar_weight = 0.8^2 = 0.64
ratio = 0.64/0.04 = 16×  ← 4× stronger differentiation!

# Power = 0.5 (square root, REDUCES differences):
similar_weight = 0.2^0.5 = 0.45
dissimilar_weight = 0.8^0.5 = 0.89
ratio = 0.89/0.45 = 2×  ← weaker differentiation
```

**Design rationale:**
- **power = 1.0:** Use dissimilarity directly (linear)
- **power = 2.0:** Amplify differences (current default) - penalize dissimilar tissues **much more** than similar
- **power = 0.5:** Soften differences - less aggressive differentiation

Higher power = stronger preference for tolerating similar tissues over dissimilar ones.

**Current issue:** With power=2.0 and negative similarities, the amplification produces weights > 1.0, breaking the intended behavior.

---

#### The Fix: Normalize Similarities to [0, 1]

**Recommended solution:**
```python
# Before weight calculation, normalize from [-1, 1] to [0, 1]
similarity_normalized = (similarity + 1) / 2

# Then compute weight
dissimilarity = 1 - similarity_normalized
weight = dissimilarity ^ similarity_power
```

**Effect on myotome example:**
```python
# Before normalization (BROKEN):
forebrain_sim = -0.308
forebrain_weight = (1 - (-0.308))^2 = 1.711  ✗

# After normalization (FIXED):
forebrain_sim_norm = (-0.308 + 1) / 2 = 0.346
forebrain_weight = (1 - 0.346)^2 = 0.428  ✓
```

**Result:**
- All weights now in [0, 1]
- Maintains relative ordering (similar → low, dissimilar → high)
- Allows `similarity_power` to work as intended
- Should restore expected performance

---

#### Conclusions

**What works:**
1. ✓ PCA-based similarity matrix is biologically realistic (154 celltypes, validation 85%)
2. ✓ Similarity weights show correct pattern (muscle-like low, neural high)
3. ✓ Weighted approach does use similarity information

**What's broken:**
1. ✗ Loss function assumes [0,1] range, but receives [-1,1]
2. ✗ Negative similarities produce weights > 1.0
3. ✗ Imbalanced penalties degrade performance (-6.87% avg)

**Why old approach showed 0% improvement:**
- Old expression-based similarity: all 0.99+ (nearly uniform)
- Accidentally worked better because no weight imbalance to exploit
- Essentially equivalent to simple approach

**Next steps:**
1. Fix: Normalize similarities from [-1,1] to [0,1]
2. Re-run 8 successful celltypes with normalized similarities
3. Fix genomepy issue and re-submit 17 failed jobs
4. Verify improvement with corrected weights

---

### Normalization Fix Implemented ✓

**Code changes:** `src/agenticcre/design/similarity_weighted_loss.py:226-244`

**Added normalization step:**
```python
# Before computing weights, normalize similarity from [-1, 1] to [0, 1]
similarity_normalized = (avg_similarity + 1.0) / 2.0

# Then compute dissimilarity and weight
dissimilarity = 1.0 - similarity_normalized
weight = dissimilarity ** self.similarity_power
```

**Effect on myotome example:**
- **Before:** forebrain sim=-0.308 → dissim=1.308 → weight=1.711 ⚠️
- **After:** forebrain sim=-0.308 → norm=0.346 → dissim=0.654 → weight=0.428 ✓

**Documentation added:**
- Explains why normalization is needed (negative similarities break weights)
- Documents similarity_power parameter (1.0=linear, 2.0=quadratic, 0.5=sqrt)
- Shows effect of different power values on weight differentiation

**Test job submitted:** Job 25263779
- Testing myotome with normalized similarities
- Compares: Simple vs Weighted (OLD unnormalized) vs Weighted (NEW normalized)
- Expected: NEW weighted should outperform both
- Runtime: ~2 hours
- Backup: Old weighted design saved to `myotome_weighted_OLD_unnormalized/`

**Full batch submitted:** Job 25263781
- **Array:** 25-49 (all 25 celltypes, weighted approach)
- **Status:** Running/Pending
- **Uses:** Normalized similarities (fix applied)
- **Expected:**
  - Will overwrite 8 existing weighted designs (with broken unnormalized version)
  - Will complete 17 previously failed jobs (if genomepy cache cooperates)
  - Should show meaningful improvements over simple approach

---

## 🔄 HOW TO RESUME THIS PROJECT

### Current Status (2025-12-02 18:40 PST)

**✓ Completed:**
1. Test job validated pipeline (Job 25209276)
2. Implemented custom ISM optimization with loss function support
3. Fixed two bugs in custom optimization:
   - Bug 1: Tensor shape issue (removed `.unsqueeze(0)`)
   - Bug 2: Float method issue (removed `.item()`)
4. Submitted corrected batch job: **25213270**
5. All 50 jobs queued and ready

**⏳ Current State:**
- **Job ID: 25213270** (50 jobs, array 0-49)
- **Status: PENDING** - waiting for H100 GPU allocation
- Jobs will auto-start when resources available
- Expected runtime: ~60 min per job (total ~4-8 hours with parallelism)

**📍 You Are Here:**
Waiting for GPU resources. Nothing to do until jobs start running.

---

### Step 1: Check Job Status

**First, check if jobs have started or completed:**

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE

# Check overall status
sacct -j 25213270 --format=JobID,State,Elapsed,NodeList | head -20

# Count running jobs
sacct -j 25213270 --format=JobID,State | grep RUNNING | wc -l

# Count completed jobs
sacct -j 25213270 --format=JobID,State | grep COMPLETED | wc -l

# Count failed jobs (hope it's 0!)
sacct -j 25213270 --format=JobID,State | grep FAILED | wc -l
```

**If jobs are still PENDING:**
- Check back later (they'll start when GPUs available)
- No action needed

**If jobs are RUNNING:**
- Monitor progress: `tail -f results/directed_evo_celltypes_16hpf/logs/job_25213270_0.out`
- Check stderr for progress bar: `tail -1 results/directed_evo_celltypes_16hpf/logs/job_25213270_0.err`

**If jobs FAILED again:**
- Check error log: `cat results/directed_evo_celltypes_16hpf/logs/job_25213270_0.err`
- Debug and fix the new issue
- Re-submit

---

### Step 2: Verify Jobs Completed Successfully

**Once all 50 jobs show COMPLETED, verify outputs:**

```bash
# Check how many design directories were created (should be 50)
ls results/directed_evo_celltypes_16hpf/designs/ | wc -l

# Check a sample output directory
ls -lh results/directed_evo_celltypes_16hpf/designs/myotome_simple/

# Should contain:
# - optimized_sequence.txt (200 bytes)
# - optimization_history.csv (~3-5 KB)
# - celltype_trajectories_per_round.csv (~10-20 KB)

# Quick validation: count total output files (should be 150: 50 dirs × 3 files)
find results/directed_evo_celltypes_16hpf/designs/ -type f | wc -l
```

---

### Step 3: Run Analysis Pipeline

**Once all 50 designs are complete and validated, run the analysis scripts in order:**

#### 3.1 Consolidate Results
```bash
python scripts/consolidate_all_results.py
```
**Expected outputs:**
- `results/directed_evo_celltypes_16hpf/all_designs_summary.csv`
- `results/directed_evo_celltypes_16hpf/all_optimization_histories.csv`
- `results/directed_evo_celltypes_16hpf/all_celltype_trajectories.csv`

#### 3.2 Generate Trajectory Plots
```bash
python scripts/plot_all_trajectories.py
```
**Expected outputs:**
- `results/directed_evo_celltypes_16hpf/plots/` directory
- 50 PNG files (one per design)
- Each shows target + 3 similar + 3 dissimilar off-target trajectories

#### 3.3 Compute Specificity Metrics
```bash
python scripts/compute_specificity_metrics.py
```
**Expected outputs:**
- `results/directed_evo_celltypes_16hpf/specificity_metrics.csv`
- Metrics: Gini, JS divergence, max off-target ratio, similarity diversity

#### 3.4 Analyze Approach Comparison
```bash
python scripts/analyze_approach_comparison.py
```
**Expected outputs:**
- `results/directed_evo_celltypes_16hpf/approach_comparison.csv`
- Statistical comparison of simple vs similarity-weighted
- Identifies which celltypes benefit most from weighting

---

### Step 4: Generate Final Report

After all analysis completes:

```bash
python scripts/generate_final_report.py
```

**Expected outputs:**
- `results/directed_evo_celltypes_16hpf/FINAL_REPORT.md`
- Comprehensive summary with figures and tables

---

### Quick Reference: Key Files

**Job submission:**
- `scripts/slurm_scripts/submit_all_celltypes.sh` - Main batch submission
- `scripts/design_all_celltypes.py` - Design script (lines 199-355: custom ISM)

**Logs:**
- `EXPERIMENT_LOG.md` - This file (chronological activity log)
- `results/directed_evo_celltypes_16hpf/logs/job_25213270_*.out` - Stdout logs
- `results/directed_evo_celltypes_16hpf/logs/job_25213270_*.err` - Progress bars

**Outputs:**
- `results/directed_evo_celltypes_16hpf/designs/` - 50 design directories
- `results/directed_evo_celltypes_16hpf/plots/` - Trajectory plots (after analysis)

**Documentation:**
- `TEST_STATUS.md` - Test validation and bug fixes
- `BATCH_SUBMISSION_SUMMARY.md` - Submission details and failure analysis

---

### Troubleshooting

**Jobs keep failing?**
1. Check error log for specific error
2. Test locally: `python scripts/design/design_all_celltypes.py --celltype myotome --approach simple`
3. Check EXPERIMENT_LOG.md for previous bug patterns

**Analysis scripts fail?**
1. Verify all 50 design outputs exist
2. Check one output file manually
3. Look for error messages in script output

**Need help?**
- Review this log: `EXPERIMENT_LOG.md`
- Check test validation: `TEST_STATUS.md`
- See submission details: `BATCH_SUBMISSION_SUMMARY.md`

---

**Current Job to Monitor: 25213270**
**Expected completion: 4-8 hours after jobs start**
**Next action: Check job status (Step 1 above)**
