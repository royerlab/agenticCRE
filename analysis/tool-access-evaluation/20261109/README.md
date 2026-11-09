# Tool-access study: execution evidence

This directory records the 2026-11-09 execution of the matched access-layer experiment. Historical audits remain under `../20261108/`; their “not run” status is dated and does not describe this execution.

The frozen study has six selected regulatory-genomics tasks, two conditions, and two repetitions (24 sessions). B exposes a low-level Python API to a shared scientific backend; C adds curated MCP tools to the same API. This tests the curated access layer under a common output contract, not package installation, the full role-delegation harness, or human time savings.

- `execution_status.json`: current execution state and job IDs.
- `launch_review.json`, `launch_payload_inventory.json`: independent launch review and payload provenance.
- `scientific_parity_report.json`, `actual_genome_window_verification.json`: six-task backend parity and physical-context verification.
- `api_smoke_report.json`: both live SDK smoke sessions, distinct from measured outcomes.
- `resume_review.json`, `resume_ready.json`: reviewed controller-only continuation after a known SDK turn-limit stop.

The original allocation, job 37993080, retained two terminal outcomes: C1_B_rep1 produced a verified deliverable; C1_C_rep1 reached the preset turn limit without one. Their combined known SDK cost was $1.12603550. The batch supervisor incorrectly stopped on the latter CLI exit. The continuation job 37993163 was intentionally cancelled after SDK traces revealed a 60-second tool-control input lifetime defect. Five sessions were attempted: two verified outputs, two terminal sessions contaminated by repeated SDK interruptions, and one interrupted session with unknown API cost. These outcomes are retained as an infrastructure feasibility pilot and do not support an arm-performance comparison. See `interrupted_v1/interruption_diagnosis.json`. A corrected version requires a long-duration SDK smoke before a new complete cohort; no v1 result will be pooled into it.

The full-vector deliverable contract requires a 304-head prediction vector and evidence identifiers. This may affect the relative effort of manipulating arrays in Python versus copying MCP responses. Actual curated-tool uptake, generated-code volume, and resource-limit outcomes must therefore accompany success rates. Failure to produce a verified artifact within budget is an unsuccessful session for this endpoint, not proof of biological invalidity.

Raw runtime artifacts are retained in the dedicated HPC study archive. Completed reports and the archive manifest will be added after execution. SDK-reported API costs are not provider invoices; GPU allocation time is not measured GPU utilization.
