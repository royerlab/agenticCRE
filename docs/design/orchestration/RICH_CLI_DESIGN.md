# AgenticCRE Rich CLI Design

## Overview

A standalone terminal interface for AgenticCRE that provides a Claude Code-like user experience:
- Visual task breakdown with progress indicators
- Interactive clarification questions
- Real-time reasoning display
- Parallel job visualization

## Architecture

```
┌────────────────────────────────────────────────────────────────────┐
│                        AgenticCRE CLI                               │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  RichDisplay (rich.live.Live)                                 │  │
│  │  ├── Header Panel (goal, session info)                        │  │
│  │  ├── TaskList Panel (todo items with status)                  │  │
│  │  ├── Progress Panel (current operation + spinner)             │  │
│  │  ├── Reasoning Panel (collapsible reasoning blocks)           │  │
│  │  └── Question Panel (interactive prompts)                     │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              │                                      │
│                              ▼                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  CLIOrchestrator                                              │  │
│  │  ├── Hooks into AgenticCREClient.hooks                        │  │
│  │  ├── Task decomposition (from Claude's planning)              │  │
│  │  ├── Question routing (pause for user input)                  │  │
│  │  └── Progress tracking (tool call monitoring)                 │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                              │                                      │
│                              ▼                                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  AgenticCREClient (existing SDK)                              │  │
│  │  ├── Claude orchestration                                     │  │
│  │  ├── Tool execution                                           │  │
│  │  └── Reasoning capture                                        │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────┘
```

## Visual Design

### Main Display

```
╭──────────────────────────────────────────────────────────────────────╮
│  🧬 AgenticCRE                                          Session: a3f2│
│  ───────────────────────────────────────────────────────────────────│
│  Goal: Design an eye-specific enhancer at 24hpf                      │
╰──────────────────────────────────────────────────────────────────────╯

╭─ Tasks ──────────────────────────────────────────────────────────────╮
│  ✓ Analyze target cell type (optic cup)                      [done]  │
│  ✓ Identify background tissues to avoid                      [done]  │
│  ▶ Generate candidate sequences                           [running]  │
│    └─ Multi-init optimization (5/10 complete)                        │
│  ○ Validate motif content                                 [pending]  │
│  ○ Check sequence naturalness                             [pending]  │
╰──────────────────────────────────────────────────────────────────────╯

╭─ Current Operation ──────────────────────────────────────────────────╮
│  ⣾ Running multi_init_optimize...                                    │
│    Target: optic_cup_24hpf                                           │
│    Initializations: 5/10                                             │
│    Best score so far: 0.847                                          │
╰──────────────────────────────────────────────────────────────────────╯

╭─ Reasoning ──────────────────────────────────────────────────────────╮
│  [Step 3] TOOL SELECTION                                             │
│  Chosen: multi_init_optimize                                         │
│  Why: Multiple random initializations increase chance of finding     │
│       global optimum for this specificity objective.                 │
│  Confidence: HIGH                                                    │
╰──────────────────────────────────────────────────────────────────────╯
```

### Interactive Question Mode

```
╭─ Question ───────────────────────────────────────────────────────────╮
│                                                                      │
│  Which background tissues should we suppress?                        │
│                                                                      │
│  [1] All non-eye tissues (recommended)                               │
│  [2] Only neural tissues (brain, spinal cord)                        │
│  [3] Only mesodermal tissues (muscle, heart)                         │
│  [4] Custom selection...                                             │
│                                                                      │
│  Enter choice [1-4]: █                                               │
│                                                                      │
╰──────────────────────────────────────────────────────────────────────╯
```

### Parallel Jobs View

```
╭─ Parallel Jobs ──────────────────────────────────────────────────────╮
│  Init 1:  ████████████████████████████████████████  100%  ✓ 0.823    │
│  Init 2:  ████████████████████████████████████████  100%  ✓ 0.847    │
│  Init 3:  ████████████████████████████████████████  100%  ✓ 0.791    │
│  Init 4:  ███████████████████████████░░░░░░░░░░░░░   67%  ⣾          │
│  Init 5:  ██████████████████░░░░░░░░░░░░░░░░░░░░░░   45%  ⣾          │
│  Init 6:  ░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░    0%  queued     │
╰──────────────────────────────────────────────────────────────────────╯
```

## Implementation Plan

### 1. Core Components

```python
# src/agenticcre/cli/display.py

from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.prompt import Prompt, IntPrompt

class AgenticCREDisplay:
    """Rich terminal display for AgenticCRE sessions."""

    def __init__(self):
        self.console = Console()
        self.tasks: List[TaskItem] = []
        self.current_operation: Optional[str] = None
        self.reasoning_steps: List[ReasoningStep] = []

    def render(self) -> RenderableType:
        """Render the full display."""
        ...

    def add_task(self, description: str, status: str = "pending"):
        """Add a task to the task list."""
        ...

    def update_task(self, index: int, status: str):
        """Update task status."""
        ...

    def show_question(self, question: str, options: List[str]) -> int:
        """Show interactive question and get user input."""
        ...
```

### 2. CLI Orchestrator

```python
# src/agenticcre/cli/orchestrator.py

class CLIOrchestrator:
    """Orchestrates the CLI experience around AgenticCREClient."""

    def __init__(self, client: AgenticCREClient, display: AgenticCREDisplay):
        self.client = client
        self.display = display

        # Wire up hooks
        self.client.hooks = ToolCallHooks(
            pre_tool_use=self._on_pre_tool,
            post_tool_use=self._on_post_tool,
            on_reasoning_parsed=self._on_reasoning,
        )

    def _on_pre_tool(self, tool_name: str, tool_input: Dict, reasoning: ReasoningStep):
        """Update display when tool starts."""
        self.display.update_current_operation(f"Running {tool_name}...")

    def _on_post_tool(self, tool_name: str, output: Dict, success: bool, duration: float):
        """Update display when tool completes."""
        self.display.mark_operation_complete(success)

    def _on_reasoning(self, step: ReasoningStep):
        """Display reasoning step."""
        self.display.add_reasoning(step)
```

### 3. Task Decomposition

Claude needs to output tasks in a parseable format. Add to system prompt:

```python
# In prompts.py, add:

TASK_DECOMPOSITION_PROMPT = """
Before starting work, decompose the goal into discrete tasks.
Output in this format:

[TASKS]
1. <task description>
2. <task description>
3. <task description>
[/TASKS]

Update task status as you work:
[TASK_UPDATE] 1 -> in_progress
[TASK_UPDATE] 1 -> complete
[TASK_UPDATE] 2 -> in_progress
"""
```

### 4. Question Routing

Enable Claude to ask clarifying questions that pause for user input:

```python
# New tool: ask_user_question

ASK_USER_SCHEMA = {
    "name": "ask_user_question",
    "description": "Ask the user a clarifying question with multiple choice options",
    "input_schema": {
        "type": "object",
        "properties": {
            "question": {"type": "string"},
            "options": {
                "type": "array",
                "items": {"type": "string"}
            },
            "recommended": {"type": "integer", "description": "Index of recommended option"}
        },
        "required": ["question", "options"]
    }
}

def handle_ask_user_question(input: Dict, display: AgenticCREDisplay) -> Dict:
    """Pause execution and ask user a question."""
    choice = display.show_question(
        input["question"],
        input["options"],
        recommended=input.get("recommended")
    )
    return {"answer": input["options"][choice], "index": choice}
```

## File Structure

```
src/agenticcre/cli/
├── __init__.py
├── main.py              # Entry point: `agenticcre design "..."`
├── display.py           # Rich display components
├── orchestrator.py      # Wires display to SDK client
├── task_parser.py       # Parses [TASKS] blocks from Claude
├── question_tool.py     # ask_user_question tool implementation
└── themes.py            # Color schemes and styling
```

## Entry Points

### Command Line

```bash
# Simple invocation
agenticcre design "Design an eye enhancer at 24hpf"

# With options
agenticcre design \
  --organism zebrafish \
  --model claude-opus-4-5-20251101 \
  --output results/my_design/ \
  "Design a muscle-specific enhancer"

# Interactive mode (no goal, prompts for input)
agenticcre design --interactive
```

### Python API

```python
from agenticcre.cli import run_interactive_design

# Run with full CLI experience
result = run_interactive_design(
    goal="Design an eye enhancer at 24hpf",
    organism="zebrafish"
)
```

## Dependencies

Add to `pyproject.toml`:

```toml
[project]
dependencies = [
    "anthropic>=0.18.0",
    "rich>=13.0.0",      # Terminal UI
    "typer>=0.9.0",      # CLI framework
]
```

## Next Steps

1. **Phase 1**: Basic display with task list and progress
   - [x] Implement `AgenticCREDisplay` class
   - [x] Wire up to existing hooks
   - [x] Test with current SDK client

2. **Phase 2**: Interactive questions
   - [x] Add `ask_user_question` tool
   - [x] Implement question UI
   - [x] Update system prompt

3. **Phase 3**: Parallel job visualization
   - [x] Track multi-init progress
   - [x] Show parallel progress bars
   - [x] Aggregate results display

4. **Phase 4**: Polish
   - [ ] Error handling and recovery
   - [ ] Keyboard shortcuts
   - [ ] Log export

---

## Implementation Summary (Completed Jan 2025)

### Files Created

```
src/agenticcre/cli/
├── __init__.py          # Module exports and convenience functions
├── display.py           # Rich terminal display components (~400 lines)
├── orchestrator.py      # Wires display to SDK client (~300 lines)
└── main.py              # CLI entry point using typer (~200 lines)

examples/cli_demo.py     # Demo script to preview the UI without SDK
tests/test_cli.py        # Unit tests for CLI components
```

### Key Components Implemented

#### 1. `AgenticCREDisplay` (display.py)

The main display class providing:

- **Task List Panel**: Visual task tracking with status icons
  - `○` pending, `▶` running, `✓` done, `✗` failed, `⊘` skipped
  - Substatus support (e.g., "5/10 initializations")
  - Inline result display when completed

- **Current Operation Panel**: Shows active tool execution
  - Spinner animation
  - Operation details (target, parameters, etc.)

- **Reasoning Panel**: Displays Claude's decision-making
  - Tool selection rationale
  - Confidence level indicators
  - Automatically updated via hooks

- **Interactive Questions**: Multiple choice prompts
  - Recommended option highlighting
  - Custom input option
  - Pauses execution for user input

- **Helper Methods**:
  - `print_sequence()` - Formatted DNA sequence display
  - `print_result()` / `print_error()` - Result panels
  - `ask_confirmation()` - Yes/no prompts

#### 2. `CLIOrchestrator` (orchestrator.py)

Bridges the display with the SDK client:

- **Hook Integration**: Connects to `AgenticCREClient.hooks`
  - `pre_tool_use` → Update task status, show operation
  - `post_tool_use` → Mark complete, show result
  - `on_reasoning_parsed` → Display reasoning panel
  - `on_deviation_detected` → Prompt for confirmation

- **Task Parsing**: Extracts tasks from Claude's responses
  - Parses `[TASKS]...[/TASKS]` blocks
  - Handles `[TASK_UPDATE] N -> status` markers
  - Auto-matches tools to tasks via patterns

- **Tool-Task Mapping**: Heuristic matching
  - Maps tool names to task descriptions
  - Falls back to next pending task

#### 3. CLI Entry Point (main.py)

Typer-based CLI with commands:

```bash
# Design command (main workflow)
agenticcre design "Design an eye enhancer at 24hpf"
agenticcre design --interactive
agenticcre design --organism zebrafish --output results/

# Utility commands
agenticcre predict ATCGATCG...
agenticcre list-celltypes --timepoint 24hpf
agenticcre --version
```

### Dependencies Added

Updated `pyproject.toml`:

```toml
dependencies = [
    # ... existing deps ...
    "rich>=13.0.0",      # Terminal UI
    "typer>=0.9.0",      # CLI framework
]

[project.scripts]
agenticcre = "agenticcre.cli.main:cli"
```

### How the Integration Works

```
User runs: agenticcre design "Design an eye enhancer at 24hpf"
                    │
                    ▼
┌─────────────────────────────────────────────────────────────┐
│  main.py                                                     │
│  - Parses CLI arguments                                      │
│  - Creates AgenticCREDisplay                                 │
│  - Creates CLIOrchestrator                                   │
└─────────────────────────────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────────┐
│  CLIOrchestrator.run()                                       │
│  - Starts live display context                               │
│  - Wires hooks to AgenticCREClient                           │
│  - Calls client.design()                                     │
└─────────────────────────────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────────┐
│  AgenticCREClient.design() [existing SDK]                    │
│  - Sends goal to Claude                                      │
│  - Processes tool calls                                      │
│  - Triggers hooks → Display updates automatically            │
└─────────────────────────────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────────┐
│  Hooks fire during execution:                                │
│  - pre_tool_use  → Show "Running {tool}..." panel           │
│  - post_tool_use → Mark task complete, show result          │
│  - on_reasoning  → Update reasoning panel                   │
└─────────────────────────────────────────────────────────────┘
```

### Testing

```bash
# Run the demo (no SDK required)
python examples/cli_demo.py

# Run unit tests
python -m pytest tests/test_cli.py -v

# Install and test CLI
pip install -e .
agenticcre --help
```

### Future Enhancements

- [ ] Keyboard shortcuts (Ctrl+C graceful cancel, etc.)
- [ ] Log export to file during session
- [ ] Theme customization
- [ ] Progress persistence across restarts
- [ ] WebSocket-based remote viewing
