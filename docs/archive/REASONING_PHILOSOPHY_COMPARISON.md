# Reasoning Philosophy Comparison: Three Agentic Frameworks

**Date**: March 2026
**Context**: Analysis of how three scientific agentic frameworks handle model decision-making
**Key Question**: How much freedom should the model get vs how tightly should we constrain it?

---

## Executive Summary

We analyzed three agentic frameworks for scientific design tasks to understand the spectrum of model autonomy vs programmatic control:

| Framework | Philosophy | Model Freedom | Guardrail Style | Reasoning Capture |
|-----------|-----------|---------------|-----------------|-------------------|
| **celltype-cli** | Trust + educate | ~90% free | Soft (workflows, knowledge primer) | Implicit (streamed text) |
| **protein-design-skills** | Document + trust | ~95% free | Documentation-only (SKILL.md) | None |
| **agenticCRE** | Guide + verify | ~80% free | Hard (decision trees, hooks, parsers) | Explicit (ReasoningStep/Trace) |

**Core finding**: The two production-deployed frameworks (celltype-cli, protein-design-skills) both favor **lightweight guardrails + maximum model freedom**, relying on Claude's reasoning ability rather than programmatic constraints. AgenticCRE is the most constrained of the three, with explicit decision trees, required reasoning blocks, and deviation tracking — infrastructure that may be over-engineering what the model can do naturally.

---

## 1. The Spectrum: Freedom vs Control

```
Full Freedom                                                    Full Control
(no guardrails)                                               (hard-coded)
    |                                                              |
    |   protein-        celltype-        agenticCRE               |
    |   design-skills   cli              (current)                |
    |       |               |                |                    |
    |   "Document it,   "Educate the     "Guide decisions,       |
    |    trust Claude"   model, trust     verify compliance"      |
    |                    the output"                               |
```

### 1.1 protein-design-skills: Pure Documentation (~95% model freedom)

**Approach**: No agent code at all. Zero orchestration logic. Everything is markdown.

Claude reads SKILL.md files and self-orchestrates. Decision trees exist but only as markdown that Claude reads — no code parses or enforces them.

**What constrains the model**:
- Skill descriptions in YAML frontmatter ("Use this when... For X, use Y instead")
- Decision trees as markdown ("Do you have a binding site? Yes → RFdiffusion")
- QC threshold tables (pLDDT > 0.85, ipTM > 0.50)
- Cross-skill references ("For sequence design after backbone, use proteinmpnn")

**What the model decides freely**:
- Which skill to invoke
- Parameter values
- When to retry or give up
- How to interpret results
- When to deviate from suggested workflows
- Error recovery strategy

**Key design decision**: No `ReasoningStep`, no hooks, no parsers, no deviation tracking. Claude's natural language reasoning in the conversation IS the reasoning trace.

### 1.2 celltype-cli: Knowledge Education (~90% model freedom)

**Approach**: Extensive system prompt education, then trust the model.

Three layers of soft guidance:
1. **Tool descriptions** (via MCP) — "what to call"
2. **Workflow templates** (25+ predefined sequences) — "how to sequence tools"
3. **Domain knowledge primer** — "why to choose and how to think"

**What constrains the model**:
- Tool registry (can only call registered tools)
- Workflow templates (`trigger_phrases` → suggested tool sequences)
- Cross-disciplinary thinking patterns ("When asked about a TARGET, use: GWAS → eQTL → MR → coessentiality → expression → druggability → safety")
- Hard synthesis rules (banned phrases, required sections, completeness checklists)
- Tool category filtering at MCP level

**What the model decides freely**:
- Tool order (workflows are suggestions, not requirements)
- Parameter values
- When to combine or abandon workflow suggestions
- Error recovery ("If tools fail, use your knowledge instead")
- How many tools to call
- When to stop and synthesize

**Key design decision**: Strong constraints on OUTPUT quality (synthesis rules, banned phrases, required "Recommended Next Steps" section with specific assay details) rather than on PROCESS. The philosophy is: "I don't care how you get there, but the answer must be complete and actionable."

### 1.3 agenticCRE: Guided Verification (~80% model freedom)

**Approach**: Explicit reasoning infrastructure that captures and validates every decision.

Multiple constraint layers:
1. **Decision tree** in system prompt (TOOL_SELECTION_DECISION_TREE)
2. **Required reasoning blocks** ([REASONING], [TOOL SELECTION], [EXPECTED], [DEVIATION])
3. **ReasoningParser** extracts and validates blocks
4. **ToolCallHooks** instrument every call
5. **Deviation guardrails** classify allowed vs forbidden deviations
6. **Agent delegation rules** (pattern matching in code)

**What constrains the model**:
- Must emit structured reasoning blocks before EVERY tool call
- Must consider at least 1 alternative tool
- Must state confidence level (HIGH/MEDIUM/LOW)
- Must define success criteria and fallback plan
- Deviations from workflow must be documented with risk assessment
- Some deviations require user confirmation (skip validation, return unoptimized)
- Agent selection via pattern matching (code-enforced)

**What the model decides freely**:
- Which tool to actually call (decision tree is guidance, not enforcement)
- Parameter values (no hard-coded defaults)
- Retry strategy (fully autonomous)
- How to interpret results
- Workflow ordering (suggested but not enforced)

---

## 2. Decision-Making Mechanisms: Deep Comparison

### 2.1 Tool Selection

| Mechanism | celltype-cli | protein-design-skills | agenticCRE |
|-----------|-------------|----------------------|-----------|
| **How tools are exposed** | MCP server with metadata | SKILL.md descriptions | ToolRegistry + system prompt |
| **Selection guidance** | Workflow templates + knowledge primer | Decision trees in markdown | TOOL_SELECTION_DECISION_TREE in prompt |
| **Selection enforcement** | None (Claude chooses freely) | None (Claude reads and decides) | ReasoningParser validates blocks exist |
| **Fallback on wrong choice** | Claude self-corrects | Claude reads "For X, use Y instead" | Deviation detected + logged |

**celltype-cli example** (from `knowledge.py`):
```python
# Cross-disciplinary thinking patterns
"When a user asks about a TARGET, use:
 1. genetic validation: GWAS → eQTL → MR → coloc
 2. functional validation: coessentiality → PPI network
 3. expression: tissue profile → single-cell → disease vs normal
 4. druggability: protein class → binding sites → trials
 5. safety: essential gene? tumor suppressor?"
```
This teaches Claude HOW TO THINK, not what to do. Claude internalizes the reasoning pattern and applies it flexibly.

**protein-design-skills example** (from `binder-design/SKILL.md`):
```markdown
## Should I use BoltzGen?
├─ What type of design?
│  ├─ All-atom precision needed → BoltzGen
│  ├─ Ligand binding pocket → BoltzGen
│  └─ Standard miniprotein → RFdiffusion (faster)
```
This is a decision tree that Claude reads and reasons through — no code enforces it.

**agenticCRE example** (from `prompts.py`):
```python
TOOL_SELECTION_DECISION_TREE = """
For DESIGN tasks:
  - If user has a specific sequence → similarity_optimize
  - If user wants de novo → multi_init_optimize
  - If single tissue, fast iteration → decima_optimize
"""
```
This looks similar to protein-design-skills' approach but is also parsed by `ReasoningParser` to verify Claude followed it.

### 2.2 Error Handling

| Mechanism | celltype-cli | protein-design-skills | agenticCRE |
|-----------|-------------|----------------------|-----------|
| **Error detection** | Claude sees failure in context | Claude sees failure | Claude sees + hooks detect |
| **Recovery guidance** | "Use your knowledge if tools fail" | Troubleshooting trees in SKILL.md | Structured [ERROR ANALYSIS] blocks |
| **Recovery enforcement** | None | None | Parser validates blocks exist |
| **Fallback strategy** | Model knowledge as backup | Suggests alternative tools | Defined in [EXPECTED] blocks |

**Critical insight**: celltype-cli has a radical fallback — if ALL tools fail, Claude must still provide a complete, authoritative answer from its training knowledge. This means tool failure is never fatal:

```python
# From knowledge.py (SYNTHESIZER_PRIMER):
"ABSOLUTE RULE: Tool results are SUPPLEMENTARY. Your biomedical
training knowledge is PRIMARY. Even if every tool failed, you MUST
still provide a complete, authoritative answer."
```

Neither protein-design-skills nor agenticCRE has this fallback philosophy.

### 2.3 Quality Control

| Mechanism | celltype-cli | protein-design-skills | agenticCRE |
|-----------|-------------|----------------------|-----------|
| **QC metrics** | N/A (research agent, not design) | 30+ metrics in protein-qc SKILL.md | Basic (Decima predictions) |
| **Threshold enforcement** | N/A | None (Claude reads thresholds) | Planned (qc.py) |
| **Output validation** | Synthesis rules (completeness) | N/A | ReasoningTrace logging |
| **Pass/fail gates** | N/A | Campaign health tables (guidance) | Not implemented |

### 2.4 Reasoning Capture

| Mechanism | celltype-cli | protein-design-skills | agenticCRE |
|-----------|-------------|----------------------|-----------|
| **Format** | Streamed natural language | None | Structured [REASONING] blocks |
| **Storage** | Trace events (text, tool_start, tool_result) | Conversation logs | JSON traces + JSONL logs |
| **Parsing** | None (human reads) | None | ReasoningParser (regex extraction) |
| **Audit trail** | Console output + notebook export | None | Session directories with metadata |
| **Paper-ready** | Manual extraction | N/A | Automatic methods_summary.md |

---

## 3. What We Can Learn from Each Framework

### 3.1 From celltype-cli: "Educate, Don't Constrain"

**Key pattern**: The knowledge primer teaches Claude domain-specific REASONING PATTERNS, not just tool descriptions.

```python
# This is NOT a decision tree. It's a thinking pattern.
"For bulk RNA-seq count data, prefer omics.deseq2 over Mann-Whitney
— it uses the proper negative binomial model with shrinkage estimators"
```

**Why it works**: Claude internalizes reasoning patterns and applies them flexibly to novel situations. A decision tree can only handle cases you've anticipated; a reasoning pattern generalizes.

**Applicable to agenticCRE**: Instead of:
```
If DESIGN task → design_agent
If VALIDATION task → validation_agent
```
Consider:
```
"When designing CREs, think about: (1) what cell type expression
pattern is needed, (2) which TF motifs drive that pattern, (3) whether
existing sequences can be adapted or de novo design is needed, (4) what
validation confirms the design works. This shapes your tool sequence."
```

### 3.2 From celltype-cli: "Constrain Outputs, Not Process"

**Key pattern**: The synthesis rules are the MOST prescriptive part of celltype-cli — far more prescriptive than the tool selection guidance:

- Banned phrases (13+ phrases that trigger auto-fail)
- Required sections (Recommended Next Steps with specific assay details)
- Completeness checklists ("Compare X vs Y" → MUST have X section, Y section, AND comparison)
- Minimum actionability ("Include assay name, model system, concentrations, expected readout")

**Why it works**: Users care about answer QUALITY, not about which tools were called internally. Constraining the output ensures value delivery regardless of process.

**Applicable to agenticCRE**: Rather than requiring `[REASONING]` blocks during tool selection, consider requiring structured OUTPUT sections:
- "Every design result MUST include: predicted expression, motif analysis, specificity assessment, synthesis feasibility"
- "If expression < threshold, MUST include suggested improvements"

### 3.3 From celltype-cli: Multi-Agent Decomposition

**Key pattern**: The `ResearchOrchestrator` decomposes complex queries into parallel research threads:

```
Query: "Analyze CRBN as a drug target"
→ Thread 1: "Target Biology" (expression, dependencies, pathway)
→ Thread 2: "Compound Chemistry" (SAR, scaffold, similar compounds)
→ Thread 3: "Clinical Development" (trials, indications, landscape)
→ All threads → EvidenceBoard → Final synthesis
```

**Applicable to agenticCRE**: For complex CRE design tasks, consider decomposing:
```
Goal: "Design a liver-specific enhancer"
→ Thread 1: "Motif analysis" (HNF4A, FOXA2, CEBPA binding sites)
→ Thread 2: "Expression baseline" (endogenous liver enhancers, Decima profiles)
→ Thread 3: "Specificity landscape" (cross-tissue expression patterns)
→ Merge → Design strategy → Optimization
```

### 3.4 From protein-design-skills: "Documentation IS the Orchestration"

**Key pattern**: Zero agent code. Skills are just markdown files that Claude reads.

**Why it works**: Claude is exceptionally good at reading structured documentation and extracting actionable guidance. Decision trees in markdown are just as effective as decision trees in code — Claude reads both with equal facility.

**The maintenance advantage**: When a domain expert wants to add "consider BoltzGen for ligand-adjacent designs", they edit a markdown file. No code review, no deployment, no testing infrastructure.

**Applicable to agenticCRE**: Decision trees in `prompts.py` could be moved to SKILL.md files. The `select_agent_for_task()` pattern matching could be replaced by documentation-guided self-selection.

### 3.5 From protein-design-skills: Cross-Skill References

**Key pattern**: Every SKILL.md has "For X, use Y" references:
```yaml
description: >
  For backbone-only generation, use rfdiffusion.
  For structure validation, use boltz.
  For QC thresholds, use protein-qc.
```

Claude naturally chains these into multi-step workflows without any orchestration code.

---

## 4. The Central Question: How Much Freedom for agenticCRE?

### 4.1 Arguments for More Freedom (toward celltype-cli/protein-design-skills)

1. **Claude is good at reasoning**. Both production frameworks trust it heavily.
2. **Structured reasoning blocks add overhead**. The `[REASONING]`, `[TOOL SELECTION]`, `[EXPECTED]` blocks consume tokens and may constrain creative problem-solving.
3. **Decision trees can't anticipate everything**. Pattern matching in `select_agent_for_task()` breaks on novel queries.
4. **Maintenance burden**. Code-based guardrails require engineering effort to update; documentation-based guidance is instantly editable.
5. **The model keeps getting smarter**. Guardrails designed for today's model may be unnecessary for tomorrow's.

### 4.2 Arguments for Keeping Structure (agenticCRE's current approach)

1. **Scientific reproducibility**. CRE design is publishable research. A reasoning trace is essential for methods sections and peer review.
2. **Debugging agentic failures**. When a design fails, structured traces make it possible to identify WHERE the reasoning went wrong.
3. **Deviation detection for safety**. In biological design, some deviations are genuinely dangerous (e.g., skipping toxicity checks). Documentation-only guardrails can't prevent these.
4. **Token overhead is manageable**. The `[REASONING]` blocks add ~100-200 tokens per tool call — small relative to tool outputs.
5. **Hooks enable extensibility**. `ToolCallHooks` allow custom logic (cost tracking, rate limiting, result caching) that pure documentation can't provide.

### 4.3 Recommended Hybrid: "Educated Freedom with Selective Verification"

**The sweet spot for agenticCRE**:

```
                    CURRENT                      RECOMMENDED
                    ───────                      ───────────
Tool Selection:     Decision tree (hard)    →    Knowledge patterns (soft)
                    + ReasoningParser             + optional structured trace

Reasoning Blocks:   Required EVERY call     →    Required for HIGH-RISK only
                    [REASONING]                   (optimization, deviation from user request)
                    [TOOL SELECTION]              Lightweight for routine
                    [EXPECTED]                    (tool name + 1-line rationale)
                    [DEVIATION]

Agent Delegation:   Code pattern matching   →    Documentation-guided
                    select_agent_for_task()       "When the task involves X, consider Y"

Deviation Rules:    Hard guardrails         →    Keep for safety-critical deviations
                    (required confirmation)        Remove for routine workflow changes

Error Recovery:     Structured blocks       →    Trust model + fallback philosophy
                    [ERROR ANALYSIS]              "If tool fails, try alternative.
                    [RECOVERY ATTEMPT]             If all fail, explain what you know."

Output Quality:     Not constrained         →    ADD output requirements
                    (focus is on process)          "Every result MUST include..."

Reasoning Capture:  Always (heavy)          →    Tiered by risk level
                                                  HIGH: full trace
                                                  MEDIUM: tool + rationale
                                                  LOW: tool name only
```

---

## 5. Concrete Recommendations for agenticCRE

### 5.1 Adopt: Knowledge Patterns (from celltype-cli)

Replace rigid decision trees with reasoning patterns that teach the model HOW to think:

**Before** (`prompts.py`):
```
For DESIGN tasks:
  - If user has a specific sequence → similarity_optimize
  - If user wants de novo → multi_init_optimize
  - If single tissue, fast iteration → decima_optimize
```

**After** (in skill docs or system prompt):
```
When approaching a CRE design task, consider these dimensions:

1. STARTING POINT: Does the user have an existing sequence to improve,
   or do they need de novo design? Existing sequences benefit from
   similarity-constrained optimization that preserves known functional
   elements. De novo design needs multiple random initializations to
   explore the fitness landscape.

2. COMPLEXITY: Is this a single-tissue target or a complex expression
   pattern? Single-tissue targets converge faster with simpler
   optimization. Multi-tissue specificity needs more iterations and
   careful objective function design.

3. VALIDATION DEPTH: How confident must we be? Quick exploratory
   designs may skip motif analysis. Designs intended for synthesis
   need full validation (expression prediction, motif preservation,
   specificity, synthesis feasibility).

Use these dimensions to select your tools and plan your workflow.
```

### 5.2 Adopt: Tiered Reasoning Requirements

Not every tool call needs a 5-block reasoning trace:

| Risk Level | Trigger | Required Reasoning |
|-----------|---------|-------------------|
| **HIGH** | Optimization runs, deviations from user constraints, multi-step workflows | Full trace: [REASONING], [TOOL SELECTION], [EXPECTED], confidence, alternatives |
| **MEDIUM** | Standard predictions, motif scans, single tool calls | Lightweight: tool name + 1-line rationale |
| **LOW** | Lookups, list operations, file reads | Tool name only (implicit) |

### 5.3 Adopt: Output Quality Constraints (from celltype-cli)

Add requirements for what the FINAL output must contain, not just how the process works:

```
Every CRE design result MUST include:
1. The designed sequence with clear formatting
2. Predicted expression in target cell type(s) with confidence
3. Specificity assessment (on-target vs off-target cell types)
4. Motif analysis (preserved TF binding sites, gained/lost motifs)
5. Synthesis feasibility (GC content, repeats, restriction sites)
6. Suggested next steps (what to validate experimentally)

If ANY of these cannot be computed, explain WHY and suggest alternatives.
Never return a sequence without at least expression prediction and motif analysis.
```

### 5.4 Keep: Reasoning Trace Infrastructure

The `ReasoningStep`/`ReasoningTrace` infrastructure is a genuine differentiator over both other frameworks. Keep it, but make it:

- **Tiered** (full trace for high-risk decisions only)
- **Optional** for interactive use (mandatory for batch/publication workflows)
- **Post-hoc extractable** from natural language (don't require structured blocks; parse them from Claude's natural reasoning if possible)

### 5.5 Keep: ToolCallHooks

Hooks are valuable for:
- Cost tracking (how many GPU-hours per design?)
- Result caching (don't re-run identical predictions)
- Rate limiting (SLURM queue management)
- Progress reporting (long optimization runs)

Neither celltype-cli nor protein-design-skills has equivalent infrastructure. This is a strength.

### 5.6 Simplify: Agent Delegation

Replace `select_agent_for_task()` code with documentation-guided self-selection:

**Before** (`agent_definitions.py`):
```python
def select_agent_for_task(task: str) -> AgentConfig:
    if "validate" in task.lower():
        return VALIDATION_AGENT
    elif "analyze" in task.lower():
        return ANALYSIS_AGENT
    elif "design" in task.lower():
        return DESIGN_AGENT
```

**After** (in system prompt):
```
You have access to specialized agents. Select the most appropriate:

- DESIGN AGENT: For tasks involving sequence optimization, de novo
  design, or iterative improvement. Has access to optimization tools.

- ANALYSIS AGENT: For tasks involving motif analysis, TF binding
  interpretation, or expression pattern understanding. Has analysis tools.

- VALIDATION AGENT: For tasks involving quality checking, expression
  prediction, or naturalness scoring. Has validation tools.

If a task spans multiple categories, start with the most critical
aspect and hand off to other agents as needed.
```

### 5.7 Add: Fallback Philosophy (from celltype-cli)

```
If a tool fails or returns unexpected results:
1. Try an alternative tool or different parameters
2. If no alternative exists, explain what you know from training
   knowledge about the biological system
3. NEVER say "I cannot answer because the tool failed"
4. ALWAYS provide the best possible guidance given available information
```

---

## 6. Summary: The Three Philosophies

### celltype-cli: "Educated Autonomy"
- Teach the model domain expertise (knowledge primer)
- Suggest workflows but don't enforce them
- Constrain the OUTPUT heavily (synthesis rules, completeness)
- Trust the PROCESS to the model
- Radical fallback: model knowledge is always available

### protein-design-skills: "Self-Orchestrating Documentation"
- Put everything in markdown
- Decision trees exist but only as documentation Claude reads
- Zero enforcement code
- Trust Claude to read, reason, and execute correctly
- Lowest maintenance burden of all three

### agenticCRE: "Guided Verification" (current)
- Explicit reasoning infrastructure
- Required structured blocks before every tool call
- Pattern-matching agent delegation
- Deviation detection and logging
- Strongest audit trail, highest overhead

### agenticCRE: "Educated Freedom with Selective Verification" (recommended)
- Knowledge patterns instead of decision trees (from celltype-cli)
- Tiered reasoning requirements (heavy for high-risk, light for routine)
- Documentation-guided agent selection (from protein-design-skills)
- Output quality constraints (from celltype-cli)
- Keep reasoning trace infrastructure but make it adaptive
- Keep hooks for operational needs
- Add fallback philosophy for tool failures

---

## Appendix A: Detailed Code Comparisons

### Tool Selection: Three Approaches

**celltype-cli** — Workflow templates (soft guidance):
```python
# workflows.py
"target_validation": {
    "trigger_phrases": ["validate target", "is this a good target"],
    "steps": [
        {"tool": "target.coessentiality", "why": "Find functionally related genes"},
        {"tool": "literature.pubmed_search", "why": "Check published validation data"},
        {"tool": "clinical.indication_map", "why": "Map to cancer indications"},
    ]
}
# Claude may follow, adapt, or combine workflows as appropriate
```

**protein-design-skills** — Decision tree as documentation:
```markdown
<!-- binder-design/SKILL.md -->
## Choosing Your Approach
├─ Standard target (protein) → RFdiffusion + ProteinMPNN
├─ Small molecule binding → BoltzGen
├─ Need high success rate → BindCraft (built-in AF2 validation)
├─ Membrane protein target → RFdiffusion with specialized protocol
└─ Existing binder to improve → ProteinMPNN redesign
```

**agenticCRE** — Code-enforced pattern matching:
```python
# agent_definitions.py
def select_agent_for_task(task: str) -> AgentConfig:
    task_lower = task.lower()
    # Validation patterns first (order-sensitive!)
    if any(p in task_lower for p in ["validate", "verify", "quality"]):
        return VALIDATION_AGENT
    if any(p in task_lower for p in ["analyze", "interpret", "motif"]):
        return ANALYSIS_AGENT
    if any(p in task_lower for p in ["design", "optimize", "create"]):
        return DESIGN_AGENT
    return DESIGN_AGENT  # default
```

### Error Recovery: Three Approaches

**celltype-cli** — Trust model + radical fallback:
```
"ABSOLUTE RULE: Tool results are SUPPLEMENTARY. Your biomedical
training knowledge is PRIMARY. Even if every tool failed, you MUST
still provide a complete, authoritative answer."
```

**protein-design-skills** — Troubleshooting trees (documentation):
```markdown
## Troubleshooting
├─ OOM errors: Use A100 or reduce designs
├─ Low pLDDT: Check design length, simplify topology
├─ Wrong binding site: Residue indices use label_seq_id
```

**agenticCRE** — Structured error analysis (required blocks):
```
[ERROR ANALYSIS]
Failed Tool: decima_predict
Error Type: RESOURCE
Root Cause: GPU memory insufficient for batch size

[RECOVERY ATTEMPT]
Strategy: Reduce batch size from 100 to 25
Modified Parameters: {"batch_size": 25}
```

---

## Appendix B: Implementation Priority

| Change | Effort | Impact | Priority |
|--------|--------|--------|----------|
| Add output quality constraints | Low | High | **Do first** |
| Add fallback philosophy | Low | Medium | **Do first** |
| Tier reasoning requirements | Medium | High | **Do second** |
| Replace decision trees with knowledge patterns | Medium | High | **Do second** |
| Simplify agent delegation | Medium | Medium | **Do third** |
| Make reasoning trace adaptive | High | Medium | **Do later** |
| Add multi-agent decomposition | High | Medium | **Do later** |

---

## Document History

| Date | Author | Changes |
|------|--------|---------|
| 2026-03-01 | Claude (reasoning analysis) | Initial version comparing three frameworks |
