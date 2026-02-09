# AgenticCRE Test Suite

A multi-level testing framework that enables fast iteration by allowing full agent tests OR partial tests that skip compute-heavy components.

## Quick Commands

```bash
# Fast feedback loop (< 30 sec) - Run during development
TEST_MODE=fast pytest tests/unit -x -q

# Before committing (< 2 min)
pytest tests/ -m "not e2e and not slow" -v

# Full E2E validation (requires GPU + API key)
sbatch tests/run_e2e_slurm.sh
```

## Test Levels

| Level | What's Mocked | Runtime | When to Run |
|-------|---------------|---------|-------------|
| **Unit** | Everything | <10s | Every save/commit |
| **Integration** | GPU tools + Claude API | <2min | Every push |
| **E2E** | Nothing | 10-30min | Weekly or pre-release |

## Test Modes

Set via environment variable `TEST_MODE`:

- **fast** (default): Mock everything, fastest iteration
- **standard**: Mock GPU tools only, run real CPU tools
- **full**: Run everything real (requires GPU + API key)

## Directory Structure

```
tests/
├── conftest.py          # MockToolRegistry, MockAnthropicClient, fixtures
├── config.py            # TestMode, TestConfig
├── fixtures/            # Pre-recorded tool responses
│   └── tool_responses/
│       ├── decima_filter_tasks/
│       ├── decima_optimize/
│       └── ...
├── unit/                # Fast, isolated tests
├── integration/         # Component interaction tests
├── e2e/                 # Full end-to-end tests
└── regression/          # Behavioral snapshot tests
```

## Using Mock Infrastructure

### MockToolRegistry

```python
from tests.conftest import MockToolRegistry

# Create with pre-configured responses
registry = MockToolRegistry({
    "decima_filter_tasks": {"target_count": 5, "target_tasks": [1,2,3]}
})

# Use in tests
result = registry.handle_tool_call("decima_filter_tasks", {"celltype": "myotome"})
assert result["target_count"] == 5

# Verify calls
registry.assert_called("decima_filter_tasks", times=1)
```

### MockAnthropicClient

```python
from tests.conftest import MockAnthropicClient

# Create with response sequence
client = MockAnthropicClient()
client.add_reasoning_response(
    task_category="DESIGN",
    specific_goal="Optimize sequence",
    tool_name="decima_optimize",
    tool_rationale="Run directed evolution",
    tool_input={"target_celltype": "myotome"},
)
client.add_response(text="Design complete!")

# Use in tests
response = client.messages.create(model="test", messages=[])
```

## Adding Fixtures

### Capture a real tool response:

```python
from agenticcre.sdk.tools.registry import handle_tool_call
import json

result = handle_tool_call("decima_filter_tasks", {"celltype": "myotome", "timepoint": "16hpf"})
with open("tests/fixtures/tool_responses/decima_filter_tasks/myotome_16hpf.json", "w") as f:
    json.dump(result, f, indent=2)
```

### Use in tests:

```python
from tests.conftest import load_tool_response

def test_with_captured_response(fixtures_dir):
    response = load_tool_response("decima_filter_tasks", "myotome_16hpf", fixtures_dir)
    # ... use response in test
```

## Markers

Tests can be marked for selective running:

```python
@pytest.mark.unit        # Fast tests, no external deps
@pytest.mark.integration # Needs mocked GPU tools
@pytest.mark.e2e         # Full tests, requires GPU + API
@pytest.mark.gpu         # Requires GPU access
@pytest.mark.slow        # Takes >10 seconds
```

Run specific markers:

```bash
pytest tests/ -m "unit"
pytest tests/ -m "integration"
pytest tests/ -m "not e2e and not slow"
```

## E2E Tests on SLURM

Submit E2E tests as a SLURM job:

```bash
# Run all E2E tests
sbatch tests/run_e2e_slurm.sh

# Run specific test
TEST_SUBSET=test_muscle_enhancer.py sbatch tests/run_e2e_slurm.sh

# With additional pytest args
PYTEST_ARGS="-k design_myotome" sbatch tests/run_e2e_slurm.sh
```

Check job status and output:

```bash
squeue -u $USER
tail -f logs/e2e_test_<jobid>_output.log
```
