# Methods draft — the simulated reviewer panel

Written to ASD-STE100. Numbers are the V2 run (15-item rubric, portal build
`6795888f06559b05e57f9b2207c1e110`). Swap in the V1 numbers if you report that round instead.

---

## Short version (one paragraph)

We tested the review instrument with a simulated panel before we gave it to human reviewers. Ten
language-model reviewers each graded all 34 agent design traces against the 15-item rubric. Each
reviewer received a written profile that stated a role, a field of expertise, a set of blind
spots, and a marking habit. The profiles spanned five seniority bands, from a first-year research
assistant to a group leader with twenty years of experience. We also varied the backing model and
the reasoning effort with the band, so that the gradient was a difference in capability and not
only a difference in instruction. The three models were `claude-haiku-4-5-20251001`,
`claude-sonnet-5` and `claude-opus-5`. One agent graded one trace, and no agent saw another agent's
marks. This produced 340 score sheets and 5,100 marks, and every mark carries a written reason.

---

## Full version (two paragraphs)

**The panel.** We tested the review instrument with a simulated panel before we committed human
reviewers to it. Ten language-model reviewers each graded all 34 agent design traces against the
15-item rubric, which gave 340 score sheets and 5,100 marks. Each reviewer received a written
profile that stated a role, a field of expertise, a set of blind spots, and a marking habit. The
profiles spanned five seniority bands of two reviewers each. The bands ran from a first-year
research assistant to a group leader with twenty years of experience. We varied the backing model
and the reasoning effort with the band. Bands 1, 2 to 3, and 4 to 5 used
`claude-haiku-4-5-20251001`, `claude-sonnet-5` and `claude-opus-5` in that order, and the
reasoning effort rose from low in band 1 to extra-high in band 5. One agent graded one trace. No
agent saw another agent's marks, and no agent
graded more than one trace, so the design carries no order effect and no end-of-set fatigue. Each
agent read the same reviewer brief that a human reviewer receives, then read one trace as the
review page renders it, then returned a mark and a written reason for each of the 15 items. The
five permitted answers were Yes, No, not-applicable-by-item, not-applicable-by-agent, and abstain.

**The measurements and the controls.** We scored each item with Krippendorff's alpha for nominal
data and treated an abstain as a missing value. We scored a run with the instrument's own rule:
Yes passes, No and not-applicable-by-agent fail, and not-applicable-by-item and abstain are
excluded. We ran three further checks. First, three reviewers read eight traces a second time,
without access to their first marks, which gives a within-reviewer agreement to compare against
the between-reviewer agreement. Second, one auditor read each reviewer's own 34 sheets and
reported whether the mark pattern matched the stated profile. Third, three synthesis agents read
all sheets under separate questions and reported the rubric defects that the reviewers named.
Twelve (run, item) pairs are excluded from the agreement figures, because the rubric hint for
those items names that run and states what the reviewer will find.

---

## Limitations paragraph (report this with the numbers)

Two limits apply to every figure from this panel. The reviewers are language models that follow a
written profile, and they are not biologists. Read an agreement figure as a property of the rubric
item under reviewer disagreement of this shape. Do not read it as a forecast of what human
reviewers will agree on. The seniority band and the model capability are also confounded by
design, because we varied both together to make the gradient real. Any effect that we report by
band therefore has two supported explanations, and this study cannot separate them.

---

## Sentence that belongs in the Results, not the Methods

The panel recovered two defects in the review page from the traces alone, without being told that
either defect existed. This supports the use of the method as a check on an instrument.


---

## Model versions, recorded rather than estimated

The harness passes a model alias, not a version string. The per-call model id is recorded in the
workflow transcripts, and it resolves the same way in both rounds:

| alias | resolved model id | agents (V2) |
|---|---|---|
| `haiku` | `claude-haiku-4-5-20251001` | 68 |
| `sonnet` | `claude-sonnet-5` | 152 |
| `opus` | `claude-opus-5` | 157 |

The three counts sum to 377, which is the agent count of the V2 run, and no agent used more than
one model. V1 ran on 2026-09-08 and V2 on 2026-09-11, and both resolve to the same three ids.

Band to model: band 1 is `claude-haiku-4-5-20251001`; bands 2 and 3 are `claude-sonnet-5`; bands 4
and 5 are `claude-opus-5`. Reasoning effort runs low, medium, high, medium, high, extra-high
across R1 to R10 as `harness/v2/panel_v2.wf.js` records it.
