# Adaptive oracle & atlas selection

**Status**: design, not implemented. PR #234 ships the human/mouse path; this is the follow-up.
**Motivating evidence**: `docs/reviews/mammalian-live-evaluation-2026-08-10.md` (runs 1–3).

---

## The observation that prompted this

In run 2, the human-cardiomyocyte agent was *told* by the system prompt to use Borzoi
(`sdk/prompts.py`: "any other celltype … → `mammalian_optimize(model="borzoi")`"). It **overrode
that instruction**, and gave a better reason than the instruction had:

> "Borzoi — **Rejected as primary scorer**. 112 human heart tracks exist, but every one is bulk
> tissue ("heart", "heart LV", "heart RV") — **no cardiomyocyte-vs-fibroblast-vs-endothelial
> separation within heart**. Cannot score the specificity you asked for.
>
> **CATlas — Selected.** Confirmed tracks: `[72] V Cardiomyocyte`, `[73] A Cardiomyocyte`,
> `[189] Fetal V Cardiomyocyte` (target set), plus `[97] Cardiac Fibroblast`,
> `[75] Endothelial Myocardial`, `[54] Macrophage General` (off-target set) — every celltype you
> named is represented at cardiac granularity."

It reached that by calling `mammalian_list_celltypes` four times and reading track vocabularies.
The selection criterion it discovered — *can the model resolve the target **and each named
off-target** to distinct tracks?* — is the right one, and it is not the criterion the prompt
encodes. Run 1, on the same task, followed the prompt and chose Borzoi.

The conclusion is not "the prompt's default is wrong". It is that **a hardcoded default cannot
track a moving field**, and the agent already demonstrates it can do better when it has the data.

## Why it is expensive today

Three obstacles, one of which is the crux.

1. **`MODEL_REGISTRY` is a Python dict** (`tools/grelu_tools.py:61`). Adding an oracle means
   editing code, so the set of candidates is fixed at release time.
2. **The selection rule is prose in the system prompt** — a lookup table (`celltype → borzoi`)
   with no notion of *why*.
3. **Track vocabulary is only available after loading the weights.**
   `self._tasks_df = pd.DataFrame(self._model.data_params["tasks"])` runs *after* `load()`
   (`grelu_tools.py:150`). So asking "can this model separate cardiomyocyte from fibroblast?"
   costs a ~700 MB download **per candidate**.

Obstacle 3 is the crux, and it is an accident of packaging rather than a real constraint:

| | size |
|---|---|
| Borzoi mouse track table (`targets_mouse.txt`, 2,608 rows) | **411 KB** |
| Borzoi mouse weights (`mouse_rep0.ckpt`) | **674 MB** |

**Capability metadata is ~1,600× smaller than the weights.** Separating them turns "download four
models to choose one" into "read four small files, then download one."

---

## Design

### Layer 1 — Capability catalog (`configs/oracles.yaml`)

Declarative, data not code. The fields are chosen to be exactly the axes a selection decision
turns on — including `track_granularity`, the axis run 2 discovered and nothing currently records.

```yaml
oracles:
  borzoi:
    organisms: [human, mouse]
    assemblies: {human: hg38, mouse: mm10}
    input_regime: locus_524kb        # needs genomic flanks
    training_readout: bulk_epigenome # RNA / CAGE / DNase / ChIP
    track_granularity: bulk_tissue   # <- disqualified it for human cardiomyocyte
    n_tracks: {human: 7611, mouse: 2608}
    vocab_artifact: borzoi_tracks_{organism}   # KBs  -> fetch freely
    weight_artifact: borzoi_{organism}         # GBs  -> fetch on permission
    maturity: validated
  catlas:
    organisms: [human]
    input_regime: element_native_200bp
    training_readout: atac_accessibility
    track_granularity: celltype_resolved
    ...
```

### Layer 2 — Cheap capability probe

```
oracle_survey(target, off_targets, organism, regime) -> ranked table
```

Reads **only** the vocab artifacts, so it covers oracles that are not installed. For each
candidate it answers the question that actually decides the choice:

| oracle | target resolvable | off-targets resolvable | distinct tracks | regime match | installed |
|---|---|---|---|---|---|
| catlas | ✅ 4 tracks | ✅ 3/3 | ✅ | ✅ 200 bp | yes |
| borzoi | ✅ 112 tracks | ❌ 0/3 (all bulk heart) | ❌ | ⚠ needs flanks | yes |
| mpra-gosai | ❌ | ❌ | — | ✅ 200 bp | yes |

This is the generalization of the four `list_celltypes` calls run 2 made by hand.

**Prerequisite**: publish vocab artifacts separately from weights. For Borzoi these already exist
upstream (`targets_{human,mouse}.txt`); for gReLU-packaged models the table must be extracted once
and cached as a small CSV.

### Layer 3 — Rubric replaces the lookup table

In `sdk/prompts.py`, in place of `celltype → model`:

1. **Hard gate** — target *and every named off-target* resolve to **distinct** tracks. Failing
   this disqualifies the oracle regardless of how good it otherwise is. (This is what run 2
   applied and the prompt did not.)
2. Input regime matches the design (200 bp insert vs. locus-scale).
3. Training readout matches the intended assay (reporter-in-vector vs. endogenous vs. bulk).
4. Species/assembly coverage — and the assembly must match the design build.
5. `maturity: validated` unless the user opts into experimental.

The agent must **record the rejected candidates and why**. That log is a paper-grade artifact:
it is the evidence the choice was reasoned rather than defaulted, and it is what makes an
adaptive run defensible in Methods.

### Layer 4 — Acquisition behind a permission gate

```
request_artifact(name, reason) ->
    cached            -> {status: "ready", path}
    not cached        -> {status: "needs_permission", size_gb, license, source_url, reason}
```

The orchestrator surfaces the request via `AskUserQuestion`; on approval it calls
`fetch-data --artifact`. Risk tier **HIGH** (network + multi-GB disk).

- Batch requests into one question — permission fatigue defeats the point.
- Headless policy: `AGENTICCRE_AUTO_FETCH=off | <max_gb>`.
- Never auto-fetch anything `maturity: experimental`.

### Layer 5 — Frozen vs adaptive

```
AGENTICCRE_ORACLE_POLICY=frozen     # default for CRE-DesignBench and the paper
AGENTICCRE_ORACLE_POLICY=adaptive   # default interactive
```

**Frozen pins per task-class, not globally**, because no single oracle is right for all of them —
run 2 demonstrated that directly:

```yaml
# configs/oracles.frozen.yaml
task_classes:
  celltype_specific_with_named_off_targets:
    human: catlas          # only human oracle with celltype-resolved tracks
  cell_line_mpra:          # K562 / HepG2 / SK-N-SH
    human: mpra-gosai
  locus_scale_or_no_celltype_resolved_alternative:
    human: borzoi
    mouse: borzoi          # the only mouse oracle at all
  endogenous_expression_readout:
    human: decima
```

Each pin is defensible in one sentence in Methods, which a single global default is not.

**Both policies must stamp the resolved oracle + artifact revision into the MasterReport.** An
adaptive run that does not record what it resolved is unreproducible, and six months later a
figure cannot be regenerated. This is not optional.

---

## Same pattern for atlases

Census is one atlas among several (CATlas, Zebrahub, DanioCell). Atlas choice determines which
cell types are *expressible at all*, so it arguably matters more than oracle choice. The
mechanism is identical: small vocabulary artifact → survey → rubric → permission → fetch.

Live evidence that this is not hypothetical: Census has **438** mouse cardiac muscle cells against
**496,299** human. An agent that could survey atlases might reach for a mouse-specific atlas
instead of accepting a 1,000× thinner basis.

---

## Risks

- **Silent drift.** Adaptive runs that do not stamp their resolution are not comparable to each
  other or to frozen runs. Mitigation: the stamp is mandatory and asserted in the report schema.
- **Wandering into unvalidated models.** Mitigation: `maturity`, gated.
- **Vocab/weight skew.** A cached vocab artifact could describe a different revision than the
  weights eventually fetched. Mitigation: pin both to one revision in the manifest and verify on
  load.
- **The rubric becoming its own stale lookup table.** Mitigation: the hard gate is computed from
  live vocabulary, not asserted in prose. If a new oracle has celltype-resolved tracks, it wins on
  the data without a prompt edit.

## Staging

1. Vocab artifacts + `configs/oracles.yaml` (no behaviour change; catalog only).
2. `oracle_survey` tool + the rubric in the prompt. **Frozen remains the default** — adaptive is
   opt-in until it has been evaluated head-to-head against frozen on CRE-DesignBench.
3. `request_artifact` + permission gate.
4. Atlas survey.

Step 2 is where this should be evaluated: run CRE-DesignBench under both policies and compare.
If adaptive does not beat frozen on task-appropriate model choice, it is not worth the complexity.
