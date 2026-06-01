# CREsted ISE — specificity objectives (simple_gap / log_gap)

> **STATUS: OPTIONAL · PHASE 2 · ISOLATED** — extends the gated CREsted oracle on the `crested`
> branch. No change to default behavior or to `main`. See `crested-oracle-integration.md`.

- **Date:** 2026-06-01
- **Branch:** `crested`
- **Builds on:** the validated CREsted design path (`crested.tl.design.in_silico_evolution`, commit `a5b8745`).

## 1. Motivation

The first GPU design run (target-only ISE for `hpf14:Midbrain`) raised target accessibility ~1046× but
the sequence ranked only **108/639** for the target — the top classes were broadly-open early/extra-embryonic
ones (`hpf4:YSL/EVL/DEL`). CREsted's default optimizer maximizes the **target logit only**, so it converges
to a generically-accessible sequence, not a *specific* one. This mirrors the project's Decima lesson:
max-target ≠ specific; you need a **gap (specificity) objective**. This spec adds two as options.

## 2. The extension hook (verified, crested 1.8.1)

`crested.tl.design.in_silico_evolution(..., enhancer_optimizer=EnhancerOptimizer(optimize_func))`, where:

```python
optimize_func(mutated_predictions, original_prediction, target, **kwargs) -> int
#             ndarray (n_mutants, n_classes)  ndarray (n_classes,)  int|np.ndarray
```

returns the **row index of the winning mutant** for that ISE round. `in_silico_evolution(**kwargs)`
**forwards `kwargs` to `get_best`** → to `optimize_func`, so off-target indices pass straight through.
The ISE loop, random seeding, mutation batching, and `n_sequences`/`n_mutations` machinery are untouched.

## 3. Objectives (decisions D-1, D-2)

Both operate per candidate mutant row of `mutated_predictions`; `original_prediction` is unused (greedy
selection over single-mutation neighbours == max absolute gap each round). `T = mean over target columns`,
`B = mean over off-target columns`.

- **`simple_gap`** = `T − B`
- **`log_gap`**   = `log(T + eps) − log(B + eps)`  (eps = 1e-6)

Each returns `int(np.argmax(score_per_mutant))`.

- **D-1 off-target default = all other classes** — `off_target_idx` defaults to every class index except the
  target(s). An explicit `off_target_celltypes` list overrides (tighter specificity).
- **D-2 log_gap uses mean off** (not worst-case max) — `B = mean(off)`. So `log_gap` differs from
  `simple_gap` only by the log transform.
- `target` may be a single class index (current `design()` resolves one) or a list → `T = mean` over them.
  The target column(s) are always excluded from the off-target set.

Out of scope: the wider Decima objective zoo (`min_gap`, `bent_*`, `hybrid_ratio`, `two_phase`, …) — only
these two, plus the existing `"target"` default.

## 4. Components

**New** `src/agenticcre/oracles/crested_objectives.py` — pure NumPy, no crested/Keras import:
```python
def _scores(mutated_predictions, target, off_target_idx): ...   # -> (T_vec, B_vec) per mutant
def simple_gap(mutated_predictions, original_prediction, target, off_target_idx=None, **_) -> int
def log_gap(mutated_predictions, original_prediction, target, off_target_idx=None, eps=1e-6, **_) -> int
OPTIMIZERS = {"simple_gap": simple_gap, "log_gap": log_gap}
```
When `off_target_idx is None`, the function falls back to "all columns except target" using
`mutated_predictions.shape[1]`.

**Modified** `src/agenticcre/oracles/crested.py` — `CREstedLoader.design()` signature gains
`objective: str = "target"` and `off_target_celltypes: Optional[Sequence[str|int]] = None`:
- `objective == "target"` → unchanged (default CREsted optimizer).
- `objective in OPTIMIZERS` → resolve target index, resolve `off_target_idx` (explicit list via
  `class_index`, else all-other), build `EnhancerOptimizer(OPTIMIZERS[objective])`, and call
  `in_silico_evolution(..., enhancer_optimizer=eo, off_target_idx=off_idx)`.
- unknown objective → `ValueError` listing valid options.

**Modified** `src/agenticcre/sdk/tools/crested_tools.py` — `crested_design()` gains `objective` +
`off_target_celltypes`; threads them to `loader.design`; echoes `objective` in the result dict; schema
adds `objective` (enum `target|simple_gap|log_gap`, default `target`) + `off_target_celltypes`.

**Modified** `src/agenticcre/mcp/crested_server.py` — `crested_design` MCP schema mirrors the new params.

**Modified** `scripts/crested/crested_cli.py` — `design` subcommand gains `--objective` and
`--off-target-celltypes` (nargs="*").

**Modified** `src/agenticcre/skills/crested/SKILL.md` — note the specificity objectives + the rank-108
result that motivates them.

## 5. Testing

`tests/unit/crested/test_crested_objectives.py` (pure, no GPU/crested):
- Hand-built `(3, 4)` `mutated_predictions` where the **highest-target** mutant is **not** the most specific.
  Assert `simple_gap` and `log_gap` both pick the specific mutant (and that a naive target-argmax would
  pick a different one) — proving the objective changes the selection.
- `off_target_idx=None` falls back to all-other-columns and excludes the target column.
- Multi-target (`target=[0,1]`) averages the target columns.
- `log_gap` handles near-zero predictions without error (eps).

`tests/unit/crested/test_crested_loader.py` (extend): with the fake crested module, assert
`design(objective="simple_gap")` passes an `enhancer_optimizer` and `off_target_idx` to
`in_silico_evolution`, and `design(objective="bogus")` raises `ValueError`.

`tests/unit/crested/test_crested_tools.py` / `test_crested_cli.py`: assert the new params thread through
and the schema/parser expose them.

Existing 17 tests must stay green (`objective="target"` default preserves current behavior).

## 6. Sorted commit plan

| # | Commit | Contents |
|---|--------|----------|
| O1 | `feat(crested): simple_gap/log_gap ISE objectives` | `crested_objectives.py` + `test_crested_objectives.py` (pure-numpy, TDD). |
| O2 | `feat(crested): wire objective into CREstedLoader.design` | `crested.py` design() params + EnhancerOptimizer wiring; extend `test_crested_loader.py`. |
| O3 | `feat(crested): expose objective in tools + MCP + CLI` | `crested_tools.py` (+schema), `crested_server.py` schema, `crested_cli.py` flags; extend tool/cli tests. |
| O4 | `docs(crested): note specificity objectives in SKILL` | `SKILL.md` update. |

## 7. Validation (manual, post-merge)

Re-run the MHB design with `objective="log_gap"` (and `simple_gap`) on GPU; expect the designed sequence's
**target rank** to improve markedly from 108/639 toward the top, at some cost to absolute target accessibility
— the specificity/strength trade-off your Decima objective work documents. (Recorded as the next GPU run; not
part of the code change.)
