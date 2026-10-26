# Mouse CRE design workflow

Purpose: design or evaluate a mouse synthetic CRE using the mammalian wrappers
without touching zebrafish orchestration code.

## Step 0 — Clarify the target

Record:

1. Target tissue and/or free-form Census cell type.
2. Desired readout, usually Borzoi RNA/regulatory activity for v1.
3. Element length, defaulting to 200 bp.
4. Intended safe-harbor report locus, defaulting to ``Rosa26_mouse``.
5. Gene context for known-CRE lookup, if applicable.

## Step 1 — Resolve tissue and cell-type labels

```python
from agenticcre.sdk.tools.mammalian_tools import mammalian_list_celltypes

mammalian_list_celltypes(
    organism="mouse",
    model="census",
    tissue="heart",
    contains="cardio",
    max_rows=20,
)
```

Use Census labels as free-form strings, matching the human workflow. Do not add
Cell Ontology indirection in v1.

## Step 2 — Select the model

For mouse v1, use ``borzoi``. CATlas, MPRA-Gosai, and human Decima are not mouse
models in AgenticCRE.

| Request | Model |
|---|---|
| Mouse RNA / regulatory activity | ``borzoi`` |
| Mouse ATAC-only specificity | ``borzoi`` with ATAC-track filtering when available |
| Mouse Decima | out of scope |
| Mouse MPRA-Gosai / CATlas | unsupported |

## Step 3 — Annotate known CREs near genes

```python
from agenticcre.sdk.tools.mammalian_tools import mammalian_known_cres

mammalian_known_cres(
    gene_symbol="Nkx2-5",
    species="mouse",
    sources=["encode_screen", "ncbi_rfe"],
    window_kb=100,
)
```

Use annotations as context/reference only. They do not replace model prediction
or off-target checks.

One mouse result holds TWO builds: ENCODE SCREEN serves mouse on mm10 only, and
NCBI RefSeq Functional Elements exist only on GRCm39. Each record names its own
build in `assembly`, `assemblies` lists the builds present, and the top-level
`assembly` is null when the records span builds. Pass the build named on the
record to ``extract_genomic_sequences``. One build for the whole set reads real
DNA from the wrong locus instead of raising.

## Step 4 — Predict or optimize with Borzoi

```python
from agenticcre.sdk.tools.mammalian_tools import mammalian_optimize

mammalian_optimize(
    target_celltype="cardiomyocyte",
    organism="mouse",
    model="borzoi",
    start_sequence="A" * 524288,
    max_iterations=100,
    objective="log_gap",
)
```

Borzoi requires a 524 kb context sequence. ``Rosa26_mouse`` metadata is reported
through the construct registry, but Phase 4 does not synthesize the full flanked
sequence.

## Step 5 — Report wet-lab context

For every mouse design report:

- organism: mouse
- assembly: named next to every coordinate, and per record for known-CRE
  rows (mm10 for ENCODE SCREEN, GRCm39 for NCBI RefSeq)
- default insertion site: ``Rosa26_mouse``
- model: Borzoi
- target/off-target labels
- known-CRE annotations consulted
- warning that mouse Decima is not part of v1

## Failure modes

- Accidentally routing mouse to human-only CATlas, MPRA-Gosai, or Decima.
- Passing bare 200 bp sequence to Borzoi.
- Treating Census tissue-level labels as model track labels without checking
  ``mammalian_list_celltypes(model="borzoi")``.
