# SDK Hooks - Observability for AgenticCREClient

**Status:** Implemented in `src/agenticcre/sdk/client.py`

## Overview

**Hooks** are callback functions that get triggered at specific points during execution. They let users inject custom behavior (logging, monitoring, alerts) without modifying the core code.

## What are ToolCallHooks?

`ToolCallHooks` is a dataclass that holds optional callback functions:

```python
@dataclass
class ToolCallHooks:
    # Called BEFORE every tool execution
    pre_tool_use: Optional[Callable[[str, Dict, Optional[ReasoningStep]], None]] = None

    # Called AFTER every tool execution
    post_tool_use: Optional[Callable[[str, Dict, bool, float], None]] = None

    # Called when reasoning block is parsed from Claude's response
    on_reasoning_parsed: Optional[Callable[[ReasoningStep], None]] = None

    # Called when agent deviates from standard workflow
    on_deviation_detected: Optional[Callable[[DeviationRecord], None]] = None

    # Called when SLURM job status changes
    on_slurm_status: Optional[Callable[[str, str, float], None]] = None
```

## Hook Signatures

| Hook | Parameters | Description |
|------|------------|-------------|
| `pre_tool_use` | `(tool_name: str, tool_input: dict, reasoning: ReasoningStep \| None)` | Called before each tool runs |
| `post_tool_use` | `(tool_name: str, tool_output: dict, success: bool, duration: float)` | Called after each tool completes |
| `on_reasoning_parsed` | `(step: ReasoningStep)` | Called when reasoning is extracted from Claude's response |
| `on_deviation_detected` | `(deviation: DeviationRecord)` | Called when workflow deviates from standard |
| `on_slurm_status` | `(job_id: str, status: str, elapsed_seconds: float)` | Called when SLURM job status changes |

## Basic Usage

```python
from agenticcre.sdk import AgenticCREClient
from agenticcre.sdk.client import ToolCallHooks
from agenticcre.sdk.result import ReasoningStep, DeviationRecord

# Define custom callbacks
def my_pre_tool_hook(tool_name: str, tool_input: dict, reasoning: ReasoningStep | None):
    """Called before each tool runs."""
    print(f"[STARTING] {tool_name}")
    if reasoning:
        print(f"  Confidence: {reasoning.confidence.value}")
        print(f"  Goal: {reasoning.specific_goal}")

def my_post_tool_hook(tool_name: str, tool_output: dict, success: bool, duration: float):
    """Called after each tool completes."""
    status = "OK" if success else "FAILED"
    print(f"[{status}] {tool_name} completed in {duration:.2f}s")

def my_deviation_hook(deviation: DeviationRecord):
    """Called when workflow deviates from standard."""
    print(f"WARNING: DEVIATION DETECTED")
    print(f"   Standard: {deviation.standard_step}")
    print(f"   Actual: {deviation.actual_action}")
    print(f"   Risk: {deviation.risk_assessment}")

# Create hooks instance
hooks = ToolCallHooks(
    pre_tool_use=my_pre_tool_hook,
    post_tool_use=my_post_tool_hook,
    on_deviation_detected=my_deviation_hook,
)

# Pass hooks to client
client = AgenticCREClient(
    organism="zebrafish",
    hooks=hooks,  # <-- hooks injected here
)

# Now every tool call will trigger your callbacks
result = client.design("Design a muscle enhancer at 16hpf")
```

## Common Use Cases

### 1. Metrics Collection

```python
import time
from collections import defaultdict

metrics = defaultdict(list)

def collect_metrics(tool_name: str, tool_output: dict, success: bool, duration: float):
    metrics[tool_name].append({
        "duration": duration,
        "success": success,
        "timestamp": time.time(),
    })

hooks = ToolCallHooks(post_tool_use=collect_metrics)
client = AgenticCREClient(organism="zebrafish", hooks=hooks)

# After running designs...
for tool, records in metrics.items():
    avg_duration = sum(r["duration"] for r in records) / len(records)
    success_rate = sum(r["success"] for r in records) / len(records)
    print(f"{tool}: avg={avg_duration:.2f}s, success={success_rate:.0%}")
```

### 2. Slack/Email Alerts on Failure

```python
def alert_on_failure(tool_name: str, tool_output: dict, success: bool, duration: float):
    if not success:
        error = tool_output.get("error", "Unknown error")
        # send_slack_alert(f"Tool {tool_name} failed: {error}")
        print(f"ALERT: {tool_name} failed - {error}")

hooks = ToolCallHooks(post_tool_use=alert_on_failure)
```

### 3. Audit Trail Logging

```python
import json
from datetime import datetime

def log_to_audit_file(tool_name: str, tool_input: dict, reasoning: ReasoningStep | None):
    record = {
        "timestamp": datetime.now().isoformat(),
        "tool": tool_name,
        "input": tool_input,
        "reasoning": reasoning.to_dict() if reasoning else None,
    }
    with open("audit_log.jsonl", "a") as f:
        f.write(json.dumps(record) + "\n")

hooks = ToolCallHooks(pre_tool_use=log_to_audit_file)
```

### 4. Deviation Approval Workflow

```python
def require_approval_for_deviations(deviation: DeviationRecord):
    print(f"\n{'='*60}")
    print("DEVIATION DETECTED - APPROVAL REQUIRED")
    print(f"{'='*60}")
    print(f"Standard step: {deviation.standard_step}")
    print(f"Actual action: {deviation.actual_action}")
    print(f"Justification: {deviation.justification}")
    print(f"Risk: {deviation.risk_assessment}")
    print(f"{'='*60}")

    # In interactive mode, could prompt for approval
    # response = input("Approve? (y/n): ")
    # if response.lower() != 'y':
    #     raise Exception("Deviation not approved")

hooks = ToolCallHooks(on_deviation_detected=require_approval_for_deviations)
```

### 5. SLURM Job Progress Monitoring

```python
def monitor_slurm_jobs(job_id: str, status: str, elapsed_seconds: float):
    mins = int(elapsed_seconds // 60)
    secs = int(elapsed_seconds % 60)
    print(f"[SLURM {job_id}] {status} - {mins}m {secs}s elapsed")

    # Could update a progress dashboard
    # dashboard.update_job(job_id, status, elapsed_seconds)

hooks = ToolCallHooks(on_slurm_status=monitor_slurm_jobs)
```

### 6. Real-time Progress Display

```python
from rich.console import Console
from rich.table import Table

console = Console()
current_step = {"tool": None, "start": None}

def show_start(tool_name: str, tool_input: dict, reasoning: ReasoningStep | None):
    current_step["tool"] = tool_name
    current_step["start"] = time.time()

    if reasoning:
        console.print(f"[bold blue]Step {reasoning.step_number}:[/] {reasoning.specific_goal}")
        console.print(f"  Tool: [cyan]{tool_name}[/]")
        console.print(f"  Confidence: {reasoning.confidence.value}")
    else:
        console.print(f"[bold blue]Running:[/] {tool_name}")

def show_end(tool_name: str, tool_output: dict, success: bool, duration: float):
    if success:
        console.print(f"  [green]Success[/] ({duration:.1f}s)")
    else:
        console.print(f"  [red]Failed[/]: {tool_output.get('error', 'Unknown')}")

hooks = ToolCallHooks(pre_tool_use=show_start, post_tool_use=show_end)
```

## Where Hooks Get Triggered

In the `design()` loop in `client.py`:

```python
# Before tool execution
self.hooks.trigger_pre_tool_use(tool_name, tool_input, reasoning_step)

# If deviation detected
if reasoning_step.is_deviation and reasoning_step.deviation:
    self.hooks.trigger_deviation_detected(reasoning_step.deviation)

# After tool execution
self.hooks.trigger_post_tool_use(tool_name, tool_output, success, duration)

# After reasoning parsed
self.hooks.trigger_reasoning_parsed(reasoning_step)
```

## Safety Feature

Hooks are wrapped to prevent failures from breaking the main workflow:

```python
def trigger_pre_tool_use(self, tool_name, tool_input, reasoning_step):
    if self.pre_tool_use:
        try:
            self.pre_tool_use(tool_name, tool_input, reasoning_step)
        except Exception as e:
            pass  # Don't let hook failures break the workflow
```

This means a buggy hook won't crash your design run. The error is swallowed without a log entry, so a failing hook produces no output. Test a hook on its own.

## Integration with ReasoningLogger

The SDK includes a built-in `ReasoningLogger` that uses these hooks internally. If you want file-based logging without writing custom hooks:

```python
from pathlib import Path

client = AgenticCREClient(
    organism="zebrafish",
    log_dir=Path("logs/"),  # Enables built-in file logging
)

# This creates:
# logs/session_YYYYMMDD_HHMMSS_{id}/
#   ├── metadata.json
#   ├── tool_calls.jsonl
#   ├── reasoning_trace.json
#   ├── transcript.md
#   └── methods_summary.md
```

## Testing Hooks

See `tests/test_reasoning.py` for hook tests:

```python
class TestToolCallHooks:
    def test_pre_tool_use_hook(self, sample_reasoning_step):
        calls = []

        def pre_hook(tool_name, tool_input, reasoning_step):
            calls.append((tool_name, tool_input, reasoning_step))

        hooks = ToolCallHooks(pre_tool_use=pre_hook)
        hooks.trigger_pre_tool_use("test_tool", {"param": 1}, sample_reasoning_step)

        assert len(calls) == 1
        assert calls[0][0] == "test_tool"

    def test_hook_exception_handling(self):
        def bad_hook(*args, **kwargs):
            raise ValueError("Hook error")

        hooks = ToolCallHooks(pre_tool_use=bad_hook)
        # Should not raise
        hooks.trigger_pre_tool_use("tool", {}, None)
```

## Summary

| Hook | Trigger Point | Common Use Cases |
|------|---------------|------------------|
| `pre_tool_use` | Before tool execution | Logging, request validation, rate limiting |
| `post_tool_use` | After tool execution | Metrics collection, alerting on failures, cost tracking |
| `on_reasoning_parsed` | After parsing Claude's reasoning | Audit trails, debugging agent decisions |
| `on_deviation_detected` | When deviating from workflow | Alerts for non-standard behavior, approval workflows |
| `on_slurm_status` | SLURM job status changes | Progress monitoring for long-running GPU jobs |

## Related Files

- `src/agenticcre/sdk/client.py` - `ToolCallHooks` class definition
- `src/agenticcre/sdk/result.py` - `ReasoningStep`, `DeviationRecord` types
- `tests/test_reasoning.py` - Hook tests (`TestToolCallHooks` class)
