# What changed since the August 4 SI plan

Audit date: 2026-09-17. The new drafting branch starts at `si-figures` commit `6ceb266`. Each figure folder provides the detailed source audit; this summary records changes that affect the discussion. Real data below means recorded computational outputs, except where coordinate overlaps or code inventories are specifically named.

| Item | Current evidence and draft | Remaining limit |
|---|---|---|
| SI-1 | Committed 80-run final-round prediction table; four settings across 20 matched seeds. Six real/analytic panels. | This replaces the claim with a three-mode/four-setting comparison, not the lost nine-objective benchmark. Legacy scaffold. |
| SI-2 | Two surviving sequence-length studies provide complete cell-type profiles; selected 200-bp designs are replotted. | Selected designs are unmatched; bent_mean_gap inversion is not reconstructed. |
| SI-3 | Five methods × five starts on the real reporter; the August 24 corrected Ledidi data supersede the August 20 prose. | Neither strict total-compute matching nor a universal ISM-win claim is supported. Mixed GPUs preclude method wallclock rankings. |
| SI-4 | Real coordinate overlaps and all 14 endogenous candidate predictions survive, with source scripts and sequences frozen. | Draft is an MHB worked example. Original overlay mixed loci and log-gap pseudocounts; the draft uses direct T/B values on one scaffold. |
| SI-5 | All three picks join scored rows; 146 source paths currently exist. Within-locus Pareto panels and raw-hit-derived motifs are reproducible. | The old Fig. 1b numbers still require reconciliation to a named design. Different loci cannot support a shared ranking. |
| SI-6 | Both checkpoint scatters replot from the 280-row table. The original pooled correlations reproduce. | DanioCell has a positive pooled association; 1/14 within-tissue tests is nominally significant and 0/14 after BH correction. |
| SI-7 | Corrected source table and existing generator replace the obsolete three-axis scorer summary: oracle 9/10 and behavior 5/5. | Some axes are constant by construction or unmeasured; the draft distinguishes these. |
| SI-8 | Recovered the newer committed reproducibility tables and 300 selected-axis decisions. Sonnet: 146/150 modal decisions, 12/15 perfectly repeated combinations, 26/30 all-five-matching runs. Opus: 150/150, 15/15, 30/30. | Three prompts, plan-only, zero recorded tool calls. Consistency is not accuracy; no sequence-distance panel. |
| SI-9 | All 120 raw texts survive and are frozen. The draft shows real inventory plus clearly labelled synthetic correctness, abstention and consistency panels. | No saved authoritative extraction found; current synonym rules also differ from the historical table. Reviewed extraction template is required before a real-results figure. |
| SI-Table 1 | Static decorator/factory audit confirms 60 unique registered tool names in six source factories. | This is a named historical source snapshot, not runtime validation of every newer branch. |
| Cross-locus | All 48 endpoint sequences and 144 transfer predictions survive. Mean MHB pairwise sequence identity independently reproduces at 53.90%; four historical panel files preserved. | Transfer log-gap is not full-profile expression correlation. Chr4 runs are historical reuse, not matched total compute. |
| Harness ablation | Pilot CSV rows resolved to the full_exec3 pair despite duplicate run IDs; endpoint values checked against preserved trajectory. Real preliminary draft. | N=1; harness endpoint harvested after timeout, no final report, faithfulness unscorable. Cannot establish a general harness effect. |
| Real-scaffold temporal | Tracked 30-row data supports three leads × ten DanioCell bins; standalone replot. | No biological validation or selection endorsement. Historical Polygraph/QC contamination is excluded, not repaired. |
| Polygraph validation | Original four-panel composite preserved; pooled AUROCs are 0.7644 and 0.7503. | Both fail the stated 0.8 criterion. Full curve replot requires score arrays or the original reference-dependent scoring run. |

The August status categories should not be copied forward unchanged. A rendered discussion figure also does not mean that its original manuscript claim is fully supported. In several cases the draft deliberately narrows the claim to the surviving evidence.
