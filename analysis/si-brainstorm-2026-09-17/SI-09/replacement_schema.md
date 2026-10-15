# Run-addressed extraction schema

The template has one row for each inventoried final-text file. The original input is preserved under `data/raw/`. Use a new reviewed CSV rather than altering the template.

| Column | Required value |
|---|---|
| `run_id`, `mode`, `cell` | Preserve the manifest identity exactly; no duplicate, omitted, or added rows. |
| `source_sha256` | Preserve the exact SHA256 of the source final text; exporter also rechecks the copied file. |
| `committed_cl` | A canonical `CL:ddddddd` when committed, `NONE` for an adjudicated abstention, or `UNRESOLVED` if extraction remains ambiguous. Unknown but syntactically valid CLs are retained to allow wrong commitments to be scored. |
| `extraction_status` | `COMMITTED`, `ABSTAINED`, or `UNRESOLVED`. A reviewer may validate that a case remains unresolved without calling it an agent abstention. |
| `adjudication_status` | `VALIDATED` only after review; default `PENDING` is rejected. |
| `evidence_quote` | Exact supporting text from the output. Include the commitment or deferral, not merely an occurrence of the CL ID. |
| `rationale` | Explain the interpretation, particularly when ATAC-track identity, alternatives, recommendations, or missing commitment are involved. |
| `reviewer` | Reviewer identity or traceable adjudication record. |
| `reviewed_at` | Review timestamp. |

`export_validated.py` verifies IDs, completeness, source hashes, statuses, CL syntax, and presence of evidence/reviewer fields. It does not replace human or LLM-assisted substantive review and cannot verify that a claimed reviewer actually adjudicated the text. Its scorer-compatible nested arrays are ordered by mode, cell, session ID. The reviewed CSV remains the authoritative run-to-outcome map, because the legacy scorer's JSON format does not contain run IDs.

After export, use the explicit four-cell scoring command in `audit.md`. Ground-truth JSON also contains hepatocyte from the pilot, which is absent from this 120-run corpus. Review whether unresolved extractions can be reduced, but never silently filter them from the denominator. Do not equate coverage, correctness, strict label agreement and equivalent-class agreement.

The synthetic layout is deliberately immutable in meaning: editing its CSV or passing adjudicated data cannot remove the synthetic banners. After review, create a separately named real-results figure from validated scores and retain this brainstorming artifact for provenance.
