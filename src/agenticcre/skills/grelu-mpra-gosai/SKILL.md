---
role: ai-ml-scientist-agent
loaded_when: "ai-ml-scientist-agent picks model='grelu-mpra-gosai' for human MPRA design (K562 / HepG2 / SKNSH); replaces deprecated CODA / Malinois"
status: production
spec_anchors:
  - DECISIONS.md D-1 (gReLU is a family; the prefix is required)
  - DECISIONS.md PR-C migration (coda_* aliases dropped; new code uses predict_activity(model="grelu-mpra-gosai"))
---

# grelu-mpra-gosai — SKILL

gReLU's wrapper around the **Gosai et al. 2024 MPRA model** (originally
known as CODA / Malinois). A 200 bp window MPRA-trained predictor for
three human cell lines: **K562 (erythroleukemia), HepG2 (hepatoma),
SKNSH (neuroblastoma)**.

This is the **MPRA-native human predictor** for this project,
replacing the retired standalone CODA / Malinois integration. The old
``coda_*`` MCP tools were dropped in PR-C, and ``coda_tools.py`` was
archived to ``_archive/coda-2026-08/`` on 2026-08-10. Use
``predict_activity(model="grelu-mpra-gosai")``.

Both are trained on the same Gosai et al. 2024 lentiMPRA with the same
three log2FC heads, so this substitutes the **capability**. It does not
reproduce the **numbers**: Malinois is BassetBranched over a 600 bp
receptive field, this is a fine-tuned Enformer. Never relabel a
Malinois score as an mpra-gosai score. To regenerate Malinois numbers,
see ``_archive/coda-2026-08/README.md``.

## Inputs

- **Sequence length:** **200 bp native window** — the model was
  trained directly on 200 bp MPRA elements with no external flanking.
  No construct registry wrapping is required for the model call.
  (Wet-lab construction still uses the construct registry for the
  full vector.)
- **Organism:** human (cell-line-specific; not tissue / primary cell).
- **Cell-type names:** exactly three — ``K562``, ``HepG2``, ``SKNSH``.
  ``list_celltypes(model="grelu-mpra-gosai")`` returns them.

## Outputs

- **3 activity scores** (K562, HepG2, SKNSH).
- **Composite metrics:**
  - ``target_mean`` — score in the target cell line.
  - ``background_mean`` — optimizer uses the maximum over the other two cell lines.
  - ``difference`` — target minus maximum off-target signed log2FC; no extra logarithm.
  - ``most_active_celltype`` — argmax over the 3-vector.
- **Cross-species transfer signal:** the ``_archive/scripts-2026-05/cross-species/`` test
  pipeline maps Gosai cell types to Decima zebrafish equivalents
  (HepG2 → hepatocyte/liver; SKNSH → neural / neural_crest;
  K562 → erythrocyte / hematopoietic). Conserved-TF tables in CLAUDE.md.

Legacy `objective="log_gap"` is a deprecated alias for the same native-output
`difference`; preserve the returned objective provenance rather than calling it
a logarithmic ratio. Zebrafish Decima's `log_gap` is a different objective.

## Default parameters

| Parameter | Default | Notes |
|---|---|---|
| ``max_iterations`` (ISM) | 100 | Same heuristic. |
| ``objective`` | ``difference`` | Native-output target mean minus maximum off-target; no extra logarithm. |
| ``flanking`` | None | 200 bp native window. |
| ``conda env`` | ``gReLu`` | gReLU 1.0.x ships the Gosai model. |
| ``GPU memory`` | ~6 GB forward | Smallest of the three gReLU models — A40 / V100 sufficient. |

## Tool integration

- ``mcp__prediction__predict_activity(model="grelu-mpra-gosai", sequence=..., target_celltype=...)``
- ``mcp__prediction__filter_celltypes(model="grelu-mpra-gosai", ...)``
- ``mcp__prediction__list_celltypes(model="grelu-mpra-gosai")``
- ``mcp__optimization__optimize_sequence(model="grelu-mpra-gosai", ...)``

The deprecated ``coda_predict`` / ``coda_optimize`` aliases were
dropped in PR-C (no one-release shim — they were already deprecated
prior to the role-based refactor). Calls to those names raise
``ImportError`` with a redirect message pointing at the new dispatcher.

## Trade-offs

| When to pick gReLU-MPRA-Gosai | When to pick something else |
|---|---|
| Human MPRA design with K562 / HepG2 / SKNSH readout | Use this — it's MPRA-native at 200 bp. |
| Cross-species transfer test (zebrafish ↔ human) | Use this for the human side; Decima for the zebrafish side. |
| Need tissue-level resolution beyond 3 cell lines | Switch to ``grelu-borzoi`` (broader track set) and accept 524 kb context. |
| Need ATAC accessibility | Switch to ``grelu-catlas`` (human ATAC) or ``grelu-borzoi`` (mixed). |

## Known failure modes

- **Only three cell lines.** Generalization to other human tissues is
  unreliable. The cell line ↔ primary tissue mapping in the cross-
  species transfer pipeline (HepG2 ≈ liver hepatocyte) is approximate;
  do not treat it as authoritative.
- **MPRA training distribution.** The model was trained on
  random-library MPRA constructs; predictions on highly-engineered
  promoters may extrapolate poorly. Polygraph naturalness check
  (comp-biologist Step 4) is the safeguard.
- **Single 200 bp window.** No spatial resolution beyond the input.
  Cooperative effects from flanking sequence are not captured.

## Citation

> Gosai, S.J., Castro, R.I., Fuentes, N., et al. *"Machine-guided
> design of cell-type-targeting cis-regulatory elements."* Nature 634,
> 1211-1220 (2024). gReLU wrapper:
> https://genentech.github.io/gReLU/.

---

> **Anti-recipe disclaimer (M1-domain contract).** MPRA-trained
> predictors generalize within the MPRA distribution; engineered
> promoter design is at the edge of in-distribution. Cross-validate
> with naturalness scoring before committing to wet-lab synthesis.
