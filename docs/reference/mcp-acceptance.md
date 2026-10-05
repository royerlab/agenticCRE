# MCP transport acceptance

The release tests exercise all 64 registered public tools through real stdio MCP sessions. Every tool has a successful call and an invalid or operational-error call. The tests check production factories, schemas, handler dispatch, representative returned fields, and machine-readable error signals. The inventory-linked test table is `BEHAVIOR_TESTS` in `tests/integration/test_mcp_inventory_stdio.py`; adding a tool without a coverage decision fails the inventory check. CI also guards collection and unexpected skips for the three inventory/behavior modules.

| Servers | Tools | Acceptance implementation |
| --- | ---: | --- |
| Prediction, optimization, mammalian | 25 | `test_mcp_model_dispatch_stdio.py`: explicit SDK/executor fixtures; actual CPU candidate ranking/comparison; seed submission/collection uses a fixture executor. |
| Analysis, discovery, synthesis | 39 | `test_mcp_data_dispatch_stdio.py`: explicit SDK fixtures; actual local QC/Pareto and session report/artifact operations. |

The test-only child launchers patch expensive SDK or executor boundaries before calling the production server runner. They are never imported by the installed application. Tests use distinct arguments and independently assert received arguments, model-dispatch aliases, backend failures, and result fields. Additional existing contract tests exercise real local atlas and literature handlers and scoped report access.

These checks establish transport and handler contracts. They do not establish model accuracy, biological reasoning, public-data availability, scheduler execution, or a complete LLM design workflow. Those still require the release acceptance work in #383 and model/data prerequisites in #345/#349.

Run the offline transport suite in the development environment:

```bash
python -m pytest tests/integration/test_mcp_*stdio.py \
  tests/integration/test_release_stdio_cpu.py \
  tests/integration/test_scoped_report_stdio.py -q
```

Both supported SDK/MCP environments must pass before accepting a transport change. Failure fixtures must remain explicit, and their returned scientific values must not be presented as model validation.
