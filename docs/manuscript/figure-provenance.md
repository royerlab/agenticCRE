# Figure Provenance

For each figure PDF referenced from the LaTeX manuscript, this file records the source
script, dataset, key parameters, and the producing commit. Update this whenever a
figure PDF in `agenticCRE-manuscript/figures/` is regenerated or replaced.

> **Scope.** This file covers only the *final assembled manuscript composites* (the `Fig_*` PDFs).
> For the broad catalog of *source analysis plots* (where each raw figure lives, committed under
> `analysis/<theme>/`), see [`docs/manuscript-figure-index.md`](../manuscript-figure-index.md).

**Format.** One section per figure. Keep entries dated. If a figure is later replaced,
keep the old entry and add a new dated entry below it (do not delete history).

---

## Fig_agent_overview/Fig_agent_overview.pdf

- **Source.** Built in BioRender. Working file: `figures/Fig_agent_overview/biorender-cartoons/`.
- **Last regenerated.** TBD — predates this provenance file.
- **Producing commit.** TBD.
- **Notes.** Schematic; not script-generated.

## Fig_agent_overview/Fig_hybrid_workflow.pdf

- **Source.** BioRender (in `biorender-cartoons/`).
- **Last regenerated.** TBD.
- **Producing commit.** TBD.

## Fig_agent_architecture/Fig_agent_architecture.pdf

- **Source.** BioRender / vector tool (TBD).
- **Last regenerated.** TBD.
- **Producing commit.** TBD.
- **Notes.** Replaces / complements the README architecture diagram in
  `agenticCRE/README.md`.

---

## Template for new entries

```
## <FigDir>/<FigName>.pdf

- **Source script.** path/to/script.py (or notebook .ipynb)
- **Source data.** absolute path or URL
- **Key parameters.** seed, n_steps, target celltype, objective, etc.
- **Last regenerated.** YYYY-MM-DD
- **Producing commit.** <agenticCRE short SHA> on branch <name>
- **Notes.** anything load-bearing for reproducibility
```
