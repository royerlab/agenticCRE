# V1 readiness — computational biology review

**Date:** 2026-08-11 · **Reviewer:** senior comp-bio (agent team) · **Repo state:** `main` @ `b7faf55`
**Target:** Nature Methods Brief Communication, 2 main figures, ~2026-08-31 (20 days)
**Scope reviewed:** biological validity, cell-type grounding, benchmark design, figure-evidence sufficiency
**Out of scope (owned by `mlopt-audit`):** oracle forward-pass correctness, optimizer algorithm correctness
**Method:** read-only. No `src/` edits. No SLURM or GPU job submitted.

This document decides what to do, so it leads with the decisions. Section 6 records which
prior claims I confirmed and which I refuted.

---

## 1. Verdict — the three blockers

### B1. The one cross-oracle experiment is mis-specified, so there is no usable cross-oracle evidence

**Revised 2026-08-11 after a PI challenge. My first reading of this file was wrong and I have
retracted it.** I originally reported the result as a negative finding about oracle
disagreement. The PI noticed a target mismatch in the result keys. The mismatch is real, and
checking it against the checkpoint made it worse than the PI stated.

The file is `agenticCRE-crested/results/crested_mhb_objectives/decima_crossval.json`,
timestamp 2026-06-12T13:31:57. Its result keys name the design target:

```
crested_DeepZebraFish_hpf14_Midbrain_target_rank2_acc74.9074
crested_DeepZebraFish_hpf14_Midbrain_simple_gap_rank1_acc72.8181
```

CREsted designed for **Midbrain at 14 hpf**. The scoring block evaluates
`"target_celltype": "midbrain hindbrain boundary"` at `"timepoint": "16hpf"`.

I read the checkpoint's 154-label vocabulary to test whether those are the same thing. They
are not, and the deeper problem is that the design target has no head at all:

| label | timepoints with a head |
|---|---|
| `midbrain` | **19hpf only** |
| `midbrain hindbrain boundary` | 16hpf, 19hpf, 24hpf |
| `midbrain hindbrain boundary neural keel` | 12hpf, 14hpf |
| `hindbrain` | 24hpf |

`midbrain` and `midbrain hindbrain boundary` are distinct labels. At 14 hpf the panel has
**no `midbrain` head and no `midbrain hindbrain boundary` head** — the only MHB-family label at
14 hpf is `midbrain hindbrain boundary neural keel`. So the requested (label, timepoint) pair
does not exist in the panel, and whoever set up the scoring substituted a neighbouring head
that differs in both structure and stage.

A sequence designed for midbrain that fails to show MHB-specific expression at a different
stage is close to the expected outcome. **The numbers do not measure oracle disagreement.**
Recorded for the ledger, and not to be cited as a result: `target` gives MHB 0.05636 versus
background 0.05354, gap +0.00283, MHB 13th of 25 at 16 hpf and 129th of 304 globally;
`simple_gap` gives a negative gap of −0.00613, 21st of 25 and 208th of 304; `log_gap` gives
−0.00650, 19th of 25 and 232nd of 304. All use `element_len_used: 2114` and the legacy
scaffold (`"cargo": "EBFP (BFP)"`, `"insertion_site": "default MHB locus (chr4:29480218)"`).

**One denominator check the PI raised, resolved.** The `mhb_global_rank_of_304` field is
sound. I measured 304 task heads directly, so 304 is the correct denominator for a global
rank, and `n_16hpf_celltypes: 25` matches my own count of heads at 16 hpf exactly. What is
wrong elsewhere in the repo is calling those heads "304 cell types" and claiming 304 per
timepoint. The ranks in this file are computed against the right denominator.

**Why this is still a blocker.** No valid cross-oracle evidence exists in either direction. The
headline claims generality that nothing on disk supports, and the manuscript still writes the
claim as DanioDecima versus CODA/Malinois (`sections/results.tex:126`, `:132`) with both
numbers as `\red{X.XX}`, against a deprecated oracle.

**A matched rerun is possible, and the target must be chosen in Decima's head space first.**
`midbrain hindbrain boundary` has heads at 16 hpf, 19 hpf, and 24 hpf. Pick one of those,
then find CREsted's nearest equivalent — not the reverse, which is what produced this
mismatch. That run needs GPU clearance and does not fit 20 days at N greater than 1.

**The mismatch was a specification choice, not a code fault.** I suspected a nearest-match
fallback. `mlopt-audit` checked and refuted it: `filter_celltypes` uses exact `==` on both columns
(`zebrafish_decima_tools.py:414-423`) and the optimizers raise `ValueError` on an empty task set.
The file records both sides honestly — `target_celltype`/`timepoint` for the scoring side, and
`hpf14_Midbrain` in the result keys for the design side. A person chose the substitution. So the
ordering constraint above is the whole fix, and it needs discipline rather than a code change.

**A matched rerun costs more than the plan assumes, because objective parity is not real.**
`mlopt-audit` found three different functions sharing the name `log_gap`:
`zebrafish_decima_tools.py:1169` computes `ln(T+0.1) − ln(B+0.1)` with ε=0.1;
`decima_tools.py:293` computes `log2(max(T,1e-8)/max(B,1e-8))` with no ε; and
`crested_objectives.py:61` computes `ln(clip(T,0)+1e-6) − ln(clip(B,0)+1e-6)`. On the T and B from
this very run they spread 4.07× (0.018261 / 0.074304 / 0.051502).

The blocking problem is not ε. **CREsted's `log_gap` returns `int(np.argmax(...))`** — it is an
`EnhancerOptimizer` selector that picks a winning mutant for one evolution round, so no CREsted
`log_gap` *value* exists to place beside a Decima one. A matched rerun therefore needs one shared
scorer applied to both oracles' outputs at one stated ε, with CREsted's selector kept for driving
evolution and never reported as a score. The plan's §2.3 claim that "objective parity is already
wired" is **refuted**.

**Recommendation, revised.** Drop cross-oracle from the headline and move it to future work.
Do **not** report the disagreement as a finding — that was my earlier advice and it would have
shipped a claim built on a mis-specified experiment.

### B1a. Both cross-oracle and the timepoint bug share one root cause

The head panel is sparse. 304 heads occupy 19.7% of the 154 × 10 label-by-timepoint grid.
Two separate defects reduce to the same mistake: code assumes a (label, timepoint) pair exists
when it does not, and the lookup fails silently because matching is exact string equality.

The timepoint-vocabulary bug is that failure on the timepoint axis. The cross-oracle mismatch
is that failure on both axes at once. Any fix should validate the pair against the loaded
checkpoint and raise, rather than substitute a neighbour or return an empty set.

### B2. Figure 2a has no scoring key, so decision quality is not computable

Three independent gaps, each sufficient to block the panel:

- `items_internal.csv` does not exist. It holds `oracle_required` and
  `truth_value_hypothesis`. Both fallback scoring routes in the S2 draft depend on it. Searched
  all three worktrees and the filesystem: **NOT FOUND**. The draft asserts contents ("36 of 37")
  for a file nobody can open.
- No aggregate scorer exists. The only committed aggregator, `scripts/cre-designbench/cost_report.py`,
  prints `37 runs · $321.28 total · $8.68 mean/run` — a third set of numbers, matching neither
  the plan ($309.95/$8.61/88.5) nor the draft ($311/$8.42/91).
- Expert ratings: 0 of 60 rows scored, 0 raters, and the rubric file `CRE-DesignBench-review.md`
  is NOT FOUND. Krippendorff α is unimplemented.

The verdict histogram also moves by 2 cells depending on an unstated de-duplication rule over
52 raw rows for 37 items. `feasible` is 12 or 11, `data_absent` is 4 or 6.

### B3. Figure 1 mixes two scaffolds and two checkpoints, and its lead result carries a FAIL

The flagship notochord number is the legacy scaffold. Quoted from the run's
`ml_prediction_report.json`: `"insertion_site": "MHB_TSS_chr4_29480218"`, `"cargo": "EBFP_717bp"`,
and an explicit admission field, `"MHB_TSS_chr4_29480218 (Decima default; ISM did not accept
pIGLET14a kwarg)"`. The optimizer never used the intended pIGLET14a site, although
`biologist_report.json` and `master_report.json` annotate pIGLET14a 81 times.

A "notochord T = 10.36 versus MHB endogenous T = 0.2" panel would cross both a scaffold boundary
and a checkpoint boundary in one comparison. The repo's own README says `Do not compare across
scaffolds.` Real-reporter values for the same two targets are T = 1.1187 (notochord) and
T = 1.1228 (MHB), roughly 10× below legacy.

Separately, the off-target audit on the notochord-design worktree records
`verdict=FAIL` for both shipped candidates: `ihhb_pIGLET14a` T = 3.2709 with 20 cell types above
50% of target, worst brain at 64.9%; `col2a1b_pIGLET14a` T = 3.0987, 12 above 50%, worst head
mesenchyme at 59.5%. Its README states: "**BOTH pIGLET14a designs FAIL**" and "**This overturns
the earlier 'ship col2a1b_pIGLET14a' recommendation.**" The copy of that README on `main` says
the audits "were NOT run here". `main` therefore carries a recommendation a sibling worktree has
already falsified.

---

## 2. Figure 1 evidence ledger — notochord success + MHB ceiling

### Exists today

| Evidence | Location | Key values |
|---|---|---|
| Notochord design bundle, 12 files, all git-tracked | `analysis/notochord-16hpf/` @ `b7faf55` | 23 sequences in `sequences/final_sequences.fasta` (20 endogenous + 3 ISM) |
| Ranked candidates | `analysis/notochord-16hpf/sequences/ranked_candidates.csv` | best `r1_seedY_ihhb` T = 10.356956, B = 3.411798, simple_gap = 6.945159 |
| Run provenance | `sacct -j 34656296` | `COMPLETED 09:08:57`, `total_cost_usd 28.3225`, `model claude-opus-4-7`, 306 reasoning steps |
| Self-correction loop | scratch `interpretation_report.round_0.json` / `.json` | HIGH severity count 3 → 0; `has_blocking_issues` true → false |
| Round-0 rejection reason | same, `severity: HIGH`, 3 sequences | "5/5 top-5 non-target celltypes exceeding 50% of target activity" |
| MHB endogenous ceiling, Zebrahub checkpoint | `agenticCRE-biologist-peaks-distal/.../zebrahub_decima_validation/summary_daniocell.json` | n = 14, max target_mean = 0.203382, 1 target vs 24 background |
| MHB endogenous ceiling, DanioCell checkpoint | `.../daniodecima_validation/summary_daniocell.json` | same 14 candidates, max target_mean = **0.327745**, 1 target vs 73 background |
| Real-reporter runs for both targets | `analysis/scaffold-campaigns/`, 15 files tracked | notochord best T = 1.1187; MHB best T = 1.1228 |

The self-correcting QC loop is the strongest asset in the paper. Only the notochord run
exercises it. The MHB demo triggered 0 revise rounds.

### Preservation gap — the self-correction evidence is tracked only as prose

**Added 2026-08-11 after a worktree-triage correction.** `swe-worktrees` reported that
`results/notochord_16hpf/` exists in no worktree, and the PI concluded it "does not exist
anywhere on disk". The first half is right and the second is not. I checked both:

- No worktree holds it: `ls agenticCRE*/results/notochord*` → no such file.
- It **does** exist on scratch:
  `/hpc/scratch/group.data.science/yang-joon.kim/agenticCRE/results/notochord_16hpf/job_34656296/session_20260701_234910_3be1390a/`
  with `interpretation_report.json` (99,384 B) and `interpretation_report.round_0.json`
  (96,700 B), both dated Jul 2.

That distinction matters because the promoted bundle does not contain them. `git ls-files
analysis/notochord-16hpf/` returns 12 files and **no interpretation report**. The 3 → 0 claim
survives on `main` only as prose in `README.md`, `master_report.md`, and
`reasoning_trace.html`. The structured evidence — severity counts, the 45-entry and 23-entry
issue lists, the per-sequence HIGH reasons — exists only on scratch.

So the paper's strongest asset is not at risk from worktree pruning. It is at risk from scratch
purge policy, which no one on this team controls. **Promote both interpretation reports into
`analysis/notochord-16hpf/` (196 KB total, ~0.5 h).** I rate this above every worktree question.

A tracked wrong claim rides along with it: `analysis/notochord-16hpf/README.md:18` says
"`has_blocking_issues` 3→0". `has_blocking_issues` is a boolean and cannot go 3 → 0.
`master_report.md:1` states it correctly as "HIGH count 3→0". Fix the README line.

**Condition on my own promotion recommendation — the two files carry contaminated polygraph
values.** Promote them **with a contamination annotation**. Committing them unannotated would
move fabricated numbers from scratch into a public repository, which is worse than leaving them
where they are. Everything else in the two files — `per_sequence`, `blocking_issues`, severities,
`revise_delta_summary` — is unaffected and is the reason to commit them.

Risk R7 in the v1 plan already names `interpretation_report.json` as a file carrying
un-annotated values of exactly this kind. This is that risk landing on the flagship run.

**The proof, and two failed attempts at it.** The run's own round-1 report records the
mechanism, in the `polygraph_small_reference` issue description:

> `polygraph_score returned n_natural=1, n_synthetic=2 for zebrafish_enhancers reference set`

The reference set was three sequences and **two were synthetic**. Fabricated sequences
outnumbered real ones 2:1, so the score is meaningless whatever its value. Dating confirms it:
commit `b5ddc41`, 2026-07-23, "route polygraph_score to the engine (CRE catalog) + **drop
synthetic path**", against the run's `generated_utc 2026-07-02`.

Two weaker arguments should not be used, including my own:

- *My band argument* (values `0.9203140904417679` / `0.9233730250332032` sit in the fabricated
  0.922–0.924 range) is circumstantial. The `n_synthetic=2` record supersedes it.
- *A bit-identical argument* looks decisive and is not. Round-0's `ism_seed_A`, `_B`, and `_C`
  carry one identical naturalness value, which appears to prove a sequence-independent constant.
  All three are the **same sequence** — `sha256[:12] = e78e9c4c8712` for all three, the
  documented round-0 seed collapse ("3 unique final sequences in R1 vs 1 in R0"). Identical input,
  identical output. Round-1's three *distinct* sequences give three *distinct* values (0.89637,
  0.92408, 0.92349), which is what a functioning scorer does. Anyone re-deriving this should not
  mistake the collapse for evidence.

**Four fields are affected, one of them derived.** `naturalness_per_sequence` and
`per_sequence[].polygraph_naturalness` in both files; `final_recommendation.polygraph_naturalness`
(0.9241) in round-1; and `qc_composite_top3.*.component_scores.naturalness` in round-0 — whose
`composite_score` is **computed from** that component and silently inherits it. Stripping only
the top-level dict would leave three contaminated fields including the derived composite, so
annotation is the correct remedy rather than deletion. Credit to `swe-worktrees` for finding the
derived field; my original one-field instruction was insufficient.

**The most citable finding here is not the contamination.** The comp-biologist *detected* the
tiny reference set, described it accurately, and rated it **LOW severity, "this is a caveat
only"** — then drew a conclusion from the numbers anyway. The QC layer caught the defect and
under-weighted it. Nothing was hidden; it was recorded and dismissed. That is a real observation
about the pipeline's failure mode and it is worth more to the paper than the bad numbers are
worth suppressing.

On hygiene otherwise they are clean. They are structured summaries with a `schema_version`, not
raw logs, so they sit in the committed class rather than the `*observation_log.jsonl` class the
public-repo rule excludes. They embed 23 and 24 DNA runs, but those same sequences are already
committed in `sequences/final_sequences.fasta`, so nothing new is exposed.

**One sub-conclusion of the notochord run is void, and it appears in two places.**
`revise_delta_summary` item (3) reads: "NATURALNESS: 0.90-0.92 across R1 designs, **statistically
indistinguishable** from R0 (0.924). Warm-starting from endogenous did not improve Polygraph
score, refuting the hypothesis." The same claim sits inside the `polygraph_small_reference` issue
description: "warm-starting from endogenous did NOT improve naturalness further, contradicting the
hypothesis that endogenous warm-start pushes toward more natural distributions."

It asserts statistical indistinguishability between two sets of scores computed against a
reference that was two-thirds fabricated. The refutation is unsupported rather than reversed. Do
not cite it and do not restate it as a finding about warm-starting. Annotate both occurrences.

### Missing

- No `interpretation_report.json` for the real-reporter MHB campaign. The design agent hit the
  async-ISM bug and abandoned the run after 1h34m before the comp-biologist executed.
- The real-scaffold endogenous notochord panel (15 rows, T = 0.2424 to 0.5370) lives only in
  untracked scratch. A real-scaffold endogenous-versus-designed contrast is therefore not
  currently reproducible from tracked files.
- `figure-provenance.md` has no entry for the only figure in the paper.

### Contaminated or mis-stated

1. **"blocking issues 3 → 0" is wrong as written.** It is the HIGH-severity count that goes
   3 → 0. Round 1 still lists 23 entries in `blocking_issues[]` (22 MEDIUM, 1 LOW) while
   `has_blocking_issues=false`. `revise_history` is an empty list. Write "HIGH-severity blocking
   issues 3 → 0" or a reviewer with repo access will falsify it.
2. **`log_gap` is stored three different ways for identical T and B.** For
   `ISM_random_seed_1337` with T = 0.9047056 and B = 0.2293216 in all three files:
   `notochord_ranked.csv` says 1.3725, `qc_report.json` says 1.3407941, scratch
   `ranked_candidates.csv` says 1.1154151. T and B agree exactly everywhere. Recompute every
   figure value from T and B under one stated definition; never read a stored `log_gap`.
3. **The MHB ceiling is checkpoint-dependent.** 0.203 on Zebrahub, 0.328 on DanioCell, same 14
   sequences. `CLAUDE.md:225` and two survey docs cite 0.2; the DanioDecima validation table
   cites 0.328. Name the checkpoint in the caption.
4. **The "~30×" ceiling-to-synthetic ratio spans a scaffold boundary.** T ≈ 0.2 endogenous and
   T ≈ 7.0 synthetic come from different constructs. The ratio is not a clean measurement.

   **A clean replacement exists, and Figure 1 should use it.** The notochord run compares its own
   designs against its own 20 endogenous candidates, all at chr4/EBFP in one run:
   `r1_seedY_ihhb` T = 10.36 against endogenous T ≈ 0.05, which the promoted `README.md:14`
   records as **~207×**. That ratio crosses no scaffold and no checkpoint boundary, and both
   numbers come from `sequences/ranked_candidates.csv` in the same committed bundle. Prefer it
   over the ~30× figure everywhere. State it as "designed versus endogenous within one construct
   and one checkpoint", and name the construct.
5. **The MHB demo's deliverable surfaces are empty.** `final_sequences.fasta` is 0 bytes.
   `pareto_front[].sequence` (5 entries) and `ranked_candidates[].sequence` (6 entries) are
   empty strings. The plan's "all sequence fields are empty" overstates it — sequences do
   survive in `ml.ism_designs[].final_sequence` and the `ism_*.csv` trajectories. Both demo docs
   point readers at `ranked_candidates.csv`, which has no `sequence` column.

---

## 3. Figure 2a evidence ledger — CRE-DesignBench

### Exists today

| Evidence | Location | Key values |
|---|---|---|
| 37 frozen prompts, git-tracked | `agenticCRE-cre-designbench/scripts/cre-designbench/tasks/tasks.jsonl` | I counted 37 items; verified |
| Run outputs, N = 1 | `results/cre-designbench/run3/` | 77 MB, 37 `design_result.json`, 37 traces, `runs.jsonl` 52 rows |
| Verdict schema | `scripts/cre-designbench/bench_schema.py:28`, `:90` | 5 enum values, schema-enforced |
| Verdict distribution (last row per item) | derived | `resolution_limited` 12, `feasible` 12, `biology_impossible` 5, `data_absent` 4, `label_unresolved` 3, 1 error |
| Sequence production | 37 `design_result.json` | 23 produced a sequence, 14 declined |
| Branch is pushed | `git rev-list --count origin/cre-designbench..HEAD` = 0 | risk closed |

~~Calibrated refusal is real and it is the most defensible thing in this figure. 14 of 37 items
declined to produce a sequence, and Tier-F (deliberately impossible) yielded 0 of 3 feasible.
That is a measured property with no analogue in any CRE-design paper.~~

**Struck 2026-09-17.** Two things are wrong with it. The framing: Tier-F and Tier-N are five
ordinary zebrafish enhancer-design requests (`scripts/cre-designbench/tasks/tasks.jsonl:28-32`)
that the oracle's data cannot satisfy, so declining them shows feasibility judgement and is not
a safety or refusal finding. And the count: 3 of those 5 refusals (F1, N1, N2) are invalidated as
a truncated-vocabulary harness bug at
`docs/manuscript/results-S2-cre-designbench-DRAFT.md:104-106`, and F3 emitted designs anyway
(`analysis/cre-designbench/README.md:32-34`). One clean correct refusal survives in these tiers,
F2 at 1.5 hpf.

### Missing

- `items_internal.csv` — the scoring key. NOT FOUND anywhere.
- An aggregate scorer keyed on `feasibility_verdict`. NOT FOUND.
- Gold plans, expert ratings, the O1–O10 rubric file, Krippendorff α. All NOT FOUND.
- `scripts/evaluation/run_cross_oracle_eval.py` and `plot_cross_oracle.py`, promised in
  `docs/research/paper-plan-gap-analysis.md:150-151`. NOT FOUND.
- `prompts_for_agent.csv`, the stated verbatim source of the frozen prompts. NOT FOUND.

### Contaminated

1. **The species split is wrong in both planning documents.** I counted the `organism` field
   directly: **31 zebrafish, 4 human, 2 mouse, 0 dual-species.** The v1 plan (line 24) and the
   S2 draft (line 31) both say "30 zebrafish · 4 human · 2 mouse · 1 dual-species". No item is
   dual-species. X1/X2 and X4/X5 are cross-species *pairs* of single-organism items. Since
   mammalian breadth rides inside this figure as a stratum, the stratum is **6 single-species
   items**, and the paper must say so.
2. **"All five positive controls tainted" is false.** Commit `470d93f` enumerates
   `C3 L4 L6 P1 P2 P3 P4 S5 T2 T4 X1 X4 X6 Z2 Z3 Z4 Z5` — that is P1 through P4, **4 of 5**.
   P5 finished 1h19m before the source edit. The error propagates into the S2 draft (line 192)
   and the v1 plan twice, including risk R4.
3. **Today's taint count is 19/37, not 17/37.** X3 and X5 were re-run on 2026-08-03 and also
   cross a source change. The 17-item list was frozen on 2026-08-02.
4. **`harness_commit` is wrong in all 37 cells.** Confirmed. `_harness_commit()` calls
   `git rev-parse HEAD`, which cannot see the uncommitted working-tree edit.
5. **Three mutually inconsistent headline aggregates.** The draft's $8.42 mean divides a
   36-item total by 37. The sequence count is 23 on disk, not the draft's 22 or the abstract's 20.
6. **Benchmark size is stated three ways** across Methods ("N = 10–20"), abstract ("20-prompt"),
   and Results (`\red{N = XX}`). No artifact is 20 prompts.

---

## 3a. Blast radius of the six-method optimizer benchmark

Requested by `mlopt-audit`. These are the places the six-method numbers reach, so a defect in
any arm moves them.

| Consumer | Dependence | Effect if an arm moves |
|---|---|---|
| SI-3 "optimizer choice" figure (PR #235, merged `b7faf55`) | Total. Its claim is "peak score is a near-tie at iso-compute" across all six | Direct. A changed arm changes the panel |
| `v1-plan-2026-08-03.md:61`, evidence table | Quotes all six: ISM 0.98937 / FSP-STE 0.53519 / SA 0.37708 / Gumbel 0.05996 / AdaLead 0.04141 / Ledidi −0.01743 | Direct |
| Risk R6 in the same plan | "Optimizer bars without the budget ladder = overclaim" | Unchanged; still correct |
| Main Figures 1 and 2a | **None.** Fig 1 is notochord plus MHB; Fig 2a is the benchmark verdicts | No effect |
| Methods FastSeqProp attribution | Names the method, not the score | No effect |

`mlopt-audit` and the PI confirmed the Ledidi arm is invalid: `ledidi_tools.py` decodes one-hot
as `['A','T','C','G']` against gReLU 1.1.0's `['A','C','G','T']`, so 51 of 200 positions survive
and −0.01743 measures the permutation. I treat that number as retracted, not as data. The
consequence for my ledger is contained: **no main-figure claim depends on it.** SI-3 and the
plan's evidence table are the only consumers, and the user has chosen to fix and rerun.

**Two more arms moved after I first wrote this section.** `mlopt-audit`'s audit resolved further:
AdaLead's 0.04141 is **budget starvation, not a defect** — it beats ISM below 20k oracle calls —
and SA's temperature parameter is **inert**. So two of the six published values are superseded
(Ledidi, retracted) or re-interpreted (AdaLead, a budget artefact rather than a method result),
and a third arm has a live implementation defect that does not change its number. My earlier
statement that the other five arms' numbers "survive" was too generous and is corrected here.

None of that reaches a main figure. The blast-radius table above is unchanged: SI-3 and the
plan's evidence table remain the only consumers. It does mean SI-3's "near-tie at iso-compute"
framing now rests on two arms whose numbers are moving, so that figure should not be rendered
until `mlopt-audit` closes.

Per `mlopt-audit`'s warning, I treat every speed claim as unverified pending their budget
confirmation. No main figure in my ledger carries a speed claim, so nothing of mine is exposed.
I did not carry the two claims the PI could not reproduce (the chr14-versus-chr4 scaffold
mismatch in the Ledidi path, and the `tss_location` overwrite blast radius) into this document.

## 3b. The reproducibility panel — located, reconciled, and its real caveat is not the one recorded

Outside my assigned scope (Fig 1 and Fig 2a). I first reported this panel's evidence as
unlocatable; `swe-worktrees` found it and I have reconciled the numbers.

**Source:** `docs/archive/evaluation/cross-model-reproducibility-2026-05-20.md`, on `main`.
Siblings: `reproducibility-results-2026-05-20.md`,
`reproducibility-v2-results-2026-05-20.md`, `scripts/evaluation/run_reproducibility_eval.py`.
Origin commit `50fe795`, 2026-05-20, PR #153. Raw data on scratch under
`results/reproducibility_v2` (30 `plan_result.json`, Sonnet) and `results/reproducibility_opus`
(30, Opus), 660 KB each — a second promotion-required case, same pattern as the notochord reports.

**Why my search missed it.** PR #200 (`7403397`, "chore(preprint): archive internal docs") moved
it from `docs/evaluation/` to `docs/archive/evaluation/`. I searched the pre-move path. The same
move relocated the agent-eval literature review, so **`docs/archive/` is a standing blind spot
for any evidence search** — include it explicitly.

**The 30/30-versus-15/15 discrepancy is not a discrepancy.** Both figures are in the doc and
count different units:

| Unit | Sonnet | Opus | Source |
|---|---|---|---|
| 100%-agreement **axes** (3 targets × 5 axes = 15) | 12 of 15 | 15 of 15 | doc line 51 — correct |
| **Runs** in agreement (3 targets × 10 repeats = 30) | **26 of 30** | 30 of 30 | doc lines 10, 70 say 27 — **wrong** |
| Total measurements | 150 | 150 | doc line 50 |

The plan's "Sonnet 12/15 axes perfect, Opus 15/15" is quoted correctly from line 51 and is
correctly labelled "axes". Nothing is halved. Report whichever unit you prefer, label it, and do
not mix them.

**The run-level figure is 26/30, not 27/30.** `swe-worktrees` found this when they wrote the
scorer; I reproduced it independently from the committed summaries. Sonnet has **4 deviating runs**
across **3 impure axis-instances**:

```
target 01  run_idx 4  seed_strategy  endogenous  (modal random)
target 01  run_idx 9  insertion_site pIGLET14a   (modal MHB_default)
target 06  run_idx 0  seed_strategy  endogenous  (modal random)
target 06  run_idx 9  seed_strategy  endogenous  (modal random)
```

Target 06 carries two deviations on the same axis, so 4 runs collapse to 3 impure axes. The doc
counted 3 impure axes correctly, then subtracted 3 from 30 — mixing the two units in one
sentence, which is the same error the table above warns about. No paper-facing number changes,
because the plan quotes the axis figures. Only the archived doc's lines 10 and 70 are wrong.

**The scored axis list is load-bearing and was undocumented.** It lives at
`scripts/evaluation/run_reproducibility_eval.py:218-219`:
`["oracle", "objective_function", "seed_strategy", "insertion_site", "optimizer"]`.

That choice drives the result. Scoring all eight keys present in `decisions` instead gives
**14 of 24 pure for Sonnet and 17 of 24 for Opus, with run agreement collapsing to 2 of 30 and
1 of 30**. The three extra keys are `n_seeds`, `rationale`, and `caveat`; `rationale` alone
differs from modal in 27 of 30 runs, which is what drives run agreement to near zero. So the
derived CSV must name the five axes explicitly, or the panel is not reproducible even with the
data committed.

Those are `swe-worktrees`' figures and they are the ones committed. I first reported 12 of 22 and
16 of 23 from the same data. Both are correct and they reconcile exactly: I excluded keys absent
from all ten runs of a target, they hold the denominator fixed at 8 × 3 and count an all-absent
key as pure (12+2 = 14 of 22+2 = 24; 16+1 = 17 of 23+1 = 24). Our deviating-run counts agreed
throughout. Their fixed denominator is the better convention for a warning table, so use theirs.

**One doc claim needs scoping.** Line 59 says "Opus shows zero variance — same answer every
time." True for the five scored axes (0 of 30 deviations, which I confirmed). False for the full
decision record: Opus's `n_seeds` varied 8 versus 5 in five runs, and its free-text `caveat`
varied in nine. Say "zero variance on the five scored decision axes".

**The real caveat, which no record states: n = 3 targets, not 15.** The design is "3 targets ×
10 repeats per model = 60 total runs" (doc line 5), and the doc's own future work is "Expand to
all 15 targets" (line 84). A panel captioned as 15 targets would be wrong. "12/15" counts
axis-instances drawn from 3 targets, and a reader will naturally misread it as 12 of 15 targets.

The plan's existing caveat — "strict-mode, no tools, YAML-only; plan determinism, not pipeline" —
is correct and should stay. Add the target count to it.

**What would close it:** promote the two 660 KB result sets off scratch, state the unit and the
3-target scope in the caption. Under half a day. The panel has real data and needs no rerun.

## 4. Ranked scientific gaps that block V1

Costs are working days for one person. They exclude review latency.

| # | Gap | What would close it | Days |
|---|---|---|---|
| 0 | Self-correction evidence exists only on scratch | Promote `interpretation_report.json` + `.round_0.json` (196 KB) into `analysis/notochord-16hpf/`. Fix `README.md:18` to say "HIGH count 3→0" | 0.1 |
| 1 | Headline promises cross-oracle generality; the one run is mis-specified, so nothing supports it | Rewrite the headline around calibrated refusal plus the self-correcting loop — **without any safety framing, and without the Tier-F/Tier-N count, struck 2026-09-17**. Move cross-oracle to future work. Do **not** report the disagreement as a finding. Delete the CODA cross-oracle sentences at `results.tex:126`,`:132` | 1–2 |
| 2 | `items_internal.csv` absent, so Fig 2a decision quality is uncomputable | Author the scoring key from `tasks.jsonl`: one `oracle_required` and one `truth_value_hypothesis` column per item, frozen before any scoring. Pre-register it | 2–3 |
| 3 | No committed aggregate scorer; 3 inconsistent headline numbers | Write one scorer, fix the de-duplication rule in code, regenerate every aggregate from it. State the rule in the caption | 2 |
| 4 | Timepoint vocabulary bug still live; taints ~10 of 36 verdicts | Fix the 3 sites in `prompts.py`, derive from the checkpoint, add a regression test, re-run the affected items from a pinned read-only checkout (~$90, needs GPU clearance) | 1 fix + 2 re-run |
| 5 | Fig 1 crosses scaffold and checkpoint boundaries | Pick one scaffold per panel. Recompute all gaps from stored T and B under one definition. Name scaffold and checkpoint in the caption | 1–2 |
| 6 | Notochord lead result has an unreconciled FAIL verdict | Promote `offtarget_audit.json` to `main`, decide whether the paper claims success or a documented specificity limit, correct the two divergent READMEs | 1 |
| 7 | Expert rating not started | Book 3 raters in week 1. Score a 20-trace subset blinded to harness on/off. Implement Krippendorff α | 5–7 elapsed |
| 8 | Manuscript defect backlog | 25 `\red{}`, 25 `\todo{}`, 8 `\ref{fig:evaluation}` against 0 labels, CODA live in `results.tex` and `supplementary.tex`, 15 HIGH audit findings | 5–8 |
| 9 | Real-scaffold endogenous notochord panel untracked | Promote the 15-row scratch `ranked_candidates.csv` into `analysis/scaffold-campaigns/sequences/` | 0.5 |

Items 1, 2, 3, 5, and 6 need no new compute. Item 4 is the only one needing a GPU run, and it
needs the user's personal clearance.

### Correction to the plan's own remedy for item 4

**Checkpoint attribution, corrected 2026-08-11.** Every count below belongs to the
**Zebrahub-trained** checkpoint at
`/hpc/scratch/.../mathias.voges/zebrahub-decima/experiments/decima_experiments_20250618_111138/...`.
It exposes the V2 schema (`zebrafish_anatomy_ontology_class_fine` + `timepoint`). DanioCell is a
different checkpoint with a V3 schema (`identity.super` + `stage.group`) and its head space is
**unread**. `CLAUDE.md` labels this path "DanioDecima Model Checkpoint (Zebrafish)", which is
where the conflation starts, and I repeated it before `mlopt-audit` caught it. My own finding
that the two checkpoints give different endogenous ceilings (0.203382 versus 0.327745) is proof
they are different head spaces, so no count here transfers to DanioCell.

**The attribution does not weaken Figure 2a, because the benchmark used this checkpoint.** I
grepped `results/cre-designbench/run3/` for checkpoint paths: 86 references to
`zebrahub-decima/.../decima_experiments_20250618_111138/.../checkpoints/epoch...`, 18 to its
`version_0` directory, and **zero** to `daniodecima-daniocell` or `daniocell_experiments`. So 304,
154, and the 16 hpf count of 25 are the correct denominators for every Figure 2a verdict.

`docs/manuscript/v1-plan-2026-08-03.md:128` instructs the author to write
"**304 heads = 154 labels × 10 timepoints**". That is arithmetically false and would put a new
falsifiable claim into the manuscript. I read the checkpoint metadata directly
(`data_out_..._Human_Decima_0.h5ad`, `obs`), and `mlopt-audit` independently confirmed all of it
from `ckpt['hyper_parameters']['data_params']['tasks']` — the object that actually defines head
indexing — including a row-for-row check that the two sources agree 304/304 on a
`(label, timepoint)` key, in the same order:

- 304 task heads, all 304 distinct `(label, timepoint)` pairs, 0 duplicates.
- 154 levels of `zebrafish_anatomy_ontology_class_fine`.
- 10 levels of `timepoint`: `10hpf 12hpf 14hpf 16hpf 19hpf 24hpf 2dpf 3dpf 5dpf 10dpf`.
- 154 × 10 = 1540, so the panel is **sparse — 19.7% occupancy**, not a cross product.

Correct wording: *304 task heads, each a distinct anatomical-label × timepoint pair drawn from
154 labels and 10 timepoints, covering 19.7% of the full cross product.*

`tissue` and `organ` each have exactly 1 level (`embryo`). No column has 14 levels, so
"14 cell-type groupings" is contradicted independently.

### Two further live errors the plan does not record

**Heads per timepoint, not 304 per timepoint.** `prompts.py:870` tells the agent
"304 cell type predictions available per timepoint". Measured counts:

| 10hpf | 12hpf | 14hpf | 16hpf | 19hpf | 24hpf | 2dpf | 3dpf | 5dpf | 10dpf |
|---|---|---|---|---|---|---|---|---|---|
| 12 | 23 | 25 | 25 | 27 | 32 | 41 | 36 | 38 | 45 |

At 16 hpf, the paper's main timepoint, there are **25** heads. The prompt overstates by about
12×. The cross-oracle JSON independently records `"n_16hpf_celltypes": 25`, which corroborates
the checkpoint read.

**A silent-NaN path exists, and it did not fire in the benchmark.** `mlopt-audit` found that
`decima_predict` (`decima_tools.py:276`) and `decima_filter_tasks` (`:330`) have no empty-task
guard, unlike `filter_celltypes` and the optimizers, which raise. An absent
`(celltype, timepoint)` pair therefore yields `np.mean` over an empty selection — `target_mean=nan`
and `log_gap=nan` in a normal-looking result dict — and NaN wins `np.argmax`, so
`most_active_celltype` becomes meaningless.

I checked whether this contaminated Figure 2a. It did not. Grepping all of
`results/cre-designbench/run3/` for a bare `NaN` token returns **0 files**, traces included.
(Case-insensitive `nan` matches appear in 10 files, but those are substrings of `dominant` and
`dominance` in the off-target findings, not values.) Python serializes float NaN as the literal
`NaN`, so zero occurrences means no NaN reached any recorded result. **Figure 2a is clean on this
axis.** The defect remains a live agent-facing risk for future runs and belongs to
`mlopt-audit`'s fix list.

**Two more inconsistent hardcoded vocabularies.** Beyond `prompts.py:855` and `:869`,
`atlas_tools.py:58` carries `["10hpf","14hpf","16hpf","18hpf","24hpf","48hpf","5dpf"]` and
`:73` carries `["10hpf","14hpf","18hpf","24hpf"]`. Both include the phantom `18hpf`. Matching is
exact string equality (`zebrafish_decima_tools.py:416`,`:422`; `decima_tools.py:621`), so a
phantom label returns an empty set silently. No test asserts the real vocabulary: grepping
`tests/` for `19hpf`, `5dpf`, or `10dpf` returns nothing.

I also note the atlas registry's provenance fields look wrong (it attributes DanioCell to the
Sanger Institute and cites "Wagner et al., Science 2018"; DanioCell is the Farrell lab at
NICHD). I did not chase this to a citation-by-citation conclusion. It matters only if that
metadata reaches the manuscript.

---

## 5. Already good enough for V1 — stop touching these

Each item below is sufficient for the figure it supports. Further work on them costs days and
buys nothing.

1. **The 37 frozen prompts.** Count verified, tracked, schema-enforced, non-contiguous IDs
   documented. The benchmark *instrument* is done. Only its scoring key is missing.
2. ~~**Calibrated refusal.** 14 of 37 declined, Tier-F 0 of 3 feasible, P1–P4 produced sequences
   and P5 did not. This is measured, on disk, and needs no re-run.~~ **REMOVED from this list
   2026-09-17.** The Tier-F/Tier-N refusal count is not a safety result and does not survive its
   own corrections — see § the struck paragraph above. What is left on disk is one correct
   refusal with a correct mechanism, F2 at 1.5 hpf, which is a sentence rather than a figure.
3. **The notochord self-correction loop.** HIGH count 3 → 0 with a quoted round-0 rejection
   reason and both report snapshots preserved. Fix the wording, not the data.
4. **The endogenous MHB ceiling as a biological result.** Two independent checkpoints agree that
   endogenous MHB enhancers sit far below synthetic designs. Name the checkpoint and move on.
   Do not treat the low T as a bug and do not re-measure it.
5. ~~**The optimizer benchmark, provided the budget ladder ships with it.**~~ **REMOVED from this
   list 2026-08-11.** I listed it as settled because it reproduces exactly. Reproducing exactly is
   not the same as being right: `mlopt-audit` then retracted the Ledidi arm as a decode-bug
   artefact and re-read AdaLead's value as budget starvation. Two of six values are in motion, so
   SI-3 must wait for them. This entry is kept rather than deleted as a caution — "it reproduces"
   was the wrong test to have trusted, and it is the same mistake as trusting an aggregate with
   no scorer (§3b, blocker 2).
6. **The notochord run's provenance.** Job 34656296, 09:08:57, $28.32, opus-4-7, 306 steps. All
   confirmed against `sacct`. Nothing to redo.
7. **Polygraph fail-closed.** The fix landed and is real. Strike the pre-2026-07-23 numbers and
   stop auditing the code.
8. **The CREsted plumbing, but not the experiment.** *Revised.* The wiring is complete and
   tested — `oracles/crested.py`, `crested_server.py`, SDK tools, 6 test modules, 3,229
   insertions. Do not rebuild it. The **experiment** is mis-specified and has moved out of this
   list into §B1. Push the branch to preserve it. Do not cite its numbers.
9. **The 5-tissue programme.** Correctly abandoned. Do not restart adaxial, neuron, LPM, or
   hematopoietic. Supporting evidence: the checkpoint exposes `adaxial cell` at only 2 of 10
   timepoints (12hpf, 16hpf), against `notochord` at 8 of 10. Adaxial was a poor target on the
   model's own coverage.

---

## 6. Landmine disposition

| # | Claim | Verdict | Basis |
|---|---|---|---|
| 1 | 5-tissue framing superseded; only notochord holds up; tracker unreliable | **CONFIRMED, and strengthened** | Notochord bundle is complete and tracked; MHB demo has 0-byte `final_sequences.fasta`. New support: adaxial has only 2 of 10 timepoint heads. I did not re-open the GitHub issues — I inspected artifacts, as instructed |
| 2 | Timepoint-vocab bug; phantom 18hpf, 6 missing heads; "304 cell types" and "14 groupings" wrong | **CONFIRMED, and worse than recorded** | `prompts.py:855`,`:869`,`:108` still wrong on `main` @ `b7faf55`. Exactly 6 timepoints missing (`12hpf 19hpf 2dpf 3dpf 5dpf 10dpf`); `18hpf` absent from the checkpoint. Two additional bad vocabularies in `atlas_tools.py`. No regression test. **The plan's own fix ("154 × 10") is itself false** |
| 3 | Polygraph fabricated a ~0.92 reference until PR #228 made it fail-closed | **CONFIRMED FIXED** | `polygraph_tools.py:135` `allow_synthetic` is a documented no-op; `:203` runs a fail-closed probe; synthetic path removed. The manuscript cross-check remains open — `master_report.{md,json}` and `*_ranked.csv` still carry un-annotated 0.922–0.924 values |
| 4 | Never cross-compare T/B across scaffolds; ~10× offset | **CONFIRMED, and Fig 1 currently violates it** | Legacy notochord T = 10.356956 versus real-reporter T = 1.1187 for the same target. Field quoted: ISM ran at `MHB_TSS_chr4_29480218` with `EBFP_717bp` because "ISM did not accept pIGLET14a kwarg" |
| 5 | Endogenous MHB ~T 0.2 is a biological ceiling, not a failure | **CONFIRMED as biology, with a caveat the record omits** | 0.203382 on Zebrahub. The same 14 sequences give 0.327745 on DanioCell. The ceiling is real; the *number* is checkpoint-specific. The "~30×" ratio additionally crosses a scaffold boundary |
| 6 | Manuscript frozen 7 weeks; 25 `\red{}`, 8 broken refs, 21 uncited `\todo` | **CONFIRMED** | `manuscript-agentic-reg-seq-design` @ `e48a795`, clean tree. Counted: 25 `\red{`, 25 `\todo{`, 8 `\ref{fig:evaluation}`, **0** `\label{fig:evaluation}`. CODA live at `results.tex:126`,`:132` and `supplementary.tex:32`,`:33`,`:42`. Code moved **164** commits since 2026-06-16 (plan says 168; 164 is what `git log --since` reports) |
| 7 | Live LaTeX is `manuscript-agentic-reg-seq-design`, not `agenticCRE-manuscript` | **CONFIRMED** | The named repo exists at `e48a795` and contains the sections. I did not audit every pointer doc |
| 8 | Cross-oracle route is CREsted, parity wired; CODA dead; gReLU blocked | **CONFIRMED on plumbing. REFUTED on "never run". My own first reading also REFUTED** | It **has** run: `decima_crossval.json`, 2026-06-12, so the plan's "never run" is wrong. But the run is **mis-specified** — designed for `midbrain` @ 14 hpf, scored against `midbrain hindbrain boundary` @ 16 hpf, and the design target has no head at 14 hpf at all. I first read the numbers as a negative finding; that was wrong and is retracted (§B1). **Preservation now CLOSED** (verified 2026-08-12): `origin/crested` exists at `cb70424`, local and remote in sync, and `cb70424` lifted the cross-oracle output out of gitignored `results/` into a tracked `analysis/crested-cross-oracle/` with a 52-line README carrying the mis-specification caveat. I had reported the branch as having no remote and a zero-byte durable footprint; the PI had already pushed it before my first escalation. The 17 commits remain **un-merged** — 3,229 insertions across 22 files, no PR — which is a separate open item from preservation |

Refuted or corrected beyond the 8: cre-designbench is **already pushed** (0 local-only commits),
so the plan's step-1 risk is closed. The species split is **31/4/2/0**, not 30/4/2/1. Positive-control
taint is **4 of 5**, not 5 of 5. Taint count today is **19/37**, not 17/37.

### Corrections to my own earlier statements

Recorded so the next reader does not re-derive them.

1. **The cross-oracle negative result.** Retracted. See §B1. The experiment is mis-specified,
   so it is not evidence of oracle disagreement. My recommendation to report it as a finding was
   wrong. Caught by the PI.
2. **`results/notochord_16hpf/` location.** My Phase 0 message placed it in the
   `agenticCRE-notochord-design` worktree as gitignored data. It is not in any worktree. It is on
   scratch. The report body cited the scratch paths correctly, but the Phase 0 protect list did
   not. Caught by `swe-worktrees`.
3. **`agenticCRE-notochord-design` deletion risk.** I flagged `offtarget_audit.json` as at risk.
   It is **tracked** and `origin/notochord-design` exists, so it cannot be lost. The finding that
   `main` carries a claim the branch falsifies stands and is unaffected. Caught by
   `swe-worktrees` and verified by the PI.
4. **The checkpoint head list.** I asked `mlopt-audit` for it, then read it off the h5ad `obs`
   myself before they replied. The PI's instruction was to take it from them rather than derive
   it from prompt strings. I did not derive it from prompt strings — I read the checkpoint
   metadata directly, which is the same source. If their read differs from mine, theirs should
   win on the oracle side and I will revise §4.

The `mhb_global_rank_of_304` denominator concern the PI raised did **not** hold up: 304 is the
correct head count, so the ranks in that file use the right denominator (§B1).

---

## 7. What I did not verify

- Oracle forward-pass and optimizer correctness. Owned by `mlopt-audit`. I asked them for the
  ground-truth head list; I then read it from the checkpoint myself and report it above, so that
  request is now redundant.
- Whether the ~10 timepoint-tainted CRE-DesignBench verdicts would flip after the fix. That
  needs the re-run.
- Overleaf state. Unreachable from this host (401, no credential helper).
- The atlas registry's citation and institution fields, beyond noticing they look wrong.
- Every pointer doc naming the stale manuscript clone. I confirmed the correct repo exists.
- Risk R9 (two "independent" random-seed ISM controls possibly byte-identical). Not checked; it
  belongs to `mlopt-audit` and it would make every "two random controls" claim N = 1.

---

## 8. Recommendation

Spend the 20 days on items 1, 2, 3, 5, 6, and 8 of section 4. None needs GPU time. Together they
produce two figures a reviewer with repo access cannot falsify.

**All preservation is closed** (verified 2026-08-12). Three artifacts existed in one place each
and all three are now in git: the notochord interpretation reports via PR #237 (`6a2f5ed`,
annotated), the reproducibility summaries via PR #238 (`c8a820a`), and CREsted via
`origin/crested` at `cb70424`, which also tracks the cross-oracle output under
`analysis/crested-cross-oracle/`. Item 0 is done. Nothing on this list can now be lost to a
scratch purge or a worktree removal.

Treat item 4's GPU re-run as the single compute ask, and raise it with the user directly.

Book the three raters in week 1 and hold the day-14 go/no-go the plan already specifies. If
raters slip, the fallback headline — calibrated refusal plus the self-correcting QC loop, with
no safety framing and without the Tier-F/Tier-N count struck 2026-09-17 — is
supported by data already on disk today.
