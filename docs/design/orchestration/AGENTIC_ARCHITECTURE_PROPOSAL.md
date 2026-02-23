# Agentic Architecture Proposal: True LLM-Orchestrated Design

**Date:** January 28, 2026
**Status:** Proposal
**Related:** `docs/design/agentic-workflow-debug.md`

---

## Executive Summary

The AgenticCRE SDK infrastructure already exists but is **not being used**. The eye enhancer design script (`design_eye_enhancer_24hpf_v2.py`) bypasses the entire SDK and runs a hardcoded procedural workflow.

**Solution:** Replace procedural scripts with calls to `AgenticCREClient.design()`, allowing Claude to orchestrate the workflow using the registered tools.

---

## Current State vs. Desired State

### Current State (Broken)

```
User runs: python design_eye_enhancer_24hpf_v2.py

Script executes:
  1. Load similarity matrix (hardcoded)
  2. Initialize Decima (hardcoded)
  3. Filter tasks (hardcoded: optic cup at 24hpf)
  4. Create loss function (hardcoded)
  5. Run ISM optimization (hardcoded)
  6. Save results (hardcoded)
  7. Print "Next steps: JASPAR, TF validation, Polygraph" (never executed)

Problems:
  - No LLM reasoning
  - No tool selection
  - No DE analysis
  - No JASPAR scanning
  - No Polygraph scoring
  - Fixed execution path
```

### Desired State (Agentic)

```
User runs: client.design("Design eye-specific enhancer for optic cup at 24hpf")

Claude orchestrates:
  1. "I should first understand eye-specific markers"
     → Calls: de_analysis(celltype="optic_cup", timepoint="24hpf")
     → Receives: PAX6, SOX2, RAX, SIX3, OTX2...

  2. "Let me check what TF binding sites I should include"
     → Calls: jaspar_scan_tfs(genes=["PAX6", "SOX2", "RAX"])
     → Receives: Motif PWMs and consensus sequences

  3. "Now I'll optimize a sequence for optic cup specificity"
     → Calls: similarity_optimize(
           target_celltype="optic cup",
           timepoint="24hpf",
           similarity_power=2.0
       )
     → Receives: Optimized sequence, specificity score

  4. "Let me verify the designed sequence has expected motifs"
     → Calls: jaspar_scan(sequence=optimized_seq, database="vertebrates")
     → Receives: Found PAX6 (p=1e-5), SOX2 (p=1e-4)...

  5. "Finally, let me check if it looks natural"
     → Calls: polygraph_score(sequence=optimized_seq)
     → Receives: Naturalness score: 0.85

  6. Claude synthesizes final report with all information
```

---

## Architecture Components

### 1. Existing Infrastructure (Ready to Use)

| Component | Location | Status |
|-----------|----------|--------|
| `AgenticCREClient` | `src/agenticcre/sdk/client.py` | Ready |
| `ToolRegistry` | `src/agenticcre/sdk/tools/registry.py` | Ready |
| `de_analysis` tool | `src/agenticcre/sdk/tools/de_tools.py` | Ready |
| `jaspar_scan` tool | `src/agenticcre/sdk/tools/jaspar_tools.py` | Ready |
| `similarity_optimize` tool | `src/agenticcre/sdk/tools/similarity_optimize_tools.py` | Ready |
| `polygraph_score` tool | `src/agenticcre/sdk/tools/polygraph_tools.py` | Ready |
| System prompts | `src/agenticcre/sdk/prompts.py` | Needs enhancement |

### 2. What's Missing

| Component | Description | Priority |
|-----------|-------------|----------|
| **Workflow-specific prompts** | Guide Claude through tissue-specific design | High |
| **Tool dependencies** | Some tools require data files not yet generated | Medium |
| **SLURM integration** | Run agent loop on GPU nodes | Medium |
| **Streaming output** | Show reasoning in real-time | Low |

---

## Implementation Plan

### Phase 1: Minimal Viable Agent (Immediate)

Replace the procedural script with a single client call:

```python
# OLD: design_eye_enhancer_24hpf_v2.py (400+ lines of hardcoded logic)

# NEW: design_eye_enhancer_agentic.py (20 lines)
from agenticcre.sdk.client import AgenticCREClient

client = AgenticCREClient(organism="zebrafish", verbose=True)

result = client.design(
    goal="""
    Design an eye-specific enhancer for optic cup at 24hpf.

    Requirements:
    1. First analyze differentially expressed genes for optic cup vs other tissues
    2. Identify key eye-specific TFs (expect: PAX6, SOX2, RAX, SIX3, OTX2)
    3. Use similarity-weighted optimization with power=2.0
    4. Validate the designed sequence has expected TF binding sites
    5. Score naturalness with Polygraph

    Return the optimized sequence with full analysis.
    """,
    max_turns=30
)

print(result.summary())
result.save("results/eye_enhancer_agentic/")
```

### Phase 2: Enhanced System Prompt

Update `prompts.py` to include workflow guidance:

```python
ENHANCER_DESIGN_WORKFLOW = """
When designing tissue-specific enhancers, follow this workflow:

1. UNDERSTAND THE TARGET
   - Call `de_analysis` to identify marker genes for the target tissue
   - Note the top TFs and their expression patterns

2. PLAN THE SEQUENCE
   - Call `jaspar_scan_tfs` to get binding site motifs for marker TFs
   - Consider which motifs to include in the design

3. OPTIMIZE THE SEQUENCE
   - Use `similarity_optimize` for tissues with clear hierarchy
   - Use `multi_init_optimize` for better exploration
   - Set appropriate parameters (power, lambda, iterations)

4. VALIDATE THE DESIGN
   - Call `jaspar_scan` on the final sequence
   - Verify expected TF binding sites are present
   - Call `polygraph_score` to check naturalness

5. SYNTHESIZE REPORT
   - Summarize key findings
   - List TF binding sites found
   - Report specificity and naturalness scores
   - Suggest experimental validation steps
"""
```

### Phase 3: Tool Chain Validation

Ensure tools work end-to-end:

```python
# tests/test_agentic_workflow.py

def test_eye_enhancer_workflow():
    """Test full agentic workflow for eye enhancer design."""
    client = AgenticCREClient(organism="zebrafish")

    result = client.design(
        "Design eye-specific enhancer for optic cup at 24hpf",
        max_turns=20
    )

    # Check that key tools were called
    tool_names = [tc['tool_name'] for tc in result.tool_calls]

    assert 'de_analysis' in tool_names, "Should analyze DE genes"
    assert 'similarity_optimize' in tool_names, "Should optimize sequence"
    assert 'jaspar_scan' in tool_names, "Should scan for motifs"

    # Check results
    assert result.designed_sequence is not None
    assert len(result.designed_sequence) >= 100
    assert result.scores.get('specificity', 0) > 0
```

---

## Workflow Comparison

### Procedural Script (Current)

```
┌─────────────────────────────────────────────────────────────────┐
│                    PROCEDURAL SCRIPT                            │
│                 (design_eye_enhancer_24hpf_v2.py)               │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   STEP 1         STEP 2         STEP 3         STEP 4          │
│  ┌─────────┐   ┌─────────┐   ┌─────────┐   ┌─────────┐        │
│  │  Load   │──>│  Init   │──>│ Filter  │──>│  ISM    │        │
│  │ Matrix  │   │ Decima  │   │ Tasks   │   │ Optimize│        │
│  └─────────┘   └─────────┘   └─────────┘   └─────────┘        │
│       │             │             │             │               │
│       v             v             v             v               │
│   Hardcoded     Hardcoded     Hardcoded     Hardcoded          │
│                                                                 │
│   NO DE         NO JASPAR      NO POLYGRAPH   NO REASONING     │
│   ANALYSIS      SCANNING       SCORING        OR FEEDBACK      │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### Agentic Workflow (Proposed)

```
┌─────────────────────────────────────────────────────────────────┐
│                    AGENTIC WORKFLOW                             │
│                 (AgenticCREClient.design())                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│                      ┌───────────────┐                          │
│                      │   CLAUDE LLM  │                          │
│                      │  (Orchestrator)│                          │
│                      └───────┬───────┘                          │
│                              │                                  │
│         ┌────────────────────┼────────────────────┐            │
│         │                    │                    │            │
│         v                    v                    v            │
│   ┌───────────┐       ┌───────────┐       ┌───────────┐       │
│   │    DE     │       │  JASPAR   │       │ POLYGRAPH │       │
│   │ ANALYSIS  │       │   SCAN    │       │   SCORE   │       │
│   │           │       │           │       │           │       │
│   │ "What are │       │ "What TF  │       │ "Does it  │       │
│   │  marker   │       │  sites    │       │  look     │       │
│   │  genes?"  │       │  exist?"  │       │  natural?"│       │
│   └─────┬─────┘       └─────┬─────┘       └─────┬─────┘       │
│         │                   │                   │              │
│         └─────────┬─────────┴─────────┬─────────┘              │
│                   │                   │                        │
│                   v                   v                        │
│            ┌───────────┐       ┌───────────┐                  │
│            │ SIMILARITY│       │  MULTI-   │                  │
│            │ OPTIMIZE  │  OR   │   INIT    │                  │
│            │           │       │ OPTIMIZE  │                  │
│            └─────┬─────┘       └─────┬─────┘                  │
│                  │                   │                        │
│                  └─────────┬─────────┘                        │
│                            │                                  │
│                            v                                  │
│                   ┌───────────────┐                           │
│                   │ FINAL REPORT  │                           │
│                   │ + REASONING   │                           │
│                   └───────────────┘                           │
│                                                               │
│   FEATURES:                                                   │
│   ✓ LLM decides tool order based on context                  │
│   ✓ Tools inform next steps (DE → JASPAR targets)            │
│   ✓ Validation is integrated, not "next steps"               │
│   ✓ Reasoning trace explains decisions                       │
│   ✓ Can recover from errors and try alternatives             │
│                                                               │
└─────────────────────────────────────────────────────────────────┘
```

---

## Example Agent Session

Here's what a real agentic session would look like:

```
======================================================================
AGENTICCRE DESIGN SESSION
======================================================================
Goal: Design eye-specific enhancer for optic cup at 24hpf
Session ID: a1b2c3d4

[Turn 1/30]
  Assistant:
    I'll design an eye-specific enhancer for the optic cup at 24hpf.
    Let me start by understanding what genes are specifically expressed
    in the optic cup at this developmental stage.

  Tool call: de_analysis
  Executing: de_analysis...
    ✓ Success

[Turn 2/30]
  Assistant:
    The DE analysis shows the top markers for optic cup at 24hpf are:
    1. PAX6 (log2FC: 4.2, adj_p: 1e-50)
    2. SIX3 (log2FC: 3.8, adj_p: 1e-45)
    3. RAX (log2FC: 3.5, adj_p: 1e-42)
    4. SOX2 (log2FC: 3.2, adj_p: 1e-38)
    5. OTX2 (log2FC: 2.9, adj_p: 1e-35)

    These are known eye development TFs. Let me get their binding motifs
    from JASPAR so I can verify the designed sequence later.

  Tool call: jaspar_scan_tfs
  Executing: jaspar_scan_tfs...
    ✓ Success

[Turn 3/30]
  Assistant:
    I have the PWMs for the key eye TFs. Now I'll optimize a sequence
    using similarity-weighted loss with power=2.0, which will more
    strongly penalize expression in dissimilar tissues like muscle
    and heart while being more tolerant of expression in related
    neural tissues.

  Tool call: similarity_optimize
  Executing: similarity_optimize...
    ✓ Success

[Turn 4/30]
  Assistant:
    Optimization complete!
    - Specificity: 1.45
    - Target activity: 3.72
    - Background: 2.27

    Let me verify this sequence has the expected TF binding sites.

  Tool call: jaspar_scan
  Executing: jaspar_scan...
    ✓ Success

[Turn 5/30]
  Assistant:
    Excellent! The designed sequence contains:
    - PAX6 binding site at position 45-55 (p=2.3e-5)
    - SOX2 binding site at position 78-88 (p=1.1e-4)
    - SIX3 binding site at position 112-122 (p=3.4e-4)

    Now let me check if the sequence looks natural.

  Tool call: polygraph_score
  Executing: polygraph_score...
    ✓ Success

[Turn 6/30]
  Assistant:
    DESIGN COMPLETE

    Summary:
    - Designed sequence: GCAGGAAACCGGGGT... (200 bp)
    - Specificity: 1.45 (target - background)
    - Contrast ratio: 1.64x

    TF Binding Sites Found:
    - PAX6 at pos 45-55 (p=2.3e-5) ✓
    - SOX2 at pos 78-88 (p=1.1e-4) ✓
    - SIX3 at pos 112-122 (p=3.4e-4) ✓

    Naturalness: 0.82 (good - similar to natural zebrafish enhancers)

    Recommendations:
    1. Clone into reporter construct with EBFP cargo
    2. Inject at 1-cell stage
    3. Image at 24hpf for optic cup expression
    4. Expected: Strong eye expression, minimal body expression

  [Design complete]

======================================================================
DESIGN RESULT SUMMARY
======================================================================
Status: designed
Sequence: GCAGGAAACCGGGGT... (200 bp)
Specificity: 1.45
Tools called: 5
  - de_analysis: ✓
  - jaspar_scan_tfs: ✓
  - similarity_optimize: ✓
  - jaspar_scan: ✓
  - polygraph_score: ✓
======================================================================
```

---

## Migration Path

### Step 1: Test Existing SDK (Immediate)

```bash
# Test that the SDK works
python -c "
from agenticcre.sdk.client import AgenticCREClient
client = AgenticCREClient(organism='zebrafish', verbose=True)
print('Available tools:', client.available_tools)
"
```

### Step 2: Create Agentic Design Script

```bash
# Create new script that uses the SDK
cat > scripts/design_eye_enhancer_agentic.py << 'EOF'
#!/usr/bin/env python3
"""Agentic eye enhancer design using Claude orchestration."""

from agenticcre.sdk.client import AgenticCREClient

client = AgenticCREClient(organism="zebrafish", verbose=True)

result = client.design(
    goal="""
    Design an eye-specific enhancer for optic cup at 24hpf.

    Workflow:
    1. Analyze DE genes for optic cup vs other 24hpf tissues
    2. Identify expected TF binding sites (PAX6, SOX2, RAX, SIX3)
    3. Use similarity_optimize with power=2.0
    4. Validate the sequence has expected motifs
    5. Score naturalness

    Return full analysis with the designed sequence.
    """,
    max_turns=25
)

# Save results
result.save("results/eye_enhancer_agentic/")
print("\nResults saved to results/eye_enhancer_agentic/")
EOF
```

### Step 3: Run and Compare

```bash
# Run agentic version
sbatch scripts/submit_agentic_design.sh

# Compare outputs
python scripts/compare_procedural_vs_agentic.py
```

---

## Success Metrics

| Metric | Procedural (V2) | Target (Agentic) |
|--------|-----------------|------------------|
| DE genes analyzed | 0 | 5+ |
| TF binding sites validated | 0 | 3+ |
| Naturalness checked | No | Yes |
| Reasoning documented | No | Yes |
| Tool calls logged | No | Yes |
| Reproducible | Partially | Fully |

---

## Appendix: Tool Availability Check

```python
# Check which tools are registered and available
from agenticcre.sdk.tools import get_available_tools, get_all_tool_schemas

tools = get_available_tools()
print(f"Registered tools: {len(tools)}")
for tool in sorted(tools):
    print(f"  - {tool}")
```

Expected output:
```
Registered tools: 20+
  - atac_check_availability
  - atac_peaks_near_tss
  - atlas_check_local
  - atlas_info
  - atlas_search
  - compare_naturalness
  - de_analysis
  - decima_filter_tasks
  - decima_list_celltypes
  - decima_optimize
  - decima_predict
  - extract_promoters
  - jaspar_scan
  - list_available_celltypes
  - motif_analysis
  - multi_init_optimize
  - polygraph_score
  - similarity_optimize
  - tfmodisco_discover
  - validate_motifs
```

---

## Conclusion

The infrastructure for true agentic design **already exists**. The fix is straightforward:

1. **Stop using procedural scripts** like `design_eye_enhancer_24hpf_v2.py`
2. **Start using `AgenticCREClient.design()`** with clear goals
3. **Enhance system prompts** to guide Claude through optimal workflows
4. **Add integration tests** to verify end-to-end tool chains

This will enable Claude to reason about the design task, select appropriate tools, and produce validated results with full reasoning traces.
