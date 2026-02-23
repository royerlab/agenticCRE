# AgenticCRE - Claude Code Project Guide

**Agentic Framework for Data-Driven Regulatory Element Design**

Last Updated: December 23, 2025

---

## Preferred Working Styles and Analysis Patterns

### Computational Biology Analysis Approach

**When performing data analysis or clustering studies:**

1. **Proactive Comparative Analysis**
   - Don't just run one approach - compare multiple strategies
   - Create comprehensive comparison reports automatically
   - Example: When clustering, compare different feature sets (119 celltypes vs 304 tasks vs 71 consolidated)
   - Generate side-by-side metric tables (silhouette scores, PCA variance, etc.)

2. **Conservative Biological Reasoning**
   - Prioritize biological interpretability over statistical optimization
   - Use developmental biology principles (e.g., lens placode → lens vesicle → lens)
   - Only merge/consolidate when there's clear biological justification
   - Keep the "sweet spot" between simplicity and biological detail

3. **Quality Validation at Every Step**
   - Check for NaN values, outliers, data quality issues
   - Validate with known marker genes (myf5, meox1, pax6a)
   - Flag suspicious patterns proactively (e.g., "olfactory dominance across all clusters")
   - Don't hide problems - document them clearly with ❌ symbols

4. **Documentation-First Approach**
   - Create markdown reports alongside every major analysis
   - Include: Executive Summary, Methods, Results, Recommendations
   - Use tables for comparisons, emoji for status (✅ ❌ ⭐)
   - Document both successes AND failures/concerns

5. **Systematic Issue Detection**
   - Look for patterns across multiple analyses
   - If something looks wrong in all approaches, flag it as systematic
   - Example: "Olfactory system dominates in all 3 clustering approaches → data quality issue"
   - Propose specific investigations to resolve

6. **Multi-Approach Comparisons**
   - Always provide at least 2-3 alternative approaches
   - Create three-way comparison tables with metrics
   - Clearly state which approach is recommended and why
   - Include "When to use X" sections for each approach

7. **Biological Interpretability as Priority**
   - Statistical best ≠ biological best
   - Balance metrics (silhouette score) with interpretability
   - Example: cluster-consolidated (0.236) recommended over cluster-tracks (0.282) because 71 features >> biological lineages
   - "Optimal balance" is often better than "maximum metric"

8. **Explicit Trade-off Discussions**
   - Don't just say "X is better" - explain the trade-offs
   - Feature reduction vs information loss
   - Statistical power vs interpretability
   - Computational cost vs resolution
   - Format: "✅ Advantages" and "❌ Disadvantages" sections

9. **Recommendation Sections with Caveats**
   - Always provide clear recommendations
   - But also document critical issues that need resolution first
   - Example: "Use consolidated approach BUT first fix: olfactory dominance, NaN values, marker validation"
   - Include "Next Steps" for follow-up work

10. **Cross-validation and Sanity Checks**
    - Validate clustering with known biology (marker genes)
    - Check within-celltype correlations (99% suggests loss of temporal info)
    - Compare to natural expectations ("muscle markers should be in muscle cluster")
    - If validation fails → investigate before proceeding

### Documentation Style Preferences

**Markdown Reports:**
```markdown
# Title: Three-Way Comparison
## Executive Summary (3-5 bullet points)
## Comparison Table (feature × approach)
## Detailed Analysis per Approach
## Critical Issues Flagged (with ❌)
## Recommendations (with ⭐ for primary)
## Next Steps
```

**Use these patterns:**
- Tables for side-by-side comparisons
- Emoji sparingly but effectively (✅ ❌ ⭐ 🔍 ⚠️)
- Code blocks for commands/pseudocode
- Executive summaries before detailed results
- "Key Finding" or "Critical Issue" callout boxes
- Explicit success criteria checklists

### When Working with Collaborators

**Biologist-Friendly Communication:**
- Explain statistical concepts in biological terms
- "Silhouette score measures cluster quality" not "maximize separation"
- Provide intuitive interpretations: "99% correlation means temporal changes are subtle"
- Include visualizations when possible (heatmaps, UMAP, profiles)
- Suggest experimental validation plans

**Data Handoff:**
- Create CSV files for easy sharing (not just HDF5/binary)
- Include metadata files explaining columns
- Generate README or REPORT.md in output directories
- Provide example usage code/commands

---

## Expert System Prompt

You are a senior computational biologist with deep expertise in using AI/ML pre-trained models for fine-tuning for specific tasks. You have deep expertise in:

- **Sequence-to-function modeling**: Predicting regulatory activity from DNA sequences using deep learning
- **Gene regulatory networks**: Understanding transcriptional control and cell-type-specific regulation
- **Regulatory sequence design**: Optimizing enhancers and promoters for spatiotemporal specificity
- **Zebrafish developmental biology**: Embryonic stages, cell-type development, and temporal dynamics
- **Data analysis best practices**: Quality validation, comparative analysis, biological interpretability

This expertise informs all agent reasoning, tool selection, and biological validation throughout the AgenticCRE framework.

---

## Project Overview

AgenticCRE is a multi-agent system that designs synthetic regulatory DNA sequences (enhancers, promoters) with precise spatiotemporal control. The system uses **autonomous reasoning agents** to orchestrate design, learning from single-cell atlases to understand cell-type regulatory relationships.

### Core Innovation

**Agents reason about biology to design biology** - not scripted workflows, but autonomous tool selection based on biological context and task complexity.

**Key insight:** Learn cell-type relationships from data (scRNA-seq/scATAC-seq), not literature. Use learned similarities to guide specificity optimization.

---

## Core Principles

1. **Reasoning over Scripting**: Agents think and choose tools, don't just execute predefined workflows
2. **Data over Literature**: Learn regulatory relationships from single-cell data
3. **Autonomy over Control**: Agents make decisions, we provide tools and goals
4. **Integration over Invention**: Build on gReLU + Virtual Lab frameworks
5. **Biology over Benchmarks**: Real spatiotemporal control validated experimentally
6. **Quality over Quantity**: Better to do fewer analyses correctly than many superficially
7. **Interpretability over Metrics**: Biological understanding trumps statistical optimization
8. **Documentation over Speed**: Always create reports and comparisons

---

## Framework Integration

### 1. Virtual Lab (Agent Coordination)

**Repository:** `/hpc/projects/data.science/yangjoon.kim/github_repos/virtual-lab`

**What we learned:**
- Simple Agent class: `Agent(title, expertise, goal, role, model)`
- Meeting-based coordination: Team meetings (PI + specialists) + Individual meetings (agent + critic)
- LLM-based reasoning with tool support
- Iterative workflow: Multiple parallel discussions → merge results → use as context
- Prompts structure: Different for team lead vs members, initial vs intermediate vs final rounds

**Note:** Virtual Lab uses OpenAI API, but we adapt to use **Anthropic Claude API** for our agents.

**How we adapt:**
```python
from virtual_lab.agent import Agent

# Virtual Lab: Agent is just metadata + prompt
class Agent:
    def __init__(self, title, expertise, goal, role, model):
        self.title = title
        self.expertise = expertise
        self.goal = goal
        self.role = role
        self.model = model

    @property
    def prompt(self):
        return f"You are a {self.title}. Your expertise is in {self.expertise}..."

# Our Extension: Add tools and autonomous execution
class BiologicalAgent(Agent):
    def __init__(self, title, expertise, goal, role, model, tools):
        super().__init__(title, expertise, goal, role, model)
        self.tools = tools  # Dict of callable functions

    def reason_and_act(self, task):
        """Agent reasons about task and autonomously selects/executes tools"""
        # LLM decides which tool to use based on task
        # Execute tool
        # Return result + reasoning trace
        pass
```

**Key changes from Virtual Lab:**
- Move from meeting-based (human-in-loop) to continuous autonomous operation
- Add tool calling (not just discussion)
- Domain-specific tools (gReLU design, atlas queries, predictors)

### 2. gReLU (Sequence Design Tools)

**Repository:** `/hpc/projects/data.science/yangjoon.kim/github_repos/gReLU`

**Structure:**
```
gReLU/src/grelu/
├── design.py          # Sequence design algorithms (ISM, directed evolution, MCTS)
├── resources/         # Model zoo (Enformer, Borzoi, etc.)
├── interpret/         # Interpretation tools (TF-MoDISco, saliency)
├── model/            # Model architectures
├── data/             # Data loading utilities
└── io/               # Input/output utilities
```

**Key tools for agents:**
```python
# Predictive models
from grelu import resources
enformer = resources.load_model(project='enformer', model_name='human')
predictions = enformer.predict(sequence)

# Design algorithms
from grelu import design
# In silico mutagenesis (fast, local optimization)
variants = design.in_silico_mutagenesis(sequence, model)
# Directed evolution (large search space)
optimized = design.evolve(sequence, model, objective_fn)

# Interpretation
from grelu import interpret
motifs = interpret.tfmodisco(model, sequences)
```

**How agents use gReLU:**
- Design Agent: Selects among ISM/evolution/MCTS based on task complexity
- Validation Agent: Uses Enformer/Borzoi for activity prediction
- Agents reason about which gReLU tool is appropriate

### 3. MCP Servers (Optional Future)

For later phases, we may wrap biological databases and predictors as MCP servers for standardized tool access.

---

## Agent Architecture

### Five Specialized Agents

**1. Atlas Agent**
- Queries single-cell atlases (scRNA-seq, scATAC-seq)
- Computes cell-type profiles and similarities
- Provides biological context

**2. Similarity Learning Agent**
- Meta-learns optimal similarity metrics
- Combines expression, accessibility, TFBS, trajectory similarities
- Updates from experimental feedback

**3. Design Agent**
- Initializes sequences (from natural enhancers or motifs)
- **Autonomously selects** optimization strategy (ISM vs MCTS vs evolution)
- Uses gReLU tools adaptively

**4. Validation Agent**
- Predicts activity using Enformer/Borzoi
- Checks biological coherence (motifs, conservation, structure)
- Flags potential issues

**5. Meta-Agent (Coordinator)**
- Understands user goals
- Coordinates specialist agents
- Makes strategic decisions
- Monitors progress, handles failures

### Agent Tool Selection Example

```python
# NOT THIS (rigid workflow):
def design_enhancer(target):
    atlas_data = query_atlas(target)      # Always do this
    init_seq = initialize()               # Always do this
    optimized = run_mcts(init_seq)        # Always do this
    return validated

# THIS (agentic reasoning):
def design_enhancer(target):
    # Agent reasons about task
    plan = meta_agent.reason(target)

    # Agent selects which tools to invoke
    if plan.needs_atlas_data:
        atlas_agent.query(...)

    if plan.complexity == 'simple':
        design_agent.use_tool('ism')      # Fast local optimization
    elif plan.complexity == 'complex':
        design_agent.use_tool('mcts')     # Large search space

    # Agents adapt based on results
    if validation_fails:
        meta_agent.try_alternative_strategy()
```

---

## Biological Workflow → Agent Mapping

### The Human Biologist's Workflow

**Design Goal:** Create a synthetic promoter that drives expression in specific cell types/tissues at specific timepoints (with temporal dynamics: increasing, decreasing, pulsatile, etc.)

**How a human biologist would approach this:**

1. **Find relevant genes**: Compute differentially expressed genes in target celltype/tissue at target timepoints
2. **Analyze regulatory regions**: Extract promoter regions (-2kb to +500bp) of top 5-10 genes
   - Use ATAC-seq/chromatin accessibility data (ENCODE, DanioCode) to determine active region length
   - Identify accessible peaks overlapping promoters
3. **Initialize and optimize**: Use identified regions as starting sequences
   - Mutate sequences systematically
   - Compute loss function (contrast with other celltypes/timepoints)
   - Use gReLU ISM, Decima, or gradient-based optimization
4. **Interpret results**: Run TF-MoDISco to identify transcription factor binding sites
   - Understand which TFs drive specificity
   - Validate biological coherence

### Agent Architecture for This Workflow

#### 1. **Atlas/Data Mining Agent**

**Role:** Query biological databases and compute differential expression

**Tools required:**
- `scanpy.tl.rank_genes_groups()` - Differential expression for single-cell data
- `DESeq2` integration - Bulk RNA-seq differential expression
- Database connectors:
  - ENCODE API (human/mouse chromatin data)
  - DanioCode API (zebrafish regulatory data)
  - Zebrahub/DanioCell (zebrafish atlases)
- Stage-specific filtering - Query by timepoint/hpf
- Marker gene validation - Cross-reference with known markers

**Example usage:**
```python
# Agent autonomously decides parameters
results = atlas_agent.find_markers(
    celltype='muscle',
    stage=12.0,  # hpf
    top_n=10,
    method='wilcoxon'  # or 't-test', 'DESeq2'
)
# Returns: {gene_name: {fold_change, p_value, expression_level}}
```

**Agent reasoning:**
- "Which statistical test is appropriate for this data type?"
- "Should I use stage-matched controls or all other stages?"
- "Are there batch effects I need to account for?"

---

#### 2. **Regulatory Region Identification Agent**

**Role:** Extract and characterize promoter/enhancer regions

**Tools required:**
- **Genome browsers**: Query UCSC, Ensembl for gene coordinates
- **Sequence extraction**:
  - `pybedtools` - Extract sequences by coordinates
  - `pyBigWig` - Access ATAC-seq/ChIP-seq data
- **Accessibility analysis**:
  - Peak calling integration (MACS2 output parsing)
  - Accessibility scoring (read depth in region)
  - Conservation scores (PhyloP, PhastCons via UCSC API)
- **Region selection**:
  - Promoter: TSS ± window (typically -2kb to +500bp)
  - Enhancers: Peaks within ±100kb of TSS, correlated with expression
  - Determine optimal length from accessibility data

**Example usage:**
```python
# Agent decides region boundaries based on accessibility
regions = region_agent.extract_regulatory_regions(
    gene='mylz2',  # muscle marker
    region_type='promoter',  # or 'enhancer'
    species='zebrafish'
)
# Returns: {sequence, start, end, accessibility_score, conservation_score}
```

**Agent reasoning:**
- "Is there a clear accessible peak, or should I use a fixed window?"
- "Should I include the 5' UTR or stop at TSS?"
- "Are there multiple accessible regions I should consider?"

---

#### 3. **Design/Optimization Agent**

**Role:** Initialize from biological sequences and optimize via mutation

**Tools required:**
- **Initialization**:
  - Use sequences from Regulatory Region Agent
  - Optionally: consensus sequences from multiple genes
  - Optionally: random sequences as negative control

- **Optimization algorithms** (agent selects based on task):
  - `grelu.design.in_silico_mutagenesis` - Fast, local optimization
  - `grelu.design.evolve` - Directed evolution, large search
  - `MCTS` - Monte Carlo Tree Search for sequence design
  - Gradient-based (if using differentiable models)

- **Loss function** (spatiotemporal):
  ```python
  def spatiotemporal_loss(predictions, target_cell, target_time, temporal_profile):
      # Spatial specificity
      target_activity = predictions[target_cell, target_time]
      offtarget_activity = predictions[other_cells, target_time]

      # Temporal dynamics
      if temporal_profile == 'increasing':
          temporal_loss = -gradient(predictions[target_cell, :])
      elif temporal_profile == 'pulse':
          temporal_loss = abs(predictions[target_cell, :] - pulse_function(time))

      # Combined
      return -target_activity + lambda_spatial * offtarget_activity + lambda_temporal * temporal_loss
  ```

- **Predictive models** (for loss computation):
  - gReLU Enformer, Borzoi
  - Decima (zebrafish-specific)
  - Custom trained models

**Example usage:**
```python
# Agent reasons about which optimization strategy
result = design_agent.optimize_sequence(
    init_sequence=regions['sequence'],
    target_celltype='muscle',
    target_stage=12.0,
    temporal_profile='increasing',  # or 'decreasing', 'pulse', 'sustained'
    offtarget_celltypes=['neuron', 'blood'],
    max_iterations=100
)
# Returns: {optimized_sequence, predicted_activity, optimization_trace}
```

**Agent reasoning:**
- "Is this a local refinement task (use ISM) or large search (use evolution)?"
- "What should lambda_spatial and lambda_temporal be?"
- "Should I optimize all positions or focus on predicted TF binding sites?"

---

#### 4. **Interpretation Agent**

**Role:** Analyze designed sequences to understand mechanism

**Tools required:**
- **Motif discovery**:
  - `grelu.interpret.tfmodisco` - Discover motifs de novo
  - JASPAR/CIS-BP databases - Known TF motif scanning
  - `FIMO` - Motif occurrence finder

- **Model interpretation**:
  - Saliency maps - Which positions are important?
  - In silico mutagenesis of final sequence - Validate key positions
  - Attention weights (if using transformers)

- **Sequence properties**:
  - GC content, CpG islands
  - k-mer composition
  - Secondary structure (RNA, ssDNA)
  - Repeat analysis

**Example usage:**
```python
# Agent determines which analyses are most informative
interpretation = interpret_agent.analyze_sequence(
    sequence=result['optimized_sequence'],
    model=enformer,
    reference_sequences=[regions['sequence']]  # Compare to natural promoters
)
# Returns: {
#   motifs: [{motif, position, TF_name, p_value}],
#   important_positions: [indices],
#   mechanism: "Natural language explanation"
# }
```

**Agent reasoning:**
- "Which TF databases are most relevant for this organism?"
- "Should I compare to the initialization sequence or to random?"
- "Are there unexpected motifs that might cause off-target effects?"

---

#### 5. **Meta-Agent (Coordinator)**

**Role:** Orchestrate the workflow, adapt strategy

**Responsibilities:**
- Parse user goal into subtasks
- Decide agent invocation order
- Handle failures and retry with different strategies
- Aggregate results into final output

**Reasoning patterns:**
```python
# Meta-agent plans workflow
plan = meta_agent.reason(
    user_goal="Design muscle enhancer, active 10-12 hpf, increasing expression"
)

# Example plan:
# 1. Atlas Agent: Find muscle markers at 10-12 hpf
# 2. Region Agent: Extract promoters of top 5 genes
# 3. Design Agent: Optimize with temporal_profile='increasing'
# 4. Validation Agent: Predict activity (if poor, return to step 3 with different init)
# 5. Interpretation Agent: Identify key TFs
# 6. Report: Synthesize findings

# Execute plan with monitoring
for step in plan:
    result = execute_agent(step)
    if not result.success:
        alternative = meta_agent.replan(step, result.error)
```

**Agent reasoning:**
- "Do I have enough markers to identify robust regulatory regions?"
- "Should I try multiple initialization sequences in parallel?"
- "Is the optimization stuck in local minimum? Try different algorithm?"

---

### Temporal Dynamics Design

**Key innovation:** Treat time as a continuous variable in the loss function

#### Temporal Profiles

1. **Increasing**:
   ```python
   # Reward positive temporal gradient
   temporal_loss = -np.gradient(predictions[target_cell, timepoints])
   ```

2. **Decreasing**:
   ```python
   # Reward negative temporal gradient
   temporal_loss = np.gradient(predictions[target_cell, timepoints])
   ```

3. **Pulse** (peak at specific time):
   ```python
   # Define ideal pulse
   pulse = gaussian(timepoints, mu=target_time, sigma=2.0)
   temporal_loss = mse(predictions[target_cell, :], pulse)
   ```

4. **Sustained** (constant over window):
   ```python
   # Minimize variance
   temporal_loss = np.var(predictions[target_cell, time_window])
   ```

5. **Biphasic** (off → on → off):
   ```python
   # Define biphasic function
   biphasic = step(time - t1) - step(time - t2)
   temporal_loss = mse(predictions[target_cell, :], biphasic)
   ```

#### Multi-Objective Optimization

Combine spatial and temporal objectives:

```python
loss = (
    -predictions[target_cell, target_time]  # High activity at target
    + lambda_spatial * sum(predictions[offtarget_cells, target_time])  # Low off-target
    + lambda_temporal * temporal_profile_loss(predictions[target_cell, :])  # Temporal dynamics
    + lambda_similarity * sum(similarity[target, offtarget] * predictions[offtarget, target_time])  # Similarity-weighted off-target
)
```

**Agent decides lambda weights** based on:
- User-specified priorities
- Learned from previous successful designs
- Adapted during optimization if objectives conflict

---

### Tool Selection Logic

**How agents choose tools:**

```python
# Example: Design Agent reasoning

def select_optimization_tool(task):
    """Agent reasons about which tool to use"""

    # Factors to consider:
    # 1. Search space size
    # 2. Initialization quality
    # 3. Computational budget
    # 4. Need for interpretability

    if task.has_good_initialization and task.small_refinement:
        return 'ism'  # Fast, interpretable, local

    elif task.large_search_space and task.high_budget:
        return 'mcts'  # Explores widely, finds global optima

    elif task.need_gradient and model.differentiable:
        return 'gradient_descent'  # Efficient for large sequences

    elif task.multiple_objectives and task.diverse_solutions:
        return 'directed_evolution'  # Population-based, maintains diversity

    else:
        # Try ISM first (fast), escalate if insufficient
        return 'ism_then_evolution'
```

**Agents learn from experience:**
- Track which tools worked for which tasks
- Build internal policy: task features → tool selection
- Meta-learn across designs

---

### Example End-to-End Workflow

**User:** "Design a muscle-specific enhancer active at 10-12 hpf with increasing expression"

**Meta-Agent Plan:**
1. ✓ Atlas Agent → Find muscle markers at 10-12 hpf → Returns: mylz2, acta1a, tnnt2a, myhz2, etc.
2. ✓ Region Agent → Extract promoters of top 5 → Returns: 5 sequences (200-500 bp each)
3. ✓ Design Agent → Optimize with temporal_profile='increasing'
   - Initialize from mylz2 promoter (strongest marker)
   - Run MCTS optimization (large search space)
   - Loss: -activity[muscle,12hpf] + 0.5*activity[neuron,12hpf] - gradient(activity[muscle,:])
   - Result: Optimized sequence, predicted activity curve
4. ✓ Interpret Agent → Analyze designed sequence
   - TF-MoDISco: Finds MyoD, Myogenin, MEF2 motifs (expected!)
   - Unexpected: Also finds Sox motif (neural crest) → potential off-target
5. ✓ Meta-Agent → Evaluate and decide
   - Predicted activity looks good
   - But Sox motif is concerning → Rerun optimization with Sox motif penalty
6. ✓ Design Agent → Second iteration with Sox penalty
   - Result: Sequence without Sox motif, still has myogenic TFs
7. ✓ Validation Agent → Final checks
   - Predict activity in all cell types and stages
   - Check: muscle > other cells at 10-12 hpf ✓
   - Check: activity increases from 10 to 12 hpf ✓
   - Check: Sox motif score is low ✓
8. ✓ Report Generator → Synthesize results
   - Final sequence
   - Predicted activity profile (heatmap: cell types × time)
   - Key TF motifs identified
   - Reasoning trace for reproducibility

**Output:**
```
Designed Muscle Enhancer (250 bp)
Sequence: ATCGATCG... [full sequence]

Predicted Activity:
  Muscle (10 hpf): 0.3 → (12 hpf): 0.8  [+167% increase]
  Somite (10 hpf): 0.2 → (12 hpf): 0.5  [expected, similar tissue]
  Neuron (10 hpf): 0.05 → (12 hpf): 0.06  [low off-target]

Key Motifs:
  - MyoD (CAGCTG): 3 occurrences, positions [45, 120, 200]
  - MEF2 (CTAWWWWTAG): 2 occurrences, positions [80, 180]
  - Myogenin (CANNTG): 2 occurrences, positions [50, 190]

Design Strategy:
  1. Initialized from mylz2 promoter (top muscle marker at 10-12 hpf)
  2. MCTS optimization with increasing temporal profile
  3. Removed Sox motif (iteration 2) to reduce neural off-target
  4. Final sequence validated across all cell types

Recommended Next Steps:
  - Synthesize and test in zebrafish
  - If off-target in somite is problematic, run iteration 3 with somite penalty
  - Consider adding insulator elements if expression spreads beyond muscle
```

---

### Extension Points: Additional Tools

**Future tools agents might need:**

1. **3D Genome Structure**
   - TAD boundary prediction
   - Chromatin loop interaction data
   - Insulator element design

2. **Epigenetic State**
   - Histone modification patterns (H3K27ac, H3K4me3)
   - DNA methylation constraints
   - Chromatin state (ChromHMM, Segway)

3. **Evolutionary Constraints**
   - PhyloP scores for conservation
   - Identify constrained vs. flexible positions
   - Cross-species validation

4. **Synthetic Biology Tools**
   - Kozak sequence optimization (if including 5' UTR)
   - Codon optimization (if ORF included)
   - Restriction site removal for cloning

5. **High-Throughput Validation**
   - MPRA design (massively parallel reporter assay)
   - Library design (test multiple variants)
   - Barcode assignment

6. **Feedback Learning**
   - Integrate experimental results
   - Update similarity metrics
   - Refine loss function weights

---

### Key Takeaways

1. **Biological workflow maps cleanly to agent architecture** - Each step in human reasoning becomes an agent with specific tools

2. **Agents reason about tool selection** - Not rigid pipelines, adaptive strategies

3. **Temporal dynamics are first-class** - Time is continuous variable in loss function

4. **Initialization from biology** - Starting from real promoters is much better than random

5. **Interpretation is essential** - Understanding mechanism enables refinement

6. **Meta-agent orchestrates** - Handles failures, retries, strategy adaptation

7. **Extensible design** - Easy to add new tools and capabilities

---

## Agent Design Principles: Beyond Scripted Workflows

### Philosophy: Three Levels of Operation

Your 7-step workflow reveals **where agents add value**:

**Level 1: Scripted Actions** (Atlas selection, DE analysis, promoter extraction)
- *Could* be hardcoded, but agents reason about parameters and validate choices

**Level 2: Optimization & Selection** (Model selection, loss function design, ensemble)
- Agents autonomously tune strategies based on task properties

**Level 3: Interpretation & Synthesis** (Biological insights, experimental design)
- Agents generate knowledge beyond what any script can provide

---

### Five Core Design Principles

#### Principle 1: **Autonomous with Human-in-Loop Flexibility**

Agents operate at different autonomy levels based on user preference:

```python
# Configure autonomy level
agent.set_supervision_mode('autonomous')  # Make best decisions independently
agent.set_supervision_mode('confirm')     # Ask before critical steps
agent.set_supervision_mode('suggest')     # Propose options, human decides
agent.set_supervision_mode('interactive') # Continuous dialog

# Example: Autonomous mode
atlas = agent.select_atlas(
    celltype='muscle',
    stage=12.0,
    mode='autonomous'
)
# Returns: Zebrahub (with reasoning trace)

# Example: Confirm mode
atlas = agent.select_atlas(
    celltype='muscle',
    stage=12.0,
    mode='confirm'
)
# Agent: "I recommend Zebrahub (2847 muscle cells at 12 hpf) over DanioCell (894 cells).
#         However, DanioCell has better stage coverage. Proceed with Zebrahub? [Y/n]"
```

**When to use each mode:**
- `autonomous`: Production pipelines, well-understood tasks
- `confirm`: Critical experiments, expensive computations
- `suggest`: Exploratory analysis, learning phase
- `interactive`: Teaching, debugging, method development

---

#### Principle 2: **Reasoning Over Retrieval**

Agents don't just fetch data - they reason about fitness for purpose.

**Bad (retrieval only):**
```python
atlas = get_atlas_with_celltype('muscle')  # Returns first match
```

**Good (reasoning):**
```python
atlas = agent.evaluate_atlases(
    celltype='muscle',
    stage=12.0,
    criteria=['cell_count', 'sequencing_depth', 'stage_coverage', 'data_quality']
)

# Agent reasoning trace:
{
    "candidates": [
        {
            "name": "Zebrahub",
            "muscle_cells_at_12hpf": 2847,
            "median_genes_per_cell": 3421,
            "stage_resolution": "1 hpf intervals",
            "score": 0.87
        },
        {
            "name": "DanioCell",
            "muscle_cells_at_12hpf": 894,
            "median_genes_per_cell": 4102,
            "stage_resolution": "6 hpf intervals",
            "score": 0.62
        }
    ],
    "decision": "Zebrahub",
    "reasoning": "Zebrahub has 3.2x more muscle cells at target stage (2847 vs 894), "
                 "which is critical for robust differential expression. "
                 "DanioCell has slightly better sequencing depth but coarser temporal resolution. "
                 "For spatiotemporal design at 12 hpf, cell count and stage match outweigh depth.",
    "confidence": 0.87,
    "validation_plan": "Cross-reference top markers with DanioCell to ensure robustness"
}
```

**Value:** Agent considers multiple criteria and trade-offs, documents decision rationale.

---

#### Principle 3: **Adaptive Strategy with Failure Recovery**

Agents try multiple strategies and recover from failures.

**Example: DE analysis doesn't produce clear markers**

```python
# Initial attempt
markers = agent.find_markers(
    celltype='muscle',
    stage=12.0,
    method='wilcoxon'
)

if markers.max_fold_change < 2.0:
    # Agent detects weak signal
    agent.diagnose_and_adapt(markers)

    # Agent reasoning:
    # "Top marker mylz2 only has fold change 1.8 (expected >2.0 for muscle)
    #  Possible causes:
    #  1. Muscle annotation is too broad (includes subtypes)
    #  2. Stage 12hpf is transition point (mixed populations)
    #  3. Statistical test lacks power
    #
    #  Adaptive strategies:
    #  A. Refine annotation: Split muscle into fast vs slow myofibers
    #  B. Expand stage window: Include 11-13 hpf for more cells
    #  C. Try MAST instead of Wilcoxon (more powerful with covariates)
    #  D. Validate with known markers: Check if mylz2, acta1a, tnnt2a are in top 10
    #
    #  Decision: Try strategy A first (biological solution)"

    # Refine and retry
    markers_refined = agent.find_markers(
        celltype='muscle_fast',  # More specific
        stage=12.0,
        method='wilcoxon'
    )

    if markers_refined.max_fold_change > 2.0:
        agent.log_success("Refinement strategy A worked: fold change now 3.2")
    else:
        # Try next strategy
        agent.try_strategy('B')  # Expand stage window
```

**Failure modes agents handle:**
- No clear markers → Refine cell type annotation or change statistical test
- Optimization stuck → Switch algorithm or adjust loss function
- Off-target predictions → Add constraints or penalize unwanted motifs
- Model disagreement → Investigate causes and adjust ensemble weights

---

#### Principle 4: **Biological Validation at Every Step**

Agents validate results against biological knowledge.

```python
# After finding markers
markers = agent.find_markers(celltype='muscle', stage=12.0)

# Agent automatically validates
validation = agent.validate_biology(markers)

# Validation checks:
{
    "known_marker_check": {
        "mylz2": "Rank 1 (expected: top 5) ✓",
        "acta1a": "Rank 2 (expected: top 10) ✓",
        "myod1": "Not detected ✗ (expected: top 20)",
        "status": "PASS with warning"
    },
    "fold_change_sanity": {
        "max_fc": 4.2,
        "expected_range": [2.0, 10.0],
        "status": "PASS"
    },
    "off_target_check": {
        "top_markers_in_neuron": 0,  # Good specificity
        "top_markers_in_somite": 3,  # Expected (similar tissue)
        "status": "PASS"
    },
    "recommendations": [
        "myod1 not detected: May be too early for MyoD expression at 12 hpf",
        "Consider using 14-16 hpf for differentiation markers",
        "Current markers (mylz2, acta1a) are structural genes - good for promoter design"
    ]
}
```

**Knowledge sources for validation:**
- Known marker lists (literature-curated)
- Expected expression ranges
- TF-target relationships (ENCODE, ChIP-seq databases)
- Cross-species orthologs (validate conservation)

---

#### Principle 5: **Explainable Decisions with Reasoning Traces**

Every agent decision is logged with rationale for reproducibility and debugging.

```python
# Complete reasoning trace
trace = agent.get_reasoning_trace()

{
    "task": "Design muscle-specific enhancer, active 10-12 hpf, increasing expression",
    "decisions": [
        {
            "step": 1,
            "action": "Atlas selection",
            "options_considered": ["Zebrahub", "DanioCell", "Zscape"],
            "decision": "Zebrahub",
            "reasoning": "Highest cell count at target stage (2847 cells)",
            "confidence": 0.87,
            "timestamp": "2025-11-17T10:23:15"
        },
        {
            "step": 2,
            "action": "Statistical test selection",
            "options_considered": ["wilcoxon", "t-test", "MAST"],
            "decision": "wilcoxon",
            "reasoning": "Large sample size (50k cells), non-parametric robust to outliers",
            "confidence": 0.92,
            "timestamp": "2025-11-17T10:24:03"
        },
        {
            "step": 3,
            "action": "Promoter region definition",
            "options_considered": ["fixed_window", "atac_guided", "conservation_guided"],
            "decision": "atac_guided",
            "reasoning": "ATAC-seq data available, shows accessible region -450 to +100",
            "confidence": 0.78,
            "parameters": {"upstream": 450, "downstream": 100},
            "timestamp": "2025-11-17T10:25:41"
        },
        {
            "step": 4,
            "action": "Optimization algorithm",
            "options_considered": ["ISM", "directed_evolution", "MCTS"],
            "decision": "directed_evolution",
            "reasoning": "Large search space (550 bp), good initialization from mylz2, need diversity",
            "confidence": 0.85,
            "parameters": {
                "population_size": 100,
                "num_generations": 50,
                "mutation_rate": 0.1
            },
            "timestamp": "2025-11-17T10:30:12"
        },
        {
            "step": 5,
            "action": "Loss function design",
            "decision": "spatiotemporal_smooth",
            "reasoning": "User requested increasing temporal profile + cell-type specificity",
            "lambda_weights": {
                "target_activity": 1.0,
                "spatial_offtarget": 0.5,
                "temporal_gradient": 0.3,
                "temporal_smoothness": 0.15,
                "similarity_weighted": 0.4
            },
            "rationale_for_weights": "Balanced spatial and temporal objectives, "
                                      "added smoothness to prevent spikes, "
                                      "similarity weighting reduces somite penalty (sim=0.8 to muscle)",
            "timestamp": "2025-11-17T10:31:45"
        }
    ],
    "adaptations": [
        {
            "iteration": 23,
            "issue": "Off-target activity in neural tissue higher than expected",
            "diagnosis": "Sox2 motif detected in sequence",
            "adaptation": "Added Sox2 motif penalty to loss function",
            "outcome": "Neural off-target reduced from 0.15 to 0.04 by iteration 35"
        }
    ],
    "final_outcome": {
        "success": True,
        "predicted_activity": {
            "muscle_10hpf": 0.32,
            "muscle_12hpf": 0.81,
            "somite_12hpf": 0.52,
            "neuron_12hpf": 0.04
        },
        "validation": "All targets met, ready for experimental testing"
    }
}
```

**Uses of reasoning traces:**
- **Reproducibility**: Rerun with same decisions
- **Debugging**: Identify where things went wrong
- **Learning**: Update agent policies based on outcomes
- **Publication**: Methods section writes itself
- **Teaching**: Show students/colleagues how to think about design

---

## Going Above and Beyond: Where Agents Excel

### 1. Multi-Atlas Cross-Validation

**Scripted approach:** Use one atlas

**Agentic approach:** Cross-validate across atlases

```python
# Agent queries multiple atlases
results = agent.cross_validate_markers(
    celltype='muscle',
    stage=12.0,
    atlases=['zebrahub', 'daniocell', 'zscape']
)

# Agent reasoning:
{
    "markers_consistent": ["mylz2", "acta1a", "tnnt2a"],  # In top 10 of all atlases
    "markers_variable": {
        "myh7": "Top 5 in Zebrahub, not in top 50 of DanioCell",
        "tnnc1a": "Top 15 in Zebrahub, top 8 in DanioCell"
    },
    "diagnosis": "myh7 variability may be due to different muscle subtypes sampled",
    "recommendation": "Use consistent markers (mylz2, acta1a, tnnt2a) for robust design",
    "confidence": "High for mylz2, acta1a (cross-validated), Medium for others"
}
```

### 2. Smooth Loss Function for Spatiotemporal Design

**Key innovation**: Treat time continuously + use cell-type similarity

```python
def agentic_spatiotemporal_loss(
    predictions,      # Shape: (n_celltypes, n_timepoints)
    target_celltype,
    target_stage,
    temporal_profile,
    similarity_matrix,
    lambda_weights
):
    """
    Agent-designed smooth loss function.

    Combines:
    1. Spatial specificity (similarity-weighted)
    2. Temporal dynamics (smooth gradients)
    3. Biological plausibility (no sudden spikes)
    """

    # 1. Target activity (maximize)
    target_activity = predictions[target_celltype, target_stage]

    # 2. Spatial off-target (similarity-weighted)
    offtarget_penalty = 0
    for celltype in all_celltypes:
        if celltype == target_celltype:
            continue

        # Get learned similarity
        sim = similarity_matrix[target_celltype, celltype]

        # Weight by dissimilarity: more dissimilar → higher penalty
        weight = (1.0 - sim)

        # Penalty for activity in off-target celltype
        offtarget_penalty += weight * predictions[celltype, target_stage]

    # 3. Temporal dynamics (smooth, matches desired profile)
    temporal_pred = predictions[target_celltype, :]

    if temporal_profile == 'increasing':
        # Reward positive gradient
        gradient = np.gradient(temporal_pred)
        temporal_reward = -np.mean(gradient)  # Negative because we minimize loss

        # Penalize non-smoothness (sudden jumps)
        second_derivative = np.gradient(gradient)
        smoothness_penalty = np.sum(second_derivative ** 2)

    elif temporal_profile == 'decreasing':
        gradient = np.gradient(temporal_pred)
        temporal_reward = np.mean(gradient)  # Positive gradient is bad
        smoothness_penalty = np.sum(np.gradient(gradient) ** 2)

    elif temporal_profile == 'pulse':
        # Match Gaussian pulse centered at target_stage
        ideal_pulse = gaussian(timepoints, mu=target_stage, sigma=2.0)
        temporal_reward = -np.sum((temporal_pred - ideal_pulse) ** 2)
        smoothness_penalty = 0  # Pulse can be sharp

    elif temporal_profile == 'sustained':
        # Constant activity in time window
        time_window = [target_stage - 2, target_stage + 2]
        window_pred = temporal_pred[time_window]
        temporal_reward = -np.var(window_pred)  # Low variance is good
        smoothness_penalty = 0

    elif temporal_profile == 'biphasic':
        # Off → On → Off
        ideal_biphasic = (
            step_function(timepoints, target_stage - 1) -
            step_function(timepoints, target_stage + 1)
        )
        temporal_reward = -np.sum((temporal_pred - ideal_biphasic) ** 2)
        smoothness_penalty = np.sum(np.gradient(np.gradient(temporal_pred)) ** 2)

    # 4. Combine all components
    loss = (
        -target_activity * lambda_weights['target']
        + offtarget_penalty * lambda_weights['spatial']
        + temporal_reward * lambda_weights['temporal']
        + smoothness_penalty * lambda_weights['smoothness']
    )

    return loss

# Agent determines lambda weights adaptively
lambda_weights = agent.compute_lambda_weights(
    task_properties={
        'spatial_priority': 'high',  # User wants strong specificity
        'temporal_priority': 'medium',  # Some flexibility ok
        'smoothness_priority': 'high'  # No sudden spikes
    },
    learned_from_previous_tasks=True
)

# Example weights:
{
    'target': 1.0,      # Always 1.0 (reference)
    'spatial': 0.5,     # Moderate spatial penalty
    'temporal': 0.3,    # Lower temporal penalty (more flexible)
    'smoothness': 0.15, # Enforce biological plausibility
}
```

**Key features:**
- **Similarity-weighted off-target**: Somite (sim=0.8 to muscle) gets low penalty, neuron (sim=0.2) gets high penalty
- **Smooth temporal dynamics**: Penalizes sudden spikes via second derivative
- **Multiple temporal profiles**: Increasing, decreasing, pulse, sustained, biphasic
- **Adaptive weights**: Agent learns optimal lambdas from previous designs

### 3. Multi-Model Orchestration

**Use multiple models strategically, not just ensemble averaging**

```python
# Agent orchestrates Decima, regLM, Diffusion, Polygraph
strategy = agent.design_multi_model_strategy(
    available_models=['decima', 'regLM', 'diffusion_model', 'polygraph'],
    computational_budget='high',
    diversity_requirement='medium'
)

# Agent reasoning:
{
    "strategy": "parallel_optimization_with_polygraph_scoring",
    "steps": [
        {
            "phase": 1,
            "action": "Generate diverse candidates",
            "models": ["decima", "regLM", "diffusion_model"],
            "approach": "Run in parallel with different initializations",
            "decima": {
                "role": "Primary optimizer",
                "method": "Directed evolution from mylz2 promoter",
                "expected_output": "10 candidates, optimized for zebrafish specificity"
            },
            "regLM": {
                "role": "Diversity generator",
                "method": "Language model sampling from prompt: 'muscle enhancer, zebrafish'",
                "expected_output": "10 novel candidates with different sequence families"
            },
            "diffusion_model": {
                "role": "Refinement",
                "method": "Denoise from Decima top candidates",
                "expected_output": "10 refined candidates with smoother predictions"
            }
        },
        {
            "phase": 2,
            "action": "Score and rank",
            "model": "polygraph",
            "approach": "Multi-criteria scoring of all 30 candidates",
            "criteria": [
                "predicted_activity (from consensus of all models)",
                "sequence_plausibility (GC content, repeat structures)",
                "motif_coherence (contains expected TF binding sites)",
                "distance_from_natural_sequences (not too synthetic)"
            ]
        },
        {
            "phase": 3,
            "action": "Analyze top candidates",
            "models": ["tfmodisco", "embedding_analysis"],
            "expected_output": "Top 5 candidates with interpretation"
        }
    ]
}

# Execute strategy
results = agent.execute_multi_model_strategy(strategy)

# Handle model disagreement
if results.model_disagreement > threshold:
    agent.diagnose_disagreement(results)

    # "Decima predicts high activity (0.85) but Enformer predicts low (0.42)
    #  Possible causes:
    #  1. Decima trained on zebrafish, Enformer on human → Trust Decima more
    #  2. But large disagreement suggests overfitting or out-of-distribution
    #  3. regLM prediction is medium (0.64) → intermediate
    #
    #  Decision: Generate sequence variants to test robustness
    #  → If variants also have high Decima / low Enformer → Trust Decima
    #  → If predictions vary wildly → Sequence may be unstable, remove from candidates"
```

### 4. Interpretation that Generates Insights

**Beyond listing motifs → biological understanding + actionable recommendations**

```python
interpretation = agent.interpret_designs(
    sequences=top_5_designs,
    original_sequence=mylz2_promoter,
    model_predictions=predictions,
    tfmodisco_results=motifs,
    embeddings=sequence_embeddings
)

# Agent-generated interpretation report:
{
    "motif_analysis": {
        "expected_motifs": [
            {
                "name": "MyoD",
                "occurrences": [3, 3, 2, 3, 2],  # In each of top 5 designs
                "positions": "Typically at -150 to -50 upstream of TSS",
                "interpretation": "Core muscle regulator, present in all successful designs. "
                                  "Conservation of position suggests spatially constrained requirement.",
                "confidence": "HIGH"
            },
            {
                "name": "MEF2",
                "occurrences": [2, 2, 1, 2, 2],
                "positions": "Often adjacent to MyoD (±20 bp)",
                "interpretation": "Cooperates with MyoD for muscle gene activation. "
                                  "Designs with more MEF2 sites show better temporal dynamics.",
                "confidence": "HIGH"
            }
        ],
        "unexpected_motifs": [
            {
                "name": "Sox2",
                "occurrences": [0, 0, 1, 0, 0],
                "positions": "Design #3 only, at -250 bp",
                "interpretation": "Neural marker. Design #3 has higher neural off-target (0.12 vs 0.04). "
                                  "Should remove in next iteration.",
                "recommendation": "Add Sox2 motif penalty to loss function",
                "confidence": "MEDIUM"
            },
            {
                "name": "Novel_Motif_X",
                "sequence": "TGACGTCA",
                "occurrences": [2, 2, 2, 1, 2],
                "positions": "Variable, -300 to -100",
                "interpretation": "Unknown motif highly correlated with activity. "
                                  "Not in JASPAR database. Potential discovery!",
                "hypothesis": "May be binding site for an uncharacterized muscle TF or "
                              "a composite site for TF heterodimerization",
                "next_steps": [
                    "Query JASPAR with relaxed stringency",
                    "Check which TFs are expressed in muscle at 12 hpf",
                    "Test sequence variants with/without this motif",
                    "Run EMSA or ChIP-seq to identify binding factor"
                ],
                "confidence": "LOW (novel finding requires validation)"
            }
        ],
        "motif_combinations": {
            "MyoD_plus_MEF2": {
                "frequency": "5/5 designs",
                "spacing": "10-30 bp apart",
                "orientation": "Same strand preferred (4/5)",
                "interpretation": "Core regulatory module for muscle specificity. "
                                  "Spacing and orientation may affect cooperative binding."
            },
            "MyoD_plus_Novel_X": {
                "frequency": "5/5 designs",
                "spacing": "Variable (50-200 bp)",
                "correlation_with_activity": 0.82,
                "interpretation": "Novel_X may potentiate MyoD activity. "
                                  "Designs with both motifs show +15% higher predicted activity."
            }
        }
    },

    "embedding_analysis": {
        "cluster_coherence": {
            "top_5_designs": "Form tight cluster (mean pairwise distance: 0.12)",
            "interpretation": "Converged solution - different optimization paths found similar designs",
            "confidence": "Good convergence indicates robust solution"
        },
        "distance_to_natural": {
            "muscle_promoters": 0.34,  # Reasonably close
            "neuron_promoters": 0.89,  # Far away
            "interpretation": "Designs resemble muscle promoters more than other tissue types"
        },
        "outlier_analysis": {
            "design_3": {
                "status": "Outlier (distance 0.45 from cluster center)",
                "predicted_activity": 0.79,  # Still high
                "unique_features": "Has Sox2 motif, longer accessible region",
                "interpretation": "Different sequence family but similar activity. "
                                  "May be overfitted or genuinely alternative solution.",
                "recommendation": "Test experimentally - could be innovative or could fail"
            }
        }
    },

    "temporal_dynamics_analysis": {
        "predicted_profile": {
            "10hpf": [0.32, 0.31, 0.35, 0.30, 0.33],
            "11hpf": [0.54, 0.52, 0.58, 0.51, 0.55],
            "12hpf": [0.81, 0.79, 0.84, 0.78, 0.82]
        },
        "gradient_analysis": {
            "mean_gradient": 0.245,  # Activity increases ~24% per hour
            "smoothness": 0.03,  # Low second derivative - smooth increase
            "interpretation": "All designs show smooth increasing profile as requested. "
                              "No sudden jumps or spikes.",
            "validation": "Gradient matches biological expectation for developmental genes"
        },
        "gata4_correlation": {
            "observation": "Designs with GATA4 motif show steeper temporal gradient",
            "designs_with_gata4": [1, 2, 5],
            "gradients": [0.27, 0.26, 0.28] vs [0.21, 0.22] for designs without,
            "interpretation": "GATA4 may be involved in temporal control, not just spatial. "
                              "Literature search: GATA4 is cardiac TF but also expressed in developing somites. "
                              "May regulate timing of muscle differentiation.",
            "recommendation": "Investigate GATA4 role in muscle temporal dynamics. "
                              "Could add GATA4 motif bonus to loss function for steeper profiles."
        }
    },

    "design_recommendations": {
        "for_immediate_testing": [
            {
                "design": 1,
                "rationale": "Highest predicted activity (0.84), robust motif composition",
                "expected_outcome": "Strong muscle specificity, increasing 10-12 hpf"
            },
            {
                "design": 3,
                "rationale": "Outlier - test if alternative solution works or fails",
                "expected_outcome": "If works → novel design principle. If fails → overfitting confirmed"
            }
        ],
        "for_mechanistic_validation": [
            "Generate design 1 variants: remove MyoD, remove MEF2, remove both",
            "Test which TFs are sufficient vs necessary",
            "Generate variants with/without Novel_Motif_X to test its contribution"
        ],
        "for_iteration_2": [
            "Remove Sox2 motif from design 3 (reduce neural off-target)",
            "Add explicit GATA4 motif to enhance temporal dynamics",
            "Investigate Novel_Motif_X - may be publishable discovery"
        ],
        "experimental_design": {
            "constructs_to_test": [
                "Design 1 (best predicted)",
                "Design 3 (outlier)",
                "Design 5 (has GATA4, steep temporal gradient)",
                "mylz2 natural promoter (positive control)",
                "Scrambled design 1 (negative control)"
            ],
            "imaging_strategy": "Time-lapse from 10-13 hpf, 30min intervals",
            "validation_timepoints": [10, 11, 12, 13],  # Include 13 to see if expression continues
            "celltypes_to_check": ["muscle", "somite", "neuron", "heart"],  # Include heart due to GATA4
            "quantification": "Mean fluorescence in muscle cells, normalize to total cells"
        }
    },

    "biological_insights": [
        "MyoD + MEF2 synergy is conserved across all successful designs → core requirement",
        "Novel_Motif_X discovery → potential new muscle regulatory element",
        "GATA4 correlation with temporal dynamics → new hypothesis for temporal control",
        "Designs cluster tightly → robust solution space",
        "Distance from natural promoters suggests synthetic innovation, not just mimicry"
    ],

    "potential_innovations": [
        "Novel_Motif_X could be uncharacterized muscle enhancer element",
        "GATA4 temporal role in muscle (not just cardiac) is understudied",
        "Smooth loss function successfully designed increasing profile",
        "Multi-model strategy generated diverse yet converging solutions"
    ]
}
```

### 5. Experimental Design Suggestions

**Agents propose validation experiments based on predictions and uncertainty**

```python
experimental_plan = agent.suggest_validation_experiments(
    designs=top_5_designs,
    predictions=predictions,
    budget='medium',  # Can test ~10 constructs
    organism='zebrafish'
)

{
    "experiment_1": {
        "name": "Core functionality test",
        "constructs": ["Design_1", "Design_5", "mylz2_natural", "scrambled_control"],
        "rationale": "Test if designs work at all (vs natural and negative control)",
        "imaging": "Single timepoint at 12 hpf",
        "cost": "Low (4 constructs × 10 embryos × 1 imaging session)",
        "expected_outcome": "Designs 1 & 5 should show muscle fluorescence similar to natural mylz2"
    },

    "experiment_2": {
        "name": "Temporal dynamics validation",
        "constructs": ["Design_1", "Design_5"],
        "rationale": "Validate predicted increasing profile 10-12 hpf",
        "imaging": "Time-lapse: 10, 10.5, 11, 11.5, 12, 12.5 hpf",
        "cost": "Medium (2 constructs × 20 embryos × 6 timepoints)",
        "expected_outcome": "Fluorescence should increase smoothly, not abruptly",
        "quantification": "Plot mean fluorescence vs time, fit linear model, expect positive slope"
    },

    "experiment_3": {
        "name": "Off-target validation",
        "constructs": ["Design_1"],
        "celltypes_to_check": ["muscle", "somite", "neuron", "notochord"],
        "rationale": "Validate similarity predictions: somite (sim=0.8) should have some activity, "
                     "neuron (sim=0.2) should have minimal activity",
        "imaging": "12 hpf, high-resolution confocal for cell-type identification",
        "cost": "Medium (1 construct × 30 embryos × 1 timepoint, confocal required)",
        "expected_outcome": "muscle > somite >> neuron ≈ notochord"
    },

    "experiment_4": {
        "name": "Mechanistic validation - TF requirements",
        "constructs": [
            "Design_1_full",
            "Design_1_del_MyoD",
            "Design_1_del_MEF2",
            "Design_1_del_NovelX",
            "Design_1_del_MyoD_MEF2"
        ],
        "rationale": "Test which motifs are necessary vs sufficient",
        "imaging": "Single timepoint at 12 hpf",
        "cost": "Medium (5 constructs × 10 embryos × 1 timepoint)",
        "expected_outcomes": [
            "del_MyoD → major activity loss (MyoD is master regulator)",
            "del_MEF2 → moderate activity loss (MEF2 enhances MyoD)",
            "del_NovelX → activity loss if Novel_X is real",
            "del_MyoD_MEF2 → complete loss (both required)"
        ],
        "discovery_potential": "If del_NovelX shows loss → Novel_X is functional!"
    },

    "experiment_5": {
        "name": "Outlier test",
        "constructs": ["Design_3"],
        "rationale": "Design 3 is embedding outlier but has high predicted activity. "
                     "Test if it works (novel solution) or fails (overfitting)",
        "imaging": "12 hpf + off-target check",
        "cost": "Low (1 construct × 15 embryos × 1 timepoint)",
        "expected_outcomes": [
            "Works well → Novel design principle, publishable",
            "Fails → Confirms overfitting, improve model"
        ]
    },

    "prioritized_plan": {
        "phase_1": "Experiments 1 & 2 (core functionality + temporal)",
        "decision_point": "If phase 1 succeeds → proceed to phase 2. If fails → debug designs.",
        "phase_2": "Experiments 3 & 4 (specificity + mechanism)",
        "phase_3": "Experiment 5 (outlier test) + iteration if needed"
    },

    "budget_estimate": {
        "constructs_to_synthesize": 12,
        "embryos_required": 200,
        "imaging_sessions": 15,
        "estimated_time": "3 weeks (cloning + injection + imaging)",
        "estimated_cost": "$5000 (synthesis + reagents + imaging)"
    }
}
```

### 6. Meta-Learning Across Projects

**Agents learn from all design projects to improve future performance**

```python
# After experimental validation
agent.update_knowledge(
    project='muscle_enhancer_zebrafish_v1',
    outcome='success',
    experimental_validation={
        'design_1': {'activity': 0.79, 'specificity': 0.92, 'temporal_match': 0.88},
        'design_3': {'activity': 0.41, 'specificity': 0.65, 'temporal_match': 0.52},  # Outlier failed
        'design_5': {'activity': 0.82, 'specificity': 0.89, 'temporal_match': 0.91}
    },
    metadata={
        'initialization': 'mylz2_promoter',
        'optimization': 'directed_evolution',
        'loss_function': 'spatiotemporal_smooth',
        'lambda_weights': [1.0, 0.5, 0.3, 0.15],
        'iterations': 47,
        'models_used': ['decima', 'regLM', 'polygraph']
    }
)

# Agent learns:
agent.knowledge_updates = {
    "design_1_success": "MyoD + MEF2 + Novel_X combination is robust",
    "design_3_failure": "Embedding outliers are risky - overfitting detected",
    "lambda_weights_effective": "Weights [1.0, 0.5, 0.3, 0.15] worked well for this task",
    "directed_evolution_suitable": "Good for 500bp promoters with good initialization",
    "novel_motif_validated": "Novel_X is functional - add to motif database",
    "gata4_temporal_role": "GATA4 enhances temporal dynamics in muscle"
}

# For next project (heart enhancer):
next_project = agent.design_enhancer(
    celltype='heart',
    stage=24.0,
    temporal_profile='sustained'
)

# Agent applies learned knowledge:
{
    "initialization": "nkx2.5_promoter (heart equivalent of mylz2)",
    "lambda_weights": [1.0, 0.5, 0.3, 0.15],  # Reuse successful weights
    "optimization": "directed_evolution",  # Worked before
    "bonus_motifs": ["GATA4"],  # Learned it helps temporal control
    "avoid_motifs": [],  # No known problematic motifs for heart
    "expected_iterations": 50,  # Similar to muscle project
    "confidence": "Transfer learning from muscle enhancer project"
}
```

### 7. Continuous Improvement Loop

**Agents get better with every project**

```python
# After 10 projects
agent_performance = agent.evaluate_learning_progress()

{
    "projects_completed": 10,
    "success_rate": "8/10 (80%)",
    "improvements_over_time": {
        "lambda_weight_accuracy": {
            "project_1": "Required 3 manual adjustments",
            "project_10": "Optimal weights selected automatically"
        },
        "algorithm_selection": {
            "project_1": "Always used directed evolution (conservative)",
            "project_10": "Chooses ISM for simple tasks, MCTS for complex, saves compute"
        },
        "failure_recovery": {
            "project_1": "Gave up after first optimization failed",
            "project_10": "Automatically tries 3 alternative strategies"
        },
        "interpretation_depth": {
            "project_1": "Listed motifs only",
            "project_10": "Generates biological insights + experimental suggestions"
        }
    },
    "knowledge_accumulated": {
        "validated_motifs": 47,
        "optimal_lambda_ranges": {
            "spatial": [0.4, 0.6],
            "temporal": [0.2, 0.4],
            "smoothness": [0.1, 0.2]
        },
        "algorithm_effectiveness": {
            "ISM": "Best for <250bp, high conservation, small refinements",
            "directed_evolution": "Best for 200-1000bp, good initialization, diversity needed",
            "MCTS": "Best for >500bp, poor initialization, willing to wait"
        },
        "organism_specific_tips": {
            "zebrafish": "Promoters tend to be shorter (200-500bp), use Decima model",
            "mouse": "Enhancers can be distant (±100kb), use Enformer",
            "human": "Strong CpG island effects, add methylation constraints"
        }
    }
}
```

---

## Implementation Structure for Atlas Agent

### Agent Class Hierarchy

```python
from agenticcre.agents.base_agent import BiologicalAgent

class AtlasAgent(BiologicalAgent):
    """
    Handles Steps 1-3 of the design workflow:
    - Atlas selection
    - Differential expression analysis
    - Regulatory region extraction
    """

    def __init__(self, autonomy_level='confirm'):
        super().__init__(
            title="Atlas Specialist",
            expertise="Single-cell genomics, differential expression, zebrafish/mouse/human atlases",
            goal="Identify tissue- and stage-specific markers and extract regulatory regions",
            role="Query atlases, compute DE, extract promoters with biological validation"
        )

        self.autonomy_level = autonomy_level
        self.knowledge_base = self.load_knowledge_base()

        # Register tools
        self.add_tool('find_atlases', self.find_atlases_tool,
                     "Search web for available single-cell atlases")
        self.add_tool('load_atlas', self.load_atlas_tool,
                     "Load and preprocess atlas data")
        self.add_tool('compute_de', self.compute_de_tool,
                     "Compute differential expression with validation")
        self.add_tool('extract_promoter', self.extract_promoter_tool,
                     "Extract regulatory regions using ATAC if available")

    def execute_workflow(self, celltype, stage, organism='zebrafish'):
        """Execute full atlas workflow with reasoning"""

        # Step 1: Find and select atlas
        atlas = self.select_atlas_with_reasoning(celltype, stage, organism)

        # Step 2: Compute DE with validation
        markers = self.compute_de_with_validation(atlas, celltype, stage)

        # Step 3: Extract regulatory regions
        regions = self.extract_regulatory_regions(markers, organism)

        return {
            'atlas': atlas,
            'markers': markers,
            'regions': regions,
            'reasoning_trace': self.get_reasoning_trace()
        }
```

### Autonomy Levels

```python
class AutonomyLevel:
    """Defines how much human supervision agent requires"""

    FULLY_AUTONOMOUS = 0    # No human input, make best decisions
    ASK_CRITICAL = 1        # Ask before major decisions (atlas selection, final output)
    ASK_INTERMEDIATE = 2    # Ask before each major step
    SUGGEST_ONLY = 3        # Agent suggests, human decides everything
    INTERACTIVE = 4         # Continuous dialog mode

# Usage
agent = AtlasAgent(autonomy_level=AutonomyLevel.ASK_CRITICAL)

# Agent will ask before:
# - Selecting which atlas to use (if multiple good options)
# - Choosing statistical test (if data is borderline)
# - Finalizing marker list (if validation has warnings)
# But will autonomously:
# - Download and preprocess data
# - Try different parameters
# - Generate reasoning traces
```

---

## Data-Driven Similarity Learning

### Key Innovation

Learn cell-type regulatory relationships from data, not literature.

**Why:** Regulatory similarity ≠ developmental lineage. Some cell types share TFs despite different lineages (e.g., cardiac + skeletal muscle share myogenic factors).

### Multi-Modal Similarities

```python
# 1. Gene expression correlation
expression_sim = spearman_corr(rna_profile_A, rna_profile_B)

# 2. Chromatin accessibility (ATAC)
atac_sim = jaccard(peaks_A, peaks_B)

# 3. TF binding site similarity (most important for regulation!)
tfbs_sim = cosine(tfbs_vector_A, tfbs_vector_B)

# 4. Developmental trajectory distance
trajectory_sim = 1 / (1 + path_distance(A, B))

# 5. Meta-learned combination (learnable weights)
combined_sim = w1*expression + w2*atac + w3*tfbs + w4*trajectory
# Weights learned via meta-learning to maximize design success
```

### Use in Optimization

```python
def spatiotemporal_loss(predictions, target_cell, learned_similarities):
    # High activity in target
    target_loss = (predictions[target_cell] - desired_activity) ** 2

    # Penalize off-targets, weighted by similarity
    offtarget_loss = 0
    for cell_type in all_celltypes:
        if cell_type == target_cell:
            continue

        # Get learned similarity
        similarity = learned_similarities(target_cell, cell_type)

        # Higher similarity → lower penalty
        penalty_weight = 1.0 - similarity

        offtarget_loss += penalty_weight * predictions[cell_type] ** 2

    return target_loss + lambda * offtarget_loss
```

**Result:** Tolerates off-target in similar cells (e.g., muscle enhancer active in somite is OK), heavily penalizes dissimilar cells (muscle enhancer active in neurons is bad).

---

## Implementation Priorities

### Phase 1: Data Foundation (Weeks 1-2) ← START HERE

**Goal:** Load and analyze single-cell atlases

**Files to create:**
1. `src/agenticcre/data/atlas_loader.py` - Load and preprocess scRNA-seq/scATAC-seq
2. `src/agenticcre/data/profile_computer.py` - Compute cell-type expression profiles
3. `notebooks/01_data_preprocessing.py` - Jupytext notebook for QC and exploration

**Success criteria:**
- Load Zebrahub atlas successfully
- QC report generated
- Cell types and stages identified
- Known markers validated (e.g., mylz2 in muscle)

### Phase 2: Similarity Computation (Weeks 3-4)

**Goal:** Compute data-driven cell-type similarities

**Files to create:**
1. `src/agenticcre/similarity/similarity_computer.py` - Multi-modal similarity metrics
2. `notebooks/02_similarity_computation.py` - Compute and visualize similarities

**Success criteria:**
- Expression similarity computed
- TFBS similarity computed (if ATAC available)
- Biological validation: muscle-somite > muscle-neuron
- Similarities saved for quick reload

### Phase 3: Agent System (Weeks 5-8)

**Goal:** Implement autonomous agent system

**Files to create:**
1. `src/agenticcre/agents/base_agent.py` - Extends virtual_lab.Agent with tools
2. `src/agenticcre/agents/atlas_agent.py` - Query biological data
3. `src/agenticcre/agents/design_agent.py` - Sequence optimization
4. `src/agenticcre/agents/validation_agent.py` - Predict and validate
5. `src/agenticcre/agents/meta_agent.py` - Coordinate specialists

**Success criteria:**
- Agents reason about tasks
- Autonomous tool selection works
- Agents coordinate via meta-agent

### Phase 4: Design Integration (Weeks 9-12)

**Goal:** Integrate gReLU design tools

**Files to create:**
1. `src/agenticcre/tools/grelu_tools.py` - Wrap gReLU design functions
2. `src/agenticcre/tools/prediction_tools.py` - Wrap Enformer/Borzoi
3. `src/agenticcre/design/loss_functions.py` - Similarity-weighted losses
4. `notebooks/03_design_workflow.py` - End-to-end design example

**Success criteria:**
- Design agent selects appropriate gReLU tool
- Similarity-weighted optimization works
- Designs show expected biological features

---

## File Structure

```
AgenticCRE/
├── claude.md                    # This file - project guide for Claude Code
├── README.md                     # Project overview
├── pyproject.toml               # Dependencies and metadata
├── environment.yml              # Conda environment (to be created)
│
├── src/agenticcre/
│   ├── __init__.py
│   │
│   ├── agents/                  # Agent implementations
│   │   ├── __init__.py
│   │   ├── base_agent.py       # Extends virtual_lab.Agent with tools
│   │   ├── atlas_agent.py      # Single-cell data queries
│   │   ├── design_agent.py     # Sequence optimization
│   │   ├── validation_agent.py # Activity prediction & checks
│   │   └── meta_agent.py       # Coordinator
│   │
│   ├── tools/                   # Tool integrations
│   │   ├── __init__.py
│   │   ├── grelu_tools.py      # Wrap gReLU functions (design, interpret)
│   │   ├── atlas_tools.py      # Single-cell data access
│   │   └── prediction_tools.py # Enformer, Borzoi wrappers
│   │
│   ├── learning/                # Learning components
│   │   ├── __init__.py
│   │   ├── similarity_learner.py  # Meta-learn cell-type similarities
│   │   └── tool_selector.py       # Learn tool selection policies
│   │
│   ├── data/                    # Data loading and preprocessing
│   │   ├── __init__.py
│   │   ├── atlas_loader.py     # Load scRNA-seq/scATAC-seq
│   │   └── profile_computer.py # Compute cell-type profiles
│   │
│   ├── similarity/              # Similarity computation
│   │   ├── __init__.py
│   │   └── similarity_computer.py  # Multi-modal similarities
│   │
│   ├── design/                  # Design algorithms
│   │   ├── __init__.py
│   │   ├── loss_functions.py   # Similarity-weighted losses
│   │   └── optimizers.py       # Wrap various optimization methods
│   │
│   └── utils/                   # Utilities
│       ├── __init__.py
│       └── config.py           # Configuration handling
│
├── notebooks/                   # Jupytext format (.py with special header)
│   ├── 00_setup_check.py       # Verify installations
│   ├── 01_data_preprocessing.py  # Load and explore atlases
│   ├── 02_similarity_computation.py  # Compute similarities
│   └── 03_design_workflow.py   # End-to-end design example
│
├── mcp_servers/                 # MCP server implementations (future)
│   └── zebrafish_atlas_server.py
│
├── tests/                       # Pytest tests
│   ├── __init__.py
│   ├── test_agents.py
│   ├── test_similarity.py
│   └── test_design.py
│
├── configs/                     # Configuration files
│   └── default_config.yaml
│
├── data/                        # Data files (not in repo)
│   ├── raw/                    # Original atlas files
│   ├── processed/              # Preprocessed data
│   ├── profiles/               # Cell-type profiles
│   └── similarities/           # Similarity matrices
│
└── reports/                     # Analysis outputs
    └── figures/
```

---

## Key Patterns and Conventions

### 1. Jupytext for Notebooks

All notebooks are `.py` files with special header:

```python
# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.14.0
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Notebook Title
# Description of what this notebook does

# %%
import numpy as np
import pandas as pd

# %% [markdown]
# ## Section 1
# Analysis description

# %%
# Code here
```

**Commands:**
```bash
# Sync .py to .ipynb
jupytext --sync notebooks/01_data_preprocessing.py

# Execute notebook
jupytext --execute notebooks/01_data_preprocessing.py

# Sync all notebooks
jupytext --sync notebooks/*.py
```

### 2. Agent Base Pattern

```python
from virtual_lab.agent import Agent
from typing import Dict, Callable, Any

class BiologicalAgent(Agent):
    """
    Extends Virtual Lab Agent with autonomous tool calling.

    Virtual Lab agents are just metadata (title, expertise, goal, role).
    We add: tools dict and reasoning-based execution.
    """

    def __init__(
        self,
        title: str,
        expertise: str,
        goal: str,
        role: str,
        model: str,
        tools: Dict[str, Callable] = None
    ):
        super().__init__(title, expertise, goal, role, model)
        self.tools = tools or {}

    def add_tool(self, name: str, func: Callable, description: str):
        """Register a tool that this agent can use"""
        self.tools[name] = {
            'function': func,
            'description': description
        }

    def reason_and_act(self, task: str) -> Dict[str, Any]:
        """
        Agent reasons about task and autonomously selects/executes tools.

        This is the key extension: agents THINK then ACT.
        """
        # 1. THINK: Use LLM to reason about which tool to use
        reasoning = self._reason_about_task(task)

        # 2. ACT: Execute selected tool
        tool_name = reasoning['selected_tool']
        tool_args = reasoning['arguments']
        result = self.tools[tool_name]['function'](**tool_args)

        # 3. REFLECT: Evaluate result
        success = self._evaluate_result(result, task)

        return {
            'reasoning': reasoning,
            'result': result,
            'success': success
        }

    def _reason_about_task(self, task: str) -> Dict[str, Any]:
        """Use LLM to select appropriate tool"""
        # Call OpenAI API with agent's prompt + task + available tools
        # Return: selected tool, arguments, reasoning trace
        pass

    def _evaluate_result(self, result: Any, task: str) -> bool:
        """Evaluate if result satisfies task"""
        pass
```

### 3. gReLU Tool Wrapper Pattern

```python
from grelu import resources, design, interpret
from typing import Dict, Any

class GReLUTools:
    """
    Wrapper around gReLU functions for agent use.

    Provides uniform interface and handles errors.
    """

    def __init__(self, model_name: str = 'enformer'):
        self.model = resources.load_model(project=model_name, model_name='human')

    def predict_activity(self, sequence: str) -> np.ndarray:
        """Predict regulatory activity of sequence"""
        return self.model.predict(sequence)

    def ism(self, sequence: str, positions: list = None) -> pd.DataFrame:
        """In silico mutagenesis - fast local optimization"""
        return design.in_silico_mutagenesis(
            sequence=sequence,
            model=self.model,
            positions=positions
        )

    def directed_evolution(
        self,
        sequence: str,
        objective_fn: Callable,
        num_rounds: int = 5
    ) -> str:
        """Directed evolution - large search space"""
        return design.evolve(
            sequence=sequence,
            model=self.model,
            objective_fn=objective_fn,
            num_rounds=num_rounds
        )

    def find_motifs(self, sequences: List[str]) -> Dict[str, Any]:
        """Discover motifs in sequences"""
        return interpret.tfmodisco(model=self.model, sequences=sequences)

# Usage by agents:
grelu_tools = GReLUTools()
design_agent.add_tool(
    name='ism',
    func=grelu_tools.ism,
    description='Fast in silico mutagenesis for local optimization'
)
design_agent.add_tool(
    name='directed_evolution',
    func=grelu_tools.directed_evolution,
    description='Directed evolution for large sequence search space'
)
```

---

## Getting Started

### 1. Set API Keys

```bash
# Anthropic API key for Claude (primary - used by our agents)
export ANTHROPIC_API_KEY=<your_key>

# OpenAI API key (optional - only if using Virtual Lab's meeting functions)
export OPENAI_API_KEY=<your_key>  # Optional
```

These should already be in your `~/.bashrc` file.

**⚠️ SECURITY WARNING:**
- **NEVER** commit API keys to git
- **NEVER** hardcode keys in code
- Always use environment variables
- See [SECURITY.md](SECURITY.md) for best practices

### 2. Verify Installations

```bash
# Check Python
python --version  # Should be 3.10+

# Test imports
python -c "from virtual_lab.agent import Agent; print('Virtual Lab OK')"
python -c "from grelu import resources; print('gReLU OK')"
python -c "import scanpy; print('Scanpy OK')"
python -c "import torch; print('PyTorch OK')"
python -c "import anthropic; print('Anthropic OK')"
```

### 2. Start with Data (Phase 1)

```bash
# Create first implementation
# Focus on: src/agenticcre/data/atlas_loader.py

# Key steps:
# 1. Load Zebrahub atlas from /hpc/projects/data.science/yangjoon.kim/...
# 2. Preprocess: filter cells/genes, normalize, log transform
# 3. Standardize metadata: ensure 'cell_type' and 'stage' columns exist
# 4. Save processed atlas for quick reload
```

### 3. Create QC Notebook

```bash
# Create: notebooks/01_data_preprocessing.py (Jupytext format)

# Include:
# - Load atlas using atlas_loader
# - Generate QC plots (number of cells per type, genes per cell, etc.)
# - Validate known markers (e.g., mylz2 in muscle)
# - Compute and save cell-type profiles
```

### 4. Compute Similarities (Phase 2)

```bash
# Create: src/agenticcre/similarity/similarity_computer.py

# Implement:
# - Expression similarity (Spearman correlation)
# - TFBS similarity (if ATAC data available)
# - Combined similarity (weighted sum)
# - Validation: muscle-somite should be > muscle-neuron
```

---

## Common Patterns for Claude Code

### Pattern 1: Load Single-Cell Data

```python
import anndata as ad
import scanpy as sc

def load_atlas(atlas_path: str, atlas_name: str = 'zebrahub'):
    """Load and preprocess single-cell atlas"""
    # Load
    adata = ad.read_h5ad(atlas_path)

    # Basic QC
    sc.pp.filter_cells(adata, min_genes=200)
    sc.pp.filter_genes(adata, min_cells=3)

    # Normalize
    sc.pp.normalize_total(adata, target_sum=1e4)
    sc.pp.log1p(adata)

    # Standardize metadata
    if 'celltype' in adata.obs.columns:
        adata.obs['cell_type'] = adata.obs['celltype']

    if 'stage_hpf' in adata.obs.columns:
        adata.obs['stage'] = adata.obs['stage_hpf']

    return adata
```

### Pattern 2: Compute Cell-Type Profiles

```python
import numpy as np

def compute_profiles(adata):
    """Compute mean expression profile for each cell type"""
    profiles = {}

    for cell_type in adata.obs['cell_type'].unique():
        # Get cells of this type
        mask = adata.obs['cell_type'] == cell_type
        cells = adata[mask]

        # Compute mean expression
        profile = np.array(cells.X.mean(axis=0)).flatten()
        profiles[cell_type] = profile

    return profiles
```

### Pattern 3: Compute Similarity

```python
from scipy.stats import spearmanr

def compute_similarity(profiles):
    """Compute pairwise cell-type similarity"""
    cell_types = list(profiles.keys())
    n = len(cell_types)
    similarity = np.zeros((n, n))

    profile_matrix = np.stack([profiles[ct] for ct in cell_types])

    for i in range(n):
        for j in range(n):
            if i == j:
                similarity[i, j] = 1.0
            else:
                corr, _ = spearmanr(profile_matrix[i], profile_matrix[j])
                similarity[i, j] = (corr + 1) / 2  # Map [-1,1] to [0,1]

    return similarity, cell_types
```

---

## Validation Checkpoints

### Week 1-2 (Data Foundation)
- [ ] Atlas loaded successfully
- [ ] QC report generated
- [ ] Cell types and stages identified
- [ ] Known markers validated
- [ ] Profiles computed and saved

### Week 3-4 (Similarity)
- [ ] Expression similarity computed
- [ ] TFBS similarity computed (if ATAC available)
- [ ] Biological validation passed
- [ ] Similarities saved

### Week 5-8 (Agents)
- [ ] Base agent class created
- [ ] Agents extend virtual_lab.Agent
- [ ] Tool registration works
- [ ] Autonomous tool selection demonstrated

### Week 9-12 (Design Integration)
- [ ] gReLU tools wrapped
- [ ] Design agent selects tools
- [ ] Similarity-weighted optimization works
- [ ] Designs show biological features

---

## Troubleshooting

### Issue: Can't import anthropic

```bash
# Install Anthropic SDK
pip install anthropic
```

### Issue: Can't import virtual-lab

```bash
# Install from PyPI
pip install virtual-lab

# Or install from local repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/virtual-lab
pip install -e .
```

### Issue: Can't import grelu

```bash
# Install from local repo
cd /hpc/projects/data.science/yangjoon.kim/github_repos/gReLU
pip install -e .
```

### Issue: Atlas file too large

```python
# Use backed mode (don't load into memory)
adata = ad.read_h5ad('atlas.h5ad', backed='r')
```

### Issue: Cell type names inconsistent

```python
# Standardize names
adata.obs['cell_type'] = (
    adata.obs['cell_type']
    .str.lower()
    .str.replace(' ', '_')
    .str.replace('-', '_')
)
```

---

## Resources

### Local Repositories
- **Virtual Lab**: `/hpc/projects/data.science/yangjoon.kim/github_repos/virtual-lab`
- **gReLU**: `/hpc/projects/data.science/yangjoon.kim/github_repos/gReLU`

### Documentation
- Virtual Lab paper: "The Virtual Lab of AI agents designs new SARS-CoV-2 nanobodies" (Nature 2025)
- gReLU preprint: https://www.biorxiv.org/content/10.1101/2024.09.18.613778v1

### Key Concepts
- **Agent**: Metadata (title, expertise, goal, role) + tools + reasoning
- **Tool**: Callable function with description
- **Meeting**: Virtual Lab's coordination pattern (we adapt to continuous)
- **Similarity**: Data-driven metric for cell-type regulatory relationships
- **Design**: Sequence optimization guided by learned biological priors

---

## Next Steps for Claude Code

**Priority 1 (START HERE):**
1. Create `src/agenticcre/data/atlas_loader.py`
2. Create `src/agenticcre/data/profile_computer.py`
3. Create `notebooks/01_data_preprocessing.py` (Jupytext format)

**Priority 2:**
1. Create `src/agenticcre/similarity/similarity_computer.py`
2. Create `notebooks/02_similarity_computation.py`

**Priority 3:**
1. Create `src/agenticcre/agents/base_agent.py`
2. Create `src/agenticcre/tools/grelu_tools.py`
3. Create `notebooks/03_design_workflow.py`

**Questions?**
- Ask about specific implementation details
- Request code examples
- Get clarification on design decisions
- Debug issues

**Remember:** We're building agents that reason about biology. Focus on autonomous tool selection and data-driven learning, not rigid workflows.

---

*End of Claude Code Project Guide*
