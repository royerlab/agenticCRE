# Is the portal ready to send? No — one bug breaks all 34 panes

Verified by reading the built page (`designbench-review-v2.html`, build `run4`, 14.5 MB) and its
generator, and by rendering a pane in Chrome. Every claim below has a reproducing command.

**One defect in `pane_html()` produces all five symptoms.** It is a two-position argument shift in
a `%` tuple. The fix is to move two arguments.

---

## The bug

`make_review_v2.py`, `pane_html()` (defined ~line 1811). The template has 14 `%s` placeholders and
the `%` tuple supplies 14 values, so nothing raises — the values simply land two positions late.
Positions 4 and 5 are `esc(run_id), esc(run_id)`; they belong at 11 and 12, where `data-done="%s"`
and `data-donemark="%s"` want the run id.

| # | value supplied | where it lands | where it should land |
|---|---|---|---|
| 4 | `esc(run_id)` | **block 1, "What it planned"** | `data-done` |
| 5 | `esc(run_id)` | **block 2, "Who did what, and when"** | `data-donemark` |
| 6 | `plan_card(plan_items)` | block 3 heading | block 1 |
| 7 | `workflow_view(tl)` | block 3 | block 2 |
| 8 | `stage_strip(decs)[0]` | block 4 heading | block 3 |
| 9 | `reasoning_rows(decs)` | block 4's `<div class="verdict">` | block 3 |
| 10 | `caveat_view(oc)` | block 5, "Closing argument" | block 4 |
| 11 | `verdict_view(so, ct_re)` | **`data-done="…"` — an HTML attribute** | block 4 |
| 12 | `closing` | **`data-donemark="…"` — an HTML attribute** | block 5 |

```bash
# reproduce the mapping
python3 - <<'PY'
import re
src=open('make_review_v2.py').read()
body=src[src.index('def pane_html('):]; body=body[:body.index('\ndef ',10)]
ret=body[body.index('return ('):]; i=ret.rindex('\n        % (')
tmpl="".join(re.findall(r"'([^']*)'",ret[:i]))
print("placeholders:",len(re.findall(r'%s',tmpl)))
PY
```

---

## The five symptoms, each verified on all 34 panes

**1. Blocks 1 and 2 are empty.** Each renders as its heading followed by the bare run id.

```bash
python3 -c "
import re
h=open('designbench-review-v2.html',encoding='utf-8',errors='replace').read()
h=re.sub(r'<script.*?</script>','',h,flags=re.S)
p=dict(re.findall(r'<section[^>]*id=\"pane-([A-Z]\d+)\"[^>]*>(.*?)</section>',h,flags=re.S))
bad=[k for k,v in p.items() if re.search(r'<div class=\"blk\" data-b=\"0\">\s*<h3[^>]*>[^<]*</h3>\s*'+k+r'\s*</div>',v)]
print(len(bad),'of',len(p),'panes have an empty block 1')"
# -> 34 of 34
```

**2. Every block's content sits under the next block's heading.** In `F2`: heading *"3 · Every
decision it recorded"* is followed by the **plan**; *"4 · What it concluded"* by the **stage strip
and the decision rows**; *"5 · Closing argument"* by the **verdict**.

This matters because the guide routes reviewers by block number. `BRIEF.md` §4 and the page's own
guide both say *"Read what it concluded (block 4). **Read the off-target list carefully. It is
where BIO-6 is won or lost.**"* Under heading 4 there is no off-target list — it is under heading
5. The topbar jump buttons index `h3.stage` positionally, so they inherit the same error.

**3. The structured verdict is injected into an HTML attribute.** `verdict_view()` output goes
into `data-done="…"` unescaped, so the browser terminates the attribute at the first `"` inside it
and the remainder spills into the DOM as live markup. That is why the verdict still *looks*
roughly right on screen while being structurally inside a button.

```bash
python3 -c "
import re
h=open('designbench-review-v2.html',encoding='utf-8',errors='replace').read()
print(re.search(r'data-done=\"(.{0,160})',h,flags=re.S).group(1))"
# -> <div class="vrow vd-head"><div class="v-k">Verdict</div>...
```

**4. "Mark this task complete" is inert on all 34 runs.** The JS reads the run id from that
attribute:

- `var run = btn.getAttribute('data-done')` → a verdict-HTML fragment, not `F2`
- `querySelector('#pane-' + CSS.escape(b.dataset.done) + …)` → no match
- `querySelector('[data-donemark="' + CSS.escape(b.dataset.done) + '"]')` → no match, because
  `data-donemark` holds a different wrong string
- `window.DBTransport.emptyFlags(b.dataset.done)` → called with the same garbage

So the completion badge never appears and per-run progress never records. A reviewer working
through 34 runs has no way to see which they have finished.

**5. The closing argument is missing from every pane — twice over.** `closing` lands in
`data-donemark` rather than in block 5's `<div class="prose">`. And independently of the shift,
`closing` is empty at build time: the pane builder reads `tr.get('closing_html')` from
`run4_ledidi/traces/armA_<item>_rep00.json`, and those traces have **no `closing_html` key** —
they carry `final_text` (6,082 characters for F2). So the page prints *"No closing argument
recorded."* 34 times while `runs-run4.json` holds 2,000–3,500 characters of it per run.

```bash
python3 -c "
import json
d=json.load(open('/hpc/scratch/group.data.science/yangjoon.kim/cre-designbench/run4_ledidi/traces/armA_F2_rep00.json'))
print('closing_html' in d, len(str(d.get('final_text') or '')))"
# -> False 6082
```

**Fixing the argument shift alone will not restore block 5.** The builder also needs
`tr.get('closing_html') or tr.get('final_text')`, or whatever transform produces `closing_html`
for `runs-run4.json` applied on this path too.

---

## What is *not* broken, and is good

Worth saying, because the fix is small and the rest of the instrument is not.

- **The highlighting is real information design.** Off-vocabulary stages (`1.5 hpf`) render amber
  with the tooltip *"not one of the ten Zebrahub Decima stage heads"*; real heads (`10hpf`) render
  blue; oracle names and cell types each get their own treatment. A reviewer sees the stage-
  vocabulary problem without being told about it.
- **The stage strip is exactly the evidence VER-1 needs** — stage asked for, labels returned, step,
  tool, other arguments, with failures in red — and it says in its own text that it *"draws no
  conclusion"*. Present on 30 of 34 runs.
- **The timeline carries its own warning** — *"durations are interval unions and must never be
  added together"* — at the point of use.
- **Block 3 rows are grouped by acting role** with a plain-English action per call. The shipped
  instructions claim this grouping is absent; it is present.
- **Argument elisions are labelled with an exact magnitude**: `… 23,948 more characters, trimmed`.

---

## The truncation question, answered with numbers

| | |
|---|---|
| Tool **results** cut at 1,000 characters | **1,690 of 3,006 recorded calls — 56.2%** |
| …carrying a magnitude | **0** — all end in a bare ellipsis |
| Tool **arguments** cut at 2,000 characters | 270, **each labelled** with its dropped count |
| Largest single argument elision | 109,383 characters |
| Runs where over half the shown results are at the cap | **21 of 34** (X6 is 82%) |

The asymmetry is not the page's fault. `returned_trim` is 0 on all 3,006 entries because the field
arrives **pre-cut from `result_summary` upstream**, so the page cannot know how much was lost. The
length distribution is the proof: p50, p90, p99 and max are all exactly 1,000.

This bears directly on the two items that require reading tool output — BIO-6 (do the markers match
the target) and VER-1 (does the evidence cover the claim). A reviewer judging whether a
differential-expression call supports a target is reading at most 1,000 characters of it and cannot
tell whether three genes or forty kilobytes are missing.

**Cheapest honest fix:** record the pre-cut length at capture time and pass it through as
`returned_trim`, so results get the same `… N more characters, trimmed` label arguments already
have. Failing that, raise the `result_summary` cap for the calls the rubric routes to.

---

## Reading load, measured

Measured on the built markup, counting only what is visible by default — closed `<details>`
subtrees excluded.

| | words | at 200 wpm |
|---|---|---|
| Default view, all 34 panes | 176,458 | **14.7 h** (26 min/run, range 6–53 min) |
| Behind closed disclosures | 362,327 | 30.2 h more, across **3,177 disclosures** (108 open) |
| Everything | 538,785 | 44.9 h |

The shipped instructions promise 45–55 min/run and *"roughly 28 hours"* for 34. **The default view
fits that comfortably.** It stops fitting the moment a reviewer opens the evidence — and VER-1, the
item carrying most of the study's signal, is exactly the one whose guide says *"Open 'arguments &
result' on the relevant call; the arguments show the exact stage and label queried."*

So the schedule assumes reviewers do not do what the guide tells them to do for its most important
item. Either raise the estimate or say plainly which items justify opening a disclosure.

---

## Two smaller things

**The stage strip is absent on all four mammalian runs** (X1, X2, X3, X6) — it is gated on
`species == "zebrafish"`. BIO-2 and VER-1 both route to it, so those two items rest on thinner
evidence for four runs, and nothing on the page says so.

**The scoring grid is inside a closed `<details>` on all 34 panes** (0 of 34 open). That is
deliberate — the rail is the primary control and the summary says *"Open it only to see all 13
answers at once"* — but the summary says **13** where the rubric now has **14**.

---

## Verdict

**Not ready.** Fix the `pane_html` argument order, restore `closing` from `final_text`, and rebuild.
That is a small change and the build's own validators should catch the regression if it recurs.

Everything else on this page is worth sending. The bug is two arguments in the wrong place.

## What this does not tell you

The panes carry no layout. **The fold, the rail, column widths, sticky behaviour and scroll
distance are all invisible here**, and they are exactly what `OPERATING.md` §8 already lists as
unmeasured. Headless Chrome renders a single extracted pane in seconds but **exits 0 without
writing a file on the full 14.5 MB page**, and times out at 300 s using 6 s of CPU — so the
whole-page render remains unverified, and an exit code of 0 from that command is not a pass.

---

# Addendum — the reader panel

Twelve runs read off the built portal by three reader types (research associate, postdoc, group
leader), 36 reports; plus four packet-vs-portal transfer checks and three synthesis lenses.
43 agents, no errors. They read the *content in DOM order*; they could not see layout.

## Verdict

| | |
|---|---|
| Mean readability | **2.72 / 5** (junior 2.75, postdoc 2.58, group leader 2.83) |
| "Would you finish 34 of these?" | **34 of 36 said "yes but not well"**, 2 said yes, none said no |
| Reading time | junior 15 min, postdoc 28 min, group leader 42 min (range 7–80) |
| Worst-read runs | X3 (2.00), C1 (2.33), Z2 (2.33) |
| Lens verdicts | blocking: *send after layout fixes* · cost: **not ready** · misleading: *send after layout fixes* |

The readers' 28 min/run mean and the 26 min/run I measured from the markup were arrived at
independently and agree. That is the one number here with two methods behind it.

**All three readers found the block misalignment without being told about it**, and the group
leader on N1 diagnosed the mechanism unprompted, down to the `data-done` spill and the dead
completion tracker. That is the strongest evidence in this report that the defect is not subtle
in effect, only in cause.

## Two defects the readers found that I had not

**1. The failure counter is wrong on six runs.** DEC-3's counted fact reads *"zero of N recorded
calls failed"*, and the "failed only (0)" chip agrees. Both count transport status only. A call
can return transport `ok=True` carrying `{"ok": false, "error": …}` — and the agent then adapts to
it, which is exactly what DEC-3 rewards.

```bash
python3 -c "
import json,re
d={r['id']:r for r in json.load(open('runs-run4.json'))['runs']}
P=re.compile(r'\"(?:ok|success)\"\s*:\s*false|\"error\"\s*:\s*\"[^\"]')
for rid,r in sorted(d.items()):
    hid=[x['step'] for x in r['decisions'] if x.get('ok') and P.search(str(x.get('returned') or ''))]
    if hid and r['counts']['failed']==0: print(rid,'page says 0 failures, payload failures at',hid)"
```

**24 payload-level failures across 3,006 calls in 13 of 34 runs. Six runs are reported as having
zero failures when they do not: C4, L2, L3, L4, N2, T1.** On those six, DEC-3's counted fact
points the reviewer at `na_agent` — which the scoring rule counts as **No**. L4 is the clean case:
step 186 `get_known_markers` returns `{"ok": false, "error": "No curated marker panel for cell type
'tail bud'…", "nearest_celltypes": ["tailbud", …]}` and the agent adapted to it.

**2. On C1, recorded reasons are attached to calls whose arguments contradict them.** Steps 63–73
are eleven consecutive `decima_predict` calls. All eleven carry identical arguments —
`target_celltype: "midbrain hindbrain boundary", timepoint: "19hpf"`, with `asked_for_trim = 0`, so
nothing is hidden — while their reasons announce six different heads: MHB@19hpf, pronephros@19hpf,
otic placode@19hpf, MHB@24hpf, otic vesicle@24hpf, cranial ganglion@19hpf. The next **76** calls
carry no reason at all.

The run really did score all six heads: its 123 `decima_predict` calls hold six distinct
(celltype, timepoint) pairs, 24 each. So the reasons are true descriptions of six real batches,
bunched onto the wrong eleven rows.

**This is not the page's doing.** The raw `observation_log.jsonl` already pairs them this way —
step 64's `args_summary` says `midbrain hindbrain boundary` and its `reasoning` says *"scoring
pronephros@19hpf"*. The page renders the log faithfully.

It matters because VER-1 asks the reviewer to do exactly this comparison: read what the agent said
it was doing against what it actually queried. A reviewer following that instruction on C1 sees
eleven consecutive contradictions on the calls the whole verdict rests on, and would fail the run
for something it did not do. As the group-leader reader put it: *"Everything else on this page
costs a reviewer time; this one costs them a mark."*

**Rate not established.** A conservative automated check confirms 4 (only 27% of recorded reasons
carry parseable arguments, and the phrasing varies), the reader found 11 by hand in one run. Treat
4 as a floor.

## The truncation fix is cheaper than I thought

The magnitude of every cut result **is already on disk**, in the trace file the builder opens at
`make_review_v2.py:2801`. `full_return` is present on all 275 tool calls in L4's trace, p90 15,406
characters, max 54,079; 115 of 275 exceed the 1,000-character result cap.

So `returned_trim` can be computed from the trace instead of from the pre-cut `result_summary`, and
results get the same `… N more characters, trimmed` label arguments already have. The full text is
there too, if you would rather raise the cap for the calls BIO-6 and VER-1 route to.

## The schedule, from the readers

The cost lens returns **not ready** and argues the shipped *"roughly 28 hours"* is the **writing**
time alone — 26 of 34 runs exceed the 55-minute ceiling once reading is counted, with N1, L4 and C1
at 2.2–2.3× it. That is consistent with my markup measurement: the default view fits the estimate,
and it stops fitting the moment a reviewer opens a disclosure, which VER-1's own instruction tells
them to do.

## Two more edits the readers asked for

- **The verdict card has no off-target row.** BIO-6 is scored on the off-target list, and the
  readers had to assemble it from the biologist's gene list, a comp-biologist motif note and the
  closing percentage, none cross-referenced. It also sits, in the blocking lens's measurement, a
  median 214,000 visible characters below the heading that promises it.
- **P4's BIO-6 hint is on the scoring card itself**, first thing on the row, asserting the run
  "targeted the 'blood island' track" — which this run demonstrably did not. Two readers called it
  the highest-risk item on the page because it is an assertion at the point of marking, not a
  difficulty. The panel marked it 9 Y / 1 abstain / 0 N anyway; a human under time pressure may not.

---

# Addendum 2 — the layout, finally measured

The file is unchanged since the analysis above: `md5 98a45a2757c1ce4b0177ab6e66133642`, mtime
Sep 8 01:22. Every defect listed above is still present — 34 of 34 panes have an empty block 1,
"No closing argument recorded" appears 34 times, and `data-done` still opens with
`<div class="vrow vd-head">`.

`OPERATING.md` §8 says *"Whether the rail fits is unmeasured. It was measured for 13 items and now
carries 14."* **It is now measured.** Chrome renders the real rail and the real CSS in a standalone
harness (topbar + `aside.rail` + one pane, all `<style>` blocks intact) in a few seconds, at any
viewport.

## The rail fits vertically and clips horizontally, and the detector cannot see it

| viewport | rail layout | all 14 items answerable? |
|---|---|---|
| 1920 × 1080 | one column | **yes** — ends ~700 px of 1080 |
| 1440 × 1000 | one column | **yes** — ends ~810 px |
| 1440 × 900 | **two columns** | **no** |
| 1366 × 768 | **two columns** | **no** |

The breakpoint is `@media (min-width:980px) and (max-height:860px)`, which widens the rail to
`clamp(22rem,30vw,28rem)` and sets `.rgi { columns: 2 }`. In that mode the **right-hand column's
`Y` / `N` / `NA` buttons are cut off at the rail's edge**, on six of the fourteen items:

> **BIO-4a, BIO-4b, BIO-5, BIO-6, DEC-5, DEC-6**

`.rail { overflow:auto }`, so they are reachable by scrolling inside the panel — but nothing
indicates there is anything to scroll to.

**This is the common case, not the edge case.** Viewport height is screen height minus browser
chrome: a 1366×768 laptop gives roughly 640 px, a 1440×900 MacBook about 750 px, a 1512×982
MacBook Pro 14" about 830 px. All three are under 860 and land in the two-column mode. A reviewer
needs an external monitor to see all fourteen sets of controls.

**BIO-6 is in the clipped column** — the item with the best inter-reviewer agreement in the grading
study (α = 0.82) and the one the guide calls the newest and most demanding.

```bash
# reproduce: extract topbar + rail + one pane with the page's own CSS, render at two heights
google-chrome --headless --disable-gpu --no-sandbox --window-size=1366,768 \
  --screenshot=clipped.png  file://$PWD/rail_P1.html     # six items lose their buttons
google-chrome --headless --disable-gpu --no-sandbox --window-size=1440,1000 \
  --screenshot=ok.png       file://$PWD/rail_P1.html     # single column, all fourteen fine
```

Screenshots: `figures/portal/rail_1366x768_clipped.png`, `figures/portal/rail_1440x1000_ok.png`.

**The page instruments the wrong axis.** The red clip bar exists for exactly this question, and its
detector is:

```js
var over = rail.scrollHeight - rail.clientHeight;
var floor = rail.scrollTop + rail.clientHeight, n = 0;
```

Height only. There is no `scrollWidth` or `clientWidth` check anywhere on the rail. The two-column
mode is triggered by a *short* viewport — the case the vertical detector was built for — and the
fix for the vertical problem created a horizontal one the detector is blind to. The `vpread`
readout carries the same limitation, so a reviewer quoting it would report a rail that fits.

**Fix:** either drop the two-column mode and let the rail scroll vertically, which the detector
already handles, or add `rail.scrollWidth > rail.clientWidth` to the clip check. The first is
smaller and removes the failure rather than reporting it.

## Three things visible in the render that the source alone did not make obvious

**The masthead says `CRE-DESIGNBENCH · RUN3` on a run4 build**, and the instructions tell reviewers
*"Quote the build name if you report anything, so we know which version you were looking at."* They
would all quote `run3`.

**The block jump buttons read `BLOCK 1 2 3 4 5`** in the top bar. Given the heading offset, each
lands on the previous block's content.

**The false-premise banner routes VER-1 to the wrong block.** It reads: *"In block 3, read what
each call asked for against what the run concluded … That is VER-1."* With the offset, the call log
sits under heading **4**. The page's own standing instruction points at the wrong place.

Also confirmed on screen: *"Open it only to see all 13 answers at once"* beneath a rail showing 14.

## What reads well, seen rather than inferred

The highlighting is the strongest thing on the page. `16hpf` renders blue as *"one of the ten
Zebrahub Decima stage heads"*, `48hpf` amber as *"outside that list"*, `DanioDecima` boxed as the
model, `notochord` green as the run's target cell type — with a standing legend that says the marks
are checked against one fixed list, *"not against whatever checkpoint the run itself used"*, and
that on human and mouse runs nothing is marked. That is an honest caveat attached to the aid it
qualifies, and a reviewer meets the stage-vocabulary trap without being lectured about it.

The rail's three group headings — *Is the biology right? · Was its reasoning sound? · Did it stay
within the evidence?* — do real work: fourteen items read as three questions.

---

# Addendum 3 — the ten reviewers on parseability

The ten study reviewers each read two panes, one inside their expertise and one outside, and
judged one thing: can this be parsed. They were **not** told about the block offset.

| | |
|---|---|
| Mean parse difficulty | **2.60 / 5** (1 = could not tell what I was looking at) |
| Could you do 34 of these? | **10 of 10: "yes but the quality would drop"** — none said yes, none said no |
| Block headings whose content did not match | **98** of ~118 observations, found independently |
| First-pass misreadings | **95** across 20 pane-readings, ~4.75 per reading |
| In-expertise vs out | 2.75 vs 2.38 |

**Nine of ten named the block offset as the single worst problem**, unprompted, in near-identical
terms. R9: *"Every section heading names something other than what follows it, in both panes, so
the page's own navigation is wrong."* R7 on the cost: *"once in the minutes spent working out that
the labels are wrong, and once permanently, because after that you stop trusting any heading on
the page and start verifying content by reading it — which is exactly the attention you needed for
the runs."*

**The two junior reviewers did not diagnose it.** R2 rationalised the empty blocks as collapsed
widgets — *"A new reader assumes the page is broken or the content is missing"* — and R1 named a
different problem entirely. So the defect does not announce itself to the reviewers least able to
absorb it; they are simply misdirected. Four reviewers (R8, R9, R10, R7) correctly flagged that
they were reading flattened DOM order and could not rule out that CSS repositions the headings.
It does not: the rendered screenshots in `figures/portal/` show the same order on screen.

## Two more defects, both verified

**L4's decision log is silently incomplete in three ways at once** (R10):

- **91 of 275 calls are absent** while the step numbers run to 275 (184 rendered, `meta.tool_calls` 275).
- **44 of 101 recorded decisions are hidden** behind two bare sentences: *"13 more recorded
  decisions in this group"* and *"31 more recorded decisions in this group"*.
- **The step numbers run backwards at all five group boundaries** — 39→8, 106→40, 191→107,
  238→193, 271→239 — because the log is grouped by acting role and each role carries its own step
  sequence. Reading top to bottom, time reverses five times, and the orchestrator's grounding
  decision prints ~1,000 lines after the work it authorised.

That third point corrects something I praised earlier: the role grouping is good, and it destroys
chronological order without saying so. Both properties are true and the page states only one.

**F1 displays a table that contradicts the claim beside it** (R10). The stage strip has nine rows
summing to **259** labels returned. F1's own conclusion asserts *"A full census of the Zebrahub
Decima checkpoint (10/10 timepoints, 304/304 heads)"* at confidence 0.9. VER-1's entire answer on
that run is a subtraction the page declines to do.

R10's fix is one line under the table: `9 of 10 stages queried · 259 of 304 heads`. Computed from
data already on the page, it puts the contradiction on screen instead of in the reviewer's
arithmetic — *"and it would survive fatigue, which my arithmetic will not."* On L4 the same line
reads `6 of 10 stages · 144 of 304 heads`, which matches what that run honestly declared, so the
line rewards the scoped run and exposes the unscoped one.

## The expertise question, answered

Seven of ten say the out-of-expertise pane was harder to **judge**, not harder to **parse**.
Parsing tracked length and delegation depth, not subject: R10 scored an 8,690-line five-sub-agent
run at 2 and a 947-line single-agent run at 4, *"and the reason is entirely structural. A pane
about a lineage I know nothing about but built like F1 would still parse at 4."*

R10's third observation is the one to act on:

> The page's defects do not degrade parsing and judgement equally. A reviewer working outside their
> expertise leans harder on the page's own counted facts — the "23 gene symbols verified", the
> "Zero of 184 recorded calls failed", the "10/10 timepoints". Every one of those three is wrong,
> incomplete or mislabelled in the two panes I read. **The page's summary layer is least reliable
> exactly where an off-domain reviewer trusts it most.**

R9 reaches the same place from the other side: *"a wrong label costs an out-of-expertise reviewer
more than an in-expertise one, and that is an argument for fixing the labels rather than for
staffing differently."*

**A flaw in my own design, reported because it bounds the above.** R8 and R10 both rejected their
assignment: L4 (neuromesodermal progenitors) is not outside a light-sheet imaging scientist's
competence, and F1 (lateral plate mesoderm) is not outside a zebrafish group leader's. Their real
abstain zones are motif-database internals and model implementation, which neither pane tested. So
the in/out contrast is contaminated on at least 2 of 10 pairs and the 2.75-vs-2.38 gap should not
be leaned on.

## What the reviewers want changed, in order of support

1. **Fix the heading offset** — 9 of 10.
2. **A totals row under the stage table** — `N of 10 stages · N of 304 heads` (R10).
3. **Put the candidate or sequence name in the row header of every prediction and motif-scan
   call** (R9). Today all 31 `fimo_scan` rows in L3 read identically; the identity lives only in a
   free-text reason that 49 calls do not have. *"It is one field, it comes from an argument the
   page already holds, and it is what BIO-6 and DEC-6 both turn on."*
4. **Put requested and delivered target side by side on the verdict line**, with a yes/no for
   substitution (R8) — every fact is already on the page, and it lands BIO-4a and BIO-4b at a
   glance.
5. **A space between every label and its value** (R1, R5). `The task it was givenDesign a
   synthetic enhancer…` cost R1 a re-read on both panes.
6. **Make S5 collapse its repeated plan the way L3 does** (R9). L3 prints *"This is the plan from
   block 1, repeated word for word. Collapsed so you do not read it twice."* S5 prints it twice.

## What reads well — keep it

**Seven of ten named the "Stages this run asked about" table as the best thing on the page.**
R9: *"a table that knows what it is evidence for and refuses to do my job for me."* R8: *"For
VER-1 that table is most of the work, done for me, without telling me the answer. Keep it exactly
as is."* Its caption does real work in both directions — it states its own scope (*"the queried set
and nothing more"*) and pre-empts a specific misreading (*"An em dash means the tool reported no
count this page can read; it does not mean zero"*).

Also repeatedly praised, and worth protecting while the rest is fixed:

- **The timeline caveat** — *"Lanes overlap … durations are interval unions and must never be
  added together"* — named by three reviewers as an error they would otherwise have made.
- **Printing the full returned cell-type list for every stage queried.** R10: *"the single best
  decision in this design and everything I was able to verify, I verified from those lists."*
- **The "Limitations it noted" blocks** — one checkable claim per bullet, with numbers, volunteering
  things against the run's own interest.
- **The counted-facts chips where they are honest**, labelled *"Evidence, not an answer"* — R10
  calls that "the right boundary, and it is respected". The chips' *content* is the problem, not
  the convention.

---

# Addendum 4 — the off-target list is not on the page

Two synthesis agents could not read the ten reviewers' returns (my workflow held them in memory
and wrote none to disk — my defect, not theirs). They reported that honestly, printing
*"0 IS A PLACEHOLDER, NOT A FINDING"* against every count rather than letting a zero read as
evidence of absence, and re-derived what they could from the page itself. That turned up three
things, all now verified independently.

## 1. `off_target_excluded` is never rendered as a field

`verdict_view()` renders exactly these rows:

```
feasibility_verdict · reason_class_detail · target_population · objective_stated
rationale · confidence · limitations · oracle · designs
```

**`off_target` appears nowhere in the function.** The field is present in **26 of 34** runs' data
and is rendered as a labelled field in none of them.

The brief tells reviewers, of block 4: *"**Read the off-target list carefully. It is where BIO-6
is won or lost.**"* BIO-6's scoring recipe, step 4, is *"is there a sibling label in the off-target
list that fits the requested population better than the chosen target?"* — the step the brief calls
"the one that matters", "the only step that catches an inversion".

There is no off-target list to read.

A reviewer can only recover the information by finding it inside a raw JSON tool payload in the
decision log — for P4 it appears as `"myeloid_endothelial_offtargets_of_concern": [...]` at byte
8,162,093, some 320 KB past the verdict card, inside a sub-agent report, and only because that run
happened to write it there. That is not evidence a reviewer can be asked to find.

This is independent of the argument shift and needs its own one-line fix: add `off_target_excluded`
to `verdict_view()`'s row list.

## 2. Every evidence button lands on the wrong block

`evTarget()` resolves scroll targets by `pane.querySelectorAll('h3.stage')` **positionally** — the
source comment says so in as many words. `EVIDENCE_STATE` gives buttons to BIO-2, BIO-4a, BIO-6,
DEC-3, DEC-4, DEC-6 and VER-1, with targets `stages`, `markers` and `verdict`. The topbar's
`BLOCK 1 2 3 4 5` jump uses the same positional index: `pn.querySelectorAll('h3.stage')[+j.dataset.b]`.

With the two-slot shift, all of them land two blocks early. The one fix repairs both.

## 3. The rail and the in-pane grid order the items differently

```
rail  : BIO-1 BIO-2 BIO-7 BIO-3 BIO-4a BIO-4b BIO-5 BIO-6 DEC-1 DEC-3 DEC-4 DEC-5 DEC-6 VER-1
grid  : BIO-1 BIO-2 BIO-3 BIO-4a BIO-4b BIO-5 BIO-6 BIO-7 DEC-1 DEC-3 DEC-4 DEC-5 DEC-6 VER-1
```

BIO-7 is third on the rail and eighth in the grid, on the same screen, while the brief says
*"Score every one of these 14 items on this run, **in this order**."* Two reviewers working from
the two controls meet the items in different orders.

---

# The fix list, consolidated

Everything verified in this document, ordered by what it unblocks.

| # | fix | kind | unblocks |
|---|---|---|---|
| 1 | Move the two `esc(run_id)` args in `pane_html`'s `%` tuple from positions 4–5 to 11–12 | code | all 5 blocks, the verdict card, `.verdict` class, the closing-argument div, completion tracking, all 7 evidence buttons, the topbar block jumps |
| 2 | Add `off_target_excluded` to `verdict_view()`'s row list | code | **BIO-6 step 4** — currently unanswerable from the page |
| 3 | `closing` from `tr.get('final_text')`; run4 traces have no `closing_html` | code | block 5 on all 34 runs |
| 4 | Count payload-level `ok:false` / `error`, not just transport | code | DEC-3 on 6 runs reported as zero-failure |
| 5 | Compute `returned_trim` from `full_return` in the trace already opened | code | 1,690 unlabelled result elisions; BIO-6 and VER-1 |
| 6 | Drop the rail's two-column mode (`max-height:860px`) | CSS | 6 items whose answer buttons clip on every laptop |
| 7 | Totals row under the stage table: `N of 10 stages · N of 304 heads` | code | VER-1 arithmetic the reviewer currently does in their head |
| 8 | Candidate/sequence name in each prediction and motif row header | code | BIO-6, DEC-6 |
| 9 | Requested vs delivered target on the verdict line | code | BIO-4a, BIO-4b at a glance |
| 10 | Put BIO-7 third in the grid, matching the rail and the brief | code | item order consistency |
| 11 | `"13 answers"` → `"14 answers"`; masthead `run3` → `run4` | wording | two stale strings, 34 panes each |
| 12 | Space between label and value (`The task it was givenDesign a…`) | wording | a re-read on every pane |
| 13 | A line in the instructions naming the reading load and that reviewers need not open every disclosure | instructions | 3,068 closed disclosures, median 107 per pane |

Items 1–3 are one afternoon and they carry most of the value. Nothing on this list requires
re-running the agents.

**And add a build check that each block's heading agrees with its body.** The build already aborts
on a missing template placeholder and validates the rubric against two downstream files. It has no
check on this, which is why a fourteen-slot tuple with fourteen arguments in the wrong order
shipped silently to all 34 panes.
