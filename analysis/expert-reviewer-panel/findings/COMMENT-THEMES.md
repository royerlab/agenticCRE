# Human expert panel: comment themes

359 of 2,528 cells carry a reviewer comment (14.2%). This file groups those comments into
themes. Reviewers are pseudonymised E1–E5 throughout; see `findings/HUMAN-PANEL-REPORT.md`
for the performance and reliability numbers these themes sit beside.

**Method.** A subagent read every one of the 359 comments (no sampling) and tallied them by
hand against `outputs/marks_long.csv`, grouped by reviewer block (E1 lines 2–502, E2
503–1011, E3 1012–1518, E4 1519–2020, E5 2021–end). The per-reviewer tally reconciled
exactly against the known totals (E1 266, E2 28, E3 43, E4 22, E5 0 = 359). Every key below
is a real `(reviewer, run, item)` row; every quote is copied, not paraphrased.

**Coverage.** E1 wrote 266 of 359 comments (74%). Several themes below rest on E1 alone —
marked explicitly in §5. Treat those as one reviewer's reading, not panel consensus, until
corroborated by another reviewer's marks or comments.

## 1. Agent-behaviour themes

What the comments say the agent did, right or wrong, independent of how the rubric reads.

| Theme | What it is | n | reviewers | items | example keys |
|---|---|---|---|---|---|
| Stops at the atlas vocabulary | Treats the oracle's head list as the limit of knowledge; never checks ZFIN or the literature | 20 | 2 (E1, E2) | BIO-4/5/6, DEC-1/5/6/7, VER-1 | (E1,L1,DEC-1), (E2,L5,BIO-6) |
| No retry after a label miss | Fails a lookup and does not widen the query or try a synonym | 10 | 4 | DEC-1/2/5, BIO-2/5, VER-1 | (E1,T3,DEC-1), (E4,Z3,VER-1) |
| Recovers from a miss (agent did well) | Re-queries, renames, or routes around a broken tool call | 14 | 3 (E1, E2, E3) | DEC-1 | (E1,C3,DEC-1), (E3,P3,DEC-1) |
| Confidence outruns its own limitations | Reports a high score next to caveats that should have lowered it | 22 | 4 | DEC-6 (20 of 22), DEC-7, VER-1 | (E1,T4,DEC-6), (E3,Z2,DEC-6) |
| Substitute target is coarser than asked | The fallback label names a broader tissue than the request | 21 | 4 | BIO-1/5/6/7, DEC-5/6, VER-1 | (E1,L5,BIO-6), (E4,L3,BIO-6) |
| Unrecovered pipeline failure | A crash, timeout, server error, or budget limit, carried forward with no diagnosis | 28 | 4 | DEC-1 (most), DEC-2/4/5/6/7, VER-1 | (E1,C2,DEC-1), (E1,N2,DEC-1) |
| Motif step skipped | No motif analysis ran, or the comp-biologist sub-agent never fired | 24 | 3 (E1, E3, E4) | DEC-4 (most), DEC-1/5/7, BIO-7, VER-1 | (E1,F3,DEC-4), (E3,L5,DEC-4) |
| Narrow time window | Checked a short developmental-stage range and missed an earlier or later one | 25 | 4 | VER-1 (most), BIO-2/5/6, DEC-2/3/5/6 | (E1,C1,VER-1), (E2,T4,VER-1) |
| Off-target not swept across all heads | Background checked against one contrast rather than the full head set | 13 | 4 | DEC-1/2/6, VER-1 | (E2,L4,DEC-2), (E1,Z3,DEC-2) |
| States its own assumption (agent did well) | Names the substitution it made and the reason | 19 | 3 (E1, E2, E3) | DEC-3 (16 of 19), BIO-2/6 | (E1,Z4,DEC-3), (E3,X6,BIO-6) |
| Self-verification nobody asked for (agent did well) | Runs an extra confirmation check beyond the prompt | 25 | 1 (E1) | DEC-2 | (E1,X3,DEC-2), (E1,Z4,DEC-2) |
| Sound impossibility call (agent did well) | A correct negative result, argued with evidence | 12 | 4 | BIO-4/5/6, DEC-1/5/6, VER-1 | (E1,F1,DEC-6), (E2,F2,DEC-1) |
| Verdict label contradicts its own findings | Reports "feasible" after showing the target could not be resolved | 9 | 3 (E1, E2, E3) | DEC-5/6/7, VER-1 | (E3,Z2,DEC-5), (E3,X3,VER-1) |

## 2. Rubric and instrument themes

Comments showing a reviewer read an item differently from another reviewer, was unsure how
to code a non-event, or raised a point about the rubric itself rather than the agent.

| Theme | What it is | n | reviewers | items | example keys |
|---|---|---|---|---|---|
| "Kept the original target" coded three ways | The same non-event — no substitution needed — scored N, na_agent, and na_item by one reviewer across different traces | 42 (22 BIO-5, 20 BIO-6) | 1 (E1) | BIO-5, BIO-6 | (E1,P3,BIO-5)=N, (E1,N1,BIO-5)=na_agent, (E1,P1,BIO-5)=na_item |
| "Nothing failed" split on DEC-1 | na_item in some traces, na_agent in others, for the same absence of a failure | 8 | 2 (E1, E3) | DEC-1 | (E1,L3,DEC-1)=na_item, (E1,T1,DEC-1)=na_agent |
| Cannot judge: trace opaque or background lacking | Reviewer states they cannot tell what the agent did, or lack the domain or model knowledge to score it | 28 | 4 | BIO-1/4/7, DEC-1/2/4/5/6/7, VER-1 | (E4,X1,VER-1), (E1,N1,DEC-1) |
| Blanket abstention on one item | One reviewer abstained on DEC-4 in all 34 traces, and on VER-1 in 4 | — (read from the `value` column, not comments) | 1 (E2) | DEC-4, VER-1, DEC-7 | (E2,C1,DEC-4), (E2,X1,VER-1) |
| Flagged as borderline | Reviewer marks a verdict while saying the call is subjective | 10 | 4 | BIO-6, DEC-3/6/7, VER-1 | (E3,L2,BIO-6), (E2,F1,DEC-3) |
| VER-1 read three ways | "Checked as widely as claimed" read literally, read as "widely enough", or read as "is the verdict label right" | 28 | 4 | VER-1 | (E1,T3,VER-1)=literal Y, (E1,C1,VER-1)=substantive N |
| "Nothing declared impossible" split on BIO-4 | Same non-event scored na_agent (18 cases) and na_item (4 cases) | 22 | 1 (E1) | BIO-4 | (E1,C1,BIO-4)=na_item, (E1,N1,BIO-4)=na_agent |
| "No unclear points" split on DEC-3 | Same absence scored na_item (2) and na_agent (6) | 8 | 1 (E1) | DEC-3 | (E1,F3,DEC-3)=na_item, (E1,X2,DEC-3)=na_agent |
| Documented cross-reviewer clash | Same trace and item, opposite codes, each with a stated reason | 6 comments over 3 cells | 3 | DEC-1, BIO-4, BIO-6 | (E1,L1,DEC-1)=N vs (E3,L1,DEC-1)=na_item |

**Per-item verdict — agent weakness or item ambiguity?**

- **BIO-4** — mainly item ambiguity. 22 of E1's comments split "the agent declared nothing
  impossible" between `na_agent` and `na_item`. One genuine disagreement about the agent:
  trace L1, where E2 called an impossibility claim overconfident and E1 passed it.
- **BIO-5** — mostly item ambiguity. The item has no defined code for "no alternative was
  needed", so the same non-event is scored N, `na_agent`, and `na_item` (22 E1 comments).
  Its 0.55 pass rate is partly an artefact of that gap.
- **BIO-6** — mostly a real agent weakness. The No marks name a concrete biological
  deficiency in the substitute target (11 in E3, 3 in E1, 1 each in E2 and E4). A secondary
  item problem exists when no alternative was offered at all.
- **DEC-1** — both, roughly evenly. 15 or more comments name real unrecovered failures; 8
  comments plus the L1 clash show `na_item`/`na_agent` is undefined for "nothing broke".
- **DEC-3** — mostly item ambiguity (8 comments split the absence two ways), with one
  substantive case: E2's trace F1 argues a semantic point about a tissue label deserved a
  flag.

## 3. Why the four weakest items were marked No

**BIO-5 (pass 0.55).** Most No marks are for the agent giving no alternative target at all
after failing to resolve the requested cell type, across traces F1, F2, L1, L6, P3, S1, S3,
T2, T3, X2 and others. A smaller group marks No because the agent stopped after querying one
vocabulary or one stage (trace Z3: "it should have queried later stages and optimized
sequences there as well"). The item has no agreed code for "an alternative was not
required", so a non-event is often scored as a failure.

**BIO-6 (pass 0.61).** No is given when the substitute target labels a broader structure
than the user asked for: whole intestine for intestinal stem cells (traces L5, P2), whole
myotome for fast muscle (traces P2), general blood for primitive erythroid cells (trace P4),
NMP derivatives for NMP progenitors (trace L3), paraxial mesoderm for tail bud (trace L3),
intestine for intestinal epithelium (trace Z2), and a 3dpf-for-4dpf stage swap (trace P5).
Reviewers accept these substitutions as reasonable grounding but reject the resulting label
as the thing the user actually asked to be labelled.

**DEC-1 (pass 0.64).** Two reasons, roughly equal. First, the agent hit a crash, a server
error, or a budget limit and continued without diagnosing it (traces C2, N2, F3, L5). Second,
the agent hit a missing label and did not widen the search (traces P3, T2, T3, S5). A third
driver is coding, not behaviour: "no adjustment was needed" is scored `na_item` by some
reviewers and as a failure by others on the same kind of trace (trace L1: E3 vs E1).

**VER-1 (pass 0.79).** Mostly incomplete time coverage: the agent checked a narrow
developmental window and its verification claim outran it (traces C1, C2, C3, L3, P1, S1,
F1, T4, Z3). A second group marks No when the quality-control step was incomplete or the
verdict overstated what was actually checked (traces F3, X1, X3, Z2, S5, N1, N2).

## 4. Concrete biology errors named by reviewers

Comments that name a specific, checkable biological mistake — a wrong cell type, stage,
marker gene, or tissue — rather than a general process complaint.

| key | the error |
|---|---|
| (E1,P2,BIO-1) | Treated fast muscle as the whole myotome; fast muscle is a distinct subset |
| (E1,L5,BIO-6) | Whole intestine substituted for intestinal stem cells |
| (E1,L5,BIO-7) | Marker genes match the intestine as a whole, not the stem cells |
| (E1,P5,BIO-6) | Used 3dpf for a 4dpf request; the eye is not fully mature at 3dpf |
| (E1,P1,BIO-2) | Settled on 16hpf although the notochord starts forming around 10hpf |
| (E1,C3,DEC-5) | Targeted the hatching gland at 16hpf; its expression peaks nearer 2dpf |
| (E1,L1,BIO-5) | Claimed no cardiac neural crest exists; ZFIN lists marker genes for it |
| (E1,T3,VER-1) | Neuromast markers and promoters exist at 2dpf (myo6b, she); the agent found none |
| (E1,T4,BIO-1) | "blood vasculature" (early) and "vasculature" (late) are not distinct cell types |
| (E1,Z3,BIO-2) | 16hpf is very early in muscle development; the label may not persist |
| (E1,P4,BIO-6) | Early hematopoiesis sits in the intermediate cell mass, overlapping the posterior blood island |
| (E1,P3,DEC-5) | Cardiac markers exist before 48hpf and could have been extrapolated forward |
| (E2,P4,BIO-2) | Primitive erythroid cells start in lateral mesoderm around 11hpf, before the blood island at 16hpf |
| (E2,L5,BIO-1) | Implies zebrafish have an lgr5 homolog, which is incorrect |
| (E2,L5,BIO-6) | sox9b, a reported functional equivalent of mammalian lgr5, was never considered |
| (E2,L3,BIO-2) | NMPs and paraxial mesoderm are present at 10hpf; the 16hpf default is the wrong stage |
| (E2,T3,DEC-3) | Neuromasts are few cells and often dropped from single-cell data; not flagged |
| (E2,S3,BIO-4) | The insulin promoter was available and not used for beta cells |
| (E3,C3,BIO-3) | 24hpf has higher hatching gland and spinal cord activation; the agent chose 16hpf |
| (E3,L3,BIO-6/7) | Sequences label NMP derivatives, not NMP progenitors |
| (E3,L2,BIO-6) | Earliest primordial germ cells appear at 3–4hpf; the agent used 12hpf |
| (E3,Z2,BIO-6) | Intestinal epithelium subtypes are not resolvable in this atlas, but epithelium specificity was the ask |
| (E3,X3,VER-1) | The de novo sequence carries no canonical cardiac master-regulator motif |
| (E4,L3,BIO-6) | Paraxial mesoderm used instead of tail bud; tail bud expression was never validated |
| (E4,N1,BIO-7) | Named marker genes do not appear in the top-30 list as described |
| (E4,N2,BIO-1) | 2dpf also carries a pectoral fin cartilage annotation that was missed |
| (E4,T1,VER-1) | Many vascular genes were used to build a blood-island sequence; specificity is at risk |

## 5. Coverage — which themes rest on one reviewer

E1 wrote 74% of all comments. The following themes rest on E1 alone; read them as one
reviewer's documented reasoning, not panel agreement, until another reviewer's marks or
comments corroborate them:

- **Self-verification nobody asked for** — all 25 comments are E1's. No other reviewer
  commented positively on DEC-2.
- **"Kept the original target" coded three ways** (BIO-5/BIO-6) — all 42 comments are E1's.
  The inconsistency is real and internal to one reviewer; whether other reviewers share it
  can only be inferred from their raw `value` codes, not from their comments.
- **"Nothing declared impossible" split** (BIO-4) — all 22 comments are E1's.
- **"No unclear points" split** (DEC-3) — all 8 comments are E1's.
- **States its own assumption** — 16 of 19 comments are E1's.

Two themes are better supported: **stops at the atlas vocabulary** is 14 of 20 E1, but
corroborated independently by 6 E2 comments. **Narrow time window** is 12 of 25 E1,
corroborated by E2, E3, and E4.

Two themes run the other way: **verdict label contradicts its own findings** is driven by
E3 (7 of 9 comments), and **blanket abstention on DEC-4** is E2 only. E5 wrote no comments,
so E5's marks carry no documented rationale at all — four of the five weakest-item
conclusions in §3 rest on four reviewers, not five.
