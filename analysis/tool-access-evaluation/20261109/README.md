# Tool-access evaluation: completed 2026-11-09

The corrected 24-session study completed on SLURM job 37993303. Frozen strict outcomes are 17 pass, six fail and one unknown; known cohort API cost is $9.53873320. The original interrupted pilot is retained separately and is excluded from the matched performance comparison.

Start with [the executive summary](EXECUTIVE_SUMMARY.md), [proposed manuscript text](manuscript_results.tex), and [claim scope](claim_scope.md). These distinguish the existing expert assessment, historical audit, added-interface comparison, and bounded replay experiment.

- [Final summary](corrected_v2/summary/summary.json) and [strict comparison figure](corrected_v2/figures/access_study.pdf).
- [Fixed post-hoc shape sensitivity](corrected_v2/sensitivity/workflow_sensitivity.json); original scores remain unchanged.
- [Workflow audit](corrected_v2/eight_workflow_scientific_execution_audit.json).
- [API cost ledger](execution_cost_ledger.json), [allocation accounting](corrected_v2/resources/resource_accounting.json), and [resource diagnostics](corrected_v2/resource_diagnostics/resource_diagnostics.json).
- [Raw evidence manifest](corrected_v2/raw_evidence/evidence_manifest.json) and [portable reproduction instructions](reproduction.md).
- [Interrupted-pilot diagnosis](interrupted_v1/interruption_diagnosis.json); its outcomes and costs are not pooled with the corrected cohort.

B is a low-level API to an already integrated backend; C adds curated MCP bindings to that same API. This is not raw scientific packages versus agenticCRE, the full role-delegation harness, or a human-effort comparison. The full-vector reporting contract and incompletely specified output shapes limit interpretation. Predictions do not establish biological efficacy.

Historical audits remain under `../20261108/`. Their dated “not run” status describes the earlier planning stage. The separate bounded replay experiment is published in [PR #497](https://github.com/royerlab/agenticCRE/pull/497); the full production-harness reproducibility draft remains unexecuted.
