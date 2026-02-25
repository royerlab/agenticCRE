# Orchestration Agent Improvement - Implementation Summary

**Date:** 2025-01-28 (implementation), 2025-02-25 (current-state review)
**Related:** [ORCHESTRATION_IMPROVEMENT_PLAN.md](./ORCHESTRATION_IMPROVEMENT_PLAN.md)

---

## Current-State Architecture (Feb 2025)

### How It Works: End-to-End

```
User Goal → System Prompt (with reasoning rules) → Claude → [REASONING] blocks → Parser → ReasoningTrace → Logger → Files
```

The reasoning is **prompt-driven**: Claude is instructed to emit structured `[REASONING]` blocks before every tool call. The `ReasoningParser` extracts them post-hoc from response text. The infrastructure doesn't control Claude's tool choices — it captures and audits them for reproducibility and publication.

### Component Relationships

```
AgenticCREClient (orchestrator)
│
├── System Prompt (prompts.py)
│   ├── TOOL_SELECTION_DECISION_TREE   # Heuristics guiding tool choice
│   ├── REASONING_REQUIREMENTS         # Required [REASONING] block format
│   ├── DEVIATION_GUARDRAILS           # What's allowed without user approval
│   └── ERROR_RECOVERY_PATTERNS        # How to handle failures
│
├── ReasoningParser (client.py)        # Regex extraction of [REASONING] blocks
│   ├── REASONING_PATTERN              # [REASONING] → task_category, goal
│   ├── TOOL_SELECTION_PATTERN         # [TOOL SELECTION] → tool, rationale, alternatives
│   ├── EXPECTED_PATTERN               # [EXPECTED] → success_criteria, fallback
│   └── DEVIATION_PATTERN              # [DEVIATION] → justification, risk
│
├── ToolCallHooks (client.py)          # Callbacks at key execution points
│   ├── pre_tool_use                   # Before tool execution (with reasoning step)
│   ├── post_tool_use                  # After execution (with timing/success)
│   ├── on_reasoning_parsed            # When reasoning extracted from text
│   ├── on_deviation_detected          # When non-standard workflow detected
│   └── on_slurm_status               # SLURM job progress updates
│
├── ReasoningLogger (client.py)        # File-based audit trail
│   └── logs/session_{timestamp}_{id}/
│       ├── metadata.json              # Session info
│       ├── tool_calls.jsonl           # Every tool call + result
│       ├── reasoning_trace.json       # Structured ReasoningSteps
│       ├── transcript.md              # Human-readable narrative
│       └── methods_summary.md         # Publication-ready text
│
├── Agent Coordination (agent_definitions.py)
│   ├── DESIGN_AGENT                   # Optimization specialist
│   ├── ANALYSIS_AGENT                 # Motif interpretation specialist
│   ├── VALIDATION_AGENT               # QC specialist
│   └── Delegation helpers
│       ├── should_delegate()          # Delegate vs call directly?
│       ├── select_agent_for_task()    # Which specialist?
│       └── create_handoff()           # Structured handoff template
│
└── Data Model (result.py)
    ├── ReasoningTrace                 # Session-level trace
    │   └── List[ReasoningStep]        # Per-tool-call reasoning
    │       ├── task_category          # DESIGN | ANALYSIS | VALIDATION | ...
    │       ├── chosen_tool + rationale
    │       ├── alternatives_considered
    │       ├── confidence             # HIGH | MEDIUM | LOW
    │       ├── success_criteria / fallback_plan
    │       ├── is_deviation → DeviationRecord
    │       └── outcome                # success | failure | partial
    └── DesignResult
        ├── designed_sequence, scores, metadata
        └── reasoning: ReasoningTrace  # Attached to final result
```

### The Design Loop (simplified `client.design()`)

```python
def design(self, goal, max_turns=20):
    trace = ReasoningTrace(session_id, goal)
    logger.start_session(session_id, goal)
    messages = [{"role": "user", "content": goal}]

    while turn < max_turns:
        # 1. Call Claude with system prompt containing reasoning requirements
        response = backend.chat(messages, system=system_prompt, tools=tool_defs)

        # 2. Parse [REASONING] blocks from response text
        steps = ReasoningParser.extract_all_reasoning_blocks(response.text)

        # 3. Execute each tool call with hooks and logging
        for tool_block in response.tool_calls:
            step = find_matching_step(steps, tool_block.name)
            hooks.trigger_pre_tool_use(tool_block.name, tool_block.input, step)

            output = execute_tool(tool_block.name, tool_block.input)
            step.outcome = "success" if ok else "failure"

            hooks.trigger_post_tool_use(tool_block.name, output, ok, duration)
            logger.log_tool_call(tool_block.name, input, output, ok, duration, step)
            trace.add_step(step)

        # 4. Feed tool results back to Claude for next turn

    trace.complete()
    result.reasoning = trace
    logger.save_reasoning_trace(trace)
    return result
```

### What Claude Is Asked to Produce

Before every tool call, the system prompt requires:

```
[REASONING]
Task Category: DESIGN
Specific Goal: Optimize sequence for muscle specificity

[TOOL SELECTION]
Chosen Tool: decima_optimize
Why This Tool: Starting sequence exists, single init, no similarity constraint
Alternatives Considered:
  - similarity_optimize: Not needed, no reference sequence to preserve
  - multi_init_optimize: Only one starting sequence available
Confidence: HIGH

[EXPECTED]
Success Criteria: Muscle score > 0.8, background < 0.2
Fallback Plan: Try multi_init_optimize with random seeds
```

The decision tree guides selection (e.g., "Has starting sequence? → YES → Want similarity? → NO → `decima_optimize`"), but Claude can deviate with documented justification.

### Delegation Logic

| Situation | Action |
|-----------|--------|
| User named a specific tool | Call directly |
| Simple lookup (list celltypes, filter) | Call directly |
| Multi-tool workflow needed | Delegate to specialist agent |
| Needs biological interpretation | Delegate to ANALYSIS_AGENT |

### Key Design Principles

1. **Guided Autonomy** — Decision trees suggest tools but don't mandate; Claude can deviate with justification
2. **Transparency by Default** — Every tool call requires structured reasoning in parseable format
3. **Reproducibility** — File-based logging creates complete audit trails for publication
4. **Publication Ready** — Auto-generate methods summaries from structured traces
5. **Non-Breaking** — All infrastructure is additive; existing code works without it

### Status & Known Gaps

- Hooks infrastructure exists but **not fully wired into `design()` loop** (P0 task)
- ReasoningParser only tested with **synthetic examples**, not real Claude responses (P1)
- No **interactive deviation approval** — deviations are logged but don't pause for user confirmation (P1)
- No **reasoning quality scoring** — no automated check that reasoning is complete/sensible

---

## Implementation Details (Jan 2025)

Below is the original implementation summary from when the reasoning infrastructure was built.

---

## Files Modified

| File | Lines Added | Description |
|------|-------------|-------------|
| `src/agenticcre/sdk/result.py` | ~200 | ReasoningStep, ReasoningTrace dataclasses |
| `src/agenticcre/sdk/prompts.py` | ~400 | Decision tree, reasoning requirements, guardrails |
| `src/agenticcre/sdk/client.py` | ~250 | Hooks, parsing, logging |
| `src/agenticcre/sdk/agent_definitions.py` | ~200 | Coordination patterns, delegation helpers |
| `tests/test_reasoning.py` | ~600 | Comprehensive test suite |

**Total:** ~1,650 lines added

---

## Phase 1: Data Structures (`result.py`)

### New Enums

```python
class TaskCategory(str, Enum):
    DESIGN = "DESIGN"
    ANALYSIS = "ANALYSIS"
    VALIDATION = "VALIDATION"
    DISCOVERY = "DISCOVERY"
    EXPLORATION = "EXPLORATION"

class Confidence(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

class ErrorCategory(str, Enum):
    PARAMETER = "PARAMETER"
    DATA = "DATA"
    RESOURCE = "RESOURCE"
    UNKNOWN = "UNKNOWN"
```

### ReasoningStep Dataclass

Captures the "why" behind each tool call:

```python
@dataclass
class ReasoningStep:
    step_number: int
    task_category: TaskCategory
    specific_goal: str
    chosen_tool: str
    tool_rationale: str
    alternatives_considered: List[AlternativeConsidered]
    confidence: Confidence
    success_criteria: str
    fallback_plan: str
    is_deviation: bool
    deviation: Optional[DeviationRecord]
    outcome: str  # success, failure, partial, pending
    outcome_details: str
    timestamp: str
```

### ReasoningTrace Dataclass

Complete session trace with output generation:

```python
@dataclass
class ReasoningTrace:
    session_id: str
    goal: str
    steps: List[ReasoningStep]

    def summary(self) -> str:
        """Human-readable summary"""

    def generate_methods_summary(self) -> str:
        """Publication-ready methods section"""

    def to_transcript_markdown(self) -> str:
        """Detailed audit transcript"""

    def save(self, path: Path) -> None:
        """Save to JSON file"""

    @classmethod
    def load(cls, path: Path) -> "ReasoningTrace":
        """Load from JSON file"""
```

---

## Phase 2: System Prompts (`prompts.py`)

### Tool Selection Decision Tree

Explicit heuristics for tool selection:

```
DESIGN Tasks:
├── Has starting sequence?
│   ├── YES → similarity_optimize OR decima_optimize
│   └── NO → de_analysis → extract_promoters → multi_init_optimize
├── Multiple starting sequences?
│   └── YES → multi_init_optimize

ANALYSIS Tasks:
├── Known TF motifs → jaspar_scan
├── De novo discovery → tfmodisco_discover
├── Biological validation → motif_validate

VALIDATION Tasks:
├── Activity predictions → decima_predict
├── Naturalness check → polygraph_score
```

### Reasoning Requirements

Required format before every tool call:

```
[REASONING]
Task Category: {DESIGN | ANALYSIS | VALIDATION | DISCOVERY | EXPLORATION}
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

### Deviation Guardrails

**Allowed (with reasoning):**
- Skip steps if data unavailable
- Reorder steps if dependencies satisfied
- Use alternative tools if primary fails

**Requires user confirmation:**
- Skip validation entirely
- Return unoptimized sequence
- Ignore user constraints

**Deviation format:**
```
[DEVIATION]
Standard Workflow Step: {expected step}
Actual Action: {what doing instead}
Justification: {why appropriate}
Risk Assessment: {what could go wrong}
```

### Error Recovery Patterns

```
[ERROR ANALYSIS]
Failed Tool: {name}
Error Type: {PARAMETER | DATA | RESOURCE | UNKNOWN}
Root Cause: {analysis}

[RECOVERY ATTEMPT]
Strategy: {what trying}
Modified Parameters: {changes}
```

---

## Phase 3: Client Updates (`client.py`)

### ToolCallHooks

Pre/post tool use hooks for observability:

```python
@dataclass
class ToolCallHooks:
    pre_tool_use: Optional[Callable[[str, Dict, Optional[ReasoningStep]], None]]
    post_tool_use: Optional[Callable[[str, Dict, bool, float], None]]
    on_reasoning_parsed: Optional[Callable[[ReasoningStep], None]]
    on_deviation_detected: Optional[Callable[[DeviationRecord], None]]
```

### ReasoningParser

Extracts structured reasoning from Claude's text responses:

```python
class ReasoningParser:
    @classmethod
    def parse_reasoning_block(cls, text: str, step_number: int) -> Optional[ReasoningStep]:
        """Parse a single reasoning block"""

    @classmethod
    def extract_all_reasoning_blocks(cls, text: str, start_step: int = 1) -> List[ReasoningStep]:
        """Extract all reasoning blocks from response"""
```

### ReasoningLogger

File-based logging for audit trails:

```python
class ReasoningLogger:
    def start_session(self, session_id: str, goal: str) -> None
    def log_tool_call(self, tool_name, tool_input, tool_output, success, duration, reasoning_step)
    def save_reasoning_trace(self, trace: ReasoningTrace) -> None
    def end_session(self, result: DesignResult) -> None
```

Creates directory structure:
```
logs/session_YYYYMMDD_HHMMSS_{id}/
├── metadata.json        # Session info
├── tool_calls.jsonl     # Every tool call + result
├── reasoning_trace.json # Structured ReasoningSteps
├── transcript.md        # Human-readable narrative
└── methods_summary.md   # Publication-ready summary
```

### Updated AgenticCREClient

New initialization options:

```python
client = AgenticCREClient(
    organism="zebrafish",
    model="claude-opus-4-6",
    hooks=ToolCallHooks(
        pre_tool_use=my_pre_hook,
        post_tool_use=my_post_hook,
    ),
    log_dir=Path("./logs"),  # Enable file logging
)
```

Result now includes reasoning:

```python
result = client.design("Design muscle enhancer")
print(result.reasoning.summary())
print(result.reasoning.generate_methods_summary())
```

---

## Phase 4: Coordination Patterns (`agent_definitions.py`)

### Delegation Helpers

```python
def should_delegate(task_description: str, user_specified_tool: Optional[str] = None) -> bool:
    """Determine if task should be delegated to subagent"""

def select_agent_for_task(task_description: str) -> Optional[str]:
    """Select appropriate agent (design-agent, analysis-agent, validation-agent)"""

def create_handoff(agent_name, task_description, context, constraints, success_criteria) -> HandoffTemplate:
    """Create structured handoff for subagent delegation"""
```

### Delegation Rules

**Delegate to subagent when:**
- Full workflow needed (multiple tools in sequence)
- Biological interpretation required
- Complex decision-making involved

**Call tool directly when:**
- Single specific tool requested
- Quick lookup (list_celltypes, filter_tasks)
- User explicitly names the tool

### Updated Agent Instructions

All agents now include:
- Tool selection guidance
- Required reasoning format
- Deviation documentation requirements

---

## Phase 5: Tests (`test_reasoning.py`)

Comprehensive test coverage:

```python
class TestReasoningStep:
    # Creation, to_dict, summary_line, deviation handling

class TestReasoningTrace:
    # add_step, complete, to_json, save/load, summary, methods_summary

class TestReasoningParser:
    # Parse reasoning blocks, alternatives, deviations, multiple blocks

class TestToolCallHooks:
    # Pre/post hooks, exception handling

class TestReasoningLogger:
    # Session management, file creation, tool logging

class TestDelegationCriteria:
    # Decision rules

class TestCoordinationHelpers:
    # should_delegate, select_agent_for_task, create_handoff

class TestReasoningIntegration:
    # Full workflow with deviations
```

---

## Usage Examples

### Basic Design with Reasoning

```python
from agenticcre.sdk import AgenticCREClient
from pathlib import Path

client = AgenticCREClient(
    organism="zebrafish",
    log_dir=Path("./reasoning_logs"),
)

result = client.design("Design a muscle-specific enhancer at 16hpf")

# Access structured reasoning
print(result.reasoning.summary())
print(result.reasoning.generate_methods_summary())

# Save for publication
result.reasoning.save(Path("./paper_supplementary/reasoning_trace.json"))
```

### Custom Hooks for Monitoring

```python
def my_pre_hook(tool_name, tool_input, reasoning_step):
    if reasoning_step:
        print(f"Calling {tool_name} with {reasoning_step.confidence} confidence")
        if reasoning_step.is_deviation:
            print(f"  WARNING: Deviation from standard workflow!")

def my_post_hook(tool_name, tool_output, success, duration):
    print(f"  {tool_name} {'succeeded' if success else 'failed'} in {duration:.2f}s")

client = AgenticCREClient(
    hooks=ToolCallHooks(
        pre_tool_use=my_pre_hook,
        post_tool_use=my_post_hook,
    )
)
```

### Generate Methods Section for Paper

```python
trace = result.reasoning

methods_text = trace.generate_methods_summary()
# Output: "The regulatory element design workflow consisted of 5 steps
#          to achieve the goal: 'Design a muscle-specific enhancer at 16hpf'.
#          Initial exploration used decima_filter_tasks to identify target
#          cell types... Sequence optimization was performed using
#          decima_optimize (HIGH confidence)..."
```

---

## Design Principles

1. **Guided Autonomy**: Decision trees suggest tools but don't mandate; agents can deviate with justification

2. **Transparency by Default**: Every tool call requires explicit reasoning in a parseable format

3. **Reproducibility**: File-based logging creates complete audit trails

4. **Publication Ready**: Auto-generate methods summaries from structured traces

5. **Non-Breaking**: All changes are additive; existing code continues to work

---

## Future Enhancements

1. **Reasoning Quality Scoring**: Automatically score reasoning completeness
2. **Interactive Deviation Approval**: Pause for user confirmation on high-risk deviations
3. **Cross-Session Learning**: Aggregate reasoning patterns across sessions
4. **Visualization Dashboard**: Web UI for exploring reasoning traces
