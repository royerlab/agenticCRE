# CODA / Malinois — archived 2026-08-10

Quarantined, not deleted. Everything needed to bring it back is recorded here.

## What was archived

| Original path | Lines |
|---|---:|
| `src/agenticcre/tools/coda_tools.py` | 604 |
| `src/agenticcre/sdk/tools/coda_tools.py` | 445 |
| `tests/unit/test_coda_tools.py` | 417 |
| test fixtures | 50 |

## Why

It was already dead on the agent path, and had been since 2026-04-23:

- **No MCP server registered it.** `prediction_server.py` and `optimization_server.py`
  register 8 and 13 tools respectively; none is a `coda_*` tool.
- **`register_coda_tools()` was never called** — it is commented out of
  `register_all_tools()` in `sdk/tools/registry.py`.
- **No live role agent held a CODA tool.** Verified at runtime: `biologist-agent`,
  `ai-ml-scientist-agent` and `comp-biologist-agent` return zero `coda_*` entries.
  The `coda_*` names remaining in `sdk_agents.py` belong to the *retired*
  specialists (`get_design_specialist`, `get_analysis_specialist`,
  `get_validation_specialist`), which `get_all_agents()` does not return.

What it *did* still cost was tokens: each of the three live agents carried six
CODA mentions in its assembled system prompt on every run.

## Restoring it

The weights were never deleted and are now recorded in the manifest:

```python
from agenticcre import paths
paths.resolve("coda_malinois_artifact")  # the 51.7 MB tarball
paths.resolve("coda_boda2_repo")         # the boda2 checkout it imports
```

```bash
export CODA_ARTIFACT_PATH="$(python -c 'from agenticcre import paths; print(paths.resolve("coda_malinois_artifact"))')"
export BODA_PATH="$(python -c 'from agenticcre import paths; print(paths.resolve("coda_boda2_repo"))')"
export PYTHONPATH="${BODA_PATH}:${PYTHONPATH}"

git show <this-commit>~1:src/agenticcre/tools/coda_tools.py > src/agenticcre/tools/coda_tools.py
git show <this-commit>~1:src/agenticcre/sdk/tools/coda_tools.py > src/agenticcre/sdk/tools/coda_tools.py
```

Then re-enable `register_coda_tools()` in `sdk/tools/registry.py`.

With those two variables set, `CODATools.predict_activity()` loads and returns real
predictions — this was confirmed during the 2026-08 audit, contradicting an earlier
claim that the weights no longer existed.

## What is lost, honestly

**1. Numeric reproducibility of Malinois-derived figures.**
`grelu_optimize(model='mpra-gosai')` covers the same assay — the *same* Gosai et al.
2024 lentiMPRA, the *same* three log2FC heads (K562 / HepG2 / SK-N-SH). But
Malinois is BassetBranched over a 600 bp receptive field, while mpra-gosai is a
fine-tuned Enformer (230 M params, val Pearson 0.8911). It substitutes the
**capability**, not the **numbers**. Previously published Malinois scores cannot be
regenerated from mpra-gosai and must never be silently relabelled.

**2. Nothing else.** In particular, this repo's `coda_optimize` was *not* the boda2
design algorithm as published. It was a hand-rolled Adam loop that softmaxed a
one-hot tensor as if it were logits, giving a near-uniform `[0.475, 0.175, 0.175,
0.175]` starting distribution instead of a one-hot relaxation, and omitting
InstanceNorm logit normalization, straight-through/Gumbel sampling, and the cosine
LR schedule. Four docstrings claimed FastSeqProp; the code did not implement it.
Equivalent optimizers already exist in-repo (`zebrafish_decima_tools.py`: SA, SHC,
AdaLead, FastSeqProp; plus `ledidi_optimize`).

If archived CODA benchmark numbers exist anywhere, they were produced by that
mis-initialised loop and should be treated with suspicion independently of this
archival.

## Why Decima/Borzoi do not simply supersede it

For a 200 bp synthetic element in a reporter vector, Malinois' supervision is the
best-matched in the field — it was trained on exactly that construct geometry.

| | Malinois / CODA | Decima | Borzoi |
|---|---|---|---|
| Receptive field | **600 bp** (200 bp element + vector flanks) | 524,288 bp | 524,288 bp |
| Needs genomic context | **No** | Yes, gene-anchored | Yes |
| Trained readout | lentiMPRA log2FC of an insert **in a vector** | endogenous scRNA pseudobulk at the native locus | bulk RNA / CAGE / epigenome |
| Cell types | 3 immortalized lines | 8,856 pseudobulks | 7,611 human + 2,608 mouse tracks |
| Species | human only | human only | human + mouse |
| Designed-sequence validation | 77,157-element MPRA + in vivo (Gosai et al., *Nature* 634:1211-1220, 2024) | none reported | none reported |

Decima and Borzoi score a *locus*; Malinois scores an *insert*. The reason this
archival is nonetheless correct for AgenticCRE is that `mpra-gosai` already occupies
the insert-scoring niche, is wired into the agent, and ships cached weights —
whereas Malinois' weights were machine-local and unreachable from a fresh clone.

## References

- Adversarial review: the mammalian agent adversarial review (not in this repository; see docs/README.md)
- Gosai et al., "Machine-guided design of cell-type-targeting cis-regulatory
  elements", *Nature* 634:1211-1220 (2024)
- Upstream boda2: https://github.com/sjgosai/boda2
