# What the test suite covers, and where

Answers #558. Two environments run this suite and neither runs all of it. This file records
which tests run where, so that contributors do not need to measure it again.

Measured 2026-11-25 at `b24f6bbe`.

## Summary

| | hosted runner (CI) | HPC login node |
|---|---|---|
| environment | ubuntu-latest, plain pip, CPU-only | gReLu conda env |
| collected | 5270, 14 deselected | 5270, 14 deselected |
| passed | 5072 | 5245 |
| failed | 9 | 14 |
| **skipped** | **176** | **11** |
| wall time | about 3 min | 30 min |

165 more tests skip on a runner than on HPC. Eight tests run in neither place, and one whole
module of fourteen tests is counted as a single skip.

### How each number was produced

CI: run `45689697005`, all three Python versions. They agree to the last digit, which
`fail-fast: false` made visible for the first time. The skip list is the 175 `SKIPPED` lines of
the 3.10 job log plus one collection-time skip, and the count reconciles exactly:

```
collecting ... collected 5270 items / 14 deselected / 1 skipped / 5256 selected
= 9 failed, 5072 passed, 176 skipped, 14 deselected in 185.72s (0:03:05)
```

9 + 5072 + 175 = 5256 selected. The 176th skip never enters the selection; see §2.5.

HPC: worktree `agenticCRE-skip-inventory`, `source ./scripts/activate_grelu.sh` then
`./scripts/assert_agenticcre_tree.sh` as its own command, printing
`OK: agenticcre -> .../agenticCRE-skip-inventory/src/agenticcre/__init__.py`. Then:

```
PYTHONPATH=$PWD/vendor/figure-style:$PWD/src MPLBACKEND=Agg TEST_MODE=fast \
  pytest tests/ -m 'not e2e and not slow' -q -rs
14 failed, 5245 passed, 11 skipped, 14 deselected in 1810.82s (0:30:10)
```

### Stability of this inventory

The 175 runtime skips are byte-for-byte the same list as at `16020815`, two merges earlier,
even though the failure count fell from 24 to 9 over those merges. The skip population moves
more slowly than the failure population, so this file keeps its value between refreshes.

## 1. Eight tests run in neither environment

These skip on a runner and skip on HPC. Nothing in the project executes them.

```
tests/integration/test_mammalian_decima_smoke.py::test_mammalian_decima_loader_real_hf_smoke
tests/unit/mammalian/test_mammalian_decima_loader.py::test_real_decima_lightningmodel_has_no_predict_on_seqs
tests/unit/test_daniodecima_checkpoint_dest.py::test_hpc_legacy_default_still_resolves_to_the_epoch_checkpoint
tests/unit/test_harness_comparison_prepare.py::test_both_arm_study_snapshots_assets_and_verifies
tests/unit/test_harness_comparison_prepare.py::test_copied_fasta_mutation_is_detected
tests/unit/test_harness_comparison_prepare.py::test_manifest_mutation_is_detected
tests/unit/test_harness_comparison_prepare.py::test_pinned_cli_content_change_is_detected
tests/test_phase2_tools.py::TestToolRegistry::test_registry_register_all
```

Three causes, and they are not equally benign.

**The two Decima tests need the `gReLu-decima-hf` env**, which neither environment activates.
Running them needs a third runner, not a code change.

**`test_daniodecima_checkpoint_dest` and the four `test_harness_comparison_prepare` tests need
files that are gitignored.** The harness tests name the file in their skip message:

```
gitignored shared runtime asset absent from this checkout:
  <worktree>/data/similarities/celltype_similarity_cosine.csv
```

They would run on a checkout that has the asset. They do not run on the login node because
each worktree is a separate checkout and the asset is not in any of them.

**`test_registry_register_all` is a test that cannot fail.** Filed as #568. Its skip message
on HPC is:

```
Registration failed: 'ToolRegistry' object has no attribute 'tools'
```

The body is a `try` block whose final `except Exception as e: pytest.skip(...)` converts every
failure into a skip, including the assertion failure the test exists to produce. See
`tests/test_phase2_tools.py:560`.

`ToolRegistry` has no public `tools` attribute and never had one. The dictionary is
`self._tools`; the public API is `__len__` or `get_available_tools()`. Registration itself is
healthy — measured in the gReLu env, `register_all_tools()` registers 51 tools. The test has
been asking the wrong object a question it cannot answer, and the trailing `except Exception`
has been hiding the answer.

This is the pattern the project already names: a check whose failure path returns the answer
you were hoping for.

## 2. The 175 CI skips, by cause

Every module that skips at least one test on a hosted runner, with how much of the module goes
silent there.

### A package the runner does not install (124 tests)

| module | skipped / ran | needs |
|---|---|---|
| `tests/unit/test_grelu_stub.py` | 79 / 91 | real gReLU, to compare against the stand-in |
| `tests/unit/test_jaspar_real_api.py` | 17 / 62 | gReLU + pyjaspar |
| `tests/unit/test_custom_models.py` | 14 / 78 | real gReLU; the stub builds no models |
| `tests/unit/test_quick_ood_score.py` | 3 / 5 | polygraph |
| `tests/unit/test_grelu_runtime_contracts.py` | 3 / 18 | installed gReLU evolve |
| `tests/unit/test_ledidi_locus_selection.py` | 3 / 6 | ledidi, and a benchmark seed |
| `tests/test_phase2_tools.py` | 3 / 47 | polygraph (2); the third is §1 |
| `tests/unit/test_tfmodisco_method_label.py` | 2 / 18 | modiscolite |
| `tests/unit/test_grelu_tools_axis_and_disclosure.py` | 2 / 31 | `grelu.utils` |
| `tests/unit/test_grelu_transform_lifecycle.py` | 1 / 5 | installed gReLU evolve |
| `tests/unit/test_polygraph_organism_guard.py` | 1 / 36 | polygraph |
| `tests/unit/test_motif_marker_alias_groups.py` | 1 / 5 | gReLU + pyjaspar |
| `tests/unit/test_extract_genomic_sequences.py` | 1 / 4 | pyfaidx |
| `tests/unit/test_construct_registry.py` | 1 / 25 | pyfaidx |
| `tests/unit/mammalian/test_mammalian_decima_loader.py` | 1 / 34 | decima |
| `tests/integration/test_mammalian_decima_smoke.py` | 1 / 1 | decima |

### Data that is not on the runner's filesystem (34 tests)

| module | skipped / ran | needs |
|---|---|---|
| `tests/unit/test_bench_schema_health.py` | 19 / 28 | the run3 corpus |
| `tests/unit/test_promoter_reference_paths.py` | 7 / 11 | reference genomes |
| `tests/unit/test_harness_comparison_prepare.py` | 4 / 5 | a gitignored similarity matrix |
| `tests/unit/test_handoff_schema_sequence.py` | 2 / 17 | real run3 C2 session artifacts |
| `tests/unit/test_tool_call_outcomes.py` | 1 / 5 | the run3 corpus |
| `tests/unit/test_daniodecima_checkpoint_dest.py` | 1 / 6 | an HPC checkpoint directory |

### A conda env the runner does not have (6 tests)

| module | skipped / ran | needs |
|---|---|---|
| `tests/unit/test_build_provenance.py` | 5 / 7 | an activatable gReLu env |
| `tests/unit/test_tree_resolution_guard.py` | 1 / 8 | an activatable gReLu env |

### A live API (2 tests)

`tests/test_llm_backends.py`, 2 of 33: `TestClaudeBackendIntegration::test_real_chat` and
`TestOpenAIBackendIntegration::test_real_chat`. These should not run in CI.

### 2.5 One module skips at collection, and costs one line

The counts above have 175 runtime skips against a reported 176. The missing one is
`tests/unit/test_ledidi_zero_edits.py`, which calls `importorskip` at module scope:

```python
torch = pytest.importorskip("torch")      # line 46
pytest.importorskip("grelu")              # line 47 — this is the one that fires
pytest.importorskip("ledidi")             # line 48
```

**`grelu` is the trigger**, at line 47. The workflow installs torch explicitly, so line 46
never fires on a runner, and line 47 skips the module before line 48 is reached. So this is not
a separate cause: it is the same absence of gReLU that hides the six `repo_id` tests in §4,
reaching one module earlier and more completely.

The module is skipped during collection, and pytest counts that as **one** skip no matter how
many tests the module holds. This one holds **fourteen**.

**It is invisible to `check_collection`.** That check reads `pytest --collect-only` output and
counts node ids per module. A module skipped at collection emits no node ids, so it cannot be
distinguished from a module that was deleted. The only trace in the whole CI log is a
`black --check` line naming the file.

### What is and is not covered

The fourteen run on HPC, where both packages import — verified directly in the gReLu env:

```
$ python -c "import torch, grelu, ledidi"
torch: present   grelu: present   ledidi: present
```

**The fix that merged in PR #563 is CI-guarded.** That PR changed the scaffold default in
`ledidi_tools.py`, and `test_ledidi_scaffold_default.py` guards it — nine functions, fourteen
cases, no module-scope skip, running on the runner. One of them names the issue directly:

```python
def test_ledidi_edit_no_longer_defaults_its_cargo_to_a_bare_element():
    default = inspect.signature(ledidi_edit).parameters["cargo_seq"].default
    assert default is None, (
        "cargo_seq defaulted to '' here, which is the bare element and the "
        "reason issue #517 saw zero edits at the default"
    )
```

**What goes unguarded on a runner is the older zero-edit suite.** The assertions that
`ledidi_optimize` raises on zero edits, that `allow_zero_edits` is an explicit opt-out, that the
edit penalty is linear rather than squared and small against one edit's worth, and that the MCP
layer flags a zero-edit result — those live only in `test_ledidi_zero_edits.py`. The
CI-running files mention zero edits in docstrings and in one `reason` string, and assert none
of it.

Of the five ledidi test files on `main`, four run on a runner:

| file | functions | module-scope guard | on CI |
|---|---|---|---|
| `test_ledidi_scaffold_default.py` | 9 | none | runs |
| `test_ledidi_default_routing.py` | 7 | none | runs |
| `test_ledidi_restart_starts_differ.py` | 4 | `importorskip("torch")` | runs; CI installs torch |
| `test_ledidi_batch_size_parity.py` | 3 | none | runs |
| `test_ledidi_zero_edits.py` | 14 | `importorskip("grelu")` | **skipped at collection** |

A module-scoped `importorskip` is not wrong. It hides fourteen tests behind one line in the
tally and behind nothing at all in the collection guard. A function-scoped guard, or a
`pytestmark` with a reason, would keep the count honest without making the tests run.

## 3. The 11 HPC skips

| test | reason |
|---|---|
| `test_mammalian_decima_smoke.py::test_mammalian_decima_loader_real_hf_smoke` | needs `gReLu-decima-hf` |
| `test_mammalian_decima_loader.py::test_real_decima_lightningmodel_has_no_predict_on_seqs` | decima only in `gReLu-decima-hf` |
| `test_phase2_tools.py::TestToolRegistry::test_registry_register_all` | see §1 |
| `test_daniodecima_checkpoint_dest.py` (1) | HPC legacy checkpoint directory absent |
| `test_harness_comparison_prepare.py` (4) | gitignored similarity matrix absent |
| `test_handoff_schema_sequence.py:113` | `/usr/bin/python3` has numpy, so the numpy-free arm is not valid here |
| `test_package_version.py:318` | the installed distribution reports version `0.0.0` |
| `test_zebrafish_prompt_checkpoint_awareness.py:399` | `decima_checkpoint` resolves from a config file here, so the unset case cannot be produced |

The last three are HPC-only skips. Each runs on a hosted runner, so the two environments cover
each other for those. They are complementary, not holes.

### Cross-check

A second HPC run, over only the 25 modules of §2 rather than the whole suite, gives
`7 failed, 567 passed, 9 skipped in 2046.89s` (taken at `16020815`; the skip set is unchanged
since). Nine of the eleven skips above fall inside those
25 modules. The two that do not are `test_package_version.py:318` and
`test_zebrafish_prompt_checkpoint_awareness.py:399`, whose modules skip nothing on a runner.
9 + 2 = 11, so the two runs agree.

## 4. What `CORE_MINIMUMS` guards, and what it cannot

`.github/scripts/check_test_coverage.py` holds two checks. `check_collection` asserts a minimum
number of collected tests per listed module and a total. `check_runtime` fails on any skip in a
listed module that `OPTIONAL_CORE_SKIPS` does not sanction.

It lists eleven modules. All eleven run on a hosted runner, and its three sanctioned skips
match the three `test_ledidi_locus_selection` skips measured above exactly.

### It cannot guard a test that skips on CI

The runtime check fails on an unexpected skip. Adding a module that legitimately skips on a
runner turns CI red permanently, so the only way to add one is an `OPTIONAL_CORE_SKIPS` entry —
and that entry silences the guard on exactly the tests the environment cannot run.

So for the 25 modules in §2, `CORE_MINIMUMS` has no useful form. The clearest case:

**The six tests that expose the `repo_id` defect (#553) cannot be guarded by CI at all.**
`tests/unit/test_custom_models.py` skips 14 of 78 on a runner, and those 14 include the six
that fail on HPC with `KeyError: 'repo_id'` at `grelu_tools.py:542`. Adding the module at a
minimum of 64 would pass while the custom-model prediction path stays broken. Adding it at 78
with the 14 exempted would pass for the same reason.

A defect in a gReLU-dependent path cannot be caught by a gate that does not install gReLU.
Either CI installs gReLU, or a second gate runs on HPC, or that path stays unguarded. Those are
the three options; none is free.

### Two listed modules are failing right now

`tests/integration/test_mcp_inventory_stdio.py` and `tests/integration/test_mcp_data_dispatch_stdio.py`
are in `CORE_MINIMUMS` and are among CI's 9 failures. The guard counts cases, not outcomes, so
a failing test still satisfies its minimum. That is the intended design — the guard detects
disappearance, not breakage — but it is worth stating, because a green coverage step next to a
red test step reads as a contradiction otherwise.

### `TOTAL_MINIMUM` no longer bounds anything

`TOTAL_MINIMUM = 2700`, and its comment cites a 2755 baseline from 2026-10-01. CI now selects
**5256**. The suite could lose 2556 tests, nearly half, without that check firing. Raising it
is a judgement call about headroom and belongs to whoever owns the gate.

## 5. Candidates for `CORE_MINIMUMS`

These run fully on a hosted runner, hold an invariant that a merge has already broken once, and
are not listed. Recorded as candidates; this file changes nothing.

| module | collected on CI | the invariant |
|---|---|---|
| `tests/unit/test_de_target_selection.py` | 17, none skipped | DE target selection is explicit and independent of atlas row order. All 15 went red wholesale on 2026-11-25, repaired in PR #560 (#559) |
| `tests/unit/test_prompt_grounding_and_provenance.py` | 28, none skipped | every registered MCP tool appears once in the prompt's server map. Failing now (#553) |
| `tests/unit/test_polygraph_organism_guard.py` | 36, one skipped | the prompt never names a `compute_qc_score` field the tool does not accept. Failing now (#553) |

`test_polygraph_organism_guard.py` skips one test on a runner (polygraph), so it would need one
`OPTIONAL_CORE_SKIPS` entry. The other two skip nothing.

Do not add a minimum to a module that is failing. The entry would record a state that was never
true, and it locks the red in.

By that rule, `test_de_target_selection.py` is the only one ready. It is green on CI since
PR #560, it skips nothing on a runner, and it has already demonstrated the failure mode a
minimum catches. The other two wait on #553.

## 6. What this file does not settle

- Nothing about `test_registry_register_all` any more. It is settled and filed as #568: the
  registry is fine, the test names an attribute that does not exist, and its blanket
  `except Exception` turns the resulting `AttributeError` into a skip.
- Whether the gitignored similarity matrix should be fetchable, which would move five tests out
  of §1.
- Whether `TOTAL_MINIMUM` should be raised, and to what.
- Whether `tests/unit/test_ledidi_zero_edits.py` should guard its imports per function rather
  than per module, so its fourteen tests count as fourteen skips instead of one and become
  visible to `check_collection`.
- Whether CI should install gReLU. That one decision covers the six `repo_id` tests and the
  fourteen in `test_ledidi_zero_edits.py`, and it is the only way either set becomes guardable
  by the gate the project already has.

## Related

- #553 — the environment-independent failures.
- #568 — the registry test that cannot fail, found while writing §1.
- #556, merged as PR #557 — the external plugin checkout that stopped CI for two days.
- #558 — this inventory, and the matrix cancelling itself.
- #559, merged as PR #560 — the 15 `test_de_target_selection` failures.
- PR #562, merged — `fail-fast: false`, which made the three-version comparison possible.
- #517, merged as PR #563 — the ledidi work whose test files §2.5 splits.
