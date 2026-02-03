# Agentic Workflow Debug Report

**Date:** January 28, 2026
**Task:** Eye-specific enhancer design at 24hpf (V2 similarity-weighted)
**SLURM Job:** 26718691

---

## Executive Summary

The "AgenticCRE V2" implementation is **not actually agentic** - it's a hardcoded Python script with a predetermined execution flow. There is no LLM reasoning, no tool calling decisions, and no task decomposition at runtime.

---

## Analysis of the Chain-of-Thought (or lack thereof)

### What the script actually does:

```
1. Load precomputed similarity matrix
2. Initialize Decima model
3. Filter target/background tasks (hardcoded: optic cup at 24hpf)
4. Create similarity-weighted loss function
5. Run ISM optimization (greedy single-base mutations)
6. Save results
7. Print "Next steps: run JASPAR, validate TFs, score with Polygraph"
```

### What's missing (Agentic behavior):

| Expected Agentic Behavior | What Actually Happened |
|---------------------------|------------------------|
| **Task decomposition** by an LLM | Hardcoded sequential steps |
| **Tool selection** - agent decides which tools to use | No tool registry, no LLM decisions |
| **DE gene analysis** from Zebrahub | Not called at all |
| **JASPAR motif scanning** to guide design | Listed as "next step" but not executed |
| **Iterative reasoning** - check motifs, adjust strategy | Pure ISM optimization, no feedback loop |
| **Polygraph scoring** for naturalness | Listed as "next step" but not executed |

---

## Why DE Genes Weren't Computed

The script **never calls any DE analysis tool** because:

1. **No LLM agent** making decisions at runtime
2. **Fixed execution path** - the script has predetermined steps
3. **Misleading label** - "AgenticCRE V2" refers to a different loss function, not an agentic architecture
4. **No tool registry** - tools like DE analysis, JASPAR, Polygraph are not integrated

---

## What a True Agentic Workflow Would Look Like

```
User: "Design eye-specific enhancer at 24hpf"

Agent thinks: I should first understand what makes eye tissue unique.
Agent calls: de_analysis_tool(celltype="optic_cup", timepoint="24hpf", reference="all_other_24hpf")
Agent receives: Top DE genes: PAX6, SOX2, RAX, SIX3, OTX2, VSX2...

Agent thinks: These are known eye TFs. I should design a sequence with their binding sites.
Agent calls: jaspar_motif_scan(genes=["PAX6", "SOX2", "RAX", "SIX3"])
Agent receives: Motif PWMs for each TF

Agent thinks: Let me start with a sequence enriched for these motifs.
Agent calls: design_initial_sequence(motifs=[PAX6_PWM, SOX2_PWM, ...])

Agent thinks: Now optimize while preserving key motifs.
Agent calls: optimize_with_constraints(sequence=..., preserve_motifs=True)

Agent thinks: Let me check if this looks natural.
Agent calls: polygraph_score(sequence=optimized_seq)
Agent receives: Naturalness score: 0.85

Agent: Design complete. Here's the sequence with analysis...
```

---

## The Real Architecture Gap

### Current State: Procedural Script

```
design_eye_enhancer_24hpf_v2.py
├── Hardcoded configuration
├── Sequential execution
├── No LLM reasoning
├── No tool selection
└── No feedback loops
```

### Required State: Agentic Architecture

```
AgenticCRE Agent
├── Claude Agent SDK integration
├── Tool registry (DE, JASPAR, Polygraph, Optimizer, etc.)
├── LLM reasoning loop
├── Dynamic tool selection based on context
├── Memory/context tracking
└── Iterative refinement with feedback
```

---

## Missing Components

### 1. Tool Registry Integration
The existing tools in `src/agenticcre/sdk/tools/` are defined but not connected to an LLM agent:
- `de_tools.py` - Differential expression analysis
- `jaspar_tools.py` - Motif scanning
- `polygraph_tools.py` - Naturalness scoring
- `similarity_optimize_tools.py` - Optimization

### 2. Agent Orchestration
No orchestration layer that:
- Receives high-level goals
- Decomposes into subtasks
- Decides which tools to call
- Processes intermediate results
- Adjusts strategy based on feedback

### 3. Reasoning Loop
No LLM-powered reasoning that:
- Analyzes what information is needed
- Interprets tool outputs
- Makes design decisions
- Validates results against biological knowledge

---

## Evidence from SLURM Log

The log shows pure procedural execution:

```
Line 40: "Loading celltype similarity data..."
Line 44: "Initializing zebrafish-specific Decima tools..."
Line 49: "Identifying optic cup tasks at 24hpf..."
Line 80: "Creating similarity-weighted loss function..."
Line 127: "Creating start sequence..."
Line 142: "STARTING SIMILARITY-WEIGHTED OPTIMIZATION"
...
Line 423-427: "Next steps:
  1. Run JASPAR motif analysis
  2. Validate eye-specific TFs (PAX6, SOX2, RAX, SIX3, OTX2)
  3. Score naturalness with Polygraph"
```

Key observation: The "Next steps" are printed but **never executed**. A true agent would:
1. Recognize these as necessary validation steps
2. Call the appropriate tools
3. Incorporate results into the final output

---

## Recommendations

1. **Implement Agent Orchestrator** using Claude Agent SDK patterns
2. **Connect existing tools** to the agent via tool definitions
3. **Add reasoning prompts** that guide the agent through the design workflow
4. **Implement feedback loops** where tool outputs inform next steps
5. **Add validation gates** where the agent checks quality before proceeding

See: `docs/design/AGENTIC_ARCHITECTURE_PROPOSAL.md` (to be created)

---

## Files Referenced

- Script: `scripts/design_eye_enhancer_24hpf_v2.py`
- SLURM log: `results/eye_enhancer_24hpf_agentV2/slurm_26718691.out`
- Tools: `src/agenticcre/sdk/tools/*.py`
- SDK docs: `docs/CLAUDE_AGENT_SDK_MIGRATION_PLAN.md`
