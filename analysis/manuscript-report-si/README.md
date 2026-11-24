# Multicolor Enhancer Workbench report figure

This discussion draft follows the *pax2a* and *rbm24a* tabs in the original HTML export. The prompts, scatter coordinates, recommended sequences, individual heatmaps and per-task FASTA all come from the embedded report JSON. The SHA-256 of the reviewed HTML is `5a245a9546dccf2869ee687574f8af2a9de2d356ffa6e524a3fecca445a1b949`. Its data are stamped 2026-10-06 and reference `4ec15c73`. The underlying all-head predictions are archived in [the gene-panel dataset](https://github.com/royerlab/zebrafish-gene-panel-design/blob/8a833b75926c418b8dbceccbfa8d5013f795b7ae/enhancer-design/predictions/all_heads_daniocell.csv).

From this directory, use the local Matplotlib environment and the Avenir Light font installed on the cluster.

```bash
~/.conda/envs/litemind_env/bin/python render_report.py \
  '/hpc/projects/data.science/yangjoon.kim/misc/agent-claude-artifact/Multicolor Enhancer Workbench (1).html' \
  --output outputs
```

The main PDF and PNG show the task recommendations under the endogenous-baseline comparison. The PDF’s FASTA filenames refer to the corresponding files in the output directory. The eight-page atlas retains the workbench’s within-task row order and shows cell types by name for each of the eight exported sequences. The proposed manuscript legend is in [caption.md](caption.md).
