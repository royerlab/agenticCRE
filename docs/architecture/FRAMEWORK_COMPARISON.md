# Agentic Framework Architecture Analysis

## Comparing protein-design-skills and agenticCRE

**Date**: January 2025
**Purpose**: Understand orchestration patterns and identify improvements for agenticCRE

---

## Executive Summary

This document compares two agentic frameworks for scientific design tasks:

| Aspect | protein-design-skills | agenticCRE |
|--------|----------------------|------------|
| **Orchestration** | Documentation-driven | SDK-based with explicit code |
| **Routing** | Claude's semantic matching | Programmatic (`select_agent_for_task()`) |
| **Skills/Tools** | 21 SKILL.md files | 12 tool modules + ToolRegistry |
| **Execution** | Modal cloud (biomodals) | HPC/SLURM local |
| **QC Framework** | Comprehensive (30+ metrics) | Basic validation agent |
| **Reasoning Capture** | Implicit | Explicit (ReasoningStep/Trace) |
| **Campaign Planning** | Sophisticated health assessment | Multi-init pipelines |

**Key Insight**: protein-design-skills achieves sophisticated orchestration through rich documentation alone, while agenticCRE provides explicit code-based control with structured reasoning capture. Both approaches have distinct merits worth learning from.

---

## Part 1: protein-design-skills Architecture Deep Dive

### 1.1 Documentation-Driven Orchestration

The protein-design-skills repository uses Claude Code's native skill system, where orchestration emerges from well-structured documentation rather than explicit agent code.

**Core Pattern**: Each skill is a standalone SKILL.md file that Claude loads and follows. There is no central "orchestrator agent" - Claude's language understanding routes between skills based on semantic matching of user requests to skill descriptions.

```
skills/
├── adaptyv/              # Adaptyv Bio-specific skills
│   ├── alphafold.md
│   ├── bindcraft.md
│   ├── boltzgen.md
│   ├── campaign-manager.md
│   ├── protein-qc.md
│   └── ...
└── design-tools/         # Generic design tools
    ├── rfdiffusion.md
    ├── proteinmpnn.md
    └── ...
```

### 1.2 SKILL.md Format with YAML Frontmatter

Each skill follows a consistent format that enables Claude to understand when and how to use it:

```yaml
---
name: rfdiffusion
description: Generate protein backbones using RFdiffusion
when_to_use:
  - Designing binder scaffolds for a target protein
  - Generating novel protein backbones from scratch
  - Scaffolding functional motifs into new proteins
related_skills:
  - proteinmpnn (for sequence design after backbone)
  - alphafold (for structure validation)
  - protein-qc (for QC thresholds)
---

# RFdiffusion Backbone Generation

## Quick Start
[command examples]

## Parameters Reference
[detailed parameter documentation]

## Sample Outputs
[example output with interpretation]

## Decision Points
[when to choose different options]
```

**Key Elements**:
- `when_to_use`: Triggers for skill activation
- `related_skills`: Cross-references for multi-step workflows
- Sample outputs: Help Claude interpret results
- Decision points: Guide choice-making during execution

### 1.3 Category Organization

Skills are organized into functional categories:

| Category | Purpose | Example Skills |
|----------|---------|----------------|
| **Design Tools** | Structure generation | rfdiffusion, bindcraft, boltzgen |
| **Sequence Design** | Inverse folding | proteinmpnn, ligandmpnn, solublempnn |
| **Validation** | Structure prediction | alphafold, chai, boltz, esm |
| **Quality Control** | Metrics & filtering | protein-qc, ipsae |
| **Orchestration** | Campaign planning | campaign-manager, binder-design |
| **Utilities** | Data access | pdb, uniprot, foldseek |

### 1.4 Modal Execution Pattern

All compute-intensive operations run on Modal cloud via `biomodals` wrappers:

```bash
# Example: RFdiffusion call
modal run biomodals/rfdiffusion.py \
  --target target.pdb \
  --hotspot A10,A15,A20 \
  --num_designs 100
```

**Characteristics**:
- Serverless GPU execution (no cluster management)
- Standardized input/output conventions
- Automatic scaling for batch jobs
- Cost tracking per run

---

## Part 2: Chain-of-Thought Patterns

### 2.1 Documentation-Guided Reasoning

Rather than explicit code, protein-design-skills guides Claude's reasoning through structured documentation sections:

**Decision Trees in Markdown**:
```markdown
## Choosing a Design Approach

1. **Do you have a known binding site?**
   - Yes → Use RFdiffusion with hotspot constraints
   - No → Use BindCraft for de novo design

2. **Is the target a small molecule?**
   - Yes → Use BoltzGen (all-atom aware)
   - No → Continue to next question

3. **Do you need high throughput?**
   - Yes → RFdiffusion (faster, more designs)
   - No → BindCraft (higher quality per design)
```

### 2.2 Campaign Manager's Goal-to-Pipeline Decomposition

The `campaign-manager` skill demonstrates sophisticated planning:

```markdown
## Campaign Planning Workflow

Given a high-level goal like "Design binders for IL-6":

1. **Target Analysis**
   - Fetch structure from PDB
   - Identify binding interfaces
   - Check for existing binders (Foldseek)

2. **Strategy Selection**
   - Assess target difficulty
   - Choose primary design tool
   - Set diversity parameters

3. **Pipeline Construction**
   - Define design → sequence → validate → QC stages
   - Set filtering thresholds per stage
   - Estimate yield at each stage

4. **Resource Estimation**
   - Calculate compute costs
   - Estimate wall-clock time
   - Plan checkpoint strategy
```

### 2.3 Checkpoint and Verification Patterns

Each skill includes verification commands:

```markdown
## Verification Steps

After RFdiffusion completes:

1. **Check output count**: `ls outputs/*.pdb | wc -l`
2. **Verify file integrity**: Files should be 50-200KB
3. **Quick visual check**: Load in PyMOL, check interface
4. **Proceed to ProteinMPNN if**:
   - Got expected number of designs
   - Backbones look reasonable
   - No obvious clashes with target
```

---

## Part 3: Intermediate Output Handling

### 3.1 Sample Output Sections

Every skill includes expected outputs to help Claude interpret results:

```markdown
## Sample Output

```
Design  pLDDT   pTM    ipTM   PAE_int
------  -----   ---    ----   -------
des_001  87.3   0.82   0.71    8.2
des_002  91.2   0.85   0.78    6.1
des_003  79.1   0.74   0.62   12.4
```

**Interpretation**:
- pLDDT > 85: High confidence structure
- ipTM > 0.7: Good interface prediction
- PAE_int < 10: Well-defined binding interface
```

### 3.2 Health Assessment Metrics

The `campaign-manager` skill tracks campaign health:

```markdown
## Campaign Health Assessment

| Stage | Input | Passed | Pass Rate | Target |
|-------|-------|--------|-----------|--------|
| Design | 1000 | 1000 | 100% | >95% |
| Sequence | 1000 | 980 | 98% | >90% |
| AF2 Valid | 980 | 650 | 66% | >50% |
| QC Pass | 650 | 180 | 28% | >10% |

**Status**: HEALTHY - All stages meeting targets

**Bottlenecks**:
- AF2 validation is the main filter (34% dropout)
- Consider adjusting hotspots if AF2 pass rate is low
```

### 3.3 QC Framework (protein-qc skill)

The `protein-qc` skill provides comprehensive quality control:

**30+ Metrics Tracked**:

| Category | Metrics |
|----------|---------|
| **Structure** | pLDDT, pTM, RMSD, TM-score |
| **Interface** | ipTM, iPAE, dG, dSASA, SC |
| **Sequence** | Cysteine count, polybasic clusters, deamidation sites |
| **Biophysical** | Instability index, GRAVY, pI, MW |
| **Expression** | Aggregation propensity, solubility score |

**Composite Scoring**:
```python
# Weighted combination of normalized metrics
composite_score = (
    0.3 * norm_ipTM +
    0.2 * norm_pLDDT +
    0.2 * norm_dG +
    0.15 * norm_SC +
    0.15 * (1 - norm_instability)
)
```

---

## Part 4: Comparison with agenticCRE

### 4.1 Orchestration Approach

| Aspect | protein-design-skills | agenticCRE |
|--------|----------------------|------------|
| **Control Flow** | Emergent from documentation | Explicit in code |
| **Routing Logic** | Semantic matching | `select_agent_for_task()` |
| **Customization** | Edit SKILL.md files | Modify Python code |
| **Debugging** | Read conversation logs | Inspect ReasoningTrace |

**protein-design-skills**:
```markdown
# In SKILL.md
when_to_use:
  - Designing binder scaffolds
  - De novo backbone generation
```

**agenticCRE**:
```python
# In agent_definitions.py
def select_agent_for_task(task: str) -> AgentConfig:
    if "validate" in task.lower():
        return VALIDATION_AGENT
    elif "design" in task.lower():
        return DESIGN_AGENT
    ...
```

### 4.2 Reasoning Capture

| Aspect | protein-design-skills | agenticCRE |
|--------|----------------------|------------|
| **Reasoning Format** | Implicit (in conversation) | Explicit (ReasoningStep) |
| **Audit Trail** | Conversation logs | Structured JSON traces |
| **Reproducibility** | Requires log parsing | Machine-readable |
| **Paper-Ready** | Manual extraction | Automatic export |

**agenticCRE's Explicit Reasoning**:
```python
@dataclass
class ReasoningStep:
    timestamp: datetime
    category: TaskCategory
    reasoning: str
    tool_selected: str
    confidence: Confidence
    expected_outcome: str
    actual_outcome: Optional[str] = None
    deviation: Optional[str] = None
```

### 4.3 Quality Control Comparison

| Aspect | protein-design-skills | agenticCRE |
|--------|----------------------|------------|
| **Metrics** | 30+ comprehensive | ~10 basic |
| **Composite Scoring** | Weighted combination | Not implemented |
| **Thresholds** | Research-backed defaults | Manual configuration |
| **Sequence Liabilities** | Cys, deamidation, etc. | Basic checks |

### 4.4 Campaign Planning

| Aspect | protein-design-skills | agenticCRE |
|--------|----------------------|------------|
| **Health Assessment** | Per-stage pass rates | Not implemented |
| **Yield Estimation** | Historical data + heuristics | Not implemented |
| **Bottleneck Detection** | Automatic flagging | Manual analysis |
| **Resource Planning** | Cost/time estimates | Basic job tracking |

### 4.5 Execution Environment

| Aspect | protein-design-skills | agenticCRE |
|--------|----------------------|------------|
| **Compute** | Modal cloud (serverless) | HPC/SLURM (cluster) |
| **Scaling** | Automatic | Manual job arrays |
| **Cost Model** | Pay-per-use | Allocation-based |
| **Data Locality** | Cloud storage | Local filesystems |

---

## Part 5: Strengths and Weaknesses

### 5.1 protein-design-skills Strengths

1. **Low Code Maintenance**
   - Changes require editing markdown, not code
   - Domain experts can update decision trees
   - Version control shows documentation changes clearly

2. **Rich QC Framework**
   - Comprehensive metrics coverage
   - Research-backed threshold defaults
   - Composite scoring for ranking

3. **Campaign Planning**
   - Goal-to-pipeline decomposition
   - Health assessment with pass rates
   - Yield estimation for planning

4. **Clear Decision Trees**
   - Embedded in documentation
   - Easy to understand and modify
   - Self-documenting for users

5. **Cross-Skill References**
   - `related_skills` creates workflow awareness
   - Claude naturally chains related skills
   - Reduces user cognitive load

### 5.2 protein-design-skills Weaknesses

1. **No Structured Reasoning Capture**
   - Decisions are in conversation logs
   - Requires manual extraction for papers
   - Hard to audit systematically

2. **Less Deterministic Routing**
   - Semantic matching can vary
   - Edge cases may route incorrectly
   - Harder to test exhaustively

3. **Cloud Dependency**
   - Requires Modal account and credits
   - Data must upload to cloud
   - Latency for large files

4. **Limited Observability**
   - No hooks for tool call monitoring
   - Harder to inject custom logic
   - Less control over execution flow

### 5.3 agenticCRE Strengths

1. **Explicit Reasoning Trace**
   - Machine-readable audit trail
   - Paper-ready documentation
   - Reproducible decision records

2. **Hooks for Observability**
   - `ToolCallHooks` for monitoring
   - Custom logging integration
   - Deviation detection and alerts

3. **Deterministic Tool Selection**
   - Pattern-matching is testable
   - Edge cases are explicit
   - Easier to debug routing

4. **HPC-Native Execution**
   - No cloud data transfer
   - Leverages existing infrastructure
   - No per-run costs

5. **Programmatic Control**
   - Full Python expressiveness
   - Easy to integrate with pipelines
   - Type-safe interfaces

### 5.4 agenticCRE Weaknesses

1. **Less Sophisticated QC**
   - Fewer metrics tracked
   - No composite scoring
   - Manual threshold management

2. **No Campaign Health Assessment**
   - Pass rates not tracked
   - Yield estimation missing
   - Bottleneck detection manual

3. **More Code to Maintain**
   - Changes require Python knowledge
   - Domain experts need developer help
   - Higher barrier to customization

4. **Harder to Edit Decision Logic**
   - Decision trees in code
   - Requires code deployment
   - Less visible to non-developers

---

## Part 6: Improvement Opportunities for agenticCRE

### 6.1 High Priority (P0)

#### 1. Composite QC Scoring Framework

Adapt the `protein-qc` approach for CRE design:

```python
@dataclass
class CREQualityMetrics:
    # Expression metrics
    predicted_expression: float
    expression_confidence: float

    # Specificity metrics
    on_target_score: float
    off_target_risk: float

    # Sequence metrics
    gc_content: float
    repeat_score: float
    synthesis_complexity: float

    # Motif metrics
    motif_preservation: float
    binding_site_strength: float

def compute_composite_score(metrics: CREQualityMetrics) -> float:
    """Weighted combination of normalized metrics."""
    return (
        0.3 * metrics.predicted_expression +
        0.25 * metrics.on_target_score +
        0.2 * (1 - metrics.off_target_risk) +
        0.15 * metrics.motif_preservation +
        0.1 * (1 - metrics.synthesis_complexity)
    )
```

#### 2. Enhanced Skill Frontmatter

Add runtime hints and resource specifications:

```yaml
---
name: decima-predict
description: Predict expression using DanioDecima
resource_requirements:
  gpu: true
  memory: 32GB
  estimated_time: "5-10 min for 100 sequences"
when_to_use:
  - Evaluating designed CRE sequences
  - Comparing expression predictions
checkpoints:
  - "Model loaded successfully"
  - "Predictions complete"
  - "Results exported"
---
```

### 6.2 Medium Priority (P1)

#### 1. Move Decision Trees to SKILL.md Files

Convert code-based decision trees to user-editable markdown:

**Before (agent_definitions.py)**:
```python
def select_agent_for_task(task: str) -> AgentConfig:
    if "validate" in task.lower():
        return VALIDATION_AGENT
    ...
```

**After (skills/design/design.md)**:
```markdown
## Task Routing

1. **Does the task mention validation?**
   - Yes → Route to Validation Agent
   - No → Continue

2. **Is this a sequence design task?**
   - Yes → Route to Design Agent
   - No → Continue

3. **Is this exploratory analysis?**
   - Yes → Route to Analysis Agent
   - No → Use General Agent
```

#### 2. Add References Directory Pattern

Create detailed documentation separate from skills:

```
docs/
├── reference/
│   ├── decima-parameters.md      # Detailed model parameters
│   ├── motif-database.md         # Available motifs
│   ├── expression-thresholds.md  # Tissue-specific thresholds
│   └── troubleshooting.md        # Common issues
```

#### 3. Compute Abstraction Layer

Abstract execution backend for future flexibility:

```python
class ComputeBackend(Protocol):
    def submit(self, job: Job) -> JobHandle: ...
    def status(self, handle: JobHandle) -> JobStatus: ...
    def result(self, handle: JobHandle) -> JobResult: ...

class SLURMBackend(ComputeBackend):
    """Current HPC execution."""
    ...

class ModalBackend(ComputeBackend):
    """Future cloud execution."""
    ...

class LocalBackend(ComputeBackend):
    """Development/testing."""
    ...
```

### 6.3 Future Improvements (P2)

#### 1. Adaptive Reasoning Requirements

Adjust reasoning verbosity based on task complexity:

```python
def get_reasoning_requirements(task: TaskCategory) -> ReasoningRequirements:
    if task == TaskCategory.HIGH_RISK:
        return ReasoningRequirements(
            required_blocks=["REASONING", "TOOL_SELECTION", "EXPECTED", "RISKS"],
            min_reasoning_length=200,
            require_alternatives=True
        )
    elif task == TaskCategory.ROUTINE:
        return ReasoningRequirements(
            required_blocks=["TOOL_SELECTION"],
            min_reasoning_length=50,
            require_alternatives=False
        )
```

#### 2. Skill Performance Tracking

Monitor and optimize skill usage:

```python
@dataclass
class SkillMetrics:
    skill_name: str
    invocation_count: int
    success_rate: float
    avg_execution_time: float
    common_failure_modes: List[str]
    user_satisfaction: Optional[float]
```

#### 3. Cross-Skill Reference System

Enable skills to reference each other:

```markdown
## Related Skills

- **Next Step**: After design, use [[motif-analysis]] to verify TFBS
- **Alternative**: For whole-genome analysis, use [[genome-scan]]
- **QC**: Validate results with [[expression-validator]]
```

### 6.4 Production Phase (Deferred from Prototype)

#### Campaign Health Assessment

**Status**: Deferred from prototype phase

**Rationale**: While campaign health tracking is valuable for production workflows, the prototype phase should focus on core functionality (QC framework, skill enhancement). Campaign health adds complexity that's better addressed once the basic pipeline is validated.

**When to implement**: After prototype demonstrates end-to-end CRE design capability

**Scope**:

Add a `/campaign-health` skill that tracks pipeline health:

```markdown
## Campaign Health Report

| Stage | Input | Passed | Pass Rate | Target | Status |
|-------|-------|--------|-----------|--------|--------|
| Design Generation | 100 | 100 | 100% | >95% | OK |
| Decima Prediction | 100 | 85 | 85% | >70% | OK |
| Motif Validation | 85 | 62 | 73% | >60% | OK |
| Synthesis Check | 62 | 58 | 94% | >90% | OK |

**Overall**: HEALTHY
**Yield**: 58/100 (58%) passed all stages
**Bottleneck**: None detected
**Recommendation**: On track for experimental validation
```

**Implementation includes**:
1. `CampaignHealthTracker` class
2. Pass rate tracking at each pipeline stage
3. Automatic health report generation
4. Alerts for low pass rates
5. Yield estimation based on historical data

**Value**: Enables autonomous strategy adjustment mid-campaign, bottleneck detection, and resource planning for large-scale design runs.

---

## Part 7: Implementation Recommendations

### Immediate Actions (Prototype Phase)

1. **Create `src/agenticcre/sdk/qc.py`**
   - Port composite scoring concept from protein-qc
   - Define CRE-specific quality metrics
   - Add threshold configuration

2. **Enhance existing SKILL.md files**
   - Add `when_to_use` sections
   - Include sample outputs
   - Document decision points

3. **Add cross-skill references**
   - Add `related_skills` to frontmatter
   - Document next steps and alternatives

### Medium-Term Actions

1. **Refactor decision trees**
   - Move from Python code to SKILL.md
   - Create parser to extract routing logic
   - Keep code as fallback for edge cases

2. **Build reference documentation**
   - Consolidate parameter documentation
   - Add troubleshooting guides
   - Document common workflows

### Architecture Evolution

The ideal end state combines both approaches:

```
┌─────────────────────────────────────────────────────────┐
│                    User Request                          │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│              Semantic Routing (from SKILL.md)            │
│         Decision trees in documentation (editable)       │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│              Explicit Reasoning Capture                  │
│       ReasoningStep/Trace (for audit & papers)          │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│              Tool Execution with Hooks                   │
│         ToolCallHooks for observability                 │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│              Comprehensive QC Framework                  │
│       Composite scoring, health assessment              │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────┐
│              Compute Abstraction Layer                   │
│         SLURM (now) + Modal/Local (future)              │
└─────────────────────────────────────────────────────────┘
```

---

## Appendix A: Key Files Reference

### protein-design-skills

| File | Purpose |
|------|---------|
| `skills/adaptyv/*.md` | Individual skill definitions |
| `skills/adaptyv/protein-qc.md` | QC metrics and thresholds |
| `skills/adaptyv/campaign-manager.md` | Campaign planning |
| `skills/adaptyv/binder-design.md` | Tool selection guidance |

### agenticCRE

| File | Purpose |
|------|---------|
| `src/agenticcre/sdk/client.py` | Main orchestration |
| `src/agenticcre/sdk/result.py` | ReasoningStep/Trace |
| `src/agenticcre/sdk/prompts.py` | Decision trees |
| `src/agenticcre/sdk/agent_definitions.py` | Agent routing |
| `src/agenticcre/sdk/tools/` | Tool implementations |

---

## Appendix B: Glossary

| Term | Definition |
|------|------------|
| **SKILL.md** | Markdown file defining a Claude Code skill with YAML frontmatter |
| **Semantic Routing** | Using Claude's language understanding to select appropriate skills |
| **ReasoningTrace** | Structured record of decisions made during task execution |
| **Composite Score** | Weighted combination of multiple quality metrics |
| **Campaign Health** | Assessment of pass rates across pipeline stages |
| **biomodals** | Modal-based wrappers for protein design tools |
| **ToolCallHooks** | Callbacks for monitoring and modifying tool execution |

---

## Related Documents

- **[REASONING_PHILOSOPHY_COMPARISON.md](./REASONING_PHILOSOPHY_COMPARISON.md)** (March 2026): Expanded analysis comparing all three frameworks (celltype-cli, protein-design-skills, agenticCRE) with focus on the model autonomy vs programmatic control spectrum. Addresses the central question: how much freedom to give the reasoning model vs how much to constrain with guardrails.

---

## Document History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-01 | Claude (reasoning analysis) | Added link to REASONING_PHILOSOPHY_COMPARISON.md |
| 2025-01-29 | Claude (agenticCRE analysis) | Initial version |
