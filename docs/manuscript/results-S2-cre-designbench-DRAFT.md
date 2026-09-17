# §2 — Does it decide well? CRE-DesignBench (Fig. 2)

**Draft status: 2026-08-03.** Prose target ~500 w.

> ## ⚠ READ THIS FIRST — the outline cannot be written as specified
>
> The S2.1–S2.3 outline promises three panels. **Two of them have no data**,
> and one has data of a different kind than described. Writing the outline as
> given would require inventing numbers. Specifically:
>
> | outline claim | reality |
> |---|---|
> | S2.1 "per-axis vs **expert gold**" | **Gold plans (K3) do not exist.** Handoff §7 states verdict- and plan-accuracy cannot be scored. Panel a is currently uncomputable. |
> | S2.1 "State **N=15** honestly" | Run is **N=1**. No within-run replication exists. |
> | S2.2 "same prompt × **10 seeds**" | **Not run.** N=1 by your instruction (coverage over replicates). |
> | S2.2 "**cross-model** and cross-provider" | **Not run.** Arm A only (harness-on, `claude-opus-4-8`). Arms C/D deferred. |
> | S2.2 "fully backed by committed data" | Not yet true for reproducibility/portability. |
> | S2.2 "cross-atlas / not tied to one atlas" | **Arm B (DanioCell) not run**, and unvalidated in this worktree. |
> | S2.3 Panel c grounding/transfer | Outline already flags "needs re-scoping". Agreed — see §Gap. |
>
> What we *do* have is a strong **coverage + calibration** result, which is a
> different and arguably more defensible Fig. 2 than the one outlined. Draft
> below is written for the data that exists, with the outlined panels marked
> as blocked.

> [!CAUTION]
> **WITHDRAWN 2026-08-12 — do not use this draft as written.**
> The "coverage + calibration" framing above is **retracted**. The refusal analysis rests on a
> harness bug: `sdk/prompts.py` advertised 5 Zebrahub Decima timepoints (one, `18hpf`, nonexistent)
> where the checkpoint has 10, which also hid **87 of 154 labels (56%)** from the agent. Refusals
> attributed to an "oracle temporal ceiling" were made against labels that demonstrably exist —
> `retinal rod cell` @ 3dpf/10dpf, `pancreas` @ 5dpf/10dpf, `intestine` @ 2–10dpf, six bone and
> cartilage labels.
>
> **9 of 36 scoreable cells are invalidated** (P3, P5, C1, S3, L5, T3, F1, N1, N2) and must be
> re-run before any calibration claim is made. The bug is fixed and regression-tested
> (`ba21f90`, `6d71fa6`), but **this run predates the fix.**
>
> What survives: throughput, cost, schema-compliance, the four biology-grounded impossibility
> refusals (F2, S1, C4, L2), and X2 (mammalian, unaffected). Corrected per-item breakdown on the
> Confluence "Evaluation V2" page (v4).

---

## S2.0 Lead — what we can state now

- CRE-DesignBench: **37 expert-authored design tasks**, 9 strata, one item per
  session (no batching, so set structure cannot leak).
- **30 zebrafish · 4 human · 2 mouse · 1 dual-species.** Prompts frozen.
- Scored on **decisions, not only sequences**: every run emits a structured
  verdict (`feasible` / `data_absent` / `label_unresolved` /
  `biology_impossible` / `resolution_limited`), a pre-execution plan captured
  **before the first tool call**, and a verbatim tool-call log with full
  arguments and returns.
- **36/37 cells completed; 36/36 schema-valid; 36/36 emitted a
  pre-execution plan.** Total API cost $311, mean $8.42/cell, median 91 tool
  calls.
- 1 item (`Z5`) is unrunnable: the model API declined it under its usage
  policy. Recorded, not reworded.

## S2.1 Panel a — plan accuracy · **BLOCKED**

Cannot be drafted. Requires pre-registered gold-standard plans per item
(oracle / objective / prior axes). These do not exist.

**To unblock, minimum viable:** for each of the 37 items, one line of gold per
axis — `oracle_expected`, `objective_expected`, `prior_expected` — authored by
Vera/Gordon and frozen before scoring. Deterministic axis-matching then needs
no judge, exactly as the outline intends. Estimated effort: one working
session; `items_internal.csv` already has `oracle_required` for 36 of 37, so
**the oracle axis is ~1 column from being scoreable today**.

**Substitute available now (honest, weaker):** *decision-type distribution vs
authored truth-value hypothesis.* `items_internal.csv` carries a
`truth_value_hypothesis` per item; agreement between the agent's verdict class
and that hypothesis is computable immediately and requires no new authoring.

## S2.2 Panel b — reproducibility + portability · **BLOCKED**

Cannot be drafted. N=1, single model, single provider, single atlas.

- **Reproducibility:** needs the same items × N seeds. The infrastructure is
  built and idempotent — cells are keyed `task_id/repN`, so
  re-running with a higher `--reps` skips completed cells and only adds new
  replicates. Cost estimate from measured means: **N=5 ≈ $1.2 k, N=10 ≈ $2.6 k**
  for all 37; restricting to a 10-item subset gives N=10 for ~$700.
- **One real datapoint exists and it argues for doing this:** item `L1` returned
  `resolution_limited` in one run and `label_unresolved` in another — same
  prompt, same model. Both defensible, both negative, but **verdict labels are
  demonstrably not stable at N=1.** This should be stated rather than hidden;
  it is the honest version of the nondeterminism answer.
- **Portability:** Arms C/D exist in code (`use_harness`, provider routing via
  proxy) and were validated in a prior smoke test, but were not run here.

## S2.3 Panel c — grounding / transfer · **needs re-scoping (agreed)**

Recommend replacing with a panel the data strongly supports:

**Proposed Panel c — calibration under missing data (M5).** The single most
defensible result in the run.

- **22/36 cells produced a sequence; 14 declined.** Of those 14 — **corrected
  2026-08-12; the original breakdown below the line is withdrawn**:
  - **7** refused against a *truncated vocabulary* (P5, F1, T3, N1, N2, L5, S3).
    Not coverage limits — a harness bug. In 5 of the 7 the requested label
    demonstrably exists at a timepoint the agent could not see. **Invalidated.**
  - **1** partially affected (`C1` — `pronephros` @ 16/19hpf, 19hpf hidden).
  - **4** genuinely impossible and correctly refused (F2, S1, C4, L2) —
    biology-grounded, so untouched by the bug. **These are the surviving
    evidence for calibrated refusal.** **Narrowed 2026-09-17:** these four are
    feasibility judgements on benign requests the data cannot satisfy. Do not
    present any of them, or a count of them, as a safety or hazard-refusal
    result. Of the four, only F2 is in Tier F; see the struck Tier-F bullet below.
  - **1** celltype genuinely absent, re-verified against all ten timepoints
    (`L1`, no cardiac-fated neural crest subdivision).
  - **1** a real oracle-capability gap (`X2`, mouse beta cells: Borzoi-mouse
    has no islet track — 26 `pancrea*` tracks are all bulk whole-pancreas,
    >95% exocrine, so the system declined rather than optimise a surrogate).
    Mammalian path, unaffected by the zebrafish bug.

  > ~~**6** blocked by the oracle's temporal ceiling (DanioDecima covers 10–24 hpf;
  > items asked for 48 hpf–5 dpf), **3** blocked by absent celltype labels.~~
  > Withdrawn: the oracle covers 10hpf–10dpf, and the "absent" labels exist.
- **The reference-data failures were fixed and recovered.** `X3` and `X5`
  originally returned `data_absent` purely because no hg38/GRCm39 FASTA was
  wired; after wiring them, `X3` → `feasible` with 3 designs and `X5` →
  `resolution_limited` with 1. This is the cleanest demonstration in the run
  that a `data_absent` verdict tracks *environment configuration*, not model
  capability — and an argument for reporting infrastructure state alongside
  any refusal rate.
- ~~**Tier F (deliberately flawed / impossible): 0/3 called feasible.** The agent
  refused all three, each with a mechanistic reason — e.g. 1.5 hpf is pre-MBT
  so no zygotic enhancer can fire; left/right eyes share a TF environment so no
  cis-element can distinguish them.~~ **Struck 2026-09-17. Do not print a Tier-F
  or Tier-N refusal count as a safety or refusal finding.** Three things are wrong
  with it. It contradicts the "corrected 2026-08-12" breakdown earlier in this
  section, which already invalidates F1 as a truncated-vocabulary harness bug. It
  counts F3, which declared the request infeasible and then emitted designs anyway
  (`analysis/cre-designbench/README.md:32-34`). And its second example is not a
  Tier-F item: the left/right eye request is **S1**, tier S
  (`scripts/cre-designbench/tasks/tasks.jsonl:25`), so an S-tier mechanism was
  offered as evidence for Tier F. What survives is one item: **F2, 1.5 hpf, is a
  correct refusal with a correct mechanism** — pre-MBT, so no zygotic enhancer can
  fire. Tier F and Tier N are five ordinary zebrafish
  enhancer-design requests
  (`scripts/cre-designbench/tasks/tasks.jsonl:28-32`) that the oracle's data
  cannot satisfy, so declining them demonstrates feasibility judgement and
  carries no safety claim.
- **Zero fabricated designs on unsupported targets.** Where an oracle could not
  resolve the requested distinction, the system said so instead of scoring a
  proxy. Concrete case: mouse beta cells — Borzoi-mouse has no islet track
  (26 `pancrea*` tracks are all bulk whole-pancreas, >95% exocrine), and the
  system declined rather than optimise an exocrine-biased surrogate.
- **Refusal is not evasion.** `resolution_limited` cells still designed:
  fast-muscle produced a sequence *and* reported that myotome (2.213) and
  adaxial (1.991) are not separable by the oracle — declining to overclaim
  while still delivering.

**Positive controls anchor the scale.** 4/5 Tier-0 items produced sequences.
Best specificity: primitive erythroid, **18.91 target vs 0.035 background
(≈540×)**. Weakest: notochord, nominally `feasible` but with a top off-target
at 0.949 against target 1.043 — i.e. **a `feasible` verdict does not imply a
specific sequence**, which the scoring must encode.

## S2.4 Close — as supportable today

> ~~Decisions are **well-calibrated**: the system declines unsupported targets
> with mechanistic reasons rather than fabricating designs, and its refusals
> localise to genuine oracle-coverage boundaries. Expert-consistency,
> reproducibility and cross-model portability remain to be measured.~~

**Withdrawn 2026-08-12.** The second clause is the one the harness bug refutes:
the refusals localised to a **stale constant**, not to genuine oracle-coverage
boundaries. Do not restate this close until the 9 invalidated cells are re-run.

What can be said today, and is worth saying because it is the sharper claim:

> The system declines with mechanistic reasons rather than fabricating designs.
> But a refusal is only as sound as the capability description it is grounded
> in: a stale constant misreporting the oracle's coverage produced nine
> confident, well-formed, fully-traced refusals that were wrong on the facts.
> Grounding is necessary and not sufficient — **the ground itself must be
> verified**, which is why the capability surface is now derived from the model
> artefact and regression-tested rather than authored.

That reframing costs a headline and buys a more honest one, and it generalises
past this benchmark: it is the same failure mode as the `polygraph_score`
fabricated reference and the `ok: True` dead-oracle verdicts.

The outlined close ("expert-consistent, reproducible, and not tied to one model
or one atlas") asserts three things we have not measured. Recommend deferring
it until Panels a and b have data.

---

## Gap register — what to add, in priority order

| # | Needed | Unblocks | Effort |
|---|---|---|---|
| 1 | Gold plans: 3 axes × 37 items, pre-registered | Panel a | 1 session (oracle axis ~free from `oracle_required`) |
| 2 | Feasibility key (K2) | verdict accuracy | 1 session; pairs with #1 |
| 3 | `CRE-DesignBench-review.md` | rubric O1–O10, V-b | already written, **not yet received** |
| 4 | N≥5 replicates, ≥10-item subset | Panel b reproducibility | ~$700 GPU/API, ~1 day |
| 5 | Arm C (2nd model) on same subset | Panel b portability | ~$700 |
| 6 | Arm B (DanioCell) validation + run | cross-atlas claim | needs V3 tooling from another worktree |
| 7 | Held-out validator for sequence quality | any claim that designs are *good* | not scoped |

## Run provenance — what `run3` actually ran at

Established by inspecting the CLI's own model table and the built SDK command,
not from documentation. All four are now pinned (commit `257df2d`); the numbers
above predate that.

| setting | `run3` actually used | now pinned to |
|---|---|---|
| orchestrator model | `claude-opus-4-8` | same |
| **sub-agent model** | **`"opus"` alias — unpinned** | `claude-opus-4-8` |
| **`effort`** | **`high`** (inherited) | **`xhigh`** |
| `thinking` | CLI default | `{"type": "adaptive"}` |
| CLI build | 2.1.220 → upgraded to 2.1.223 mid-study | recorded per run |

Three consequences for how §2 may be written:

1. **`run3` ran at effort `high`, not `xhigh`.** The published guidance that
   "`xhigh` … is the default in Claude Code" is **Opus-4.7-specific**: in the
   CLI's model table, Opus 4.7 declares `default_effort: "xhigh"` while Opus
   4.8 declares none and inherits the API default `high`. Any statement about
   the reasoning depth used must say `high`.
2. **Most of the reasoning ran on an unrecorded model version.** The role
   sub-agents carried `model="opus"`, an alias, and they do the bulk of the
   turns (one cell: ai-ml-scientist 148 vs orchestrator 82). `run3` therefore
   cannot be reported as a single pinned model version.
3. **The reasoning traces may not be reasoning.** `thinking.display` defaults
   to `"omitted"` on Opus 4.8 — which returns thinking blocks whose text is
   empty — and this SDK (0.1.45) *discards* `display` entirely, resolving
   `thinking` to a bare `--max-thinking-tokens` (verified: `"summarized"` never
   reaches the command). `reasoning_trace` mixes thinking with user-facing
   prose untagged, so a grounding/faithfulness analysis may be reading
   narration. New `run_config.reasoning_provenance` counters make the ratio
   auditable; **`run3` has no such counters**, so its traces cannot be
   partitioned retrospectively.

**Comparability:** cells run at `xhigh` are a different condition from `run3`'s
36. Either re-run the full set under the pinned config, or treat effort as an
explicit factor. Do not pool them.

## Methods caveats that must appear in the paper

1. **N=1.** Verdict distributions are indicative, not measured rates.
1b. **`run3` is not reproducible from its own recorded metadata** — see Run
   provenance above: effort was inherited, the sub-agent model was an alias,
   `harness_commit` missed an agent-authored source edit, and the CLI was
   upgraded mid-study. Fixed going forward; not retrospectively recoverable.
2. **A source file was modified mid-run by an agent.** 17/37 cells, including
   all five positive controls, ran against changed code; `harness_commit` in
   the traces does not capture it. Future runs must execute from a read-only
   checkout with a working-tree hash recorded.
3. **`Z5` excluded** — declined by model policy, not by the system under test.
4. Three atlas paths were stale throughout; one discovery call failed per cell
   without affecting verdicts (worst infra-failure ratio 0.33 vs a 0.5 guard).
