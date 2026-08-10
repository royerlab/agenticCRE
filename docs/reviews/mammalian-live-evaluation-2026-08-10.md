# Live evaluation: human/mouse CRE design groundwork

**Branch** `agent-human-mouse-v2` · **Date** 2026-08-10 · **Job** 35197192 (gpu-b-6, RTX A6000)
**Configuration** orchestrator + `biologist-agent` only, no ISM/optimization, `claude-opus-4-7`

---

## Verdict

The agent can now ground a human or mouse cell type against Census, pull marker genes from
the atlas, retrieve reference annotations, select a model, and get real numbers back from a
real checkpoint — for **all three** tasks, with **zero** optimizer calls.

Before this branch none of that was true end-to-end: the Census DE tools did not exist on
`main`, and Borzoi — the prompt-recommended human model and the *only* mouse oracle — raised
`FileNotFoundError` on any clean checkout.

| | human cardiomyocyte | human hepatocyte | mouse cardiomyocyte |
|---|---|---|---|
| Status | completed | completed | completed |
| Wall time | 887 s | 769 s | 493 s |
| Tool calls | 14 | 21 | 18 |
| Census calls | 7 | 6 | 8 |
| Predictions | 1 | 2 | 3 |
| **Optimizer calls** | **0** | **0** | **0** |
| Canonical label committed | yes | yes | yes |
| CL ontology IDs quoted | 6 | 8 | 6 |
| Cost | $2.04 | $2.13 | $1.51 |

"No ISM" is structural, not prompt-obedience: only `biologist-agent` is registered, and its
26 tools contain no optimizer. `ai-ml-scientist-agent` is never passed to the SDK.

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

Human (Wilcoxon, 25k target vs 25k rest-in-heart, all adj-p = 0):
**TTN, LDB3, RYR2, SLC8A1, SORBS2, TNNT2, RBM20, CTNNA3, FGF12, MYBPC3** — every one a
canonical cardiomyocyte gene. Mouse: **Mb, Tnni3, Pln** plus the Cox/Atp5 OXPHOS battery.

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
| Live agent (GPU) | 4 cpu / 48 G / 4 h | 5.91 G, 17% CPU, 35:55 | 2 cpu / 16 G / 90 min |

Both are latency-bound (LLM API + Census S3), not compute-bound; CPU efficiency stays low
regardless of cores. Budget ~$2/task for groundwork.

---

## Reproduce

```bash
source scripts/activate_grelu.sh .
sbatch scripts/e2e-tests/census_restore_smoke.sbatch          # tool layer
sbatch scripts/e2e-tests/mammalian_live_biologist_eval.sbatch # agent layer
```

Session artifacts (gitignored, on HPC): `logs/mammalian_live_biologist/session_*/final_text.md`,
`results/mammalian_live/live_biologist_eval.json`.

**Harness caveat.** The `label_ok=False` in the raw JSON is a harness bug, not an agent
failure: it read `result.final_text`, which is a property on `AgenticCREAgent` and not a field
on the `DesignResult` that `run()` returns, so it silently yielded `""`. Rescoring against the
persisted `final_text.md` shows all three tasks committed the canonical label *and* the correct
CL ID. Fixed for future runs, and the check now also asserts the CL ontology ID — a stronger
signal, since a CL ID can only come from a real Census response.
