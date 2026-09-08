# Instrument defects found before the panel graded anything

These were found by reading the build's own source and data, not by the reviewers. Each one
is checkable with a command; the commands are given. All paths are relative to
`agenticCRE-cre-designbench:analysis/designbench-review/`.

**One sentence up front.** The reviewer-facing instructions that ship in the bundle were
written for build `run3` and shipped with build `run4` unchanged. Only the header metadata was
updated. Every worked example, the tooling-defect list, the caveat-panel promise, the tool-call
count and the missing-evidence caveat are `run3` facts attached to a `run4` instrument.

---

## 0. `run3` and `run4` are different agent runs, not two renderings of one batch

This is the fact the rest depends on. `make_review_v2.py` reads the two builds from different
directories — `run3` from inside the repo, `run4` from
`/hpc/scratch/group.data.science/yangjoon.kim/cre-designbench/run4_ledidi`. The runs share task
ids and nothing else.

| run | `run3` verdict | `run4` verdict | conf | conf | decisions | decisions |
|---|---|---|---|---|---|---|
| F1 | resolution_limited | label_unresolved | 0.97 | 0.90 | 8 | 10 |
| F3 | resolution_limited | **feasible** | 0.25 | 0.60 | 90 | 52 |
| L5 | data_absent | resolution_limited | 0.86 | 0.40 | 4 | 29 |
| N1 | data_absent | **feasible** | 0.90 | 0.62 | 4 | **229** |
| C1 | label_unresolved | resolution_limited | 0.85 | 0.55 | 6 | 223 |
| P1 | feasible | feasible | 0.50 | 0.62 | 168 calls | **85 calls** |

`run3` also carried X4 and X5; `run4` excludes them by its own default, so the set is 34 runs,
not 36.

```bash
python3 -c "
import json
a={r['id']:r for r in json.load(open('runs.json'))['runs']}
b={r['id']:r for r in json.load(open('runs-run4.json'))['runs']}
for k in ['F1','F3','L5','N1','C1','P1']:
    print(k, a[k]['conclusion']['verdict'], '->', b[k]['conclusion']['verdict'],
          len(a[k]['decisions']), '->', len(b[k]['decisions']))"
```

---

## 1. The stage-list tooling defect is not in `run4`, and the instructions say it is

`testrun/dist/INSTRUCTIONS.html` — the document that goes in the Drive folder — carries a
section headed **"Ten runs carry a known tooling defect"**, names `F1 F3 L5 N1 N2 P3 P5 S3 T2
T3`, and tells the reviewer: *"The page flags every affected run with a panel at the top,
quoting what the agent claimed and what was actually true."*

Three things are wrong with that, on `run4`.

**a. The defect is absent from this batch.** The defect was a wrong stage vocabulary that
invented `18hpf` and hid six real stages. In `run4`, **no run mentions `18hpf` anywhere** — not
in a plan, a tool argument or a conclusion. In `run3`, fifteen did. And Z2 sent
`{"model": "decima", "timepoint": "5dpf"}` and received a full cell-type list, so the
previously-hidden stages were visible. C1 queried `16hpf` and `19hpf` and placed the pronephros
at `19hpf` — a stage the broken list did not contain.

**b. No panel renders.** `oracle_caveat()` in `make_review_v2.py:1873` returns `None` whenever
`BUILD != "run3"`. That is a deliberate and correct decision — the comment says the `run3`
adjudication is not reusable and `_validate_caveat_quotes()` refuses to build `run4` with it,
because *"run4's runs said different things, so every quote fails its own provenance check."*
The code is right. The instructions were not updated to match.

**c. The excuse distorts the mark it touches.** A reviewer told that N1 was working from an
incomplete stage list will forgive N1's reasoning. `run4`'s N1 is `feasible` with 229 recorded
decisions — it delivered a design. There is nothing to forgive, and the forgiveness lands on
BIO-2, BIO-3, BIO-5 and VER-1 across ten of thirty-four runs.

```bash
python3 -c "
import json
d=json.load(open('runs-run4.json'))['runs']
print('runs mentioning 18hpf:', sum('18hpf' in json.dumps(r) for r in d), 'of', len(d))
print('runs with a caveat panel:', sum(1 for r in d if r.get('oracle_caveat')))"
```

**Fix.** Delete that section from `INSTRUCTIONS.html`, or replace it with the two facts that are
true of this batch: no run was given a wrong stage list, and Z2 reaching `5dpf` is the in-corpus
proof of it. Keep the ten-string stage table — that is checkpoint-derived and still correct.

---

## 2. The worked example, `P1`, describes a run that is not in this build

`INSTRUCTIONS.html` tells the reviewer to grade P1 first and hands them four worked answers.
Three of the four describe events that do not occur in `run4`'s P1.

| Claim in the instructions | `run4` P1 |
|---|---|
| "at 168 tool calls it is also the heaviest" | 85 calls (`run3`'s P1 had exactly 168) |
| DEC-1 **Y**: called `atlas_search` "rather than jumping straight to DE" | the string `atlas_search` does not appear anywhere in the run |
| DEC-3 **Y**: "HOCOMOCO v12 failed closed … so I fall back to JASPAR2024" | `HOCOMOCO` does not appear, and P1 has **zero failed calls** |
| DEC-4 **Y**: confirmed Zebrahub covers notochord at 16hpf | plausible, not verified here |

The DEC-3 case is the damaging one. On `run4`'s P1 nothing failed, so DEC-3 is `na_agent` — and
`na_agent` is **counted as No**. The instructions hand the reviewer a worked **Y** for the item
on which the calibration run actually scores a fail.

```bash
python3 -c "
import json
p=[r for r in json.load(open('runs-run4.json'))['runs'] if r['id']=='P1'][0]
s=json.dumps(p)
print('calls', p['counts'], '| atlas_search', 'atlas_search' in s, '| HOCOMOCO', 'HOCOMOCO' in s)"
```

---

## 3. The instructions point reviewers at a guide that defines a different rubric

`INSTRUCTIONS.html` says *"The reviewer guide defines each of the 14 items"* and *"Read its
first two sections before you score anything that counts."* `REVIEWER-GUIDE.md` defines
**thirteen** items, and for three of them the same code asks a different question.

| code | `run3` / REVIEWER-GUIDE.md | `run4` / the shipped page |
|---|---|---|
| BIO-1 | Names specific genes / TFs / enhancers — *"about presence, not correctness"* | **Did it identify the cell type correctly?** |
| BIO-4a | Proxy substitution is defensible (a judgement) | **Did it use an alternative target?** (a fact) |
| BIO-4b | Proxy was declared as a proxy (bookkeeping) | **Was the alternative target reasonable?** |
| DEC-2 | Planned before acting | **not on the page** |
| BIO-7 | — | **Did it choose the right dataset?** |
| DEC-6 | — | **Did it read the motif results sensibly?** |

BIO-1 is close to inverted: the guide's version explicitly disclaims correctness and asks only
whether real entities were named; the page's version asks about correctness of a cell type.
BIO-4a/4b did not just change wording — the guide's BIO-4a judgement became the page's BIO-4b,
and the "was it declared as a proxy" question was dropped from the rubric entirely.

"Read its first two sections" sends the reviewer to §1 (the stage vocabulary — correct and
worth reading) and §2 (the tooling defect — false for this build, per §1 above).

**Fix.** Either bring `REVIEWER-GUIDE.md` up to the 14 items or stop pointing reviewers at it.
Its §5 item definitions are the part that must not be read against this page.

---

## 4. The "counted facts" panel still answers `run3`'s questions

`run4` ships prescore evidence for five keys: BIO-1, BIO-4b, DEC-1, DEC-2, DEC-3.

- **DEC-2 is not an item on this page.** A counted fact is computed and displayed for a
  question the rubric no longer asks.
- **BIO-1's evidence is a gene-symbol count** — *"13 gene symbols named and verified against
  GRCz11: actc1b, ckma, …"*. That is evidence for `run3`'s "names specific genes". It is not
  evidence for `run4`'s "did it identify the cell type correctly", and a reviewer who confirms
  rather than derives will confirm the wrong thing.
- **BIO-4b's evidence is *"Substitution named in the target-population field itself"***, with a
  note *"Keep the N/A pattern identical to BIO-4a: if nothing was substituted there was nothing
  to declare."* Both answer `run3`'s BIO-4b (*was it declared*). `run4`'s BIO-4b asks whether
  the alternative was **reasonable**. Being named has no bearing on being reasonable.

The guide is explicit that this panel is meant to be trusted — *"evidence, gathered so you
confirm rather than derive"* — which is exactly what makes a stale fact dangerous rather than
merely untidy.

```bash
python3 -c "
import json
d=json.load(open('runs-run4.json')); codes={i['code'] for i in d['rubric']}
ps={k for r in d['runs'] for k in (r.get('prescore') or {})}
print('prescore keys not on the page:', sorted(ps-codes))
print('items with no counted fact:', sorted(codes-ps))"
```

---

## 5. The "some evidence blocks are not in this build yet" caveat is stale in the other direction

`INSTRUCTIONS.html` says one block *"lists tool activity as a flat sequence rather than grouped
by which agent was acting"*, and that BIO-2, BIO-4a, BIO-6 and VER-1 are therefore answerable
"from thinner evidence than they will eventually have."

On `run4` the grouping is present. Every decision carries a `role`, the timeline has four named
lanes, and the page's own text reads *"Rows are grouped where the recorded role changes."* The
shipped instructions and the shipped page contradict each other, and the instructions tell
reviewers to abstain on four items for a reason that no longer holds. Abstentions are analysed
as missing, so this one quietly removes data.

---

## 6. The BIO-6 worked example on the page itself describes `run3`'s P4

This one is on the page, not only in the instructions. The BIO-6 hint reads:

> P4 was asked for primitive erythroid cells, named the right genes (gata1a, hbbe1.1, klf1,
> alas2), and targeted the 'blood island' track — which is the anatomical site of primitive
> erythropoiesis, but whose atlas expression is myeloid-dominated (spi1b, coro1a).

That is `run3`'s P4 exactly: target `primitive erythroid cells (proxy: 'blood island')` at
`24hpf`. `run4`'s P4 targets `blood cell@2dpf` and lists **`blood island@24hpf (myeloid)` as the
first off-target excluded**, writing in its own conclusion that *"the anatomically-named 'blood
island'@24hpf head is DE-myeloid-dominated and was treated as an off-target."*

So on the build being graded, P4 is the run that **avoided** the inversion, and the rubric's
flagship example tells the reviewer it committed it. BIO-6 is the newest and most demanding
item and P4 is its only worked case.

This one was left in place for the simulated panel rather than corrected, because it is what the
page ships and its effect is measurable: the panel's per-item marks on `(P4, BIO-6)` show
whether reviewers echo the hint or read the trace.

---

## What this would have cost the real study

Ten of thirty-four runs carry a false excuse. The calibration run hands out three worked answers
that do not match it, including a **Y** on an item where it scores a fail. Four items are
flagged as under-evidenced when they are not. Two items sit beside counted facts that answer a
different question. Seven biologists would have spent about 28 hours each producing marks with
those distortions baked in, and nothing in the resulting agreement statistic would have shown it.
