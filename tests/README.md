# AgenticCRE Test Suite

A multi-level testing framework that enables fast iteration by allowing full agent tests OR partial tests that skip compute-heavy components.

## Quick Commands

```bash
# Fast feedback loop (duration depends on installed dependencies)
TEST_MODE=fast pytest tests/unit -x -q

# Before committing (CI scope)
pytest tests/ -m "not e2e and not slow" -v

# Full E2E validation (requires GPU + API key)
sbatch tests/run_e2e_slurm.sh
```

## Test Levels

| Level | Isolation | Observed/expected runtime | When to run |
|-------|-----------|---------------------------|-------------|
| **Unit** | Test-specific mocks; no global interception | Environment dependent | Every save/commit |
| **Integration** | Component interaction, including real local stdio transport | Environment dependent | Every push |
| **E2E** | Real SDK/GPU/API when credentials and assets exist | Environment dependent | Weekly or pre-release |

## Test Modes

Set via environment variable `TEST_MODE`. The mode controls marker skipping and configures the
`MockToolRegistry` fixture when a test requests it; it does not globally patch production tools:

- **fast** (default): Skip E2E, GPU, and slow markers; the mock registry permits no passthrough
- **standard**: Skip E2E markers; the mock registry permits CPU-tool passthrough
- **full**: Do not add mode-based skips; real execution still depends on each test's fixtures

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
└── regression/          # Behavioral regression tests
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

### Live, billed LLM API tests

A test that sends a real request to a paid provider API carries `@pytest.mark.e2e` **and** is
gated on `AGENTICCRE_LIVE_LLM_TESTS=1`, so an exported `ANTHROPIC_API_KEY` or `OPENAI_API_KEY`
alone never spends money. The pre-commit sweep (`-m "not e2e and not slow"`) stays offline.

```bash
# Opt in explicitly; the key is still required on top of this.
AGENTICCRE_LIVE_LLM_TESTS=1 TEST_MODE=full pytest tests/test_llm_backends.py -m e2e -k Integration
```

Model ids for those tests live in one module-level constant per provider
(`CLAUDE_LIVE_MODEL`, `OPENAI_LIVE_MODEL` in `tests/test_llm_backends.py`), each overridable via
`AGENTICCRE_LIVE_CLAUDE_MODEL` / `AGENTICCRE_LIVE_OPENAI_MODEL`.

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

## What CI covers

A hosted runner and the HPC login node run different parts of this suite, and eight tests run
in neither. Measured 2026-11-25 at `b24f6bbe`:

| | hosted runner (CI) | HPC login node |
|---|---|---|
| collected | 5270 | 5270 |
| skipped | 176 | 11 |

One of those 176 is a whole module of fourteen tests, skipped at collection and counted once.

Before you read a green CI as a clean suite, read
[`docs/reference/ci-test-coverage.md`](../docs/reference/ci-test-coverage.md). It lists every
skipped test, why it skips, which eight run nowhere, and what `CORE_MINIMUMS` in
`.github/scripts/check_test_coverage.py` can and cannot guard.
