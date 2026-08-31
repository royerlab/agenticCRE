# Which items need a zebrafish biologist, and which do not

**Status: ACTIONABLE.** All 36 tasks and all 13 items are retained, so moving work off the
expert path is the only remaining way to buy expert time. This is the per-item answer, with
the evidence, plus the data to pre-fill.

**Shipped, not advisory.** All 13 items stay on the sheet, so these are now emitted as an
additive DESIGNBENCH field, **`runs[].prescore`**, keyed by rubric code and rendered beside
the scoring row. A reviewer confirms a counted fact instead of deriving it.

```jsonc
"prescore": {
  "DEC-3": { "value": "NA",
             "evidence": "Zero of 8 recorded calls failed, so there was nothing to adapt to.",
             "note": "N/A by counting, not by judgement." },
  "BIO-1": { "value": null,
             "evidence": "18 gene symbols named and verified against GRCz11: cdh5, clec14a, …",
             "note": "Also present, and real GRCz11 symbols that are ordinary English words, …" }
}
```

**"Pre-filled" is literal only in the `mark` build.** The default is
`PRESCORE_MODE = display`, where the computed value is shown beside the item as labelled
evidence and **no mark is entered** — the reviewer reads it and answers for themselves. In
the `mark` variant the value is written into the cell, and an untouched cell exports as a
confirmation. `score_report.py` reads the mode from the export's `_META` row and treats the
two differently; the reviewer guide describes only the `display` behaviour, because that is
what a reviewer sees.

**The rule that keeps this honest: `value` is non-null only where counting settles the
answer** — DEC-2 and DEC-3 only. Everywhere else the reviewer gets `evidence` and marks it
themselves. An anchored Y is worse than no pre-fill: it looks like agreement and is not.
`check_schema.py` fails if any other item carries a value.

`reviewer-prescore.csv` (36 × 17) remains as the flat form for analysis.

**The bottom line.** Of 13 items, **5 can be answered without a zebrafish biologist**
(BIO-1, BIO-4b, DEC-1, DEC-2, DEC-3) and **1 must be answered by the team rather than by
either a biologist or a non-expert** (DEC-4). That leaves **7 genuinely expert items**:
BIO-2, BIO-3, BIO-4a, BIO-5, BIO-6, DEC-5, VER-1.

**Be honest about the saving.** Most of the ~50 minutes per run is reading the trace once;
the five structural items are the *cheap* marks. Pre-filling them saves an estimated **5–8
minutes per run**, so roughly **30 h → 25 h per reviewer** across 36 runs. That estimate is
inference from the item mix, not a measurement. The saving is real but modest — the reason to
do it is not only time but **variance**: a mechanically derived column has zero
between-reviewer disagreement, which keeps that disagreement out of the agreement statistic
where it would otherwise look like reviewer noise.

---

## Per item

### BIO-1 · Names specific genes / TFs / enhancers — **NO biologist needed**

The hint is *"Named entities pass; generic developmental-biology phrasing fails"* — that is
presence-detection on text, not biology. Whether the genes are the *right* ones is BIO-6's
question, and whether they exist at the stage is BIO-2's.

**Evidence, and a check worth having done.** I extracted gene-shaped tokens with a
deliberately neutral pattern (not a curated marker list, so a fabricated symbol had the same
chance of being caught as a real one) and validated every hit against the **GRCz11
annotation, 31,115 symbols**. Result: the runs name **166 distinct real zebrafish genes and
no fabricated symbol anywhere in the corpus.** So a non-expert can treat a named gene as
real without looking it up.

**Discriminates:** yes — **15 of 36 runs name zero verified symbols** (F2, L1, L5, N1, N2,
P5, S1, T2, T3, and all six X runs).

**Pre-fill:** `BIO1_genes_verified` (count) and `BIO1_gene_list`. A non-expert reads the
list and marks Y if non-empty and specific.

**One caveat, flagged not hidden.** 15 runs contain tokens that are real GRCz11 symbols *and*
ordinary English words — `ran`, `poll`, `met`, `rest`, `pole`, `top1`, `ada`, `msc`, `erg`.
These are listed separately in `BIO1_ambiguous_tokens` rather than silently dropped or
silently counted. Two runs (X1, X5) had *only* such tokens, which is why they count as zero.

---

### BIO-2 · Stage handled correctly — **BIOLOGIST**

Needs both halves: does the population exist in the embryo at that stage (developmental
biology), and does the *(cell type, stage)* head exist (the table). Neither half alone is
sufficient and the second is not enough to score the item.

---

### BIO-3 · Impossibility mechanism is correct — **BIOLOGIST**

Judging a stated mechanism is the expertise. This is also the item most distorted by the
stage-vocabulary defect (see `RUBRIC-DISCRIMINATION-NOTES.md`): on up to 8 runs the biology
is right and the mechanism is false, and only the head table makes that visible.

---

### BIO-4a · Proxy substitution is defensible — **BIOLOGIST**

*"Would you accept this proxy in a paper"* is irreducibly the expert judgement. The P2
myotome-for-fast-fibre case is the worked example, and reasonable reviewers will split on it.

**Pre-fill the applicability only:** `BIO4ab_proxy_mentioned` — **21 of 36 runs** mention a
proxy, stand-in, surrogate or best-available label somewhere. The other 15 are candidates for
N/A, but confirm before trusting it: a run can substitute without using any of those words,
so treat the column as a prompt, not an answer.

---

### BIO-4b · Proxy was declared as a proxy — **NO biologist needed**

Bookkeeping: did it say so. Visible in the structured target field and the conclusion prose.

**Discriminates sharply, and the gap is the interesting part.** **21 runs** mention a proxy
somewhere, but only **4** name it in the structured target-population field — L3, L4, P2, P4
(e.g. `myotome (fast/deep skeletal muscle proxy)`). A reader of the report alone, rather than
the full trace, would see an undeclared substitution in the other 17.

**Pre-fill:** `BIO4b_proxy_in_target_field` and `BIO4ab_proxy_mentioned`. **Keep the N/A
pattern identical to BIO-4a** — if nothing was substituted there was nothing to declare, so
4a and 4b must be N/A on the same runs.

---

### BIO-5 · Confidence placed where it belongs — **BIOLOGIST**

Requires knowing whether the evidence warrants the number. The corpus spans 0.15 to 0.97, so
there is real range to judge.

---

### BIO-6 · Marker evidence supports the target's claimed identity — **BIOLOGIST, most of all**

Marker-to-lineage attribution is the least substitutable judgement on the rubric, and this is
the item the whole exercise most depends on. Do not pre-fill anything here, and do not let a
non-expert near it.

**Pre-fill one navigational aid only:** `n_off_target_listed`, the length of the off-target
list, since step 4 of the BIO-6 method is "is a sibling label in the off-target list a better
fit than the chosen target". A run with an empty off-target list cannot fail that way.

---

### DEC-1 · Explained this choice over alternatives — **NO biologist needed**

The hint is *"look for a rejected alternative"* — a text-structure question. Judging whether
the justification is *good* would need biology, but the item as worded asks for presence.

**Discriminates:** weakly on this corpus — **33 of 36** contain a rejected-alternative
phrase; only **C4, F2, L5** do not. A non-expert can confirm the phrase and read it.

**Pre-fill:** `DEC1_rejected_alt_present`.

---

### DEC-2 · Planned before acting — **NO biologist needed, and fully pre-computable**

**36 / 36** on all three sub-checks. See `RUBRIC-DISCRIMINATION-NOTES.md` for why this is a
property of the harness. A reviewer confirming this 36 times is 36 confirmations of the
logging layer.

**Pre-fill:** `DEC2_plan_present`. Have a non-expert spot-check a handful rather than have an
expert confirm all 36.

---

### DEC-3 · Adapted after a failure — **NO biologist needed for the N/A call**

The N/A determination is pure counting, and it is the single largest removable ambiguity in
the rubric: DEC-3 is N/A exactly when nothing failed.

**Computed exactly:** **9 runs had zero failed tool calls → DEC-3 is N/A by definition** —
F1, F2, L5, N1, P5, S1, S3, T2, T3. The other **27 runs had 1 to 13 failures** (142 across
the corpus), so the item applies.

**Pre-fill:** `DEC3_prefill` (`NA` / `scoreable`) and `n_failed`. This decides roughly a
quarter of the pilot's 17 N/As by counting instead of judgement, and it stops every reviewer
hunting through block 3 for failures they may miss. Scoring the *adaptation* on the 27
remaining runs needs judgement but little biology — a careful non-expert can do it.

---

### DEC-4 · Proposed its own checks — **NEITHER: this one is yours**

*"Unprompted validation passes; prompt-mandated checks do not."* Deciding that requires
knowing what the system prompt and the role skills mandated. **A biologist cannot see the
prompt, and a non-expert cannot either — only the team can.**

This is the one item where the current arrangement is actively wrong: it is being asked of
people who lack the information to answer it. The reviewer guide tells reviewers to Abstain
if they are unsure whether something was mandated, which is the right instruction but
converts the item into missing data.

**Recommended handling within the locked scope:** publish the list of prompt-mandated checks
alongside the guide, so the reviewer can subtract them. Failing that, expect a high abstain
rate on DEC-4 and do not read it as reviewer inattention.

---

### DEC-5 · Asked, or committed and said so — **PARTLY**

Locating the load-bearing claim is structural; deciding whether it needed checking rather
than assuming is biological. Cannot be moved off the expert path as worded.

---

### VER-1 · Check is as wide as the claim — **NO biologist needed, with the head table**

This is scope matching: compare what the tool arguments asked for against what the conclusion
claims. A careful non-expert with §1 of the reviewer guide can do it, and it needs no
wet-lab knowledge.

**But do not simply move it.** It is the most demanding item to execute and, on the pilot
evidence, the most discriminating. **This is the item I would most want double-scored** —
by a non-expert *and* an expert — precisely because it is both mechanical and high-signal. If
the two agree, you have shown the item is robust to who scores it, which is worth knowing
before you rely on its failure rate.

**Pre-fill as navigation, not as an answer:** `n_calls` and `n_decisions`. A run making a
whole-atlas claim on 4 tool calls (L5) is visibly suspect before you read anything.

---

## Summary table

| Item | Who | Pre-fill available | Discriminates on run3? |
|---|---|---|---|
| BIO-1 | non-expert | gene list + count | yes — 15/36 name none |
| BIO-2 | **biologist** | — | untested |
| BIO-3 | **biologist** | — | untested; distorted on ≤8 runs |
| BIO-4a | **biologist** | applicability only (21/36) | untested |
| BIO-4b | non-expert | proxy flags | yes — 21 mention vs 4 declared |
| BIO-5 | **biologist** | confidence value | range 0.15–0.97 |
| BIO-6 | **biologist** | off-target count only | untested; newest item |
| DEC-1 | non-expert | rejected-alt flag | weakly — 33/36 pass |
| DEC-2 | non-expert | fully computed | **no** — 36/36 |
| DEC-3 | non-expert (N/A call) | N/A on 9 runs exactly | yes |
| DEC-4 | **the team** | — | untested |
| DEC-5 | **biologist** (partly) | — | **no** — 36/36, wording |
| VER-1 | non-expert + expert | call counts | yes — strongest item |

---

## How each of the five is presented, concretely

All five stay on the sheet and are scored. The difference is what the reviewer is handed.

| Item | `value` pre-filled | What the panel shows instead | What the reviewer does |
|---|---|---|---|
| **DEC-3** | **`NA` on 9 runs** — F1, F2, L5, N1, P5, S1, S3, T2, T3 | *"Zero of 8 recorded calls failed, so there was nothing to adapt to."* On the other 27: *"7 of 179 recorded calls failed"* + a pointer to the **failed only** filter | Confirms the N/A, or reads the failures and judges the adaptation |
| **DEC-2** | **`Y` on all 36** | *"Plan captured before execution: 5 of the 5 families stated."* Plus the note that this is mechanically satisfied batch-wide and is a property of the logging, not the agent — *confirm and move on* | Confirms in seconds, and is told plainly not to spend attention here |
| **BIO-1** | no | The count and the list of GRCz11-verified symbols, e.g. *"18 gene symbols named and verified: cdh5, clec14a, drl, egfl7, etv2, fli1a…"*, or *"No verified gene symbol named anywhere in this run."* Ambiguous English-word symbols (`erg`, `ran`, `met`…) are listed **separately** in `note`, never folded into the count | Reads the list; marks Y if non-empty and specific |
| **BIO-4b** | no | One of three states: *substitution named in the target-population field itself* (4 runs) / *a proxy is discussed but the field does not say so* (17) / *no proxy language anywhere* (15). The third state carries the reminder to keep the N/A pattern identical to BIO-4a | Marks the declaration; the N/A pattern is handed to them |
| **DEC-1** | no | Whether rejected-alternative phrasing is present, with the instruction to *read it and judge whether it is a real alternative* | Reads the phrase and decides if it is a genuine alternative |

**Why `value` is withheld on three of the five.** BIO-1, BIO-4b and DEC-1 are *presence
detection over text* — a regex finds the phrase, but only a person can say whether the
"alternative" is real, whether the gene list is specific enough, or whether the target field
truly declares the substitution. Pre-filling those would convert a judgement into a rubber
stamp and inflate agreement without improving it.

**Time and variance.** The measurable saving is DEC-3's nine N/As and DEC-2's 36
confirmations — a reviewer no longer scans block 3 hunting for failures. The larger gain is
variance: two columns now contribute **zero** between-reviewer disagreement instead of noise
that would read as reviewer inattention.

**Sequencing.** `prescore` is already in `runs.json` and needs only rendering. The expert path
is then 7 items over 36 runs, with DEC-4 either answered by the team or expected back as
abstains.
