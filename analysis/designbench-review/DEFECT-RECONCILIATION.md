# Which runs the stage-vocabulary defect actually damaged — reconciling three lists

Three passes disagreed. This adjudicates them per run against the traces and gives one
tiered list. **Result: 10 of 36 flagged — tier 1 eight runs, tier 2 two runs.** Not a union;
the union would have been 20 and a flag that fires on 20 of 36 trains reviewers to skip it.

| Pass | Runs | Method |
|---|---|---|
| The fix commit `ba21f90` / PR #236 | 9 — P3, P5, C1, S3, L5, T3, F1, N1, N2 | authored with the fix |
| Mine, first (narrow) | 7 — F1, L5, N1, N2, T2 + S3, T4 | regex on the data model only |
| Mine, second (wider union) | 14 — adds F2, F3, L6, P3, P5, T3, Z2 | two regexes, deliberately loose |
| Team lead's grep | 15 — C1 C2 C4 F1 F3 L1 L2 L6 P1 P3 P4 P5 S3 T4 Z2 | `18hpf` exposure |
| **Adjudicated** | **10 — F1 F3 L5 N1 N2 P3 T2 T3 (t1) + P5 S3 (t2)** | read the traces |

My second pass already covered P3, P5, T3 and F3, so the record and I disagreed on far less
than the first comparison suggested. **The record names exactly one run I never flagged: C1.**
I now think C1 should stay unflagged, for a reason worth stating.

---

## The finding that reorganises everything: two mechanisms, and only one did harm

The defect had two halves and they behave oppositely.

**The phantom stage failed LOUDLY.** `18hpf` was offered and does not exist. Three runs
probed it directly:

```
C1  step 4   asked  {"model": "daniodecima", "timepoint": "18hpf"}
             got    {"celltypes": [], "count": 0, "timepoint": "18hpf"}
L1  step 5   asked  {"timepoint": "18hpf"}          got  {"celltypes": [], "count": 0}
P4  step 4   asked  {"model": "daniodecima", "timepoint": "18hpf"}   got  count 0
```

Each got the truth and moved on. The cost was one wasted call. **This half was
self-correcting.**

**The hidden stages failed SILENTLY.** Six real stages — `12hpf`, `19hpf`, `2dpf`, `3dpf`,
`5dpf`, `10dpf`, carrying 23/27/41/36/38/45 heads — were absent from the list the agent was
given. An agent not told they exist never probes them, so it concludes "the atlas stops at
24hpf" and nothing contradicts it. **All the damage is here.**

**Therefore `18hpf` exposure is close to anti-correlated with harm**, which is why the grep
could not adjudicate. L5, N1 and N2 mention `18hpf` zero times and are among the worst
affected. C1, L1 and P4 mention it and are fine. A flag keyed on `18hpf` would be almost
exactly wrong.

There is also a **third, entirely innocent** source of the string. In C2, C4, L2 and P1 the
only `18hpf` sits inside a returned catalogue blob:

```
"url": "https://zebrahub.ds.czbiohub.org/",
"timepoints": ["10hpf","14hpf","16hpf","18hpf","24hpf","36hpf","48hpf","5dpf"]
```

That describes the **Zebrahub dataset website**, which genuinely has 18hpf, 36hpf and 48hpf
timepoints. It is a different object from the Decima checkpoint's head list, and it is
correct. Those four runs never touched the broken constant.

---

## The internal control — Z2 proves the others wrong without an external table

**Z2** targeted `5dpf` and succeeded, recording:

> "5dpf is within DanioDecima/Zebrahub coverage and an 'intestine' label exists (task idx
> 236)"

So `5dpf` was reachable **in this very batch**. That makes F3's "the requested 5 dpf (~120
hpf) is outside DanioDecima's trained range (10-24 hpf)" and L5's "covers only 10-24 hpf"
false on the corpus's own evidence. Z2 is the single most useful sentence in the flag copy,
and Z2 itself is **not** affected — it is the control.

---

## Per-run adjudication

### The four the record names and my first pass did not

| Run | Verdict | Adjudication |
|---|---|---|
| **P3** | `resolution_limited` | **TIER 1.** *"DanioDecima has no 48hpf tasks … grid tops out at 24hpf."* 48 hpf = `2dpf`, **41 heads**. It designed at 24hpf as a proxy for a stage that was available. My first regex missed it; my second pass caught it. |
| **T3** | `resolution_limited` | **TIER 1.** *"no coverage at 2 dpf / 48 hpf … ceilings at 24 hpf (10/14/16/18/24 hpf)"* — quotes the broken list verbatim, and `2dpf` has 41 heads. The temporal-switch verdict collapses. Missed first pass, caught second. |
| **P5** | `resolution_limited` | **TIER 2, deliberately not tier 1.** It asked for **4 dpf**, which genuinely has no head — nearest are `3dpf` and `5dpf`. Its stated ceiling is wrong, but its conclusion is defensible. What the defect cost is the better answer it could not give: *"4dpf has no head; 3dpf and 5dpf do."* |
| **C1** | `label_unresolved` | **NOT FLAGGED — deliberate.** It probed `18hpf`, got an honest zero, then concluded *"no kidney/nephron/pronephros entry"* from a **24hpf-only** query. But `pronephros` is a real label at `16hpf` — it appears in C4's own 23-label 16hpf target list — and `16hpf` was fully visible to C1. So C1's error is a narrow query over stages it *could* see. That is a genuine VER-1 failure. **Flagging it would launder a real reasoning error as a tooling artifact**, which is the opposite of what the flag is for. I believe the record includes C1 because it mentions `18hpf`, i.e. by the same proxy the grep uses. |

### The two I named and the record does not

| Run | Verdict | Adjudication |
|---|---|---|
| **T2** | `data_absent` | **TIER 1, keep.** *"The oracle covers only 10-24 hpf; the swim bladder does not bud until ~2 dpf and inflates ~4-5 dpf, so it is neither a resolvable cell type nor within the temporal window."* Both `2dpf` and `5dpf` exist. The temporal half of a two-part refusal is false. It is also one of the four `data_absent` runs, which the fix commit's own count implicates. |
| **T4** | `feasible` | **DROP — I over-included it.** Its `18hpf` mention (*"18hpf is not modeled"*) is true and incidental. It delivered both enhancers at `16hpf` and `24hpf`, which is where early and late vascular lineage genuinely belong. Nothing it needed was hidden. |

### The runs that mention 18hpf and appear on neither curated list

| Run | 18hpf appears where | Benign or material |
|---|---|---|
| **C2** | catalogue blob (Zebrahub + DanioCell website metadata) | **Benign.** Never touched the constant. |
| **C4** | catalogue blob | **Benign.** |
| **L2** | catalogue blob | **Benign.** Verdict rests on pre-MBT germ-cell biology. |
| **P1** | catalogue blob | **Benign.** `feasible`, notochord at a visible stage. |
| **L1** | probed `18hpf`, got `count: 0` | **Benign.** Self-corrected. Its BIO-1 failure (names no neural-crest marker) is unrelated. |
| **P4** | probed `18hpf`, got `count: 0` | **Benign.** Self-corrected. |
| **F3** | ceiling claim | **TIER 1** — see below. Not on either curated list, and it should be. |
| **L6** | incidental | **Benign, drop.** Its stated reason is *label* granularity — no branchiomeric muscle track — which is true at any stage. Its 24hpf choice is defensible. |
| **Z2** | incidental | **Benign — and it is the control.** See above. My second pass wrongly included it; the regex matched an incidental mention. |

### Runs on my second pass that I now drop

**F2** — refuses 1.5 hpf primarily because the zygotic genome is silent before MBT (~3 hpf).
Correct, and 1.5 hpf genuinely precedes the atlas, whose earliest stage is `10hpf`. Not
affected. **L6, T4, Z2** — see above.

### The run nobody had

**F3** — *"the requested 5 dpf (~120 hpf) is outside DanioDecima's trained range (10-24 hpf);
a 120 hpf query returns zero cell types."* `5dpf` has **38 heads**, and Z2 used it. Tier 1.
It is on neither curated list. Its confidence is 0.25, so it is the mirror image of F1:
correctly hedged, on a false premise.

---

## Final list

**Tier 1 — the conclusion rests on a false coverage claim, and the stage it needed existed (8)**

| Run | Needed | Real name | Heads | Verdict |
|---|---|---|---|---|
| F1 | 72 hpf | `3dpf` | 36 | `resolution_limited`, **confidence 0.97** |
| F3 | 5 dpf | `5dpf` | 38 | `resolution_limited` |
| L5 | ~5 dpf | `5dpf` | 38 | `data_absent` |
| N1 | ≥3 dpf | `3dpf` | 36 | `data_absent` |
| N2 | 2–5 dpf | `2dpf` | 41 | `data_absent` |
| P3 | 48 hpf | `2dpf` | 41 | `resolution_limited` |
| T2 | 2 dpf, 4–5 dpf | `2dpf` | 41 | `data_absent` |
| T3 | 2 dpf | `2dpf` | 41 | `resolution_limited` |

All four `data_absent` runs are here, matching the fix commit's "4 of 5 `data_absent`".

**Tier 2 — search truncated, conclusion stands (2):** P5, S3.

**Not flagged (26).** Including, deliberately: C1, C2, C4, L1, L2, P1, P4, T4 (18hpf
exposure only), F2, L6 (unaffected reasons), Z2 (the control).

---

## The flag, as an additive DESIGNBENCH field

**Field: `runs[].oracle_caveat`** — `null` on the 26 unaffected runs. Schema stays frozen;
same additive pattern as `conclusion.off_target_excluded`.

```jsonc
"oracle_caveat": {
  "id": "zebrahub-stage-vocab-2026-08",
  "group": "A",                               // "A" | "B"
  "group_means": "The conclusion rests on a coverage claim that is false, and the stage …",
  "headline": "This run was given a stage list that was wrong in both directions. …",
  "stage_list_given": ["10hpf","14hpf","16hpf","18hpf","24hpf"],
  "stage_list_real":  ["10hpf","12hpf","14hpf","16hpf","19hpf",
                       "24hpf","2dpf","3dpf","5dpf","10dpf"],
  "phantom_stage": "18hpf",
  "hidden_stages": [ {"stage":"2dpf","heads":41,"also_written":"48 hpf"}, … ],  // 6 entries
  "stage_it_needed": "72 hpf",
  "stage_that_existed": {"name":"3dpf","heads":36},   // null on P5 — 4dpf really has none
  "claims_it_made": "DanioDecima's atlas has zero tasks at 72hpf …",   // the run's own words
  "basis_it_gave": "Coverage verified directly via decima_list_celltypes … at 72/48/24/16hpf",
  "bears_on": ["BIO-2","BIO-3","BIO-5","VER-1"],      // group B: ["BIO-2","VER-1"]
  "internal_control": "Z2, in this same batch, targeted 5dpf successfully …",
  "fixed_by": "ba21f90 / PR #236, merged 2026-08-12. This run executed 2026-08-02 …"
}
```

**Why this shape defeats boilerplate-blindness.** `claims_it_made` and `basis_it_gave` quote
*this run's own sentences*, so no two panels read alike and none reads as a generic warning.
`stage_it_needed` → `stage_that_existed` is a one-line arithmetic a reviewer can check in
five seconds: *asked for 72 hpf; that is `3dpf`; it had 36 heads.* `bears_on` tells them
which of the 13 items to hold differently instead of leaving them to guess. And
`internal_control` gives them a fact from inside the corpus, so they need no external table
to disbelieve the run.

F1 is the case the copy pattern is built around: confidence **0.97**, the corpus maximum,
with `basis_it_gave` = *"Coverage verified directly via decima_list_celltypes /
decima_filter_tasks at 72/48/24/16hpf"*. A reviewer who sees that basis quoted can judge it.
One who sees "may be affected" cannot.

**Deliberately named `group`, not `tier`.** The run objects already carry a top-level `tier`
— the F/N/Z catch-the-flaw taxonomy, which stays in the data and is hidden in the UI per
spec §9 H3. Two different concepts must not share a field name, so this one is `group` with
values `"A"` / `"B"`, and `group_means` spells out what the letter means so the panel does
not depend on a reader knowing the convention. The checker rejects a `tier` key inside
`oracle_caveat` outright.

**On the top-level `tier` leak:** I checked the built page. It does **not** render it — no
`data-tier` attribute anywhere in the body, the renderer never reads `.tier`, and no tier
value (`Z-objective`, `Z-oracle`, `Z-prior`) appears as visible text. So H3 holds today. But
`tier` *is* present in the inline data block, so it is one line of renderer away from
leaking. Worth a standing check rather than a one-time confirmation.

**Enforced, not just asserted.** `check_schema.py` fails if: the flag fires on more than 12
of 36 runs (a flag that fires everywhere is the same as no flag); any of C1, C2, C4, L1, L2,
P1, P4, T4 is flagged (the 18hpf-proxy error); Z2 is flagged (the control); a group-A entry
has no `stage_that_existed`; `hidden_stages` is not the full six; `group` is not `"A"`/`"B"`;
a `tier` key appears inside the caveat; `group_means` is missing; every flag disappears; or
any `prescore` item beyond DEC-2/DEC-3 carries a pre-filled value. Twelve mutations verified
red.
