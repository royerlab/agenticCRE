# Agent Architecture: Workflow vs True Agent

This document explains the AgenticCRE architecture, the distinction between guided workflows and true agentic behavior, and how to interpret the system's outputs.

## Overview

The `AgenticCREClient` uses a **single-agent architecture with tool calling**. A single Claude instance (Opus 4.5) orchestrates the entire design process by:

1. Receiving a design goal
2. Reasoning about what to do
3. Calling tools (Python functions)
4. Interpreting results
5. Repeating until done

This is **NOT** a multi-agent system - there are no sub-agents or message passing between agents.

---

## The Agentic Loop

### Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      AgenticCREClient (Claude Opus 4.5)                     │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │                         AGENTIC LOOP                                │   │
│   │                                                                     │   │
│   │   1. Receive design goal from user                                  │   │
│   │          ↓                                                          │   │
│   │   2. Claude reasons about what to do next                           │   │
│   │          ↓                                                          │   │
│   │   3. Claude selects a tool to call (via Anthropic tool_use API)     │   │
│   │          ↓                                                          │   │
│   │   4. Tool executes locally (Python function on GPU node)            │   │
│   │          ↓                                                          │   │
│   │   5. Tool result returned to Claude                                 │   │
│   │          ↓                                                          │   │
│   │   6. Claude reasons again → back to step 3 (or finish)              │   │
│   │                                                                     │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│   Available Tools (~20+ functions):                                         │
│   de_analysis, similarity_optimize, jaspar_scan, polygraph_score,           │
│   decima_predict, validate_motifs, extract_promoters, atlas_search, ...     │
└─────────────────────────────────────────────────────────────────────────────┘
```

### What is a "Turn"?

Each **turn** is one complete cycle of the agentic loop:

```
┌─────────────────────────────────────────────────────────────┐
│                    ONE TURN                                 │
│                                                             │
│   1. Claude receives context (goal + previous results)      │
│                         ↓                                   │
│   2. Claude REASONS and decides what to do                  │
│                         ↓                                   │
│   3. Claude calls a TOOL (e.g., de_analysis)                │
│                         ↓                                   │
│   4. Tool executes and returns result                       │
│                         ↓                                   │
│   5. Result added to conversation → NEXT TURN               │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

When you see `[Turn 5/30]` in the logs, it means:
- **5**: Claude has completed 5 reasoning+tool cycles
- **30**: Maximum allowed turns (safety limit to prevent infinite loops)

### Loop Termination

The loop exits when:
1. Claude stops calling tools (decides task is complete)
2. `max_turns` is reached (safety limit)
3. An unrecoverable error occurs

---

## Guided Workflow vs True Agent

The behavior of the system depends critically on **how you write the prompt**.

### Guided Workflow (Prescriptive)

A guided workflow explicitly tells Claude which tools to use and in what order:

```python
design_goal = """
WORKFLOW (follow these steps):

1. UNDERSTAND THE TARGET
   - Use `de_analysis` to find DE genes for optic cup at 24hpf
   - Use `get_known_markers` to see expected eye TFs

2. OPTIMIZE THE SEQUENCE
   - Use `similarity_optimize` with these parameters:
     - target_celltype: "optic cup"
     - similarity_power: 2.0
     - max_iterations: 50

3. VALIDATE TF BINDING SITES
   - Use `jaspar_scan` on the optimized sequence
...
"""
```

**Characteristics:**
- ❌ Steps are numbered (1, 2, 3...)
- ❌ Tools are explicitly named (`Use similarity_optimize`)
- ❌ Parameters are hard-coded (`similarity_power: 2.0`)
- ❌ The word "WORKFLOW" signals following instructions
- ❌ Claude's "reasoning" is actually justifying preset steps

**When to use:** Reproducible pipelines where you want consistent behavior.

### True Agent (Autonomous)

A true agentic prompt provides goals without prescribing methods:

```python
design_goal = """
Design an eye-specific enhancer for zebrafish.

Target: optic cup cells at 24 hours post fertilization (24hpf)

Success criteria:
- The enhancer should be highly specific to optic cup
- It should contain biologically relevant TF binding sites
- The sequence should appear natural (not obviously synthetic)

You have access to various bioinformatics tools. Explore the available tools,
decide which ones are appropriate for this task, and design your own approach.

Think carefully about:
1. What information do you need to understand the target cell type?
2. How will you generate candidate sequences?
3. How will you validate the designed sequence?

Report your reasoning at each step. If something doesn't work, adapt your approach.
"""
```

**Characteristics:**
- ✅ No prescribed steps or tool names
- ✅ Claude discovers which tools exist and are appropriate
- ✅ Claude chooses parameters based on biological context
- ✅ Claude adapts strategy when things fail
- ✅ Genuine problem-solving and reasoning

**When to use:** Exploratory design where you want novel approaches.

### Comparison Table

| Aspect | Guided Workflow | True Agent |
|--------|-----------------|------------|
| **Prompt style** | "Use tool X with param Y" | "Achieve goal Z" |
| **Tool selection** | Pre-specified | Autonomous discovery |
| **Parameters** | Hard-coded | LLM chooses |
| **Step order** | Fixed (1→2→3→...) | Dynamic based on results |
| **Adaptation** | Limited | High (changes approach on failure) |
| **Reasoning quality** | Justifying preset steps | Discovering approach |
| **Reproducibility** | High | Lower (may vary between runs) |
| **Novelty potential** | Low | High |

---

## Example: True Agentic Behavior

From SDK v5 run, Claude autonomously:

1. **Discovered tools:** "Let me check what tools are available..."
2. **Chose approach:** "I'll first use `decima_list_celltypes` to confirm optic cup exists"
3. **Adapted to failure:** "Since `extract_promoters` failed, I'll use a different strategy..."
4. **Reasoned about parameters:** "Given the cell type similarity data, I'll use higher penalty weights for dissimilar tissues"

Example log showing genuine adaptation:
```
Strategy: Since we can't extract natural promoters, we'll use a two-pronged approach:
1. Run optimization from random sequence using similarity_optimize
2. This will still find eye-specific regulatory patterns through directed evolution
```

This is **genuine reasoning** - Claude is solving a problem, not following a script.

---

## Output Files and Logs

### Available Log Files

| File | Description | How to View |
|------|-------------|-------------|
| `chain_of_thought.log` | Timestamps + tool call summary | `cat results/.../chain_of_thought.log` |
| `slurm_*.out` | Full execution with reasoning | `cat results/.../slurm_*.out` |
| `summary.txt` | Human-readable final report | `cat results/.../summary.txt` |
| `agent_session.json` | Structured JSON (all data) | `python -m json.tool results/.../agent_session.json` |
| `design_result.json` | Final result with scores | `cat results/.../design_result.json` |

### Interpreting the Logs

**Tool Call Summary:**
```
Tool Call Summary:
  1. de_analysis: [OK]
  2. get_known_markers: [OK]
  3. similarity_optimize: [OK]
  4. jaspar_scan: [OK]
```

**Reasoning Blocks:**
```
[REASONING]
Task Category: EXPLORATION
Specific Goal: Understand what genes are expressed in optic cup

[TOOL SELECTION]
Chosen Tool: de_analysis
Why This Tool: Will reveal differentially expressed genes specific to optic cup
Alternatives Considered:
  - decima_list_celltypes: Only confirms cell type exists, no marker info
Confidence: HIGH

[EXPECTED]
Success Criteria: Get top 10 DE genes with log fold changes
Fallback Plan: Use known markers from literature if DE fails
```

**Key indicators of true agentic behavior:**
- "Let me explore..." / "I'll try..."
- Genuine alternatives considered (not just restating the prompt)
- Adaptation when tools fail
- Novel parameter choices with biological justification

---

## Resource Requirements

### SLURM Time Limits

| Mode | Recommended Time | Reason |
|------|------------------|--------|
| Guided Workflow | 2 hours | Fixed steps, predictable runtime |
| True Agent | **6 hours** | May run multiple optimizations, adapt strategies |

**Why True Agent needs more time:**
- Agent may try multiple optimization approaches when initial results are poor
- Each `decima_optimize` or `similarity_optimize` can take 30-60+ minutes
- Agent may run parallel optimizations to compare results
- More turns = more API calls = more processing time

Example from v5: The agent autonomously decided to run BOTH `decima_optimize` AND `similarity_optimize` when the first attempt showed low activity.

---

## Best Practices

### For Reproducible Pipelines (Guided Workflow)

1. Use explicit tool names and parameters
2. Number your steps clearly
3. Specify exact success criteria per step
4. Use for production/publication workflows

### For Exploratory Design (True Agent)

1. Provide high-level goals, not methods
2. Let Claude discover and justify tools
3. Include success criteria but not implementation
4. Review and validate Claude's novel approaches
5. Use for hypothesis generation and exploration

---

## References

- SDK Implementation: `src/agenticcre/sdk/client.py`
- Example Scripts:
  - Guided Workflow: `scripts/eye_enhancer_24hpf_SDK_v4/`
  - True Agent: `scripts/eye_enhancer_24hpf_SDK_v5/`
- Results with analysis: `results/eye_enhancer_24hpf_SDK_v4/summary_diagnosis.md`
