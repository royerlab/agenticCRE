# Human CRE design workflow

Purpose: design or evaluate a human synthetic CRE while keeping the mammalian
track isolated from zebrafish MVP orchestration.

## Step 0 — Clarify the experimental target

Record these before tool calls:

1. Target tissue and/or free-form Census cell type.
2. Desired readout: RNA expression, ATAC accessibility, MPRA activity, or model
   comparison.
3. Element length, defaulting to 200 bp unless the user specifies otherwise.
4. Intended safe-harbor report locus, defaulting to ``AAVS1_human``.
5. Whether known endogenous CREs near a gene should be used as references.

If the user gives only a tissue, list candidate cell types before optimizing.

## Step 1 — Resolve tissue and cell-type labels

Use the mammalian wrappers rather than calling Census directly from workflow
code:

```python
from agenticcre.sdk.tools.mammalian_tools import mammalian_list_celltypes

mammalian_list_celltypes(
    organism="human",
    model="census",
    tissue="heart",
    contains="cardio",
    max_rows=20,
)
```

Proceed only after the target cell type is explicit enough for the chosen model.
Free-form labels are acceptable, but record the Census guidance and cell counts
in the report.

## Step 2 — Select the model

Use ``model-selection-mammalian.md``. Short version:

| Objective | Default model | Notes |
|---|---|---|
| RNA / broad regulatory activity | ``borzoi`` | Requires 524 kb AAVS1 context. |
| Human ATAC accessibility | ``catlas`` | Accessibility does not guarantee expression. |
| K562 / HepG2 / SKNSH MPRA | ``mpra-gosai`` | Native 200 bp input. |
| Human Decima oracle check | ``decima`` | Prediction-only; requires ``gReLu-decima-hf``. |

Do not use CATlas or MPRA-Gosai for mouse. Do not use Decima for optimization in
v1.

## Step 3 — Annotate known CREs near relevant genes

When a gene is part of the request, fetch known-CRE context:

```python
from agenticcre.sdk.tools.mammalian_tools import mammalian_known_cres

mammalian_known_cres(
    gene_symbol="SOX2",
    species="human",
    sources=["encode_screen", "ncbi_rfe"],
    window_kb=100,
)
```

Report the source, cCRE/feature ID, coordinates, biotype, and evidence. Treat
these annotations as biological context or seed/reference candidates, not as
proof that a designed sequence will work.

## Step 4 — Predict or optimize

Prediction:

```python
from agenticcre.sdk.tools.mammalian_tools import mammalian_predict

mammalian_predict(
    sequence="A" * 200,
    organism="human",
    model="mpra-gosai",
    celltypes=["HepG2"],
)
```

Optimization:

```python
from agenticcre.sdk.tools.mammalian_tools import mammalian_optimize

mammalian_optimize(
    target_celltype="HepG2",
    organism="human",
    model="mpra-gosai",
    off_target_celltypes=["K562", "SKNSH"],
    max_iterations=100,
    objective="log_gap",
)
```

For Borzoi, make sure the sequence is already wrapped in a valid 524 kb context.
Phase 4 records AAVS1 construct metadata but does not synthesize the flanks for
you.

## Step 5 — Report wet-lab context

For every human design report:

- organism: human
- assembly: hg38 / GRCh38 as applicable
- default insertion site: ``AAVS1_human``
- model used and why
- target and off-target labels
- known-CRE annotations consulted
- whether Decima-HF was used and which env/checkpoint

## Failure modes

- Bare 200 bp sequence passed to Borzoi.
- User requests a tissue but no cell type; ask or list Census options.
- CATlas accessibility result is over-interpreted as expression.
- Decima-HF requested from ``gReLu`` instead of ``gReLu-decima-hf``.
