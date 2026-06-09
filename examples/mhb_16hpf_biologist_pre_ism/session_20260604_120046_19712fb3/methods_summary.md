# Methods Summary

The regulatory element design workflow consisted of 47 steps to achieve the goal: "Design a synthetic enhancer (one cis-regulatory DNA element) that
drives expression specifically in the zebrafish MIDBRAIN-HINDBRAIN BOUNDARY
(MHB), at the 16 hpf developmental stage.

=== SCOPE OF THIS RUN: pre-ISM, BIOLOGIST DISCOVERY ONLY ===

I only want to see the BIOLOGIST discovery phase right now. Concretely:

1. Delegate to the biologist-agent to do endogenous-anchored candidate
   discovery for this target (MHB @ 16 hpf): identify the marker / DE genes
   for the cell type, then draw 10-20 candidate regions from ATAC peak summits
   and/or TSS-proximal windows of those marker genes, with full provenance.
   Have it write biologist_report.json as usual.
2. Read biologist_report.json and give me a concise summary of (a) the DE /
   marker genes it anchored on and (b) the candidate regions / peaks it chose
   and why, then STOP.

HARD CONSTRAINTS for this run:
- Do NOT delegate to the ai-ml-scientist-agent or the comp-biologist-agent.
- Do NOT run ANY optimization / ISM tool (optimize_sequence, decima_optimize,
  decima_optimize_seeds, similarity_optimize, multi_init_optimize, ledidi_*,
  grelu_optimize, mammalian_optimize).
- Do NOT call ANY model-prediction tool (predict_activity, decima_predict,
  grelu_predict, mammalian_predict, filter_celltypes). This run is on a CPU
  node with NO GPU. The biologist's job here is endogenous-anchored discovery,
  not model scoring.
- This is a non-interactive run: do NOT call AskUserQuestion. Proceed with your
  best interpretation of the request and document any assumptions, limitations,
  or substitutions in biologist_report.json `notes`.

End your final message with exactly:
STOPPING — pre-ISM biologist discovery complete.
" Initial exploration used Agent, record_step, record_step, record_step, record_step, record_step, record_step, record_step, Bash, Bash, Bash, Read, Read, record_step, record_step, Bash, record_step, record_step, record_step, record_step, record_step, record_step, Write, Bash, Bash, Write, Bash, Bash, Bash, Bash, Read, Read to identify target cell types and establish optimization parameters.