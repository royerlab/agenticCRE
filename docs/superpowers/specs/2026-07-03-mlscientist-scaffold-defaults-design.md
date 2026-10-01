# Historical design (corrected 2026-10-01)

Implementation uses `legacy_scaffold=True`, not `scaffold="legacy"`. The EBFP
cargo default is a sentinel for the realistic scaffold; non-default cargo removes
minP with a warning. The historical 30 bp leader below belongs to another vector
lineage; current minP-to-ATG spacer is `GCAAAC`. See
[verified provenance and TSS limits](../../construct-provenance.md).

# AI/ML Research Scientist — realistic-scaffold, pIGLET14a-default ISM

> **Corrections before you read this.** This document ships because
> `src/agenticcre/skills/ai-ml-scientist/SKILL.md` cites it as the authority for the scaffold
> defaults that skill applies. It is the only document under `docs/superpowers/` in the public
> release; the rest were internal working records. It is a design specification, so read it for
> the defaults it sets and not as a measurement. Any absolute target or background value it
> quotes for the legacy chr4 locus is a legacy-scaffold value and is not comparable to a
> pIGLET14a reporter value; see [`docs/limitations.md` section 4](../../limitations.md).


**Date:** 2026-07-03
**Branch/worktree:** `mlscientist-scaffold-defaults` @ `agenticCRE-mlscientist-scaffold`
**Status:** approved (user pre-approved implementation on spec completion)

## Motivation

The zebrafish DanioDecima ISM pipeline models a synthetic enhancer by **overwriting a
reference gene's TSS** with `element + cargo(EBFP)` at the **chr4 `MHB_default`** locus
(`zebrafish_decima_tools.py:253`, `get_tools_instance` default `tss_location=("4", 29480218)`).
That does not match the reporter constructs actually built and injected. The real V2
reporter plasmids (Biohub `Design synthetic reporter plasmids/V2 plasmids/*.dna`,
parsed 2026-07-03) are:

```
[ 200bp synthetic enhancer ] → [ mouse β-globin minimal promoter · 129bp ] → [ 5'UTR leader · 30bp ]
        → [ mNeonGreen · 711bp ] → [ SV40 polyA · ~135bp ]
   backbone: Tol2 transposon arms + attB (φC31 integrase → pIGLET attP landing sites)
```

Two consequences of the mismatch, both confirmed empirically:
- The MHB→pIGLET cross-locus run (array `34658342`) showed MHB-default activity does **not**
  transfer to the real integration site (T 10.36 → ~3.1). Optimizing at the wrong locus, with
  no core promoter and the wrong reporter, produces predictions that don't reflect the assay.
- The model has **no minimal promoter at all** — it treats the enhancer's own 5′ end as the TSS.

**Goal:** make the AI/ML-scientist's default ISM model the *actual* reporter cassette —
enhancer upstream of a β-globin minimal promoter driving mNeonGreen at pIGLET14a — so Decima
predictions correspond to what gets injected. This changes only tool/registry **defaults**
(the ai-ml-scientist SKILL is a stub and hardcodes none of these), so the agent inherits the
new behavior automatically.

## Non-goals

- Mammalian / Borzoi path (`borzoi_context.py`, AAVS1/Rosa26) is **unchanged**. The new
  `minimal_promoters` registry is written generically so mammalian can adopt it later.
- No change to objective functions, seed strategy, or the agent's orchestration flow.
- Not re-deriving enhancers; this is about the scaffold/context the enhancer is scored in.

## Current vs. real (what changes)

| Aspect | Real reporter | Current ISM model | Change |
|---|---|---|---|
| Locus | pIGLET14a (chr14:32826253, φC31 attP) | chr4 `MHB_default` TSS | default → **pIGLET14a** |
| Enhancer | 200 bp synthetic (variable) | 200 bp element (variable) | unchanged (only-mutated region) |
| Core promoter | mouse **β-globin minP (129 bp)** = TSS | none | **add** minP upstream of transcript |
| Reporter ORF | mNeonGreen (711 bp) | EBFP (717 bp) | default cargo → **mNeonGreen** |
| polyA | SV40 polyA | SV40 polyA (optional) | included by default |
| Placement | enhancer *upstream of* promoter | enhancer *at* the TSS | **Option A** (below) |

## Design

### Scaffold placement (Option A — promoter-anchored)

Within the 524,288 bp Decima window (`tss_offset = 163840`), anchor the **TSS at the
β-globin minP → transcript boundary**:

```
window: [ genomic 5' flank ][ enhancer ][ β-globin minP ] | TSS=tss_offset | [ leader ][ mNeonGreen ][ SV40 polyA ][ genomic 3' flank ]
                             └───── upstream (U) ─────────┘                  └──────────── transcript body (D) ──────────────┘
        mask = 1 over the entire synthetic insert  [tss_offset - len(U) , tss_offset + len(D)]
```

- `U = enhancer + minP_seq` (enhancer 5′, minP 3′; the minP's 3′ end ≈ the +1).
- `D = leader + fp_seq + polyA_seq` (the transcript body).
- Implementation: assemble `combined = U + D` and write it into the reference genomic window
  **starting at `tss_offset - len(U)`**, so the U/D boundary lands exactly on `tss_offset`.
  Set the mask channel to 1 across `combined`.
- **Legacy placement** (backward-compat): `combined = element + cargo` written starting **at**
  `tss_offset`, mask over `[tss_offset, tss_offset+len]`, no minP — reproduces today's behavior.

### ISM masking — enhancer only

`optimize_sequence` mutates **only the enhancer** (`start_sequence`). The scaffold (minP +
leader + FP + polyA) is fixed context re-applied on every Decima forward pass. Concretely,
the ISM's mutable index set is `range(len(element))`; scoring calls the scaffolded
`predict_activity(element, scaffold=...)`. minP and FP are never mutated.

### Component changes

1. **`data/minimal_promoters.fa`** (new) — `>beta_globin_min` (129 bp, see Appendix A).
2. **`configs/constructs.yaml`**
   - new `minimal_promoters:` section (fasta_file + `beta_globin_min` entry w/ `full_name`, `source`).
   - `defaults:` → `fluorescent_protein: mNeonGreen`, `insertion_site: pIGLET14a`,
     `minimal_promoter: beta_globin_min`, `transcript_leader: "GGAGCGCCAGCTGGAGGTGCAGGTGCAGCA"`, `include_polya: true`.
3. **`construct/registry.py`**
   - `MinimalPromoter` dataclass (name, sequence, full_name, source) + loader `get_minimal_promoter` / `list_minimal_promoters`.
   - `Scaffold` dataclass: `minimal_promoter: Optional[MinimalPromoter]`, `fp: FluorescentProtein`,
     `utr: Optional[UTRSequence]`, `leader: str`, `placement: Literal["promoter_anchored","legacy"]`.
     Properties: `upstream_seq()` (minP or ""), `transcript_body()` (leader+fp+utr), `is_legacy`.
   - `build_scaffold(minimal_promoter=..., fp_name=..., include_polya=..., leader=..., placement=...)`
     defaulting from config. `MHB_default` + `EBFP` + `placement="legacy"` reconstructs the old model.
4. **`tools/zebrafish_decima_tools.py`**
   - `predict_activity` / `predict_activity_batch` accept `scaffold: Optional[Scaffold]`. When
     promoter-anchored, build `U`/`D` and place `combined` at `tss_offset - len(U)` with the
     insert-spanning mask; when legacy/None, current behavior.
   - `optimize_sequence` accepts `scaffold`, threads it into the per-round scoring, keeps the
     mutable region = element only.
5. **`sdk/tools/decima_tools.py`**
   - `get_tools_instance`: when `insertion_site is None`, resolve the **registry default**
     (`get_default_insertion_site_name()` → pIGLET14a) instead of the hardcoded chr4 fallback.
   - `decima_optimize` / `predict_activity`: add `scaffold` param defaulting to
     `build_scaffold()` (β-globin minP + mNeonGreen + SV40 polyA, promoter-anchored). Legacy via
     `scaffold="legacy"` (or `minimal_promoter=None` + `cargo_seq=EBFP_CARGO_SEQ` + `insertion_site="MHB_default"`).
     `cargo_seq`/`fp_name` retained for the legacy path.
6. **`skills/ai-ml-scientist/SKILL.md`** (+ `skills/decima/SKILL.md`) — one paragraph: default is
   pIGLET14a + β-globin-minP + mNeonGreen, promoter-anchored, ISM mutates only the enhancer;
   note the legacy flag for reproducing chr4/EBFP baselines.

### Backward compatibility

New scaffold is the default. The pre-change model is reproducible via
`decima_optimize(..., insertion_site="MHB_default", scaffold="legacy")`. If the legacy plumbing
proves awkward, it is acceptable to drop the flag (user: "if it's too tricky, it's fine to drop it")
— but the default must be the realistic scaffold.

## Testing

- **Registry** (`tests/unit`): `beta_globin_min` loads (129 bp); `build_scaffold()` defaults to
  β-globin + mNeonGreen + SV40 polyA; `Scaffold.transcript_body()` / `upstream_seq()` correct;
  config defaults are pIGLET14a / mNeonGreen.
- **Placement** (mock model, no GPU): for a known 200 bp element, the assembled window places the
  U/D boundary exactly at `tss_offset`; enhancer+minP occupy `[tss_offset-329, tss_offset)`;
  transcript occupies `[tss_offset, tss_offset+len(D))`; mask matches the insert. Golden test that
  `U+D` equals `enhancer + β-globin-minP + leader + mNeonGreen + SV40-polyA`.
- **Legacy**: `scaffold="legacy"` + `MHB_default` reproduces `element+EBFP@chr4-TSS` byte-for-byte.
- **ISM masking**: `optimize_sequence` proposes mutations only at indices `< len(element)`.
- **Smoke (slow/e2e, GPU)**: `predict_activity` with the default scaffold at pIGLET14a returns a
  finite target/background profile.

## Validation / success criteria

- Golden-sequence test passes: assembled cassette structure == parsed `.dna` cassette.
- Agent default run (`agenticcre design "…notochord…"`) now targets **pIGLET14a** with the
  β-globin-minP + mNeonGreen scaffold, ISM mutating only the enhancer, **with no prompt override**.
- Re-run the notochord enhancer through the new scaffold at pIGLET14a and record the activity vs.
  the no-minP pIGLET14a number (T≈3.1) — the point is model↔assay fidelity, not a higher T.

## Risks / open items

- Exact +1 within the 129 bp minP is approximated at the minP 3′ end; sub-promoter offset is
  negligible at Decima's resolution but noted.
- SV40 polyA: registry copy (sense, 134 bp) used; plasmid annotates it on the − strand.
- Singleton `_tools_instance` already invalidates on `tss_location` change; ensure it also
  respects scaffold changes (or pass scaffold per-call, not per-instance).

## Appendix A — exact part sequences (from `V2 plasmids/3_ISM-random_seed42_mNeongreen_tol2.dna`)

- **β-globin minimal promoter (129 bp; contains TATA box `TATATAAAG`):**
  `CCAATCTGCTCAGAGAGGACAGAGTGGGCAGGAGCCAGCATTGGGTATATAAAGCTGAGCAGGGTCAGTTGCTTCTTACGTTTGCTTCTGAGTCTGTTGTGTTGACTTGCAACCTCAGAAACAGACATC`
- **5′UTR leader (30 bp, minP→ATG):** `GGAGCGCCAGCTGGAGGTGCAGGTGCAGCA`
- **mNeonGreen (711 bp):** EXACT match to registry `mNeonGreen` (use registry copy).
- **SV40 polyA:** use registry `SV40_polyA` (134 bp, sense).
