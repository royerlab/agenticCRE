# SI-Table 1 audit

Rechecked 2026-09-17 against `si-figures` at `6ceb266edf707e4be27a51208d9f4f07f1a412be`.

All six `src/agenticcre/mcp/{prediction,optimization,analysis,discovery,synthesis,mammalian}_server.py` files are tracked in that snapshot. Frozen copies live under `data/source/`; the standalone builder uses Python AST to compare every `@tool` name with the matching factory's `tools=[...]` list. It asserts a bijection and globally unique registered names. The resulting CSV contains 60 rows: 8 prediction, 13 optimization, 17 analysis, 15 discovery, 3 synthesis, 4 mammalian. No tool calls or server launches occur in the audit.

The draft is a real code inventory, not a simulated figure. It names its source commit because later branches may have a different registry. The description in `mcp/__init__.py` is stale for analysis/discovery; source registration lists take precedence. No risk classification or transport description is inferred. This supplies the tool-name table; runtime registry validation remains a separate check before a current-release manuscript claim.

Regenerate with `python build.py` in this folder (matplotlib required). All inputs are local. `data/tool_registry.csv` is the machine-readable table. No new experiment is required.
