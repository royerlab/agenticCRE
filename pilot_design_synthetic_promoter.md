# Pilot: Design Synthetic Muscle Enhancer for 14-19 hpf

**Goal:** Use the DesignAgent to create a synthetic enhancer that activates muscle tissue (specifically myotome) at 14-19 hours post fertilization in zebrafish.

**Status:** Ready to run
**Date:** 2025-11-19

---

## Executive Summary

This pilot demonstrates the minimal agent system designing a regulatory sequence with precise spatiotemporal control. The agent will:

1. **Target**: Myotome (muscle tissue) at 16 hpf
2. **Off-targets**: Brain, heart, neural tissues at same developmental stage
3. **Method**: ISM-based directed evolution using Decima predictions
4. **Output**: 200 bp synthetic enhancer optimized for muscle specificity

**Key innovation:** Agent autonomously optimizes sequence while recording complete reasoning trace for transparency.

---

## Quick Start

```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE
./run_muscle_design.sh
```

**Expected runtime:** 5-10 minutes on GPU
**Output location:** `reports/muscle_enhancer_14_19hpf.fasta`

---

## Background: Understanding Decima's Task Structure

### Decima Model Overview
- **Model:** Human_Decima_0 (pretrained on human, fine-tuned on zebrafish)
- **Target organism:** **Zebrafish (Danio rerio)** 🐟
- **Output:** 304 tasks representing zebrafish (cell type × developmental stage) combinations
- **Prediction shape:** (304,) array of regulatory activity values
- **Checkpoint:** `/hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/.../last.ckpt`

> **⚠️ Important:** Despite the name "Human_Decima_0", this model predicts **zebrafish** regulatory activity!
> The name refers to the pretraining source (human genomics data), but the model was fine-tuned on
> zebrafish single-cell atlas. All 304 tasks are zebrafish tissues at zebrafish developmental stages.
> See `ORGANISM_NAMING_CLARIFICATION.md` for details.

### Task Discovery Process

I inspected the Decima model using `scripts/inspect_decima_tasks.py` and found:

**Available timepoints:**
```
10hpf, 12hpf, 14hpf, 16hpf, 19hpf, 24hpf, 2dpf, 3dpf, 5dpf, 10dpf
```

**Key finding:** Task 72 = **Myotome at 16 hpf** = muscle tissue!

### Complete Task Mapping for Muscle Design

| Task Index | Tissue | Timepoint | Category | Role |
|------------|--------|-----------|----------|------|
| **72** | **Myotome** | **16 hpf** | **PRIMARY TARGET** | **Actual muscle tissue** |
| 60 | Adaxial cell | 16 hpf | Secondary target | Muscle progenitors |
| 81 | Somite | 16 hpf | Secondary target | Gives rise to muscle |
| 58 | Somite | 14 hpf | Secondary target | Early somite |
| 48 | Paraxial mesoderm | 14 hpf | Secondary target | Forms somites |
| 78 | Paraxial mesoderm | 16 hpf | Secondary target | Forms somites |
| 61 | Brain | 16 hpf | Off-target | Neural tissue |
| 67 | Heart | 16 hpf | Off-target | Cardiac tissue |
| 74 | Neural tube | 16 hpf | Off-target | Neural tissue |
| 73 | Neural crest | 16 hpf | Off-target | Neural tissue |
| 75 | Notochord | 16 hpf | Off-target | Axial structure |

**Rationale for selections:**
- **Primary target (task 72):** Myotome is differentiated muscle tissue - the main target
- **Secondary targets (60, 81, 58):** Muscle progenitors - we want to activate these too
- **Off-targets (61, 67, 74, 73, 75):** Critical tissues we DON'T want to activate

---

## Design Strategy

### Objective Function

```
score = mean(target_activity) - lambda * mean(offtarget_activity)
```

Where:
- `target_activity` = predictions for tasks [72, 60, 81] (myotome, adaxial, somite)
- `offtarget_activity` = predictions for tasks [61, 67, 74, 73, 75] (brain, heart, neural)
- `lambda = 0.5` (balanced penalty for off-targets)

**Goal:** Maximize score by increasing muscle activity and decreasing off-target activity.

### Optimization Method

**ISM (In Silico Mutagenesis):**
- Test all single nucleotide mutations at each position
- Select best mutation
- Repeat for N iterations
- Local optimization (good for refining sequences)

**Parameters:**
- `max_iterations = 20` (default for pilot)
- `start_sequence = 200bp` with TATA box
- `verbose = True` (show progress)

**Why ISM for pilot:**
- Fast: ~0.5 min per iteration
- Interpretable: can see exactly what changed
- Reliable: guaranteed to improve or maintain score
- Good baseline: establishes minimum performance

**Future:** Use MCTS for global optimization (Priority 3.5)

---

## Implementation Details

### File Structure

```
agenticCRE/
├── scripts/
│   ├── design_muscle_enhancer.py       ← Main design script
│   ├── find_muscle_tasks.py            ← Task discovery script
│   └── inspect_decima_tasks.py         ← Model inspection script
├── run_muscle_design.sh                ← Wrapper script (handles conda)
├── src/agenticcre/
│   ├── agents/design_agent.py          ← DesignAgent class
│   ├── tools/grelu_tools.py            ← Decima integration
│   └── design/simple_loss.py           ← Loss function
├── data/
│   ├── decima_all_tasks.csv            ← Full task mapping (304 tasks)
│   └── muscle_14_19hpf_task_mapping.csv ← Muscle-specific tasks
└── reports/                             ← Output directory
    ├── muscle_enhancer_14_19hpf.fasta  ← Designed sequence
    └── muscle_enhancer_results.txt     ← Detailed results
```

### Script Workflow

`design_muscle_enhancer.py` executes:

1. **Setup** (5 sec)
   - Load task mapping
   - Create start sequence (200 bp with TATA box)

2. **Load Model** (30-60 sec)
   - Load Decima from checkpoint
   - Move to GPU if available

3. **Baseline Prediction** (2 sec)
   - Predict activity of start sequence
   - Compute baseline score

4. **Optimization** (5-10 min)
   - Run 20 iterations of ISM
   - Each iteration: test ~800 mutations (200 bp × 4 nucleotides)
   - Select best mutation
   - Report progress

5. **Validation** (2 sec)
   - Predict activity of designed sequence
   - Verify score improvement

6. **Save Results** (1 sec)
   - Write FASTA file
   - Write detailed results
   - Display summary

---

## Expected Results

### Successful Design Indicators

**1. Score Improvement** (most important)
```
Score improvement: +0.15 to +0.30
  Baseline:  -0.05 to 0.00
  Optimized: +0.10 to +0.30
```
- Positive score = good (target > off-targets)
- Score improvement > 0.1 = successful design

**2. Target Activity Increase**
```
myotome_16hpf:        0.12 → 0.25 (+0.13)  ✓ GOOD
somite_16hpf:         0.10 → 0.18 (+0.08)  ✓ GOOD
adaxial_cell_16hpf:   0.08 → 0.15 (+0.07)  ✓ GOOD
```
- All target tissues should increase (positive change)

**3. Off-Target Activity Decrease**
```
brain_16hpf:          0.23 → 0.12 (-0.11)  ✓ GOOD
heart_16hpf:          0.19 → 0.10 (-0.09)  ✓ GOOD
neural_tube_16hpf:    0.21 → 0.13 (-0.08)  ✓ GOOD
```
- All off-target tissues should decrease (negative change)

**4. Sequence Changes**
```
Mutations: 40-60 / 200 bp (20-30%)
```
- Too few (<10%): optimization not effective
- Too many (>50%): might lose biological plausibility
- Sweet spot: 20-30% mutations

### What If Results Are Poor?

**Problem:** Score doesn't improve or improves very little (<0.05)

**Diagnosis:**
- Start sequence might already be near local optimum
- 20 iterations might not be enough
- Lambda penalty might be too strong/weak

**Solutions:**
1. Increase iterations: `max_iterations=50`
2. Try different random seed: `seed=123`
3. Adjust lambda: `lambda_offtarget=0.3` (less penalty) or `0.8` (more penalty)
4. Use natural promoter as start instead of random

**Problem:** Off-targets don't decrease

**Diagnosis:**
- Lambda penalty too weak
- Off-targets not actually expressed at this stage

**Solutions:**
1. Increase lambda: `lambda_offtarget=1.0`
2. Check which off-targets are most active, focus on those
3. Add more off-target tasks to loss function

---

## Customization Guide

### 1. Change Optimization Intensity

**Edit:** `scripts/design_muscle_enhancer.py` line ~180

```python
# Quick test (5 min)
max_iterations=10

# Default pilot (10 min)
max_iterations=20

# Production (20-30 min)
max_iterations=50

# High quality (45-60 min)
max_iterations=100
```

**Tradeoff:** More iterations = better results but longer runtime

### 2. Adjust Off-Target Penalty

**Edit:** `scripts/design_muscle_enhancer.py` line ~160

```python
# Weak penalty - focus on activating target
lambda_offtarget=0.2

# Balanced (default)
lambda_offtarget=0.5

# Strong penalty - aggressively minimize off-targets
lambda_offtarget=1.0

# Very strong penalty
lambda_offtarget=2.0
```

**When to use:**
- High lambda: When off-target activation is critical to avoid
- Low lambda: When target activation is most important

### 3. Include/Exclude Tissues

**Edit:** `scripts/design_muscle_enhancer.py` line ~85

```python
# Option A: Only myotome (most specific)
target_indices = [72]  # Just myotome

# Option B: Myotome + progenitors (default)
target_indices = [72, 60, 81]  # Myotome, adaxial, somite

# Option C: All muscle-related tissues
target_indices = [72, 60, 81, 58, 48, 78]  # Include all stages
```

**Edit:** Off-targets (line ~95)

```python
# Add more off-targets if needed
offtarget_indices = [
    61,  # brain
    67,  # heart
    74,  # neural tube
    73,  # neural crest
    75,  # notochord
    # Add others from data/decima_all_tasks.csv
]
```

### 4. Change Sequence Length

**Edit:** `scripts/design_muscle_enhancer.py` line ~130

```python
# Short (fast optimization)
start_sequence = create_start_sequence(length=100, seed=42)

# Default
start_sequence = create_start_sequence(length=200, seed=42)

# Long enhancer
start_sequence = create_start_sequence(length=500, seed=42)

# Very long
start_sequence = create_start_sequence(length=1000, seed=42)
```

**Note:** Longer sequences have more positions to optimize, so need more iterations.

### 5. Use Natural Promoter

**Edit:** `scripts/design_muscle_enhancer.py` line ~130

Replace semi-random sequence with known muscle promoter:

```python
# Example: Use actin promoter
start_sequence = """
ATCGATCGATCG...your promoter sequence here...
""".replace("\n", "").replace(" ", "")

# Or load from file
with open("path/to/natural_promoter.fasta") as f:
    lines = f.readlines()[1:]  # Skip header
    start_sequence = "".join(line.strip() for line in lines)
```

---

## Validation Plan

### Computational Validation (Immediate)

After design completes, check:

**1. Score Metrics**
- [ ] Score improved from baseline (positive improvement)
- [ ] Final score is positive (target > off-targets)
- [ ] Improvement is substantial (>0.1)

**2. Target Tissues**
- [ ] Myotome activity increased
- [ ] All secondary targets increased
- [ ] No target decreased

**3. Off-Target Tissues**
- [ ] Brain activity decreased
- [ ] Heart activity decreased
- [ ] Neural tissues decreased

**4. Sequence Quality**
- [ ] Valid DNA (only ATCG)
- [ ] Length preserved (200 bp)
- [ ] Reasonable mutation rate (10-40%)

**5. Compare to Controls**
- [ ] Better than random sequence
- [ ] Better than reverse complement
- [ ] Better than shuffled sequence

### Experimental Validation (Future)

**Reporter Assay:**

1. **Clone designed sequence**
   - Into GFP reporter vector (minimal promoter + enhancer + GFP)
   - Verify by Sanger sequencing

2. **Inject into zebrafish embryos**
   - 1-cell stage injection
   - ~50-100 embryos
   - Include controls (no enhancer, scrambled enhancer)

3. **Image at 14-19 hpf**
   - Fluorescence microscopy
   - Time series: 14, 16, 18, 19 hpf
   - Focus on trunk region (where myotomes are)

4. **Quantify expression**
   - Muscle specificity: % embryos with muscle-specific GFP
   - Off-target expression: % with brain/heart GFP
   - Intensity: compare to known muscle enhancers

**Expected outcomes:**
- **Success:** GFP in myotomes/somites, minimal off-target
- **Partial success:** Muscle activation but also some off-targets
- **Failure:** No expression or widespread expression

**If experimental validation fails:**
- Check if Decima predictions match reality (model validation issue)
- Try longer enhancer (200 bp might be too short)
- Combine with known muscle motifs (hybrid approach)
- Iterate design with experimental feedback

---

## Comparison to Non-Agentic Approach

### Traditional Manual Approach

**Workflow:**
1. Manually select optimization algorithm (ISM? Evolution? MCTS?)
2. Manually define objective function
3. Manually set hyperparameters
4. Run optimization
5. Manually interpret results
6. Manually decide if good enough or iterate

**Problems:**
- Requires deep expertise in optimization
- Trial and error to find good parameters
- No record of decisions made
- Hard to reproduce

### Agentic Approach (This Work)

**Workflow:**
1. Specify high-level goal: "Design muscle enhancer at 14-19 hpf"
2. Agent selects tools and parameters
3. Agent executes and records reasoning
4. Agent validates results
5. Complete transparency via reasoning trace

**Benefits:**
- Accessible to biologists without ML expertise
- Systematic exploration of design space
- Complete reproducibility
- Clear audit trail for publication

**For Methods Paper:**
- Compare same task: agentic vs. manual
- Metrics: time to result, quality of result, reproducibility
- Show agent reasoning trace as key differentiator

---

## Next Steps After Pilot

### Short-term (This Week)

1. **Run pilot design**
   ```bash
   ./run_muscle_design.sh
   ```

2. **Analyze results**
   - Check score improvement
   - Visualize activity changes
   - Identify what worked/didn't work

3. **Iterate if needed**
   - Adjust parameters based on results
   - Try different start sequences
   - Test different timepoints

4. **Document findings**
   - Save results to `reports/pilot_analysis.md`
   - Screenshot/plot key metrics
   - Write up lessons learned

### Medium-term (Next 2 Weeks)

1. **Test on other cell types**
   - Design neural enhancer (brain at 16 hpf)
   - Design cardiac enhancer (heart at 16 hpf)
   - Compare difficulty across cell types

2. **Implement sophisticated loss** (Priority 3.5)
   - Add similarity-based spatiotemporal weighting
   - Incorporate cell type relationships
   - Test if results improve

3. **Compare optimization methods**
   - ISM (current)
   - MCTS (global optimization)
   - Hybrid ISM→MCTS

4. **Start methods paper outline**
   - Introduction: Why agents for sequence design?
   - Methods: Agent architecture, tools, reasoning
   - Results: Pilot + additional experiments
   - Discussion: Advantages, limitations, future

### Long-term (Next Month)

1. **Experimental validation**
   - Collaborate with wet lab
   - Test top 3-5 designed sequences
   - Compare to known enhancers

2. **Scale to genome-wide design**
   - Design enhancers for all tissues
   - Design temporal dynamics (activate then repress)
   - Multi-tissue targeting

3. **Multi-agent system**
   - Design agent (current)
   - Critic agent (validates designs)
   - Explainer agent (interprets motifs)
   - Coordinator agent (manages workflow)

4. **Production deployment**
   - Web API for agent access
   - GPU cluster for parallel designs
   - Database of designed sequences

---

## Success Criteria

### Pilot Success (End of This Week)

- [ ] Agent runs end-to-end without errors
- [ ] Designed sequence shows score improvement >0.1
- [ ] Target tissues increase by >0.05
- [ ] Off-target tissues decrease or stay flat
- [ ] Results saved and documented
- [ ] Can reproduce result with same seed

### Ready for Methods Paper (End of Month)

- [ ] Tested on 5+ different cell types
- [ ] Comparison to manual optimization shows benefit
- [ ] Reasoning traces analyzed and documented
- [ ] Architecture diagrams created
- [ ] Preliminary experimental validation (at least 1 sequence tested)
- [ ] Draft methods section written

### Ready for Publication (3-6 Months)

- [ ] 10+ designed sequences experimentally validated
- [ ] Benchmark against existing tools (DeepSEA, Basset, etc.)
- [ ] User study with biologists (ease of use)
- [ ] Reproducibility package (Docker, Colab notebook)
- [ ] Preprint posted, journal submission

---

## Technical Notes

### Environment Setup

**Conda environment:** `sc_rapids`
**Required packages:**
- anthropic (Claude API)
- grelu (sequence design)
- pytorch (model inference)
- anndata (data loading)
- pandas, numpy (data manipulation)

**Activation:**
```bash
source /etc/profile.d/modules.sh
module load anaconda
module load data.science
conda activate sc_rapids
```

### GPU Usage

**Check GPU:**
```bash
nvidia-smi
```

**Request GPU node:**
```bash
srun --gres=gpu:1 --mem=32G --cpus-per-task=4 --time=1:00:00 --pty bash
```

**Force CPU (if GPU unavailable):**
Edit `src/agenticcre/tools/grelu_tools.py`:
```python
device = 'cpu'  # Instead of checking torch.cuda.is_available()
```

### Performance Benchmarks

**On GPU (Tesla V100):**
- Model loading: 30-60 sec
- Single prediction: 1-2 sec
- ISM iteration: 30-40 sec
- 20 iterations total: 10-15 min

**On CPU:**
- Model loading: 1-2 min
- Single prediction: 10-20 sec
- ISM iteration: 5-8 min
- 20 iterations total: 2-3 hours

**Recommendation:** Use GPU for any serious work.

---

## Troubleshooting

### Common Issues

**1. "Model checkpoint not found"**
```
FileNotFoundError: /hpc/scratch/group.data.science/mathias.voges/.../last.ckpt
```
**Solution:** Verify checkpoint path exists:
```bash
ls -lh /hpc/scratch/group.data.science/mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/pretrained_decima-human_rep0_lr3e-05_seed42/version_0/checkpoints/last.ckpt
```

**2. "CUDA out of memory"**
```
RuntimeError: CUDA out of memory
```
**Solution:** Request more GPU memory or use CPU:
```bash
srun --gres=gpu:1 --mem=64G --pty bash
```

**3. "anthropic.AuthenticationError"**
```
AuthenticationError: Invalid API key
```
**Solution:** Set API key:
```bash
export ANTHROPIC_API_KEY='your-key-here'
```

**4. "ImportError: No module named grelu"**
```
ImportError: No module named 'grelu'
```
**Solution:** Install gReLU:
```bash
cd /hpc/projects/data.science/yangjoon.kim/github_repos/gReLU
pip install -e .
```

**5. Results are poor (no improvement)**

**Check:**
- Baseline score: If already very positive, hard to improve
- Number of iterations: 20 might be too few
- Lambda parameter: Might be too strong/weak

**Try:**
- Different random seed: `seed=123`
- More iterations: `max_iterations=50`
- Adjust lambda: `lambda_offtarget=0.3`

---

## Resources

### Documentation
- `MINIMAL_AGENT_COMPLETE.md` - System overview
- `HOW_TO_RUN_MUSCLE_DESIGN.md` - Detailed how-to guide
- `core_architecture_design.md` - Architecture design
- `missing_files_checklist.md` - Implementation checklist

### Data Files
- `data/decima_all_tasks.csv` - Complete task mapping (304 tasks)
- `data/decima_task_mapping.csv` - Gene-level mapping (31767 genes)
- `data/muscle_14_19hpf_task_mapping.csv` - Muscle-specific tasks

### Scripts
- `scripts/design_muscle_enhancer.py` - Main design script
- `scripts/find_muscle_tasks.py` - Task discovery
- `scripts/inspect_decima_tasks.py` - Model inspection
- `run_muscle_design.sh` - Wrapper script

### Source Code
- `src/agenticcre/agents/base_agent.py` - Base agent class
- `src/agenticcre/agents/design_agent.py` - Design-specific agent
- `src/agenticcre/tools/grelu_tools.py` - Decima integration
- `src/agenticcre/design/simple_loss.py` - Loss functions

---

## Questions to Answer During Pilot

### Technical Questions

1. **How many iterations are needed for convergence?**
   - Plot score vs. iteration
   - Identify diminishing returns point
   - Recommend optimal iteration count

2. **How sensitive is design to lambda parameter?**
   - Test lambda = [0.1, 0.3, 0.5, 0.8, 1.0]
   - Plot score vs. lambda
   - Identify sweet spot

3. **Does start sequence matter?**
   - Compare random vs. natural promoter
   - Compare different random seeds
   - Measure final score variance

4. **What mutation rate is optimal?**
   - Track mutations per iteration
   - Identify if saturation occurs
   - Determine if longer sequences need more iterations

### Biological Questions

1. **Are Decima predictions accurate?**
   - Compare predicted activities to known biology
   - Check if muscle tasks have sensible baseline activities
   - Validate off-target predictions

2. **Which off-targets are hardest to suppress?**
   - Rank off-targets by final activity
   - Identify which tissues are most challenging
   - Adjust future designs accordingly

3. **Do designed sequences contain known muscle motifs?**
   - Scan for MEF2, MyoD, GATA binding sites
   - Compare motif enrichment to natural enhancers
   - Check if agent discovers known biology

4. **How specific can we get?**
   - Compare muscle specificity to natural enhancers
   - Measure dynamic range (target/off-target ratio)
   - Determine practical limits of computational design

---

## Citation

If you use this work, please cite:

```bibtex
@software{agenticcre2025,
  title={AgenticCRE: Autonomous Agents for Regulatory Sequence Design},
  author={Kim, Yangjoon and Contributors},
  year={2025},
  url={https://github.com/yourusername/agenticCRE},
  note={Minimal agent system for designing tissue-specific enhancers}
}
```

---

## Contact

**Developer:** Yangjoon Kim
**Repository:** `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE`
**Decima Model:** Mathias Voges
**Questions:** Open GitHub issue or contact directly

---

**Ready to run! Execute `./run_muscle_design.sh` to start the pilot.** 🚀
