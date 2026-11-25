# SI-Table 1 audit

Re-pinned 2026-10-25. The figure now reads the tag `designbench-approved-run4b`
(commit `fcffc69f58cdb37979f96a73d94b97331b919249`, 2026-09-09) and no longer the
`si-figures` snapshot `6ceb266`.

## Why the pin moved

The old snapshot gave 60 tools: 8 prediction, 13 optimization, 17 analysis, 15 discovery,
3 synthesis, 4 mammalian. At the tag, discovery has two more (`census_validate_expression`,
`census_de_genes`), so the registry is 62 across the same six factories. `6ceb266` is not a
reachable release and the manuscript cannot cite it; the tag is the approved run.

## What the builder does

`build.py` parses the frozen modules under `data/source/mcp/` with `ast`. For each factory
it reads the literal `tools=[...]` list and resolves every name to a `@tool`-decorated
function, following a relative import into a sibling module when the name is not defined in
the server module. It asserts a bijection between decorators and registrations per server,
globally unique tool names, and that the total matches the figure the pin records.

**The resolver keeps the old builder's failure and removes its blind spot.** The old
builder walked only `<server>_server.py`. On `main` that undercounts, because the synthesis
factory registers `read_session_report_mcp` and `write_session_report_mcp`, which it
imports from `mcp/session_reports.py`. The old builder could not resolve them and raised,
which is the only reason a wrong number never reached the manuscript. A name that resolves
nowhere still raises. `selftest_import_resolution` runs the resolver over the frozen `main`
synthesis factory and requires five tools, so the import branch is proved to fire rather
than assumed to.

## Provenance

`data/PIN.json` records, for both refs, the ref name, the commit, the date, the expected
tool count, and git's own blob id for every frozen file. `verify_frozen` recomputes those
blob ids on every build, so a frozen file edited in place fails the build.

Frozen under `data/source/` (the pin): the six `mcp/*_server.py` and `sdk/prompts.py`,
which holds `TOOL_RISK_CLASSIFICATION`. Frozen under `data/source_main/` (the head,
`84a572a`, 2026-10-22): the six server modules and `mcp/session_reports.py`, so the delta
to the head is derived rather than remembered.

## What the audit establishes, and what it does not

Establishes: 62 uniquely named tools across six factories at the pin, 64 at the head, four
deprecated Decima-specific aliases forwarding to four oracle-selecting dispatchers, and 48
of 62 tools carrying an explicit risk tier.

Does not establish: runtime availability, transport, or that any tool works. No server was
launched and no tool was called. The risk tier is not drawn, because the 14 tools that set
none take a silent `MEDIUM` default and a half-default column would read as a measurement.

No `coda_predict`, `coda_list_celltypes` or `coda_optimize` is registered at either ref, and
no registered tool is a placeholder; `build.py` asserts both, and asserts that each guard
still matches the stale LaTeX table it was written against.

## Open for the author

1. `sections/results.tex` l.26 says 60 tools across six servers; the Fig. 1 caption (l.16)
   and `sections/supplementary.tex` l.21 say thirty-nine across four. Neither matches the
   pin. The LaTeX table also still carries the three `coda_*` rows and two `[placeholder]`
   rows.
2. Which pin the manuscript cites: 62 at the tag or 64 at the head.
   *Corrected 2026-11-08:* read against manuscript main at `bf4f163`, the 60 and the thirty-nine-tool table are gone or commented out. The live counts are `methods.tex` l.26 (64 on main) and the Supplementary Table caption (62 at the tag).

Regenerate with `/home/yang-joon.kim/.conda/envs/litemind_env/bin/python build.py` in this
folder. All inputs are local. `data/tool_registry.csv` is the machine-readable table and
carries the full description, source file, line, deprecation target and risk tier of every
tool. Renders go to
`manuscript-agentic-reg-seq-design/figures/SI/SI-Table-1.{png,pdf,svg}`.
