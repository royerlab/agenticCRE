# Archived Scripts (May 2026)

**Status:** archived, not part of active development. Preserved for reference and reproducibility of past results.

## What's here

Snapshots of 13 `scripts/` subdirectories that were dormant (last touched 1+ months before 2026-05-19) and whose work has either been merged via past PRs or superseded by newer approaches.

**Categorization principle:** dirs are tagged by what they *encoded* (the decision or methodology), not what they *called* internally. See `scripts/README.md` for the same principle applied to active dirs.

| Subdir | Role intent | Last touched | Work shipped via | Description |
|---|---|---|---|---|
| `auto-design/` | ai-ml-scientist | 2026-04-10 | PRs #42, #52, #72, #74, #82 | AutoDesign V3-V9 — autonomous ML pipeline tuning (LLM-driven experiment loop). V8 record `log_spec=2.184`. V9 parked (didn't beat V8). |
| `benchmark/` | ai-ml-scientist | 2026-04-10 | PR #82 | ISM→AdaLead optimizer benchmark (negative result). |
| `consolidation/` | infrastructure | 2026-03-11 | PRs #40, #84 | One-off scripts for the 2026-04-14 consolidation pass (path fixes, CI cleanup). |
| `cross-species/` | biologist | 2026-03-10 | Early exploration | Cross-species transfer hypothesis (zebrafish/human/mouse). |
| `cross_locus/` | biologist | 2026-04-01 | PR #80 | "Where to insert" decision — chr4 vs pIGLET14a/24b. Sequences diverge to ~54% identity; always optimize at intended insertion site. |
| `demo/` | infrastructure | 2026-03-10 | PRs #6, #8, #34, #39 | Conference demo video generation (used `agenticcre demo` CLI). |
| `experiments/` | infrastructure | 2026-03-10 | Various early PRs | Early exploration scripts (agent-test-V6, muscle-enhancer-test, eye-enhancer). |
| `peak_seeds/` | biologist | 2026-03-27 | PR #75 | "What seeds" decision — ATAC peaks as ISM starting points (negative result: ATAC specificity ≠ Decima expression specificity). |
| `polygraph/` | comp-biologist | 2026-04-14 | PRs #83, #88 | Polygraph OOD analysis for designed CRE sequences. **Note:** `polygraph/reference.py` in SDK now points at `_archive/scripts-2026-05/polygraph/build_reference_set.py` to regenerate reference sets. |
| `reasoning_tests/` | infrastructure | 2026-02-26 | PR #17 | Early reasoning-parser tests during agent loop development. |
| `reproduce/` | ai-ml-scientist | 2026-02-26 | PRs #15, #16 | ML pipeline reproduction of the baseline's adaxial_cell + MHB directed evolution. The EBFP cargo sequence canonicalised in the construct registry was lifted from `reproduce/reproduce_adaxial_cell.py`. |
| `seed_exploration/` | ai-ml-scientist | 2026-04-14 | PRs #18, #73, #87 | Seed-strategy methodology — Pareto seed exploration and multi-objective ISM sweep. |
| `sequence_length/` | ai-ml-scientist | 2026-03-08 | PRs #29, #32, #41 | Length-effect ML experiment — concatenation length vs log-gap comparison. |

`cns_v1_tissue/` (the 14th candidate from the 2026-05-19 audit) was excluded from this archive because its content was already `.gitignore`d at the time. It remains on disk as a local-only working area and is not tracked.

## How to revive an archived subdir

If you need to resume work on one of these:

```bash
git mv _archive/scripts-2026-05/<subdir> scripts/<subdir>
# Then update any external references (search the repo):
grep -rln "_archive/scripts-2026-05/<subdir>" src/ tests/ docs/
```

The three live code references (as of 2026-05-19 archive):
- `src/agenticcre/polygraph/reference.py` — docstrings + error messages pointing at `_archive/scripts-2026-05/polygraph/build_reference_set.py`
- `src/agenticcre/skills/grelu-mpra-gosai/SKILL.md` — references `_archive/scripts-2026-05/cross-species/` test
- `tests/unit/test_construct_registry.py` — comment referencing `_archive/scripts-2026-05/reproduce/reproduce_adaxial_cell.py`

These were updated automatically when the archive happened. If you revive a subdir, also update or remove the `_archive/scripts-2026-05/` prefix in those references.

## What's still active

See `scripts/README.md` for the up-to-date map of active script subdirectories grouped by sub-agent role.
