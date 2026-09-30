# SI-9 — grounding / cell-type resolution audit

Audit date: 2026-09-17. Status: **MIXED DISCUSSION DRAFT** (A: observed file inventory; B–D: wholly synthetic results). Scientific status remains **NEEDS_REDERIVATION**. No scaffold label applies: this evaluation concerns target-label resolution, not sequence activity.

The corpus needed for a defensible figure survives. Publication-grade outcome extraction was **not located in the audited locations**. The current draft therefore makes no finding about which mode performs better.

## Exact sources and availability

`W = /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE/.worktrees/si-brainstorm-2026-09-17`

`S = /hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-headless-grounding`

| Material | Source path | Observed state / use |
|---|---|---|
| Raw final outputs | `S/logs/mammalian_eval_powered/{substring,fetch_all}/{cell}/session_*/final_text.md` | **120 files; 603,690 bytes**. Exactly 15 in each of eight groups. Original files are gitignored and not tracked. All 120 are copied byte-for-byte into this package's `data/raw/`; per-file absolute source path, local path, size and SHA256 are in `data/observed_corpus_manifest.csv`. |
| Evaluation summaries | Four `S/logs/mammalian_eval_powered/*_summary.json` files | Carry trial/status/tool-call/session/cost metadata. They do not provide the missing adjudicated CL extraction. Not used as result evidence. |
| Deterministic scorer | `W/scripts/eval/score_mammalian_resolution.py` | Tracked. Copied to `data/source/`. Supports authoritative `--extractions` JSON, equivalence groups, correct/acceptable CLs, abstention, unresolved counts and Wilson intervals. |
| Ground truth | `W/scripts/e2e-tests/mammalian_resolution_ground_truth.json` | Tracked. Copied. Census version **2025-11-08**. Contains five cells including pilot hepatocyte; the powered corpus contains four, so explicit `--cells` is required. |
| Harness | `W/scripts/e2e-tests/mammalian_resolution_eval.py` | Tracked. Copied as regeneration/protocol evidence. No new model calls were made. |
| Report and caveats | `W/docs/evaluation/mammalian-celltype-resolution-eval.md` | Tracked. Copied. Contains pilot, powered and subsequent equivalence-class sections, which use different target sets and metric definitions. Do not cite the first table by accident. |
| Scorer unit tests | `W/tests/unit/test_resolution_scorer.py` | Tracked. Copied as supporting source; publication-grade extraction is not established by its tests. |
| Validated extraction | Not located in the scoped `S/{logs,docs,scripts,analysis}` search | No filename containing extraction data was found; checked powered-run summary keys as well. This is a scoped absence finding, not a filesystem-wide proof. |
| Existing result panels/generator | No resolution/grounding-specific PDF/PNG/SVG found in `S/logs/mammalian_eval_powered` or `S/analysis`; no dedicated plot generator located in matching tracked paths | This package supplies a new layout generator. It does not silently promote historic tabulated claims. |

The five copied tracked source files have SHA256 provenance in `data/source_provenance.json`. This new draft package is uncommitted; no source branch was changed or committed. Preserving ignored raw material here does not itself commit it.

## What was verified

- Corpus counts were computed from existing files and preserved in `data/observed_inventory.csv`. Panel A reads this CSV, and does not infer successful runs from file presence.
- The retained scorer ran successfully on the copied corpus with the four powered cells explicitly selected. `data/NONPUBLICATION_regex_triage_scores.json` records this diagnostic run. It reports **14 UNRESOLVED outputs**; that count is a property of this extraction algorithm, not an established biological outcome. Those scores are never used by the draft figure.
- The original documentation explicitly calls regex extraction a token-free triage path and asks for adjudicated extraction for publication. This audit did not independently adjudicate the claimed historic false-positive case or any of the 120 texts.
- The 120-row replacement template is indexed by source session and source hash. The exporter rejects its default PENDING rows; no `validated_extractions.json` was generated.
- PNG/PDF/SVG render successfully. The PNG was visually inspected; panel labels and all synthetic markings are visible.

## Scientific decisions before replacement

1. **Define a commitment.** An ATAC-track selection, a list of equivalent Census IDs, a recommendation, and a deferral are distinct events. Store the exact evidence quote and adjudication rationale for each run; do not infer commitment just because a CL ID occurs in prose.
2. **Keep run denominators.** All eight groups contain 15 output files. Preserve `NONE` and `UNRESOLVED` instead of dropping them. A wrong but valid CL must remain a wrong target, including one outside the prelisted candidate set.
3. **Specify label equivalence.** The current ground truth pools three tuft labels into one biological class; AT1 and AT2 remain distinct. The older strict tuft mode-agreement table is not the current equivalent-class metric. Cardiomyocyte acceptable subtypes count as correct but are not automatically equivalent for consistency.
4. **Name the consistency statistic honestly.** The retained scorer includes `NONE` and `UNRESOLVED` as classes in its modal calculation; an all-abstaining group can therefore appear highly consistent. Show abstention alongside consistency, and decide whether a committed-target-only statistic is preferable before using real data. This draft uses invented modal counts solely to explore layout.
5. **Use intervals only for prespecified correctness.** Panel B uses Wilson intervals on invented correct/incorrect counts. Panel D shows descriptive modal fractions without intervals: the winning class is selected from the same outcomes, so the retained scorer's naive Wilson interval on that count is not selection-adjusted and is deliberately not plotted. No significance claim is made here.
6. **Separate extraction uncertainty from agent abstention.** An unresolved extraction does not establish that the agent abstained. Panel C therefore shows both U (unresolved) and W (wrong target) alongside abstentions.

## Replacement workflow

Copy `data/validated_extraction_TEMPLATE.csv` to a new reviewed file and adjudicate all 120 rows. Required fields are documented in `replacement_schema.md`. Keep the original template and synthetic counts.

```bash
python export_validated.py data/validated_extraction_REVIEWED.csv
python data/source/score_mammalian_resolution.py \
  --gt data/source/mammalian_resolution_ground_truth.json \
  --modes substring,fetch_all \
  --cells cardiomyocyte_heart,tuft_small_intestine,beta_cell_pancreas,pneumocyte_lung \
  --extractions data/validated_extractions.json \
  --out data/validated_scores.json
```

Review extraction evidence, ground-truth equivalences, score totals and uncertainty conventions. Author a separate validated-results rendering path and caption, preserving the synthetic brainstorming draft. **Do not remove synthetic labels from this figure or overwrite its counts to make it appear validated.** `build.py` deliberately has no real-data switch and regenerates its explicitly invented input file.

## Draft assets and regeneration

`SI-09.{pdf,png,svg}` are gallery-friendly aliases of `draft_synthetic_results.{pdf,png,svg}`. All result panels carry **SYNTHETIC PLACEHOLDER — NOT EVIDENCE** inside the panel; the full layout says **DISCUSSION DRAFT** and **SYNTHETIC RESULTS**. `data/synthetic_placeholder_counts.csv` contains deterministic invented counts, distinct from the old powered table. The source manifest and observation CSV are separately named and never blended with those counts.

```bash
/home/yang-joon.kim/.conda/envs/gReLu/bin/python build.py
```

Dependencies: Python, NumPy, Matplotlib. Regeneration is local, CPU-only and independent of the original worktree, network and model APIs.
