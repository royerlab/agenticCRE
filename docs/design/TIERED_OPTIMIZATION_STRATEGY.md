# Tiered Optimization Strategy for Enhancer Design

**Date**: 2025-12-08
**Status**: Research Planning / Brainstorming
**Context**: Following successful muscle promoter optimization, exploring hierarchical approaches

---

## Executive Summary

This document proposes a **two-stage tiered optimization strategy** for enhancer design that mirrors biological developmental hierarchy:

1. **Stage 1**: Optimize at tissue-level (10 coarse-grained tissues) to find global optimum
2. **Stage 2**: Refine at cell-type-level (304 fine-grained celltypes) using Stage 1 output as initialization

This approach is motivated by both biological principles (developmental hierarchy) and computational principles (coarse-to-fine optimization, curriculum learning).

---

## 🧬 Biological & Computational Rationale

### Why This Makes Sense Biologically

#### 1. Developmental Hierarchy

Zebrafish development follows a clear hierarchical organization:

```
Germ Layers (ectoderm, mesoderm, endoderm)
    ↓
Tissues (muscle, neural, heart, etc.)
    ↓
Cell Types (myotome, adaxial cell, neural tube, etc.)
```

**Key insight**: Regulatory elements likely follow this hierarchy too. Many enhancers have:
- **Core elements** that define broad tissue expression
- **Fine-tuning elements** that specify cell-type and temporal patterns

#### 2. Enhancer Architecture

Many well-studied enhancers have modular structure:
- *cis*-regulatory modules (CRMs) contain distinct TF binding clusters
- Different modules control different granularities (tissue vs cell-type)
- Example: Eve stripe 2 enhancer in *Drosophila* has separable activator and repressor modules

#### 3. Evolutionary Perspective

Enhancers evolve hierarchically:
- **Conserved elements** define tissue specificity (ancient, stable)
- **Variable elements** tune cell-type specificity (recent, adaptive)
- **Tiered approach mimics evolution**: Establish core function first, then specialize

### Why This Makes Sense Computationally

#### 1. Optimization Landscape Structure

**Problem**: 304 tasks = extremely high-dimensional, rugged fitness landscape
- Vast sequence space (4^200 ≈ 10^120 possibilities)
- Many local optima
- Sparse signal from any single cell type

**Solution**: 10 tissues = smoother landscape, fewer local optima
- Coarse-to-fine helps escape local optima
- Similar to optimization techniques in physics (simulated annealing with decreasing temperature)

#### 2. Curse of Dimensionality

With 304 tasks:
- Sequence space is vast relative to constraint density
- Easy to get "stuck" optimizing irrelevant features
- Signal-to-noise ratio is lower

Tissue-level provides:
- Strong initial guidance (10× fewer constraints)
- Better signal-to-noise
- More efficient exploration of promising regions

#### 3. Curriculum Learning Analogy

In deep learning, curriculum learning = training on easy examples first, then hard examples

Our approach:
- **"Easy" task**: Tissue-level specificity (10 classes)
- **"Hard" task**: Cell-type-level specificity (304 classes)
- Curriculum = Stage 1 → Stage 2

#### 4. Transfer Learning Perspective

Similar to how CNNs learn features hierarchically:
- **Early layers**: Broad, general features (edges, textures)
- **Late layers**: Specific, task-relevant features (object parts)

Our approach:
- **Stage 1**: Learn "broad features" (tissue-specific motifs)
- **Stage 2**: Refine "specific features" (cell-type-specific motifs)

---

## 🎯 Proposed Two-Stage Strategy

### Stage 1: Tissue-Level Global Optimization

**Goal**: Find sequence with strong tissue-specific activity

**Model**: 10-tissue coarse-grained Decima checkpoint

**Input**:
- Random sequence OR natural promoter sequence
- Tissue-level schema

**Schema Example** (for muscle tissue):
```json
{
  "optimization_goal": "Design muscle-specific enhancer at tissue level",
  "target_tasks": [
    {
      "tissue": "muscle",
      "timepoint": "16hpf",
      "weight": 1.0,
      "description": "Primary target tissue"
    }
  ],
  "penalized_tasks": [
    {
      "tissue": "neural",
      "timepoint": "16hpf",
      "weight": 0.5,
      "description": "Major off-target"
    },
    {
      "tissue": "heart",
      "timepoint": "16hpf",
      "weight": 0.5
    },
    {
      "tissue": "blood",
      "timepoint": "16hpf",
      "weight": 0.3
    }
  ],
  "optimization_params": {
    "num_rounds": 50,
    "population_size": 100,
    "mutation_rate": 0.05
  }
}
```

**Loss Function** (simpler):
```python
loss = -target_tissue_activity + λ * mean(off_tissue_activities)
```

**Optimization Parameters**:
- Rounds: 30-50
- Learning rate: Standard (e.g., 0.01)
- Mutation rate: Standard (e.g., 0.05)

**Output**:
- "Tissue-specific seed sequence"
- Should have strong tissue specificity but no cell-type specificity yet

**Benefits**:
- ✅ Faster convergence (simpler optimization space)
- ✅ Establishes broad specificity foundation
- ✅ Avoids cell-type-level local optima
- ✅ More interpretable intermediate result

---

### Stage 2: Cell-Type-Level Refinement

**Goal**: Fine-tune for specific cell type within the tissue, while maintaining tissue specificity

**Model**: 304-celltype fine-grained Decima checkpoint

**Input**:
- **Stage 1 output sequence** ← KEY INNOVATION
- Cell-type-level schema with hierarchical structure

**Schema Example** (refining muscle → myotome):
```json
{
  "optimization_goal": "Refine muscle enhancer for myotome specificity",
  "initialization": {
    "source": "stage1_output",
    "description": "Use tissue-specific sequence as starting point"
  },
  "target_tasks": [
    {
      "celltype": "myotome",
      "timepoint": "16hpf",
      "weight": 1.0,
      "description": "Primary cell-type target"
    }
  ],
  "related_tasks": [
    {
      "celltype": "adaxial_cell",
      "timepoint": "16hpf",
      "weight": 0.3,
      "description": "Same tissue - penalize gently to maintain tissue coherence"
    },
    {
      "celltype": "somite",
      "timepoint": "16hpf",
      "weight": 0.3
    },
    {
      "celltype": "paraxial_mesoderm",
      "timepoint": "16hpf",
      "weight": 0.2
    }
  ],
  "penalized_tasks": [
    {
      "celltype": "neural_tube",
      "timepoint": "16hpf",
      "weight": 0.7,
      "description": "Different tissue - penalize strongly"
    },
    {
      "celltype": "neural_crest",
      "timepoint": "16hpf",
      "weight": 0.7
    },
    {
      "celltype": "brain",
      "timepoint": "16hpf",
      "weight": 0.5
    }
  ],
  "optimization_params": {
    "num_rounds": 50,
    "population_size": 100,
    "mutation_rate": 0.03,
    "initial_mutation_rate": 0.01,
    "description": "Start conservative to preserve tissue specificity"
  },
  "similarity_weighting": {
    "enabled": true,
    "power": 0.5,
    "description": "Use similarity-weighted penalty for off-targets"
  }
}
```

**Loss Function** (more nuanced):
```python
loss = -target_celltype_activity
       + α * similarity_weighted_penalty(off_target_celltypes)
       + β * tissue_specificity_preservation_term
```

Where:
- `similarity_weighted_penalty`: Weight off-targets by developmental similarity
- `tissue_specificity_preservation_term`: Ensure we don't lose Stage 1 gains

**Optimization Parameters**:
- Rounds: 30-50 (may converge faster due to good initialization)
- Learning rate: Start low (0.005), gradually increase
- Mutation rate: Start conservative (0.01), increase to 0.05

**Output**:
- "Cell-type-specific enhancer"
- Should maintain tissue specificity AND have cell-type specificity

**Benefits**:
- ✅ Starting in right "neighborhood" of sequence space
- ✅ Can focus on fine-tuning rather than broad search
- ✅ Preserves tissue specificity while adding cell-type resolution
- ✅ More biologically realistic optimization trajectory

---

## 🔬 Key Design Considerations

### 1. Tissue-to-CellType Mapping Hierarchy

**Critical requirement**: Define which celltypes belong to which tissues

**Proposed mapping** (needs validation with data):
```python
TISSUE_HIERARCHY = {
    "muscle": [
        "myotome",
        "adaxial_cell",
        "somite",
        "paraxial_mesoderm"
    ],
    "neural": [
        "neural_tube",
        "neural_crest",
        "brain",
        "spinal_cord",
        "midbrain_hindbrain_boundary"
    ],
    "heart": [
        "cardiac_muscle",
        "endocardium",
        "heart_progenitor"
    ],
    "blood": [
        "hematopoietic_system",
        "blood",
        "erythrocyte"
    ],
    "notochord": [
        "notochord"
    ],
    "endoderm": [
        "gut",
        "pharyngeal_endoderm",
        "intestine"
    ],
    "eye": [
        "lens_placode",
        "retina",
        "optic_vesicle"
    ],
    # ... complete mapping needed
}
```

**Implementation**:
- Extract from `task_to_celltype_mapping.json`
- May need biological expertise to define tissue categories
- Should validate that tissue groupings make developmental sense

### 2. Schema Evolution Between Stages

**Question**: How should the schema change from Stage 1 to Stage 2?

#### Option A: Direct Refinement
- **Stage 1**: Optimize "muscle tissue" vs all other tissues
- **Stage 2**: Optimize "myotome" specifically, penalize non-muscle strongly
- **Pro**: Simple, clear objective
- **Con**: May lose tissue specificity in Stage 2

#### Option B: Progressive Constraint (RECOMMENDED)
- **Stage 1**: Optimize "muscle tissue" vs all other tissues
- **Stage 2**: Optimize "myotome" vs other muscle celltypes, maintain off-tissue penalty
- **Pro**: Preserves tissue specificity, adds cell-type resolution
- **Con**: More complex loss function
- **Why best**: Most aligned with developmental biology hierarchy

#### Option C: Modular Composition
- **Stage 1**: Create multiple tissue-specific "modules" (different sequence regions)
- **Stage 2**: Combine and refine modules for cell-type specificity
- **Pro**: May discover modular enhancer architecture
- **Con**: Requires significant architectural changes

**Recommendation**: Implement Option B first, explore Option C if modular structure emerges

### 3. Loss Function Coordination

#### Stage 1 Loss (Simple)
```python
def stage1_loss(predictions, schema):
    """
    Simple tissue-level loss
    predictions: dict mapping tissue_id -> activity
    """
    target_activity = predictions[schema.target_tissue]
    off_target_activities = [predictions[t] for t in schema.penalized_tissues]

    loss = -target_activity + lambda_penalty * np.mean(off_target_activities)
    return loss
```

#### Stage 2 Loss (Nuanced)
```python
def stage2_loss(predictions, schema, stage1_baseline):
    """
    Cell-type-level loss with tissue preservation
    predictions: dict mapping celltype_id -> activity
    stage1_baseline: tissue-level activities from Stage 1 sequence
    """
    # Primary objective: cell-type specificity
    target_activity = predictions[schema.target_celltype]

    # Similarity-weighted penalty for off-target celltypes
    off_target_penalty = compute_similarity_weighted_penalty(
        predictions,
        schema.penalized_celltypes,
        power=schema.similarity_power
    )

    # Tissue preservation: ensure tissue-level pattern is maintained
    current_tissue_activities = aggregate_to_tissue_level(predictions)
    tissue_preservation = compare_tissue_patterns(
        current_tissue_activities,
        stage1_baseline
    )

    loss = -target_activity
           + alpha * off_target_penalty
           + beta * tissue_preservation

    return loss
```

**Key parameters**:
- `alpha`: Weight on cell-type off-target penalty (e.g., 0.5)
- `beta`: Weight on tissue preservation term (e.g., 0.3)
- `similarity_power`: For weighted penalty (0.5 or 1.0)

### 4. Model Checkpoint Compatibility

**Critical question**: Do we have access to tissue-level checkpoint?

#### Scenario A: Tissue-level checkpoint exists
✅ **Ideal case**
- Use tissue-level model for Stage 1
- Use cell-type-level model for Stage 2
- Need to verify:
  - Predictions are consistent between models
  - Correlation test: Does high tissue activity predict high celltype activity?
  - Same genome reference and window size?

#### Scenario B: No tissue-level checkpoint (LIKELY)
🔧 **Requires approximation**

**Option B1**: Aggregate cell-type predictions to tissue level
```python
def aggregate_to_tissue(celltype_predictions, tissue_hierarchy):
    """
    Create pseudo tissue-level predictions
    """
    tissue_predictions = {}
    for tissue, celltypes in tissue_hierarchy.items():
        # Could use mean, max, or weighted average
        tissue_predictions[tissue] = np.mean([
            celltype_predictions[ct] for ct in celltypes
        ])
    return tissue_predictions
```

**Option B2**: Train a simple tissue-level model
- Aggregate training data to tissue level
- Fine-tune Decima on 10-task tissue classification
- Use this as Stage 1 model

**Option B3**: Use cell-type model but aggregate schema
- Still use 304-task model in Stage 1
- But schema targets all celltypes within target tissue
- Effectively "tissue-level" optimization through schema design

**Recommendation**: Try Option B3 first (simplest), then B1 if needed

### 5. Initialization Strategy

#### Warm Start Benefits
- Stage 1 output provides sequence with established motifs
- TF binding sites for tissue specification already present
- Stage 2 can focus on adding/modifying motifs for cell-type specificity

#### Potential Issues
- **Valley problem**: Stage 1 optimum might be in a "valley" where small changes hurt tissue specificity
- **Premature convergence**: Stage 2 might get stuck near Stage 1 output

#### Solutions
1. **Conservative start**: Begin Stage 2 with very low mutation rate (0.01)
2. **Learning rate scheduling**: Gradually increase mutation rate over rounds
3. **Temperature annealing**: Use higher "temperature" early to allow exploration
4. **Multiple initializations**: Run Stage 2 from multiple Stage 1 outputs

**Recommended approach**:
```python
mutation_schedule = {
    "rounds_1-10": 0.01,    # Very conservative
    "rounds_11-25": 0.03,   # Moderate
    "rounds_26-50": 0.05    # Standard
}
```

### 6. Evaluation Metrics

#### Performance Metrics
- **Target activity**: Final predicted activity for target celltype
- **Off-target activity**: Mean activity across penalized celltypes
- **Specificity ratio**: Target / mean(off-targets)
- **Tissue coherence**: Activity correlation within tissue vs across tissues

#### Efficiency Metrics
- **Convergence speed**: Rounds to plateau
- **Total compute time**: Stage 1 + Stage 2 time
- **Sample efficiency**: Final performance / total sequences evaluated

#### Interpretability Metrics
- **Motif enrichment**: TF binding sites in final sequence
- **Sequence evolution**: Edit distance from Stage 1 to Stage 2
- **Modular structure**: Can we identify tissue vs cell-type regions?

#### Comparison Baselines
1. **Simple approach**: Random init → Cell-type model (current standard)
2. **Tiered approach**: Random init → Tissue model → Cell-type model
3. **Oracle**: Natural promoter → Cell-type model (if available)

---

## 🧪 Experimental Design

### Phase 1: Proof of Concept (Single Cell Type)

**Target**: Myotome (muscle tissue)
- **Rationale**: We already have baseline results from simple approach
- **Stage 1**: Optimize for muscle tissue
- **Stage 2**: Refine for myotome celltype

**Comparisons**:
1. Simple: Random → myotome optimization (50 rounds)
2. Tiered: Random → muscle tissue (50 rounds) → myotome refinement (50 rounds)
3. Analysis: Compare final sequences, trajectories, and performance

**Success criteria**:
- Tiered approach achieves ≥ simple approach final activity
- Tiered approach shows better tissue coherence
- Tiered approach identifies interpretable motifs

### Phase 2: Diverse Cell Types

Test generalization across developmental contexts:

| Cell Type | Tissue | Lineage | Timepoint | Rationale |
|-----------|--------|---------|-----------|-----------|
| Myotome | Muscle | Mesoderm | 16hpf | Baseline, already tested |
| Neural tube | Neural | Ectoderm | 14hpf | Different germ layer |
| Notochord | Axial | Mesoderm | 12hpf | Unique, transient structure |
| Endothelial cell | Vasculature | Mesoderm | 24hpf | Distributed tissue |
| Lens placode | Eye | Ectoderm | 19hpf | Sensory organ |

**Analysis**:
- Does tiered approach work across lineages?
- Which celltypes benefit most from tiered approach?
- Are there common patterns in sequence evolution?

### Phase 3: Systematic Comparison

**Full factorial design**:
- 3 optimization strategies: Simple, Tiered, Natural init
- 2 similarity powers: 0.5, 1.0
- 5 cell types (from Phase 2)
- 3 replicates each

**Total experiments**: 3 × 2 × 5 × 3 = 90 runs

**Statistical analysis**:
- ANOVA: Effect of optimization strategy on final activity
- Correlation: Sequence similarity vs performance
- Clustering: Do tiered sequences form distinct cluster?

### Computational Resources

**Per experiment**:
- Stage 1: ~50 rounds × ~2 min/round = ~100 min
- Stage 2: ~50 rounds × ~2 min/round = ~100 min
- Total: ~3.5 hours per experiment

**Phase 1**: 2 experiments × 3.5 hr = 7 hours
**Phase 2**: 10 experiments × 3.5 hr = 35 hours
**Phase 3**: 90 experiments × 3.5 hr = 315 hours (~13 days on 24 cores)

**Resource planning**:
- Can parallelize across cell types
- May need to stagger submissions
- Priority: Phase 1 first for validation

---

## 🚀 Alternative & Extended Strategies

### 1. Three-Stage Hierarchy

Even finer granularity:

```
Stage 1: Germ Layer (mesoderm vs ectoderm vs endoderm)
    ↓ (Broad specificity)
Stage 2: Tissue (muscle within mesoderm)
    ↓ (Intermediate specificity)
Stage 3: Cell Type (myotome within muscle)
    ↓ (Fine specificity)
```

**Pros**:
- More gradual refinement
- May discover modular architecture at each level
- Even more biologically aligned

**Cons**:
- 3× compute time
- Diminishing returns?
- Need germ-layer checkpoint or aggregation

**When to try**: If two-stage works well but plateaus early

### 2. Multi-Objective Optimization with Pareto Fronts

Instead of sequential stages, optimize both objectives simultaneously:

```python
objectives = [
    tissue_specificity_score(sequence, tissue_model),
    celltype_specificity_score(sequence, celltype_model)
]

# Find Pareto optimal sequences
pareto_front = optimize_multi_objective(objectives)

# Select from front based on desired trade-off
final_sequence = select_from_pareto(pareto_front, preference_weights)
```

**Pros**:
- Explores trade-off space explicitly
- May find better compromises
- More flexible for different use cases

**Cons**:
- Computationally expensive (need both models)
- Complex implementation
- Less interpretable

**When to try**: If sequential approach creates tension between stages

### 3. Ensemble Initialization

Generate diverse starting points:

```
Stage 1: Generate N=10 tissue-specific sequences (different random seeds)
    ↓
Stage 2: Refine each independently for cell-type
    ↓
Selection: Choose best performing or ensemble predict
```

**Pros**:
- Explores multiple basins of attraction
- More robust to local optima
- Can identify sequence diversity

**Cons**:
- N× compute for Stage 2
- Need selection strategy

**When to try**: If single-path tiered approach is sensitive to initialization

### 4. Temporal Curriculum

Leverage timepoint dimension:

```
Stage 1: Optimize for broad temporal expression window (10-24hpf)
    ↓
Stage 2: Refine to specific peak timepoint (e.g., 16hpf)
```

**Example schema progression**:
```python
# Stage 1: Broad temporal target
targets = [
    ("myotome", "12hpf", 0.3),
    ("myotome", "14hpf", 0.4),
    ("myotome", "16hpf", 1.0),
    ("myotome", "19hpf", 0.4),
]

# Stage 2: Sharp temporal peak
targets = [
    ("myotome", "16hpf", 1.0)
]
```

**When to try**: If temporal dynamics are critical (e.g., inducible promoters)

### 5. Gradient-Based Hybrid Optimization

Combine gradient information from both models:

```python
def hybrid_gradient(sequence, tissue_model, celltype_model, alpha=0.5):
    """
    Combine gradients from both models
    """
    grad_tissue = tissue_model.get_gradient(sequence)
    grad_celltype = celltype_model.get_gradient(sequence)

    # Weighted combination
    grad_total = alpha * grad_tissue + (1 - alpha) * grad_celltype

    return grad_total

# Update sequence using combined gradient
sequence_new = sequence + learning_rate * hybrid_gradient(sequence)
```

**Pros**:
- Single-stage optimization (faster)
- Smooth transition between objectives via alpha scheduling
- Theoretically elegant

**Cons**:
- Requires gradient access (may need model modifications)
- Less interpretable than staged approach
- May not work if models have conflicting gradients

**When to try**: If models are gradient-compatible and sequential stages show consistent objectives

### 6. Attention-Weighted Regions

Identify which regions control tissue vs cell-type specificity:

```python
# After Stage 1: Identify "tissue-specific regions"
tissue_regions = identify_critical_regions(stage1_sequence, tissue_model)

# Stage 2: Protect tissue regions, mutate only cell-type regions
constrained_optimization(
    sequence=stage1_sequence,
    protected_regions=tissue_regions,
    mutable_regions=celltype_regions
)
```

**Pros**:
- Directly encodes modularity hypothesis
- More efficient (fewer mutations needed)
- Highly interpretable

**Cons**:
- Requires attribution/saliency methods
- May be too restrictive if modularity assumption is wrong

**When to try**: If we find clear modular structure in early experiments

---

## 🔍 Critical Questions to Address

### 1. Model Availability & Specifications

**Q1a**: Do we have access to a tissue-level (10-task) Decima checkpoint?
- If yes: What are the 10 tissues and their definitions?
- If no: Which approximation approach should we use?

**Q1b**: How were the tissue and cell-type models trained differently?
- Different data aggregation strategies?
- Different architectures or hyperparameters?
- Different training datasets?

**Q1c**: Are the models compatible (same genome, window size, architecture)?

### 2. Biological Validation

**Q2a**: What is the correct tissue-to-celltype mapping for zebrafish development?
- Should we derive from data or use biological knowledge?
- Are there ambiguous cases (e.g., multi-tissue celltypes)?

**Q2b**: What is the correlation between tissue and celltype predictions?
- Do tissue-level predictions aggregate well from celltype predictions?
- Are there cases where they disagree?

**Q2c**: Do known natural enhancers show modular structure?
- Can we analyze existing muscle/neural/heart enhancers?
- Do they have separable tissue vs cell-type regions?

### 3. Optimization Strategy

**Q3a**: What learning rate/mutation rate schedule works best?
- Should Stage 2 start very conservatively?
- When should we increase exploration?

**Q3b**: How many rounds are needed per stage?
- Does Stage 2 converge faster (warm start benefit)?
- Is there a plateau we can detect?

**Q3c**: What loss function weights (α, β) optimize the trade-off?
- How much should we prioritize cell-type vs tissue preservation?
- Should these change during optimization?

### 4. Evaluation & Interpretation

**Q4a**: What are the right success metrics?
- Just final activity, or also specificity/coherence?
- Should we consider sequence interpretability?

**Q4b**: How do we validate that improvements are real?
- Need experimental validation eventually
- Can we use cross-validation with held-out data?

**Q4c**: What sequence features distinguish tiered from simple approach?
- Motif composition differences?
- Sequence similarity to natural enhancers?

### 5. Computational Feasibility

**Q5a**: What is the computational budget for pilot experiments?
- Can we afford Phase 1-3 experiments?
- Should we start with just Phase 1?

**Q5b**: Can we parallelize effectively?
- Independent cell types can run in parallel
- Can we use model parallelism for predictions?

**Q5c**: How do we handle long-running experiments?
- Checkpointing strategy?
- Ability to resume failed jobs?

---

## 📋 Proposed Implementation Roadmap

### Step 1: Investigation & Setup (Week 1)

**Tasks**:
- [ ] Locate and inspect tissue-level checkpoint (if exists)
- [ ] Define tissue-to-celltype mapping hierarchy
- [ ] Validate cell type groupings with biological knowledge
- [ ] Test correlation between tissue-level and celltype-level predictions
- [ ] Design initial schema pairs for myotome test case

**Deliverables**:
- `TISSUE_HIERARCHY.json`: Complete mapping
- `model_compatibility_report.md`: Analysis of model consistency
- `schema_pairs/`: Directory with paired schemas for test cases

### Step 2: Pipeline Implementation (Week 2)

**Tasks**:
- [ ] Extend optimization scripts to support staged initialization
- [ ] Implement tissue-level aggregation (if needed)
- [ ] Create schema generation utilities for stage transitions
- [ ] Add tissue preservation term to loss function
- [ ] Implement learning rate scheduling for Stage 2

**Deliverables**:
- `scripts/two_stage_optimization.py`: Main pipeline
- `src/agenticcre/optimization/staged_optimizer.py`: Core logic
- `src/agenticcre/schema/schema_generator.py`: Auto-generate stage schemas

### Step 3: Pilot Experiment (Week 3)

**Tasks**:
- [ ] Run myotome two-stage optimization
- [ ] Run myotome simple baseline (for comparison)
- [ ] Track metrics throughout both approaches
- [ ] Generate trajectory comparison plots
- [ ] Analyze sequence evolution from Stage 1 → Stage 2

**Deliverables**:
- `results/tiered_vs_simple_myotome/`: All outputs
- `reports/pilot_analysis.md`: Initial findings
- Trajectory plots comparing approaches

### Step 4: Analysis & Iteration (Week 4)

**Tasks**:
- [ ] Compare final activities and specificity
- [ ] Motif enrichment analysis
- [ ] Identify if modular structure emerged
- [ ] Tune hyperparameters (α, β, mutation schedule) if needed
- [ ] Decision: Proceed to Phase 2 or iterate?

**Deliverables**:
- `reports/pilot_results.md`: Comprehensive analysis
- `reports/hyperparameter_tuning.md`: Optimization recommendations
- Decision document: Go/No-go for Phase 2

### Step 5: Scale-Up (Weeks 5-8)

**If pilot successful**:
- [ ] Run Phase 2: 5 diverse cell types
- [ ] Automated comparison pipeline
- [ ] Statistical analysis across cell types
- [ ] Identify patterns in when tiered approach excels

**Deliverables**:
- `results/tiered_optimization_phase2/`: All cell type results
- `reports/cross_celltype_analysis.md`: Systematic comparison
- `reports/method_manuscript_draft.md`: Initial manuscript outline

### Step 6: Publication & Method Release (Weeks 9-12)

**If broadly successful**:
- [ ] Write up methodology and results
- [ ] Create tutorial notebooks
- [ ] Package as reusable tool
- [ ] Submit to bioRxiv/peer-reviewed journal

**Deliverables**:
- Manuscript submission
- `examples/tiered_optimization_tutorial.ipynb`
- Updated documentation
- Blog post / Twitter thread

---

## 💭 Expected Outcomes & Success Criteria

### Minimal Success (Proof of Concept)
- [ ] Tiered approach matches simple approach performance on myotome
- [ ] Clear tissue specificity maintained from Stage 1 → Stage 2
- [ ] Interpretable sequence features identified

### Moderate Success (Method Validation)
- [ ] Tiered approach outperforms simple on ≥3/5 test cell types
- [ ] Faster convergence or better specificity observed
- [ ] Modular enhancer structure discovered

### High Success (Significant Contribution)
- [ ] Tiered approach consistently outperforms simple across all cell types
- [ ] Clear biological insights into enhancer architecture
- [ ] Generalizable framework for other organisms/models
- [ ] Publishable methodology in high-impact journal

### Potential Publications
1. **Methods paper**: "Hierarchical optimization for cell-type-specific enhancer design"
2. **Application paper**: "Designing tissue and cell-type specific enhancers in zebrafish"
3. **Perspective paper**: "Incorporating developmental hierarchy in AI-driven sequence design"

---

## 🎓 Key Insights & Design Philosophy

### Core Principle
**Match the optimization strategy to the biological reality**

The success of the initial "simple" myotome optimization suggests that schema design matters enormously. The tiered approach extends this by structuring the optimization trajectory to mirror developmental hierarchy.

### Why This Is More Than Just "Multi-Stage Optimization"

This is **biologically-informed algorithm design**:
- Not just "optimize twice"
- But "optimize according to how biology actually works"
- Tissue identity → Cell type identity is how development proceeds
- We're teaching the algorithm to follow the same path

### Hypothesis Generation

This approach will generate testable hypotheses:
- Do successful sequences have modular structure?
- Are tissue-specific motifs conserved across cell types in that tissue?
- Can we identify "cell-type specifier" motifs distinct from "tissue specifier" motifs?

### Broader Impact

If successful, this framework could extend to:
- **Other organisms**: Mouse, human organoid systems
- **Other modalities**: scRNA-seq prediction, chromatin accessibility
- **Other problems**: Drug design (tissue → cell type), protein engineering (function → specificity)

---

## 📚 References & Related Work

### Biological Background
- Davidson, E. (2006). *The Regulatory Genome* - Gene regulatory networks
- Levine, M. (2010). *Nature* - Transcriptional enhancers in animal development
- Small, S. et al. (1992). *EMBO J* - Even-skipped stripe 2 enhancer architecture

### Computational Methods
- Bengio et al. (2009). *ICML* - Curriculum learning
- Sohn et al. (2020). *NeurIPS* - Progressive learning
- Agarwal & Kelley (2022). *Nature Methods* - Design of regulatory DNA

### Related Approaches
- Hierarchical reinforcement learning (Options framework)
- Coarse-to-fine optimization in computer vision
- Multi-fidelity optimization in engineering

### Validated Tissue Groupings (NEW!)
For implementing tiered optimization with biologically-grounded tissue definitions:
- **[`../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md`](../reference/CELLTYPE_TISSUE_GROUPING_VALIDATION.md)** - Comprehensive validation of 14 zebrafish tissue groups against ZFIN ontology and developmental biology literature (60+ pages)
- **`data/celltype_tissue_groups_refined.json`** - Machine-readable tissue grouping structure with germ layers, developmental origins, and molecular markers
- **[`REWARD_FUNCTION_DESIGN_DEEP_DIVE.md`](REWARD_FUNCTION_DESIGN_DEEP_DIVE.md)** - Integration of tissue groupings into reward function design (see Sections 3.1.3, 4.4, and Appendix A)

**Key Insight**: The validated groupings provide a biologically-grounded definition of the 14 "tissue-level" groups for Stage 1 optimization, replacing ad-hoc clustering approaches.

---

## 🔄 Document Status & Updates

**Version**: 1.0
**Last Updated**: 2025-12-08
**Status**: Research planning phase
**Next Review**: After pilot experiment completion

**Change Log**:
- 2025-12-08: Initial brainstorming and documentation

**Contributors**:
- Yang-Joon Kim (Primary Investigator)
- Claude (AI Assistant) - Brainstorming and documentation

---

## ✉️ Questions & Discussion

For questions or suggestions about this strategy, consider:
1. Validating tissue hierarchy with developmental biology experts
2. Testing model compatibility experimentally
3. Running small-scale pilots before full commitment
4. Consulting computational biology literature for related approaches

**Next immediate action**: Address critical questions (Q1a-Q1c) about model availability before implementation begins.
