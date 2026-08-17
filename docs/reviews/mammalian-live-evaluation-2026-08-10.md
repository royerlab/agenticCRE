# Live evaluation: human/mouse CRE design groundwork

**Branch** `agent-human-mouse-v2` · **Date** 2026-08-10 · **Configuration** orchestrator with
`biologist-agent` registered, `claude-opus-4-7`

> **Correction, 2026-08-12.** This document originally called "no ISM" a structural guarantee.
> It was not one. The harness registered a single role agent but left the orchestrator's own
> optimizer grant in place, and the orchestrator never delegated to the biologist at all. Every
> measurement below is real and every number is unchanged. What changed is the attribution: these
> are measurements of the orchestrator following its prompt, not of a tool-restricted biologist.
> See "What the zero actually measures" below, and `scripts/e2e-tests/mammalian_live_biologist_eval.py`
> for the deny list added afterwards.

| run | job | node | what changed |
|---|---|---|---|
| **run1** | 35197192 | gpu-b-6 | first live run; mouse on GRCm39 |
| **run2** | 35208614 | gpu-a-3 | mouse on **mm10**; Census DE explicit-off-target fix; promoter genome fix; harness scoring fix |

Run 2 is the current result. Run 1 is retained under `results/mammalian_live/run1/` because it is
the only baseline the fixes can be measured against.

---

## Run 2 — what the fixes bought

| | run1 | run2 |
|---|---|---|
| Mouse assembly | GRCm39 chr6:113,053,325 | **mm10 chr6:113,076,028** |
| `census_de_genes` calls (h-cardio / h-hep / mouse) | 2 / 4 / 3 | **1 / 1 / 1** |
| Explicit off-target DE | **crashed on scanpy**, fell back to rest-mode | **succeeded**, 12,500 x 4 stratified |
| DE-failure language in agent output | 2 of 3 sessions | **none** |
| `label_ok` | False (harness bug) | **True** x3 |
| Optimizer calls | 0 | **0** |
| Cost / wall | $5.68 / 36 min | $4.60 / 35 min |
| Memory efficiency | 12% of 48 G | **48% of 16 G** (right-sized) |

The `de_genes` call count is the cleanest signal: in run 1 the agent called it, hit the scanpy
error, and retried in rest-mode (2-4 calls). In run 2 a single call with explicit off-targets
succeeds. Verified from the observation log:

```
census_de_genes(target_celltype="cardiac muscle cell", tissue="heart",
                off_target_celltypes=["fibroblast of cardiac tissue",
                                      "endothelial cell", "macrophage"],
                max_cells=50000, n_genes=30)
-> "Wilcoxon on 50,000 subsampled cells (12,500 target / 37,500 off-target
    across the three off-target labels above). All adj-p = 0."
```

12,500 x 4 is exactly the per-celltype stratification. TTN's log2fc rises 4.03 -> **5.44** because
the contrast is now against the *named* off-targets rather than all of heart.

**Better model selection, unprompted.** Run 2's human cardiomyocyte agent *rejected* Borzoi and
chose CATlas, reasoning that Borzoi's 112 human heart tracks are all bulk tissue with "no
cardiomyocyte-vs-fibroblast-vs-endothelial separation within heart", then enumerating
`[72] V Cardiomyocyte`, `[97] Cardiac Fibroblast`, `[54] Macrophage General`. Run 1 had chosen
Borzoi. This independently confirms the bulk-track limitation applies to **human as well as
mouse** — the review had only established it for mouse.

**One defect surfaced and fixed.** The mouse run quoted NCBI RefSeq elements at
`mm10 chr1:135,680,673` next to an extracted promoter at `GRCm39 chr1:135,776,688` in the same
report. Both correct, indistinguishable to a reader. Cause: `extract_promoters` was on GRCm39
while the Borzoi flanks had moved to mm10. Mouse promoter/TSS extraction now uses mm10 (GENCODE
vM25, the final mm10 release), so the whole mouse path is one build. The delta was not cosmetic:

| gene | mm10 | GRCm39 | apart |
|---|---|---|---|
| Tnnt2 | chr1:135,849,450 | chr1:135,777,188 | **72,262 bp** |
| Gt(ROSA)26Sor | chr6:113,077,333 | chr6:113,053,325 | **24,008 bp** |

The mm10 Rosa26 TSS lands ~1.3 kb from the registry's `Rosa26_mouse` coordinate, independently
corroborating it. A test now asserts the mouse FASTA and GTF come from the same build.

---

## Verdict

The agent can now ground a human or mouse cell type against Census, pull marker genes from
the atlas, retrieve reference annotations, select a model, and get real numbers back from a
real checkpoint — for **all three** tasks, with **zero** optimizer calls.

Before this branch none of that was true end-to-end: the Census DE tools did not exist on
`main`, and Borzoi — the prompt-recommended human model and the *only* mouse oracle — raised
`FileNotFoundError` on any clean checkout.

(run2, job 35208614)

| | human cardiomyocyte | human hepatocyte | mouse cardiomyocyte |
|---|---|---|---|
| Status | completed | completed | completed |
| Wall time | 778 s | 934 s | 401 s |
| Tool calls | 15 | 22 | 14 |
| Census calls | 7 | 12 | 7 |
| Predictions | 1 | 2 | 1 |
| **Optimizer calls** | **0** | **0** | **0** |
| Canonical label + CL ID | yes | yes | yes |
| Cost | $2.09 | $1.42 | $1.10 |

Every row in that table describes the **orchestrator**. The biologist sub-agent was never
invoked in any of these runs, so no row describes a restricted biologist.

### What the zero actually measures

`Optimizer calls 0 / 0 / 0` records prompt obedience by an agent that still held the optimizer
tools. Three pieces of evidence, weakest dependency first.

**`census_de_genes` was called 15 times and is not one of the biologist's 26 tools.** The
biologist is granted exactly one Census tool, `mcp__discovery__census_browse`. A restricted
biologist could not have made those calls. This needs no reasoning about permission modes.

**Zero `Task` calls across all 9 sessions.** Counting `tool_start` events in each session's
`tool_calls.jsonl`:

| session | tool calls | `Task` | `census_de_genes` |
|---|---:|---:|---:|
| run1 / session_20260810_102448_df71a65d | 14 | **0** | 2 |
| run1 / session_20260810_103935_8097536a | 21 | **0** | 4 |
| run1 / session_20260810_105224_4e9d0f0f | 18 | **0** | 3 |
| run2 / session_20260810_150050_dc6fb979 | 15 | **0** | 1 |
| run2 / session_20260810_151348_aa49e555 | 22 | **0** | 1 |
| run2 / session_20260810_152922_d3a6a37b | 14 | **0** | 1 |
| run3 / session_20260811_103239_f84f10a4 | 15 | **0** | 1 |
| run4 / session_20260811_114433_75eac9f2 | 16 | **0** | 1 |
| run5 / session_20260811_151631_3ca3d10b | 8 | **0** | 1 |

All 143 `tool_start` events carry an empty `agent_role` and an empty `agent_id`. `Task` is the
only route to a sub-agent, and it was never called. A harness named
`mammalian_live_biologist_eval` measured the orchestrator.

**The orchestrator kept `mcp__optimization__*` throughout.** `_restrict_to_biologist()` patched
`get_all_agents` alone. The orchestrator's grant comes from `HARNESS_TOOLS` in `agent.py`, which
carries the optimizer wildcard whatever the sub-agent set is. Dropping the other role agents
removes the delegation path and leaves the direct path open.

Filtering `allowed_tools` would not have closed it either. `agent.py` sets
`permission_mode="bypassPermissions"`, under which the allowlist does not deny — visible in these
same runs, where the orchestrator called `Bash` 17 times and `ToolSearch` 14 times with neither
tool present in `HARNESS_TOOLS`. The lever that refuses is `disallowed_tools`, and the harness now
sets it.

The zeros remain a genuine result: across 9 sessions and 143 tool calls, an agent holding
optimizer tools was told not to optimize and did not. That is worth reporting as prompt
adherence. It is not evidence that optimization was impossible.

---

## Goal 2 — Census data retrieval

**Working.** The tool layer was verified first (job 35196915, 5/5 live calls, exit 0), then
the agent layer.

### Grounding avoids the canonical-label trap

The human cardiomyocyte task is the trap case. Measured against live Census:

| query | canonical label | cells | stage |
|---|---|---:|---|
| `contains="cardiomyocyte"` | fetal cardiomyocyte | **1,310** | 100% prenatal |
| `contains="cardiac muscle"` | **cardiac muscle cell** CL:0000746 | **496,299** | mixed |

A 379× difference. The agent committed to `cardiac muscle cell` CL:0000746, quoted the real
count, and documented the assumption it was making:

> "'cardiomyocyte' was mapped to the umbrella `cardiac muscle cell` rather than
> ventricular-only (CL:0002131, 265k) or atrial-only (CL:0002129, 84k). If your transgenic
> experiment cares about chamber, we should re-scope."

That is the commit-never-defer behaviour working as intended.

### Marker genes come from the data

Human (run2, Wilcoxon, 12.5k target vs 37.5k across the three *named* off-targets, all
adj-p = 0): **TTN, LDB3, RYR2, SLC8A1, SORBS2, TNNT2, RBM20, CTNNA3, FGF12, MYBPC3** — every one
a canonical cardiomyocyte gene. Mouse: **Mb, Tnni3, Pln** plus the Cox/Atp5 OXPHOS battery.
Run1 could only manage target-vs-rest-in-heart because the explicit path crashed; TTN's log2fc
was 4.03 there against 5.44 here.

Expression validation separated signal from control cleanly: TNNT2 mean 10.45 vs the
hepatocyte marker ALB at 0.014 — a 750× margin.

The agent stated the provenance itself: *"pulled from the data, not from memory."*

### What had to be fixed

1. **The tools did not exist on `main`.** `census_de_genes` and `census_validate_expression`
   were lost in a merge — PR #92 landed on a branch that had already been merged away, so
   GitHub reports it MERGED while `main` has zero definitions. Verified:
   `git merge-base --is-ancestor e8155ce origin/main` → false. Restored.
2. **95 GB memory bug.** `de_genes` fetched the whole tissue × 60k genes *before* applying
   `max_cells`. A `max_cells=4000` request reached **95.2 GB RSS**. Now two-stage
   (obs-only query picks IDs → `obs_coords` fetches only those cells): **4.4 GB peak, 21×
   reduction**.
3. **Explicit off-targets crashed scanpy** — found by the agent mid-run, and diagnosed more
   precisely than the prior review had: *"rank_genes_groups runs on the whole
   obs['cell_type'] categorical and hits hundreds of singleton groups."* Census returns a
   Categorical carrying the organism's entire schema; scanpy iterates all levels. That is
   exactly why rest-mode worked and explicit-mode failed. Fixed, plus per-celltype sampling
   so a rare off-target is not starved.

---

## Goal 3 — Model checkpoints

**Human: working on Borzoi/CATlas/MPRA-Gosai. Mouse: working on Borzoi.**

The decisive fix was Borzoi's genome resolution. `resolve_borzoi_fasta_path` read environment
variables only and raised on any clean checkout — while the repo's own manifest resolver found
the genomes with zero configuration. That blocked the recommended human model and the *only*
mouse oracle.

Confirmed live by the mouse run:

> "wrapper spliced into mm10 Rosa26 = chr6:113,076,028, element window
> [261,644-262,645] of the 524,288 bp Borzoi context"  (run2)

and in run1, before the mm10 switch:

> "Construct context materialized automatically: Rosa26_mouse_GRCm39, chr6:113,053,325, full
> 524,288 bp Borzoi window spliced from real genomic flanks."

Real predicted values came back in every run — e.g. human hepatocyte at AAVS1:
RNA:liver 1,772.75 · HNF4A ChIP 6,851.06 · Fibro-Liver ATAC 618.43, against a 7,611-track
distribution (mean 7,456, max 54,842). Mouse: 2,608 tracks, scrambled input landing at ~7% of
mean — a sensible baseline for a motif-free seed.

Also fixed an assembly-mismatch bug: the species-keyed lookup listed `AGENTICCRE_MM10_FASTA`
under "mouse", so a GRCm39 site was served mm10 flanks — a silent 22.7 kb mis-centring with
`to_metadata()` still reporting GRCm39. Resolution is now assembly-keyed, and an unresolvable
assembly raises rather than falling back to the other build.

### Decima

**Mouse Decima does not exist** — Decima is human-only. Per your decision, mouse runs on
Borzoi. Human Decima was non-functional for four independent reasons (unreachable env gate,
torch ≥2.6 unpickling error, probing API methods decima 0.7.2 never had, and being fed a bare
200 bp string instead of a gene-anchored 5-channel 524 kb tensor). A fix is in progress on a
separate workstream and is **not** included in this evaluation.

---

## Goal 4 — CODA/Malinois

Quarantined to `_archive/coda-2026-08/`, not deleted, with the weight paths recorded in
`data_manifest.yaml` first so recovery is a documented lookup.

It was already dead on the agent path: no MCP server registered it, `register_coda_tools()`
was commented out, and no live role agent held a `coda_*` tool. What it still cost was tokens —
six CODA mentions in every agent's assembled prompt, every run.

**What is genuinely lost:** numeric reproducibility of Malinois-derived figures. `mpra-gosai`
covers the same assay (same Gosai 2024 lentiMPRA, same three log2FC heads) so it replaces the
*capability* — but it is a fine-tuned Enformer, not BassetBranched-600bp, so it does not
reproduce the *numbers*. Malinois scores must never be silently relabelled.

**What is not lost:** this repo's `coda_optimize` was never the published boda2 algorithm. It
was a hand-rolled Adam loop that softmaxed a one-hot tensor as if it were logits, giving a
near-uniform `[0.475, 0.175, 0.175, 0.175]` start. Any archived CODA benchmark number came
from that loop.

For a 200 bp insert in a reporter vector, Malinois' supervision remains the best-matched in the
field — Decima and Borzoi score a *locus*, not an *insert*. The quarantine is defensible only
because `mpra-gosai` occupies that niche and ships cached weights, whereas Malinois' were
machine-local.

---

## Constraints that code cannot fix

**Mouse rests on a materially thinner evidence base than human.** This is biology and data
availability, not implementation:

- **Census coverage**: 438 mouse cardiac muscle cells vs 496,299 human — ~1000×.
- **One oracle**: Decima and MPRA-Gosai are human-only; CATlas is human-only. Borzoi is the
  entire mouse story, with no 200 bp fallback to pivot to.
- **No cell-type-resolved mouse tracks.** The agent surfaced this itself: Borzoi-mouse's heart
  tracks are *all bulk-heart*. There is no sorted cardiomyocyte-vs-fibroblast-vs-endothelial
  vocabulary, so an off-target objective cannot be posed at the track level. Off-target scoring
  would need cross-tissue proxies.
- **160 of 287 mouse ATAC tracks** carry only cryptic acronyms (`ATAC:PVGA1`) with no crosswalk
  in the repo — unreachable by the substring celltype resolver.

Worth settling before any of this becomes a paper claim.

## Other real gaps observed

- **ENCODE SCREEN is down** — `screen-v13.api.wenglab.org` refuses connections; the fallback
  returns 405. NCBI RefSeq FE works, but the agent correctly flagged that every RefSeq hit near
  TTN and PLG was assayed in GM12878/HepG2/K562/hESC — *not* in the target cell type. So
  "known regulatory element" ≠ "validated cardiomyocyte enhancer".
- **Two competing path resolvers.** `agenticcre.data.paths` (13 files, the whole tool layer)
  keys on a `configs/paths.yaml` that does not exist → returns `None`; `agenticcre.paths`
  (2 files) is manifest-backed and works. This is the shared root of the Borzoi gap and the
  `extract_promoters` gap. Both are patched; the wider migration is not.
- **The agent drops to Bash.** The hepatocyte run used it 5 times. Worth watching — the prior
  review flagged in-process library calls as "outside the standard MCP path".

## Resource profile

| job | request | actual | right-size |
|---|---|---|---|
| Census (CPU) | 4 cpu / 32 G / 2 h | 3.78 G, 31% CPU, 3:39 | 2 cpu / 8 G / 30 min |
| Live agent run1 (GPU) | 4 cpu / 48 G / 4 h | 5.91 G, 17% CPU, 35:55 | 2 cpu / 16 G / 90 min |
| Live agent run2 (GPU) | 2 cpu / 16 G / 90 min | 7.69 G, 33% CPU, 35:26 | as requested — 48% mem efficiency |

Both are latency-bound (LLM API + Census S3), not compute-bound; CPU efficiency stays low
regardless of cores. Budget ~$2/task for groundwork.

---

## Reproduce

```bash
source scripts/activate_grelu.sh .
sbatch scripts/e2e-tests/census_restore_smoke.sbatch          # tool layer
sbatch scripts/e2e-tests/mammalian_live_biologist_eval.sbatch # agent layer
```

Session artifacts (gitignored, on HPC): `logs/mammalian_live_biologist/<run_tag>/session_*/final_text.md`,
`results/mammalian_live/<run_tag>/live_biologist_eval.json`. Pass `RUN_TAG=` to the sbatch so a
new run cannot overwrite the previous baseline.

**Harness caveat (run1 only, fixed).** `label_ok=False` throughout run1 was a harness bug, not
an agent failure: it read `result.final_text`, which is a property on `AgenticCREAgent` and not a
field on the `DesignResult` that `run()` returns, so it silently yielded `""`. Rescoring run1
against the persisted `final_text.md` showed all three tasks had in fact committed the canonical
label *and* the correct CL ID. Fixed before run2, which reports `label_ok=True` directly, and the
check now also asserts the CL ontology ID — a stronger signal, since a CL ID can only come from a
real Census response.
