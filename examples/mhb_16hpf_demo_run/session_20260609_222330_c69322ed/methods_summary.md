# Methods Summary

The regulatory element design workflow consisted of 124 steps to achieve the goal: "Design synthetic enhancers (cis-regulatory DNA elements) that drive
expression specifically in the zebrafish MIDBRAIN-HINDBRAIN BOUNDARY (MHB), at
the 16 hpf developmental stage.

=== TARGET CONSTRUCT ===
- Locus / insertion site: chr4 MHB_default (the canonical MHB locus,
  GRCz11 chr4:29480218).
- Cargo: EBFP (use the construct registry default; do NOT hardcode a sequence).
- Developmental stage: 16 hpf.

=== FULL PIPELINE — run end-to-end through the master report ===

1. BIOLOGIST DISCOVERY. Delegate to the biologist-agent to do
   endogenous-anchored candidate discovery for MHB @ 16 hpf: marker / DE genes,
   then candidate regions (ATAC peak summits and/or TSS-proximal windows) with
   full provenance. Carry the TOP ~10-12 candidates forward.

2. SAME-SEED MULTI-OBJECTIVE ISM SWEEP. Delegate to the ai-ml-scientist-agent
   to run a same-seed multi-objective ISM sweep in ONE decima_optimize_seeds
   call: hold each seed fixed and vary objective_mode over
   {log_gap, simple, target_only}, for BOTH a random 200 bp seed AND an
   endogenous warm-start seed taken from the top biologist candidate
   (i.e. {random, endogenous} x {log_gap, simple, target_only} = 6 runs),
   at 100 iterations each.

3. UNIFORM COMP-BIOLOGIST RE-SCORE. Delegate to the comp-biologist-agent to
   re-score EVERY sequence at a single fixed MHB@16hpf locus with a UNIFORM
   procedure: the endogenous candidates AND all six ISM designs, so the
   target_mean / background_mean / log_gap are directly comparable across
   sources and objectives. The Pareto front MUST be built from this uniform
   re-score, NEVER from per-run final_score (which is not comparable across
   objectives).

4. MASTER REPORT. The master report MUST present (a) the Pareto front over the
   union of endogenous candidates + ISM designs, and (b) the agent's own ranked
   TOP-3 picks with a one-line rationale each (pick one Pareto-optimal
   high-activity design, then diversify by seed source / objective / Pareto
   position). Write master_report.json + master_report.md as usual.

HARD CONSTRAINTS for this run:
- This is a non-interactive run: do NOT call AskUserQuestion. Proceed with your
  best interpretation and document any assumptions in the reports.
- Use the construct registry for the EBFP cargo and the MHB_default insertion
  site; do not hardcode fluorescent-protein sequences or TSS coordinates.

End your final message with exactly:
DONE — MHB@16hpf demo complete: Pareto front + ranked top-3 in master_report.
" Initial exploration used Agent, record_step, record_step, record_step, record_step, Bash, Bash, Bash, Bash, Bash, Bash, record_step, filter_celltypes, list_celltypes, filter_celltypes, record_step, Bash, predict_activity, predict_activity, predict_activity, predict_activity, predict_activity, predict_activity, Bash, Bash, Bash, Read, Bash, Bash, Read, record_step, predict_activity, predict_activity, predict_activity, predict_activity, predict_activity, predict_activity, predict_activity, predict_activity, predict_activity, predict_activity, predict_activity, Bash, Bash, Read, Bash, Bash, Bash, Bash, Agent, Read, Bash, record_step, filter_celltypes, Bash, record_step, record_step, decima_optimize_seeds, record_step, record_step, decima_optimize_seeds_wait, Bash, Bash, Bash, Bash, Bash, Bash, Bash, Bash, Agent, record_step, Read, Read, record_step, filter_celltypes, record_step, predict_activity, record_step, predict_activity, record_step, record_step, record_step, record_step, record_step, Bash, Write, Read to identify target cell types and establish optimization parameters. Post-design analysis employed jaspar_scan, polygraph_score for biological interpretation. Quality control was performed using decima_predict to verify design specificity.