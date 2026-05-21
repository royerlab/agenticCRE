# Mammalian model-selection guide

Use this guide when choosing among the mammalian v1 models.

## Decision tree

1. **Organism is mouse** → use ``borzoi``.
2. **Organism is human and readout is ATAC/accessibility** → use ``catlas``.
3. **Organism is human and readout is K562/HepG2/SKNSH MPRA** → use
   ``mpra-gosai``.
4. **Organism is human and readout is broad RNA/regulatory activity** → use
   ``borzoi``.
5. **User explicitly requests human Decima** → use ``decima`` for prediction
   only, in ``gReLu-decima-hf``. Do not optimize with Decima in v1.

## Model table

| Model | Organism | Native task | Input | Optimize? | Notes |
|---|---|---|---|---|---|
| ``borzoi`` | human, mouse | RNA / ATAC / CAGE / ChIP / DNase tracks | 524 kb context | yes | Default broad mammalian model. |
| ``catlas`` | human | ATAC accessibility | short-window gReLU model | yes | Accessibility-specific; not expression. |
| ``mpra-gosai`` | human | K562 / HepG2 / SKNSH MPRA | 200 bp | yes | Best for native MPRA cell-line readout. |
| ``decima`` | human | Decima-HF oracle | model-native Decima window | prediction only | Requires ``gReLu-decima-hf``. |

## Practical routing examples

- "Design a human hepatocyte enhancer for HepG2 MPRA" → ``mpra-gosai``.
- "Design a human cardiomyocyte enhancer for expression" → ``borzoi`` with
  cardiomyocyte/RNA track discovery.
- "Design a human ATAC-open enhancer in T cells" → ``catlas`` first, then audit
  with Borzoi if expression is important.
- "Design a mouse cardiomyocyte CRE" → ``borzoi`` with ``Rosa26_mouse`` context
  reporting.
- "Run Decima on a human sequence" → ``decima`` prediction in
  ``gReLu-decima-hf``; no optimization.

## Off-target guidance

- Keep off-target comparisons within a meaningful readout family.
- Avoid RNA-vs-ATAC aggregate comparisons unless explicitly normalized and
  justified.
- For MPRA-Gosai, off-targets are the other two cell lines.
- For Borzoi, discover exact model tracks using ``mammalian_list_celltypes``
  with ``model="borzoi"`` before optimizing.

## Environment guidance

- ``borzoi``, ``catlas``, and ``mpra-gosai`` use the default ``gReLu`` env.
- ``decima`` uses ``gReLu-decima-hf`` only.
- On the HPC, set ``LD_LIBRARY_PATH`` to put ``${CONDA_PREFIX}/lib`` first before
  importing gReLU/SciPy/PyTorch.

## Out-of-scope for v1

- Mouse Decima.
- ENCODE-rE2G enhancer-gene predictions.
- Cell Ontology routing.
- Automatic Borzoi 524 kb flank synthesis in the Phase 4 SDK wrapper.
