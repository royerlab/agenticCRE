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
