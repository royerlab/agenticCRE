# Figure 2 — CRE-DesignBench evaluation draft

Two editable drafts built from the observed V2 Claude-managed simulated-reviewer experiment. All plotted results are derived from saved grading sheets; there are no synthetic outcome values.

- [Main Figure 2 — PNG](figure2_draft.png), [PDF](figure2_draft.pdf), [editable SVG](figure2_draft.svg)
- [Evaluation framework — PNG](figure2_framework.png), [PDF](figure2_framework.pdf), [editable SVG](figure2_framework.svg)
- [Draft caption](CAPTION.md)
- [Evidence and limitations](AUDIT.md)
- [Derived statistics](derived/summary.json)

The main draft explains the evaluation procedure, displays the 15 criterion distributions and agreement, shows how the two n/a categories affect a run's score, and walks through one evidence-scope judgment. The framework-only alternative is a simpler methods schematic for discussing the main-figure layout.

These are **simulated reviewer results**, not human expert ratings or an accuracy benchmark against an adjudicated answer key. A high Yes rate and high agreement are different properties, and neither alone establishes biological correctness.

## Files and provenance

The draft lives in the existing SI drafting worktree, now on PR branch `figures/si-review-drafts`, under `analysis/figure-2-cre-designbench-2026-09-17/`.

The requested evaluation worktree was located at `agenticCRE-simulated-eval`, branch `eval/simulated-reviewer-panel`, revision `2818dbd4f9215f1907fefe485b2c39df91ca25c4`. The reviewed run4 trace export came from `agenticCRE-cre-designbench`, branch `designbench-rail-13rows`, revision `260a73bc8bf65fed11023a57a66c288175e13ee5`.

`data/` freezes the 340 initial grading sheets, 24 repeat sheets, 34 rendered trace packets, committed marks and summary, rubric, personas, audits, reviewer feedback, run4 trace export, and checkpoint head vocabulary. `source_code/` preserves the grading brief, workflow, and original analysis code. `sources_manifest.json` records all 422 source paths, byte counts, SHA-256 hashes, and tracking status. Original inputs from the other session remain untouched.

## Rebuild from the repository

```bash
/home/yang-joon.kim/.conda/envs/gReLu/bin/python render.py
```

`render.py` uses committed grading and plotting tables, verifies their hashes, recomputes initial-round category distributions, agreement and run scores, and checks the C3 excerpt before rendering both layouts. Generated PNG/PDF/SVG files are ignored. Full execution traces, raw reviewer sheets and rendered trace packets remain local on HPC; they are not required for this rendering route. The repeat-reading summary remains a frozen audit output with the documented discrepancy, not a newly rescored result.

## Full source-snapshot audit (original HPC worktree)

```bash
/home/yang-joon.kim/.conda/envs/gReLu/bin/python build.py
```

The following full audit requires the original local snapshot, including the ignored `data/raw/` and `data/runs-run4.json`. Run from any directory. Uses only the frozen local inputs and requires NumPy, pandas, and Matplotlib. It verifies source hashes, reconstructs marks from the raw sheets, checks them against the committed CSV, reproduces the initial-round statistics, writes `derived/`, and renders both figures as PDF, PNG, and SVG. PDF text is embedded as TrueType; SVG text remains editable.

`freeze_sources.py` documents the original copy operation. It is not needed to rebuild and should not be rerun against a moving session unless intentionally creating a new source snapshot.

## Discussion points

1. Whether Figure 2 should lead with the complete pilot (main draft) or only the evaluation framework (second draft).
2. Whether scoring an in-scope but untriggered item as failure matches the eventual benchmark objective. Panel d exposes this choice without calling either score biological accuracy.
3. Which rubric items need revision before collecting human ratings, particularly motif interpretation and scope of verification.

The repeat-reading summary has a specific unresolved source discrepancy for R3; see the audit. The figure reports the repeat sample size but does not use the disputed percentage as a result.
