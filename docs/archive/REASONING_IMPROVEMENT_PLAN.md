# Plan: Reasoning Infrastructure Improvement

## Context

Analysis of celltype-cli and protein-design-skills revealed that both production frameworks give the model **~90-95% freedom** with lightweight guardrails, while agenticCRE constrains at ~80% with mandatory structured reasoning blocks for every tool call. The core changes shift from "guided verification" to "educated freedom with selective verification" — teaching the model HOW to think rather than mandating WHAT format to write.

**Worktree**: `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-reasoning-improve/`
**Analysis doc**: `docs/architecture/REASONING_PHILOSOPHY_COMPARISON.md`

---

## Phase 1: System Prompt Overhaul (`prompts.py`) — Highest impact, no dependencies

**File**: `src/agenticcre/sdk/prompts.py`

### 1A. Replace `TOOL_SELECTION_DECISION_TREE` → `REASONING_PATTERNS` (lines 35-80)

Remove the rigid if/else tree. Replace with knowledge patterns that teach reasoning dimensions:
- **Starting point**: existing sequence → similarity_optimize; de novo → multi_init_optimize; unknown → decima_optimize
- **Complexity**: single cell type → simpler; multi-tissue specificity → careful objective design; cross-species → Decima + CODA
- **Validation depth**: quick exploration (predict only) → standard (optimize + predict + motif) → publication-ready (full pipeline)
- **Tool selection principles**: grouped by function, not by decision tree branches

### 1B. Replace `REASONING_REQUIREMENTS` → `TIERED_REASONING_REQUIREMENTS` (lines 87-147)

Add a `TOOL_RISK_CLASSIFICATION` dict mapping each tool to HIGH/MEDIUM/LOW:
- **HIGH**: optimization tools (decima_optimize, similarity_optimize, multi_init_optimize, ledidi_optimize, coda_optimize) — expensive GPU, irreversible
- **MEDIUM**: analysis/prediction tools (decima_predict, coda_predict, jaspar_scan, etc.) — moderate cost
- **LOW**: lookups (decima_list_celltypes, decima_filter_tasks, atlas_search, etc.) — fast, cheap

Tiered instructions in the prompt:
- HIGH → explain goal, alternatives, success criteria, fallback (like current full blocks, but in natural language — no mandatory `[REASONING]` / `[TOOL SELECTION]` / `[EXPECTED]` block format)
- MEDIUM → state tool and brief rationale (1-2 sentences)
- LOW → just call the tool, no explicit reasoning needed

### 1C. Add `OUTPUT_QUALITY_REQUIREMENTS` (new constant, after TRANSPARENCY_REQUIREMENTS)

Adapted from celltype-cli's SYNTHESIZER_PRIMER:
- **Every CRE design result MUST include**: designed sequence, predicted expression, specificity assessment, key motifs, synthesis notes, recommended next steps
- **Banned patterns**: returning sequence without prediction, claiming optimization when none ran, "I cannot determine..." without alternatives
- **Completeness checklist**: all requested cell types addressed, quantitative metrics included, biological interpretation provided

### 1D. Simplify `DEVIATION_GUARDRAILS` (lines 154-202)

Keep "Never Allowed" safety rules and "Deviations Requiring User Confirmation" list. Remove the `[DEVIATION]` block format mandate — instruct Claude to explain deviations in natural language instead.

### 1E. Replace `ERROR_RECOVERY_PATTERNS` → `ERROR_RECOVERY_PHILOSOPHY` (lines 209-258)

Remove `[ERROR ANALYSIS]` and `[RECOVERY ATTEMPT]` format mandates. Replace with the fallback philosophy:
1. Try alternative tools or parameters
2. If all tools fail, explain what you know from training knowledge
3. Never say "I cannot answer because a tool failed"
4. Always provide value

### 1F. Update `ORCHESTRATOR_SYSTEM_PROMPT` (lines 299-407)

- Remove `**CRITICAL: You must provide EXPLICIT REASONING before every tool call**` (line 305-306)
- Remove "Use the Tool Selection Decision Tree" from Standard Workflow (line 338)
- Remove "State the reasoning block (required!)" from Execute Design section (line 345-346)
- Remove "Always Provide Reasoning" from Important Guidelines (line 366)
- Add reference to tiered reasoning and output quality requirements
- Keep the Output Format section (lines 372-397) — it's good
- Simplify Error Handling section to reference the philosophy instead of format mandates

### 1G. Update `get_orchestrator_prompt()` (lines 504-570)

- Add `include_output_quality: bool = True` parameter
- Replace `TOOL_SELECTION_DECISION_TREE` with `REASONING_PATTERNS` in assembly
- Replace `REASONING_REQUIREMENTS` with `TIERED_REASONING_REQUIREMENTS`
- Replace `ERROR_RECOVERY_PATTERNS` with `ERROR_RECOVERY_PHILOSOPHY`
- Add `OUTPUT_QUALITY_REQUIREMENTS` when `include_output_quality=True`
- Keep backward compat: old param names still work

### 1H. Update `get_example_interactions()` (lines 573-680)

Replace all four examples with tiered demonstrations:
- **Example 1 (HIGH-risk)**: Optimization — shows full reasoning in natural language (goal, alternatives, success criteria)
- **Example 2 (MEDIUM-risk)**: Prediction — shows brief "I'll use decima_predict because..."
- **Example 3 (LOW-risk)**: Lookup — shows direct tool call, no preamble
- **Example 4 (Deviation)**: Shows natural language deviation explanation (no `[DEVIATION]` block)

---

## Phase 2: Add risk_tier to ReasoningStep (`result.py`) — Small, no dependencies

**File**: `src/agenticcre/sdk/result.py`

### 2A. Add field to `ReasoningStep` (line 144, after `timestamp`)

```python
risk_tier: str = "MEDIUM"  # HIGH, MEDIUM, LOW
```

### 2B. Update `to_dict()` to include `risk_tier`

### 2C. Update `summary_line()` to display tier

Backward compatible — existing serialized traces deserialize with default "MEDIUM".

---

## Phase 3: Tiered Parsing in Client (`client.py`) — Depends on Phase 1 & 2

**File**: `src/agenticcre/sdk/client.py`

### 3A. Add `parse_tiered()` to `ReasoningParser` (after existing methods, ~line 371)

New classmethod that takes `text`, `tool_name`, `step_number`, and `risk_classification` dict:
- **HIGH**: Try existing `parse_reasoning_block()` for structured blocks; if fails, scan surrounding natural language for goal/rationale/alternatives
- **MEDIUM**: Extract tool name + brief rationale from natural language context
- **LOW**: Create minimal ReasoningStep with just tool name and `risk_tier="LOW"`

Keep `parse_reasoning_block()` and `extract_all_reasoning_blocks()` unchanged for backward compat.

### 3B. Update `design()` loop (lines ~837-948)

Import `TOOL_RISK_CLASSIFICATION` from prompts. In the tool processing loop, after identifying `tool_name`:
1. Look up `risk_tier = TOOL_RISK_CLASSIFICATION.get(tool_name, "MEDIUM")`
2. Use `ReasoningParser.parse_tiered(...)` instead of the current extract-then-match approach
3. Set `step.risk_tier = risk_tier`

The existing fallback (creating minimal ReasoningStep when no block found, ~lines 870-878) becomes the intentional LOW-tier path rather than an error fallback.

---

## Phase 4: Simplify Agent Delegation (`agent_definitions.py`) — Independent

**File**: `src/agenticcre/sdk/agent_definitions.py`

### 4A. Trim subagent instructions (lines 167-525)

Each agent definition (DESIGN_AGENT, ANALYSIS_AGENT, VALIDATION_AGENT) currently duplicates ~30 lines of `[REASONING]` block format requirements. Remove those sections. Replace with:
- Concise role + tool list with brief guidance
- "Follow tiered reasoning requirements from orchestrator"
- Keep tool-specific tips (e.g., "decima_optimize generates 200bp by default")

Target: each agent ~40 lines (from ~100).

### 4B. Add `AGENT_SELECTION_GUIDANCE` to prompts.py

New constant describing agents for Claude to read (documentation-guided self-selection):
```
When a task is complex, you can delegate to:
- design-agent: sequence optimization (decima_optimize, similarity_optimize, etc.)
- analysis-agent: motif analysis (jaspar_scan, tfmodisco_discover, etc.)
- validation-agent: quality checking (decima_predict, polygraph_score, etc.)
For simple single-tool tasks, call tools directly.
```

### 4C. Simplify `select_agent_for_task()` (lines 716-753)

Keep the function as a utility but simplify. Add a comment that the primary selection mechanism is now documentation-guided (from system prompt), and this function serves as a programmatic fallback.

---

## Phase 5: Update Tests (`test_reasoning.py`) — Depends on all above

**File**: `tests/test_reasoning.py`

### 5A. All existing tests must pass

Changes are additive. Existing `parse_reasoning_block` tests still work (they exercise the HIGH-tier path). `ReasoningStep` tests still work (new field has a default).

### 5B. Add `TestTieredReasoning` class

- `test_parse_tiered_high_risk`: Full block parsed for optimization tools
- `test_parse_tiered_high_risk_natural_language`: Natural language reasoning (no `[REASONING]` tags) still extracts goal/rationale for HIGH-risk tools
- `test_parse_tiered_medium_risk`: Brief rationale extracted for prediction tools
- `test_parse_tiered_low_risk`: Minimal step for lookup tools
- `test_risk_tier_in_step`: Verify serialization
- `test_risk_classification_coverage`: All registered tools appear in `TOOL_RISK_CLASSIFICATION`

### 5C. Add prompt assembly tests

- `test_output_quality_included`: Verify `OUTPUT_QUALITY_REQUIREMENTS` in prompt
- `test_reasoning_patterns_replaces_decision_tree`: Verify new constants used
- `test_backward_compat_params`: Old parameter names still work in `get_orchestrator_prompt()`

### 5D. Update coordination tests if needed

If `select_agent_for_task` is simplified, adjust tests to match new behavior.

---

## Verification

```bash
# After each phase:
cd /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-reasoning-improve
TEST_MODE=fast pytest tests/unit -x -q

# Before committing:
pytest tests/ -m "not e2e and not slow" -v

# Manual smoke test:
python -c "from agenticcre.sdk.prompts import get_orchestrator_prompt; print(get_orchestrator_prompt()[:500])"
```

---

## What We Keep (do NOT remove)

- `ReasoningStep`, `ReasoningTrace`, `DesignResult` classes (result.py)
- `ToolCallHooks` (all 5 hook types) (client.py)
- `ReasoningLogger` (file-based session logging) (client.py)
- `ReasoningParser.parse_reasoning_block()` and `extract_all_reasoning_blocks()` (client.py)
- `DeviationRecord` dataclass (result.py)
- `AgentDefinition` dataclass (agent_definitions.py)
- `ORGANISM_CONTEXT` (prompts.py)
- `TRANSPARENCY_REQUIREMENTS` (prompts.py) — may lighten the "before each tool call" section
- Output Format section in `ORCHESTRATOR_SYSTEM_PROMPT` (prompts.py)

## What We Remove

- `[REASONING]` / `[TOOL SELECTION]` / `[EXPECTED]` mandatory block format for every call
- `[DEVIATION]` mandatory block format
- `[ERROR ANALYSIS]` / `[RECOVERY ATTEMPT]` mandatory block format
- "At least 1 alternative must be considered" (keep for HIGH-tier only)
- "CRITICAL: explicit reasoning before EVERY tool call" in orchestrator prompt
- ~150 lines of duplicated reasoning block examples from 3 agent definitions
