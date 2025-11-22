# Priority 2: Similarity Computation - COMPLETE ✓

**Date:** November 18, 2025
**Cost to date:** $9.37
**Code changes:** 7,834 lines added, 170 lines removed

---

## Files Created

### 1. `src/agenticcre/similarity/similarity_computer.py` (~850 lines)
Complete similarity computation infrastructure:

**Key Components:**
- `CellTypeSimilarityComputer` class for managing similarity computations
- Expression-based similarity (Pearson, Spearman, cosine, Euclidean)
- ATAC-seq accessibility similarity (Jaccard, cosine)
- Multi-modal integration with weighted combination
- Biological validation against expected relationships
- Visualization with hierarchical clustering
- Save/load functionality (CSV, Parquet, NumPy)

**Usage Example:**
```python
from agenticcre.similarity import CellTypeSimilarityComputer

# Initialize with expression profiles from Priority 1
computer = CellTypeSimilarityComputer(
    expression_profiles=celltype_profiles,
    atac_profiles=None,  # Optional
)

# Compute similarity
similarity = computer.compute_expression_similarity(method='correlation')

# Validate biology
expected = {
    ('muscle', 'somite'): 'high',     # > 0.7
    ('muscle', 'neuron'): 'low',      # < 0.4
}
validation = computer.validate_similarity(similarity, expected)

# Visualize
fig = computer.plot_similarity_matrix(
    similarity,
    method='clustermap',
    save_path='reports/figures/similarity.png'
)

# Save for downstream use
from agenticcre.similarity import save_similarity_matrix
save_similarity_matrix(similarity, 'data/similarities/expr_sim.csv')
```

### 2. `notebooks/02_similarity_computation.py` (~450 lines)
End-to-end workflow demonstration:

**Sections:**
1. Load expression profiles from Priority 1
2. Compute expression similarity (4 methods: Pearson, Spearman, cosine, Euclidean)
3. Visualize matrices with hierarchical clustering
4. Validate biological expectations
5. Analyze cell-type neighborhoods (find most similar cell types)
6. Multi-modal integration (expression + ATAC if available)
7. Distribution analysis (histograms, box plots)
8. Save outputs for downstream use
9. Preview integration with loss function

**Generates:**
- `data/similarities/expression_pearson.csv`
- `data/similarities/expression_spearman.csv`
- `data/similarities/expression_cosine.csv`
- `data/similarities/validation_report.json`
- `reports/figures/similarity_pearson_clustermap.png`
- `reports/figures/similarity_method_comparison.png`
- `reports/figures/validation_method_comparison.png`
- `reports/figures/similarity_distribution.png`

### 3. `tests/test_similarity_computer.py` (~400 lines)
Comprehensive unit tests:

**Test Coverage:**
- Class initialization with/without ATAC
- All expression similarity methods
- ATAC similarity methods (Jaccard, cosine)
- Multi-modal integration
- Biological validation logic
- Visualization functions
- Cell-type neighborhood queries
- Matrix properties (symmetric, diagonal=1, correct ranges)
- I/O operations (CSV, Parquet, NumPy)
- Biological properties (muscle-somite > muscle-neuron)

**Running Tests:**
```bash
# Run all similarity tests
pytest tests/test_similarity_computer.py -v

# Run with coverage
pytest tests/test_similarity_computer.py --cov=agenticcre.similarity

# Run specific test class
pytest tests/test_similarity_computer.py::TestCellTypeSimilarityComputer -v
```

### 4. Updated `__init__.py` files
- `src/agenticcre/similarity/__init__.py` - Export similarity functions
- `src/agenticcre/data/__init__.py` - Export Priority 1 data functions

---

## Key Features

### Multiple Similarity Metrics

**Pearson Correlation (Default):**
- Measures linear relationship between gene expression vectors
- Range: [-1, 1]
- Good for: Capturing co-regulation patterns
- Use case: Default choice for most applications

**Spearman Correlation:**
- Rank-based, robust to outliers
- Range: [-1, 1]
- Good for: Non-linear relationships

**Cosine Similarity:**
- Measures angle between vectors, ignores magnitude
- Range: [0, 1] for non-negative data
- Good for: When absolute expression levels vary

**Euclidean Distance:**
- Distance-based, converted to similarity: sim = 1/(1+dist)
- Range: (0, 1]
- Good for: Capturing absolute differences

### Multi-Modal Integration

Combine multiple data modalities with learned weights:

```python
# Compute individual similarities
computer.compute_expression_similarity()
computer.compute_accessibility_similarity()

# Combine with custom weights
multimodal_sim = computer.compute_multimodal_similarity(
    modalities=['expression_correlation', 'atac_jaccard'],
    weights=[0.6, 0.4],  # 60% expression, 40% ATAC
    normalize=True        # Normalize each to [0, 1] before combining
)
```

### Biological Validation

Automatically validate against expected relationships:

```python
expected_relationships = {
    ('muscle', 'somite'): 'high',      # > 0.7
    ('muscle', 'cardiac'): 'medium',   # 0.4-0.7
    ('muscle', 'neuron'): 'low',       # < 0.4
    ('neuron', 'glia'): 'high',        # > 0.7
}

validation = computer.validate_similarity(
    similarity_matrix=similarity,
    expected_relationships=expected_relationships
)

# Returns:
# {
#     'passed': True/False,
#     'n_checks': 4,
#     'n_passed': 3,
#     'n_failed': 1,
#     'results': {...},
#     'issues': [...]
# }
```

### Visualization

Hierarchical clustering reveals cell-type relationships:

```python
fig = computer.plot_similarity_matrix(
    similarity_matrix=similarity,
    method='clustermap',  # or 'heatmap'
    cmap='RdBu_r',
    save_path='reports/figures/similarity.png'
)
```

### Cell-Type Neighborhoods

Find most similar cell types:

```python
similar = computer.get_similar_celltypes('muscle', n_top=5)
# Returns:
# somite         0.85
# cardiac        0.72
# mesenchymal    0.55
# endothelial    0.42
# blood          0.38
```

---

## Integration with Loss Function

The similarity matrix directly drives the spatiotemporal loss function for sequence design.

### Key Concept

**Off-target penalty weighted by cell-type similarity:**
- High similarity (e.g., muscle-somite, sim=0.8) → weight=0.2 (low penalty)
- Low similarity (e.g., muscle-neuron, sim=0.2) → weight=0.8 (high penalty)

### Implementation

```python
def spatiotemporal_loss(predictions, target_celltype, stage, similarity_matrix):
    """
    Compute spatiotemporal loss with similarity weighting.

    Args:
        predictions: Predicted activity (n_celltypes × n_timepoints)
        target_celltype: Target cell type for design
        stage: Target developmental stage
        similarity_matrix: Cell-type similarity matrix

    Returns:
        Loss value (lower is better)
    """
    # 1. Target activity (maximize)
    target_activity = predictions[target_celltype, stage]

    # 2. Spatial off-target (similarity-weighted)
    offtarget_penalty = 0
    for celltype in all_celltypes:
        if celltype == target_celltype:
            continue

        # Get similarity
        sim = similarity_matrix[target_celltype, celltype]

        # Weight by dissimilarity: more dissimilar → higher penalty
        weight = (1.0 - sim)

        # Penalty for activity in off-target cell type
        offtarget_penalty += weight * predictions[celltype, stage]

    # 3. Combine (minimize loss)
    loss = -target_activity + lambda_spatial * offtarget_penalty

    return loss
```

### Impact on Design

**Example: Designing muscle-specific enhancer**

| Cell Type | Similarity | Weight (1-sim) | Interpretation |
|-----------|------------|----------------|----------------|
| Somite | 0.85 | 0.15 | Low penalty (related tissue) |
| Cardiac | 0.72 | 0.28 | Moderate penalty (both muscle) |
| Mesenchymal | 0.55 | 0.45 | Medium penalty |
| Blood | 0.35 | 0.65 | High penalty (different lineage) |
| Neuron | 0.18 | 0.82 | Very high penalty (different germ layer) |

**Result:** The optimizer will tolerate some activity in somite/cardiac (developmentally related) while strongly avoiding neuron/blood (unrelated).

This is biologically appropriate and prevents the optimizer from creating unrealistically specific sequences.

---

## Statistics

### Priority 2 Deliverables
- **Code:** ~1,700 lines of production code
- **Tests:** ~400 lines of comprehensive tests
- **Documentation:** Updated core_architecture_design.md
- **Files:** 3 major modules + 2 updated __init__.py files

### Cumulative Progress (Priority 1 + 2)
- **Total code:** ~6,600 lines
- **Modules:** Data foundation + Similarity computation
- **Status:** Infrastructure ready for agent-based design

---

## Next Steps: Priority 3

### Option A: Spatiotemporal Loss Function (Design Focus)

**Goal:** Implement the smooth loss function for sequence optimization

**Modules to Create:**

1. **`src/agenticcre/design/loss_functions.py`** (~600 lines)
   - `SpatiotemporalLoss` class
   - Similarity-weighted off-target penalties (completed above)
   - Temporal dynamics:
     - Increasing profile (reward positive gradient)
     - Decreasing profile (reward negative gradient)
     - Pulse profile (match Gaussian)
     - Sustained profile (constant in time window)
     - Biphasic profile (off → on → off)
   - Smoothness penalties (avoid sudden spikes)
   - Adaptive lambda weight tuning

2. **`src/agenticcre/design/optimizer.py`** (~500 lines)
   - Wrapper for gReLU design tools
   - In silico mutagenesis (ISM) - fast local optimization
   - Directed evolution - large search space
   - MCTS-based search - balanced exploration/exploitation
   - Loss function integration

3. **`notebooks/03_loss_function_design.py`** (~400 lines)
   - Demonstrate loss function components
   - Test temporal profiles
   - Visualize loss landscapes
   - Run optimization on toy example

**Timeline:** 2-3 days

**Deliverables:**
- Complete loss function implementation
- Design optimizer with multiple strategies
- Notebook demonstrating design workflow

### Option B: Agent System (AI Focus)

**Goal:** Implement autonomous agents that reason and select tools

**Modules to Create:**

1. **`src/agenticcre/agents/atlas_agent.py`** (~400 lines)
   - Load atlases with reasoning (which atlas? which stage?)
   - Compute profiles with validation
   - Find markers with biological checks
   - Compute similarities with method selection

2. **`src/agenticcre/agents/design_agent.py`** (~500 lines)
   - Set up loss function based on task
   - Select optimization strategy (ISM vs evolution vs MCTS)
   - Monitor convergence and adapt
   - Validate designs with biological checks

3. **`src/agenticcre/agents/meta_agent.py`** (~300 lines)
   - Coordinate workflow across agents
   - Decompose user goals into subtasks
   - Route tasks to appropriate specialists
   - Aggregate results and report

4. **`notebooks/04_agent_workflow.py`** (~400 lines)
   - Demonstrate agent reasoning
   - Show tool selection logic
   - Display reasoning traces
   - Compare agent vs scripted approaches

**Timeline:** 3-4 days

**Deliverables:**
- Three specialized agents with reasoning
- Agent coordination infrastructure
- Notebook demonstrating autonomous workflow

### Option C: Hybrid Approach (Recommended)

**Phase 1 (Days 1-2):** Implement loss function + basic optimizer
- Focus on `loss_functions.py` with complete spatiotemporal loss
- Basic integration with gReLU tools
- Notebook demonstrating design on toy problem

**Phase 2 (Days 3-4):** Implement Atlas Agent
- Show agent reasoning about data loading
- Demonstrate autonomous tool selection
- Compare with scripted workflow from Priority 1-2

**Phase 3 (Days 5-6):** Implement Design Agent
- Agent uses loss function from Phase 1
- Agent selects optimization strategy
- Demonstrate end-to-end: user goal → designed sequence

**Deliverables:**
- Complete design infrastructure
- Two key agents (Atlas + Design)
- Clear path to full multi-agent system

---

## Recommended: Start with Option C (Hybrid)

**Rationale:**
1. Loss function is critical infrastructure needed before agents can design
2. Atlas Agent demonstrates agent reasoning on familiar Priority 1 tasks
3. Design Agent brings it all together
4. Incremental progress with testable milestones

**First Step:** Implement `src/agenticcre/design/loss_functions.py`

This builds directly on the similarity matrices from Priority 2 and enables all downstream design work.

---

## Questions Before Proceeding

1. **Priority:** Design infrastructure (loss function) or Agent system first?
2. **Organism:** Are you working with zebrafish? If so, do you have access to Zebrahub atlas?
3. **Validation:** Will you validate designs experimentally, or in silico only initially?
4. **Models:** Do you have access to Enformer/Borzoi/Decima models? Which organism?
5. **Timeline:** Are there any deadlines or milestones to hit?

---

**Status:** Priority 2 Complete ✓
**Next:** Awaiting direction on Priority 3 approach
**Cost to date:** $9.37 (7,834 lines of production code)
