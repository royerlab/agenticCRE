# CREsted → DanioDecima cross-oracle scoring (2026-06-12)

`decima_crossval.json` is the only cross-oracle result the project has produced. It is
committed here because it lived in `results/`, which `.gitignore:5` excludes, so it had a
durable footprint of zero bytes.

## Read the caveat before you cite this file

**The experiment is mis-specified. It does not measure cross-oracle agreement.**

The three sequences were designed by CREsted for **`midbrain` at 14 hpf**. The scoring block
evaluates them for **`midbrain hindbrain boundary` at 16 hpf**. Those are different labels and
different timepoints.

The **Zebrahub** Decima checkpoint has no head for `midbrain` at 14 hpf. `midbrain` appears only
at 19 hpf; `midbrain hindbrain boundary` appears at 16, 19, and 24 hpf; `midbrain hindbrain
boundary neural keel` appears at 12 and 14 hpf. The requested pair was unscoreable, so the
scoring substituted the nearest available head.

The head map above is **Zebrahub's, not DanioCell's** — do not transfer it. This file's own
`"model"` field says `DanioDecima (Zebrahub)`, and its `celltype_col` /`timepoint_col` are
`zebrafish_anatomy_ontology_class_fine` / `timepoint`, which is the V2 Zebrahub schema. The
DanioCell checkpoint is a different file on the V3 schema (`identity.super` / `stage.group`).
The two differ measurably: endogenous MHB ceiling 0.203 against 0.328 on the same 14 sequences,
and background sets of 24 against 73 tasks. `CLAUDE.md` labels the Zebrahub path "DanioDecima
Model Checkpoint (Zebrafish)", which is where this conflation starts.

A sequence designed for one cell type that fails to show specificity for a different cell type
at a different timepoint is the expected outcome. Do not read these numbers as evidence that
the two oracles disagree.

## The numbers

| objective | gap (MHB − background) | MHB rank at 16 hpf | MHB global rank |
|---|---|---|---|
| `target` | +0.0028 | 13 / 25 | 129 / 304 |
| `simple_gap` | −0.0061 | 21 / 25 | 208 / 304 |
| `log_gap` | −0.0065 | 19 / 25 | 232 / 304 |

n = 3 sequences, 1 target, no overlap with the 37 CRE-DesignBench items.

Scaffold is legacy chr4/EBFP (`"insertion_site": "default MHB locus (chr4:29480218)"`). Never
compare these absolute values against a PR #218 real-reporter number — the scaffolds differ by
about 10× in absolute T.

The 304 denominator is correct: the checkpoint exposes 304 task heads, which are 304 distinct
(label, timepoint) pairs, not 154 labels × 10 timepoints. The 16 hpf count of 25 matches an
independent count of 16 hpf heads.

## How to run this properly

Choose the target in Decima's head space first, then find CREsted's nearest equivalent. Doing
it in the reverse order produced this mismatch. `midbrain hindbrain boundary` at 16, 19, or
24 hpf is scoreable on both sides.

## Provenance

Produced on branch `crested` (pushed to `origin/crested` on 2026-08-11 at commit `7c17ea6`
after review found it existed on one disk only). Source path in that worktree:
`results/crested_mhb_objectives/decima_crossval.json`, dated 2026-06-12T13:31:57.
