# AgenticCRE figure review tracker

Review index updated 2026-10-05. Figure revisions and update dates are recorded in review_tracker.csv. SI-01 v03 proposes a shared style; the other drafts retain their existing layouts pending review.

[Contact sheet](contact_sheet.png) · [Complete SI packet](SI_discussion_packet.pdf) · [Editable review tracker (CSV)](review_tracker.csv) · [Review questions](review_questions.md) · [Evidence audit](AUDIT_SUMMARY.md)

Click a figure ID to open its PNG. Each SI folder now uses its identifier as the filename, for example `SI-01/SI-01.png`, with matching PDF and SVG. `SI-X1`–`SI-X4` remain optional promotion candidates, not assigned final SI numbers.

To give feedback, reply with the figure ID and panel, for example: **SI-03, panel B: enlarge the axis labels; keep panel A.** Or edit `feedback`, `review_status`, `priority`, `owner`, and `next_decision` in `review_tracker.csv`, then run `python build_packet.py` to refresh this table. Builds preserve that CSV.

Suggested review states: **Awaiting review → Changes requested → Revised → Approved**; use **Hold** or **Drop** when appropriate. “Approved” records a review decision, not a claim that all scientific limitations are resolved. No individual figure approvals are inferred from earlier general feedback.

## Supplementary figures and table

Evidence describes the plotted material; review status describes your iteration decisions. Recorded computational predictions are not wet-lab validation. **SI-09 has observed inventory in panel A and synthetic result placeholders in B–D.**

| Figure / preview | Title | Evidence | Review / version | Next decision | Feedback | Files |
|---|---|---|---|---|---|---|
| [SI-01](SI-01/SI-01.png) | Objective choice controls predicted specificity | Recorded data | Revised; awaiting style review · v03 | Review v03 panel spacing and square response plots before applying the shared style to other SI figures. | v02 looks better; move b closer to a and make its plots square without enforcing column alignment; shift heatmap f left. | [PDF](SI-01/SI-01.pdf) · [SVG](SI-01/SI-01.svg) · [Caption](SI-01/caption.md) · [Audit](SI-01/audit.md) |
| [SI-02](SI-02/SI-02.png) | Per-cell-type profiles | Recorded data | Awaiting review · v01 | Use leakage profiles; designs are unmatched and do not recover the inverted-ranking example. | — | [PDF](SI-02/SI-02.pdf) · [SVG](SI-02/SI-02.svg) · [Caption](SI-02/caption.md) · [Audit](SI-02/audit.md) |
| [SI-03](SI-03/SI-03.png) | Optimizer choice on the real reporter | Recorded data | Awaiting review · v01 | Agree on quality-versus-work framing; not strictly matched compute. | — | [PDF](SI-03/SI-03.pdf) · [SVG](SI-03/SI-03.svg) · [Caption](SI-03/caption.md) · [Audit](SI-03/audit.md) |
| [SI-04](SI-04/SI-04.png) | Marker-anchored discovery: an MHB worked example | Recorded data | Awaiting review · v01 | Keep the MHB example or expand to other tissues. | — | [PDF](SI-04/SI-04.pdf) · [SVG](SI-04/SI-04.svg) · [Caption](SI-04/caption.md) · [Audit](SI-04/audit.md) |
| [SI-05](SI-05/SI-05.png) | Pareto master and picked-three motif evidence | Recorded data | Awaiting review · v01 | Reconcile Fig. 1b with a named pick; compare candidates within locus. | — | [PDF](SI-05/SI-05.pdf) · [SVG](SI-05/SI-05.svg) · [Caption](SI-05/caption.md) · [Audit](SI-05/audit.md) |
| [SI-06](SI-06/SI-06.png) | Accessibility rank and predicted expression specificity | Recorded data | Awaiting review · v01 | Explain the DanioCell pooled association and within-tissue results. | — | [PDF](SI-06/SI-06.pdf) · [SVG](SI-06/SI-06.svg) · [Caption](SI-06/caption.md) · [Audit](SI-06/audit.md) |
| [SI-07](SI-07/SI-07.png) | What a plan-only benchmark measures | Recorded data | Awaiting review · v01 | Keep the plan-only scope; identify unmeasured or constant axes. | — | [PDF](SI-07/SI-07.pdf) · [SVG](SI-07/SI-07.svg) · [Caption](SI-07/caption.md) · [Audit](SI-07/audit.md) |
| [SI-08](SI-08/SI-08.png) | Reproducibility and cross-model plan consistency | Recorded data | Awaiting review · v01 | Keep consistency distinct from accuracy; no sequence-distance evidence. | — | [PDF](SI-08/SI-08.pdf) · [SVG](SI-08/SI-08.svg) · [Caption](SI-08/caption.md) · [Audit](SI-08/audit.md) |
| [SI-09](SI-09/SI-09.png) | Grounding a biological target | Mixed: synthetic results B–D | Awaiting review · v01 | Review layout; replace synthetic panels B–D after reviewed extraction. | — | [PDF](SI-09/SI-09.pdf) · [SVG](SI-09/SI-09.svg) · [Caption](SI-09/caption.md) · [Audit](SI-09/audit.md) |
| [SI-Table-1](SI-Table-1/SI-Table-1.png) | Tool registry | Code inventory | Awaiting review · v01 | Choose the historical snapshot or a named newer release. | — | [PDF](SI-Table-1/SI-Table-1.pdf) · [SVG](SI-Table-1/SI-Table-1.svg) · [Caption](SI-Table-1/caption.md) · [Audit](SI-Table-1/audit.md) |
| [SI-X1](SI-X1/SI-X1.png) | Cross-locus ISM and score transfer | Recorded data | Awaiting review · v01 | Decide whether to promote into numbered SI; legacy loci. | — | [PDF](SI-X1/SI-X1.pdf) · [SVG](SI-X1/SI-X1.svg) · [Caption](SI-X1/caption.md) · [Audit](SI-X1/audit.md) |
| [SI-X2](SI-X2/SI-X2.png) | Harness ablation: endpoint quality and run completion | Recorded data; N=1 pilot | Awaiting review · v01 | Keep as N=1 preliminary pilot or await completed replicates. | — | [PDF](SI-X2/SI-X2.pdf) · [SVG](SI-X2/SI-X2.svg) · [Caption](SI-X2/caption.md) · [Audit](SI-X2/audit.md) |
| [SI-X3](SI-X3/SI-X3.png) | Real-scaffold temporal predictions | Recorded data | Awaiting review · v01 | Decide on SI promotion; temporal predictions only, excluding contaminated QC. | — | [PDF](SI-X3/SI-X3.pdf) · [SVG](SI-X3/SI-X3.svg) · [Caption](SI-X3/caption.md) · [Audit](SI-X3/audit.md) |
| [SI-X4](SI-X4/SI-X4.png) | Polygraph OOD validation | Preserved source panels | Awaiting review · v01 | Decide on SI promotion; both pooled AUROCs fall below 0.8. | — | [PDF](SI-X4/SI-X4.pdf) · [SVG](SI-X4/SI-X4.svg) · [Caption](SI-X4/caption.md) · [Audit](SI-X4/audit.md) |

## Main-figure drafts from this thread

| Figure / preview | Title | Evidence | Review / version | Next decision | Feedback | Files |
|---|---|---|---|---|---|---|
| [Fig-02](../figure-2-cre-designbench-2026-09-17/figure2_draft.png) | CRE-DesignBench evaluation | Observed simulated-reviewer pilot | Awaiting review · v01 | Review five-panel narrative; simulated reviewers only. Repeat statistic has an audited source discrepancy. | — | [PDF](../figure-2-cre-designbench-2026-09-17/figure2_draft.pdf) · [SVG](../figure-2-cre-designbench-2026-09-17/figure2_draft.svg) · [Caption](../figure-2-cre-designbench-2026-09-17/CAPTION.md) · [Audit](../figure-2-cre-designbench-2026-09-17/AUDIT.md) |
| [Fig-02-alt](../figure-2-cre-designbench-2026-09-17/figure2_framework.png) | CRE-DesignBench evaluation framework | Observed simulated-reviewer pilot | Awaiting review · v01 | Choose this methods schematic or the full Figure 2 layout. | — | [PDF](../figure-2-cre-designbench-2026-09-17/figure2_framework.pdf) · [SVG](../figure-2-cre-designbench-2026-09-17/figure2_framework.svg) · [Caption](../figure-2-cre-designbench-2026-09-17/CAPTION.md) · [Audit](../figure-2-cre-designbench-2026-09-17/AUDIT.md) |

## Rebuild and provenance

**Style proposal:** SI-01 v03 uses the requested figure-style plugin, with unmodified helpers and mplstyle frozen in `style/`. It uses explicit definition spacing, a rectangular colorbar, 8/6 pt typography, and 18 passing style checks. The v03 layout brings b closer to a with square response plots and shifts the heatmap left. Review S1 before applying this profile to the other SI items.

**Repository policy:** PNG, PDF, and SVG files in these two draft folders are ignored. Image links become available after a local rebuild. Scripts, compact evidence, captions, audits, and feedback are tracked. The full SI-09 response corpus and scheduler logs remain in the original HPC snapshot. SI-X4 reuses the already-tracked original Polygraph panels and verifies their hashes. Figure 2 uses `render.py` for a fresh-checkout rebuild; its full source-snapshot audit remains available separately.

PR branch: `figures/si-review-drafts`, based on current `main`; the original drafts used `si-figures` at `6ceb266`. Each SI folder contains its own `build.py` and frozen inputs. The renamed output filenames are used by all 14 builders and the packet assembler.

Run an individual figure builder after a figure edit, then run `python build_packet.py` here to refresh the packet, contact sheet, review table, manifest, and checksums. `rebuild_all.py` redraws all SI figures before assembly. Figure 2 has its own builder in its linked folder.

Verified HPC interpreter: `/home/yang-joon.kim/.conda/envs/gReLu/bin/python`. Some SciPy imports need `LD_LIBRARY_PATH=/home/yang-joon.kim/.conda/envs/gReLu/lib`.

`manifest.json` records panel-level evidence. `file_inventory.csv` records file sizes and SHA-256 checksums. The local-only `filename_changes_2026-09-30.json` maps the 42 old output names to their new names and preserves their unchanged-content hashes. Original source paths and tracking status remain in each audit.

Review feedback is maintained in `review_tracker.csv`; this README is generated from it. Figure revision dates are changed when figure contents change, not when files are renamed.
