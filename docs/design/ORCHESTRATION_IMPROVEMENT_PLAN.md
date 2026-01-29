# Orchestration Agent Improvement Plan

**Date:** 2025-01-28
**Status:** Draft - Awaiting Approval

## Goal
Improve the AgenticCRE orchestration agent with **guided autonomy**, **better tool selection**, and **transparent reasoning**.

---

## What We Were Doing

You asked to focus on the **orchestration agent** - specifically to:
1. Read the README and existing plans
2. Revise the plan together
3. Ensure the orchestration agent has a "good harness" while keeping room for creativity

After discussion, you clarified you want:
- **Guided autonomy**: Structured workflow as suggestions, agent can deviate with explicit reasoning
- **Focus areas**: System prompts, subagent coordination, tool selection, error handling
- **Pain points to fix**: Wrong tool selection, missing reasoning transparency

---

## Summary of Proposed Changes

| File | Changes |
|------|---------|
| `src/agenticcre/sdk/prompts.py` | +400 lines: Decision tree, reasoning requirements, deviation guardrails |
| `src/agenticcre/sdk/result.py` | +150 lines: `ReasoningStep`, `ReasoningTrace` dataclasses |
| `src/agenticcre/sdk/client.py` | +100 lines: Reasoning parsing, updated design loop |
| `src/agenticcre/sdk/agent_definitions.py` | +100 lines: Coordination rules, delegation criteria |
| `tests/test_reasoning_*.py` | +180 lines: Unit and integration tests |

---

## Part 1: Tool Selection Decision Tree (prompts.py)

Add explicit heuristics for when to use which tool:

```
DESIGN Task:
├── Has starting sequence?
│   ├── YES → similarity_optimize (weighted loss) OR decima_optimize (basic)
│   └── NO → de_analysis → extract_promoters → multi_init_optimize
├── Multiple starting sequences?
│   └── YES → multi_init_optimize

ANALYSIS Task:
├── Known TF motifs → jaspar_scan
├── De novo discovery → tfmodisco_discover
├── Biological validation → motif_validate

VALIDATION Task:
├── Activity predictions → decima_predict
├── Naturalness check → polygraph_score
```

---

## Part 2: Reasoning Requirements (prompts.py)

Require explicit reasoning **before each tool call**:

```
[REASONING]
Task Category: {DESIGN | ANALYSIS | VALIDATION | DISCOVERY}
Specific Goal: {One sentence}

[TOOL SELECTION]
Chosen Tool: {tool_name}
Why This Tool: {rationale}
Alternatives Considered:
  - {tool1}: {why not chosen}
  - {tool2}: {why not chosen}
Confidence: {HIGH | MEDIUM | LOW}

[EXPECTED]
Success Criteria: {what success looks like}
Fallback Plan: {if this fails}
```

---

## Part 3: Deviation Guardrails (prompts.py)

Define when deviation from standard workflow is allowed:

**Allowed (with reasoning):**
- Skip steps if data unavailable
- Reorder steps if dependencies satisfied
- Use alternative tools if primary fails

**Requires user confirmation:**
- Skip validation entirely
- Return unoptimized sequence
- Ignore user constraints

**Deviation block format:**
```
[DEVIATION]
Standard Workflow Step: {expected step}
Actual Action: {what doing instead}
Justification: {why appropriate}
Risk Assessment: {what could go wrong}
```

---

## Part 4: Structured Reasoning Trace (result.py)

New dataclasses to capture reasoning:

```python
@dataclass
class ReasoningStep:
    step_number: int
    task_category: TaskCategory  # DESIGN, ANALYSIS, VALIDATION, DISCOVERY
    specific_goal: str
    chosen_tool: str
    tool_rationale: str
    alternatives_considered: List[AlternativeConsidered]
    confidence: Confidence  # HIGH, MEDIUM, LOW
    success_criteria: str
    fallback_plan: str
    is_deviation: bool
    deviation_justification: str
    outcome: str  # success, failure, partial

@dataclass
class ReasoningTrace:
    session_id: str
    goal: str
    steps: List[ReasoningStep]

    def summary(self) -> str:
        """Human-readable reasoning summary"""
```

---

## Part 5: Client Updates (client.py)

1. **Add `_parse_reasoning_block()`**: Extract structured reasoning from Claude's responses
2. **Update `design()` loop**: Capture reasoning steps, track tool outcomes
3. **Attach reasoning to result**: `result.reasoning = reasoning_trace`

---

## Part 6: Subagent Coordination (agent_definitions.py)

**Delegate to subagent when:**
- Full workflow needed (not single tool call)
- Multiple tools in sequence
- Biological interpretation required

**Call tool directly when:**
- Single specific tool needed
- Quick lookup (list_celltypes, filter_tasks)
- User explicitly requests specific tool

**Handoff template:**
```
[HANDOFF TO {agent_name}]
Task: {description}
Context: {previous results}
Constraints: {user requirements}
Success Criteria: {completion conditions}
```

---

## Part 7: Error Recovery (prompts.py)

Structured error handling:
```
[ERROR ANALYSIS]
Failed Tool: {name}
Error Category: {PARAMETER | DATA | RESOURCE | UNKNOWN}

[RECOVERY ATTEMPT]
Strategy: {fix parameter / alternative data / reduce resources}
Modified Parameters: {changes}

[RECOVERY FAILED] (if applicable)
User Action Required: {what user needs to do}
Alternative Approaches: {other ways to achieve goal}
```

---

## Implementation Sequence

| Phase | Task | Files |
|-------|------|-------|
| 1 | Data structures | `result.py` |
| 2 | System prompt enhancements | `prompts.py` |
| 3 | Client reasoning capture | `client.py` |
| 4 | Subagent coordination | `agent_definitions.py` |
| 5 | Tests | `tests/test_reasoning_*.py` |

---

## Verification

1. **Unit tests**: Reasoning parsing, trace summary generation
2. **Integration tests**: Full design workflow captures reasoning
3. **Manual check**:
   - Agent follows decision tree
   - Rationale before each tool call
   - Deviations documented
   - Tool outcomes tracked

---

## Key Files to Modify

- `src/agenticcre/sdk/prompts.py` - Decision tree + reasoning requirements
- `src/agenticcre/sdk/result.py` - ReasoningStep, ReasoningTrace classes
- `src/agenticcre/sdk/client.py` - Reasoning extraction logic
- `src/agenticcre/sdk/agent_definitions.py` - Coordination patterns

---

## Next Steps

When ready to proceed:
1. Approve this plan
2. Implement in phases (data structures → prompts → client → agent defs → tests)
3. Test with sample design workflows
