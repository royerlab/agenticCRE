> Archived 2026-12, dated 2025-11-19. The `checkpoint_paths` dict it describes no longer exists; the package resolves the checkpoint through `DECIMA_CHECKPOINT_DIR`, `configs/paths.yaml` and the fetch-data cache.

# Checkpoint naming: "Human_Decima_0" is a zebrafish model

The checkpoint file name contains "Human_Decima_0", but the model predicts
**zebrafish** regulatory activity. Designs made with it are for zebrafish, not human.

## Why the name says "human"

The name records the training route, not the output organism. Decima was
pretrained on human data, then fine-tuned on a zebrafish single-cell atlas.
"0" is the replicate number.

## Evidence that the model is a zebrafish model

- The training data has zebrafish developmental stages: `10hpf`, `12hpf`, `14hpf`,
  `16hpf`, `19hpf`, `24hpf`, `2dpf`, `3dpf`, `5dpf`, `10dpf`.
- The task column is named `zebrafish_anatomy_ontology_class_fine`.
- All 304 tasks are zebrafish tissues at zebrafish stages. `data/decima_all_tasks.csv`
  lists them.

## What `organism='human'` means in the older scripts

In the older design scripts, `organism='human'` only selects the checkpoint.
Both `'human'` and `'zebrafish'` map to the same checkpoint file, so the value does
not change which model loads. A comment in the script states this.

## Practical consequences

- Validate designs in zebrafish embryos. A model fine-tuned on zebrafish does not
  support a claim about human cells.
- To design for human, use a checkpoint trained on human data.
- Name the checkpoint in every figure and report. This repository uses two
  zebrafish checkpoints, and the table in `CLAUDE.md` shows how to tell them apart.

## Related files

- `data/decima_all_tasks.csv`: the task mapping.
- `src/agenticcre/tools/grelu_tools.py`: the checkpoint selection code.
