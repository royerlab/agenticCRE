# Verification harness — workstream B

Checks for `designbench-review-v2.html`, the blinded scoring page built by
`../../../make_review_v2.py`.

All paths are derived from this directory's own location, so these run from a fresh
checkout with no editing. Every script follows one exit convention:

| exit | meaning |
|---|---|
| 0 | the checks ran and passed |
| 1 | the checks ran and something failed |
| 2 | usage error — **the checks did not run.** Not a failure, and not a pass |

Exit 2 exists because a usage error and a real failure look identical in a CI log,
and both have been misread on this branch. If a script prints `USAGE ERROR`, no
check was evaluated.

## Run everything

```bash
cd analysis/designbench-review
python3 make_review_v2.py                      # rebuild first; the checks read the build
scratchpad/engB/verify/run_all.sh designbench-review-v2.html
```

`run_all.sh` runs the static gate then the browser checks. On a loaded login node the
browser checks time out — **a timeout is not a pass.**

## The static gate — runs anywhere, no browser

| script | covers | does NOT cover |
|---|---|---|
| `check_static.py` | tag balance in markup and in the script payload, zero `<mark>` inside a tag, `<meta charset>`, the Google Fonts deferral and its `<noscript>`, external-reference census | anything about layout, and anything the renderer builds at runtime. **"panes: 0" is correct** — panes are built in the browser |
| `check_sticky.py` | the pinned rail: breakpoint, `--railfloor` agreeing with the media query, cascade order, the clip warning, the viewport readout, the short-screen fallback, and that the advisory note gate is advisory | **whether the rail FITS.** No script here can measure height. That question needs a browser, or the reviewer's own window |
| `check_vocab.py` | the five wire values are the complete `data-set` vocabulary, a bare `NA` is unreachable, the NA control carries no value, the expansion offers exactly the two real values, the keyboard still reaches all five | whether a click actually writes a mark. That is `check_scoring.py`, which needs a browser |
| `check_one_writer.py` | exactly three functions write a mark, `setMark` resolves the canonical `td.sc[data-rv]` and dispatches `change`, the rail reads `data-needcmt` rather than setting it | runtime behaviour. It proves the *structure* that makes two marks impossible, not that a mark round-trips |
| `check_flag_rows.py` | the FLAG rows this page emits survive `score_report.py`, and a flag does not inflate an item's mark count | the rest of the reader. Needs `score_report.py` as its second argument |
| `check_pure.js` | pure functions lifted out of the built page and run under node: gist construction, glossary substitution, the number extractor | anything needing a DOM. Needs `runs.json` as its second argument |
| `check_terms.js` | the term table ships, definitions are non-trivial, and per-run term detection is **bounded** — `ISM` is not reported from `ISM_random_seed_42` alone | whether the strip renders. It tests the detection function, not the markup |

## The browser checks — cannot run on this login node

`check_rail.py`, `check_deeplink.py`, `check_scoring.py`. They drive headless Chrome.
Chrome has returned exit 124 (timeout) on every attempt for days at load ~18, so
**everything the static gate cannot see is currently unverified**, and the geometry
questions have been answered by asking the reviewer to read their own screen.

`probe.py` and `make_nc.py` support them: `probe.py` injects a measurement script into
a copy of the page and reads the result out of `document.title`; `make_nc.py` derives
negative controls **per build, with asserted anchors**, because a stored bad copy keeps
passing after the code it was cut from moves.

Fixtures are not tracked — they were 110 MB. Regenerate with:

```bash
python3 scratchpad/engB/verify/make_nc.py ../../../designbench-review-v2.html
```

## Mutation suites — a check that has only ever passed is not evidence

| script | interpreter | mutations |
|---|---|---|
| `mutate_sticky.py` | `python3` | 18 |
| `mutate_vocab.py` | `python3` | 5 |
| `mutate_evidence.py` | **`/usr/bin/python3.11`** — it uses `from __future__ import annotations`, which the system `python3` (3.6) rejects | 3 |

Each plants one defect in the generator, rebuilds, requires the named assertion to go
red, then restores and confirms the rebuild is byte-identical to the control. A
mutation that does not change the source, or that breaks the build so the check never
ran, is reported as a **BROKEN MUTATION** — never as a pass.

Two traps these suites have already caught, both in the checks rather than the page:

- **An assertion that accepts a prefix of the truth accepts a lie.** `"dbrv2.minw" in src` is satisfied by `dbrv2.minwidth`. Quoting the full literal was not enough either, because the `setItem` call still carried it — the property was that the read and the write name *one* key.
- **An anchor pinned to layout instead of to the property.** An adjacency regex requiring two calls on consecutive lines went red when an unrelated line was inserted between them. Three anchors have drifted this way; anchor on the property.
- **A normaliser narrower than the text it normalises manufactures a difference.** A verbatim check that decoded `&#x27;` and nothing else reported `>=` against `&gt;=` as a rewrite, and nearly became a false accusation against a quote that was correct. A hand-listed set of entities is luck, not coverage — use `html.unescape`.
  **And entities are the smaller half of this.** Highlight tokens are injected *through the middle of* sentences — `is outside [[orc:DanioDecima]]&#x27;s trained range (10-[[real:24 hpf]])` — so **no raw grep of `runs.json` can verify a quote**, however many entities you decode. Verifying `F3.claims_it_made` needs all three: tokens stripped, entities decoded, and punctuation normalised (its quote ends on a full stop where the run continues with a comma). A raw search finds the text only inside `oracle_caveat` itself and concludes it was composed. Call `_validate_caveat_quotes` instead of reimplementing it.
- **A check's prose and its exit code must agree.** A guard detected that its subject was unreachable, said so in words — "not reachable, nothing was compared" — and returned **exit 0**. The commit message asserted it "reports nothing was compared rather than passing" while the code told every reader of `$?` that it passed. This is not the absent-subject trap below: the absence was correctly detected AND correctly described, and only the machine-readable channel lied. `run_all.sh` reads exit codes, not prose. Whenever a check can decline to run, assert the code, not the sentence.
- **A diagnosis that was right once is not evidence the second time.** Twice on this branch a stale served copy explained a colleague's contradictory reading. The third time I asserted the same cause — "you are reading the stale copy again" — without measuring, and I was wrong: their count was 2 in *comments* against my 0 in *code*, and both copies agreed. The pattern was real, my confidence came from the pattern rather than from the artifact, and I made the claim immediately after being right about it. A recognised shape tells you what to measure; it never substitutes for the measurement.
- **Mutate the input, not the output — and check which one you have.** A guard was tested by planting a bad value into `runs.json` and rebuilding. `runs.json` is something the generator *writes*, so the rebuild erased the planted value before anything read it: exit 0, and the first reading was "the guard does not fire". A mutation that never reaches its target is indistinguishable from a target that never fires. It is not always obvious that a file is both an artifact and an input — here the same path is a build output and the reader's data source. Plant in the generator, or in a genuine input, and prove the plant survived to the point of use.
- **A probe must establish its subject exists before reporting on its behaviour.** A probe searched a module for a function, found none, fell back to the string `'?'`, and printed six confident DIFFERS rows — including for a case where the code under test was already correct. A fallback that yields a *comparable* value turns "I could not measure this" into "I measured a difference".

Those last two are distinct, and the remedies do not substitute for each other:

| | what happened | fails toward | remedy |
|---|---|---|---|
| mis-measurement | the instrument ran but was narrower than its input | **blocking work that was fine** | make the instrument at least as wide as what it reads |

**The operational form, and the one worth remembering: when a check says a thing is ABSENT, prove the check can see it — find one known-present instance first.** Absence is the one result a narrow instrument produces for free. Five instruments in a single thread reported correct work as broken this way: a regex that assumed the rule shape returned 0 static per-reviewer CSS rules; a head slice at `s.find('<body')` cut a 63 KB stylesheet down to 19 KB, because the first `<body` in the file is inside a CSS selector, and concluded the rules did not exist; a `grep` for `_validate_caveat_quotes()` missed the real call because it takes an argument; and a raw substring search for a caveat quote found it only inside the caveat, because highlight tokens are injected mid-sentence.
| non-measurement | the subject was absent and a fallback produced output anyway | **reporting on work you never looked at** | assert the subject exists, then abort |

A third class accounts for most sightings on this branch and is not a check defect at all: **a fact established in one snapshot, reported as if snapshot-free** — "verified" without "committed as X", a `grep -c` hit treated as a finding before its provenance was established, a cause announced without going to look. Remedy: name the frame in the output. Every check here does: the quote validator names the run it compared against, the advisory names the source field, the mutation suites name the md5 they restored to, and this file names what each check does not cover.

That third class has a recurrence worth recognising on sight, because it has now
happened twice here in different clothes: **a check whose subject the codebase moved
out from under it.** `make_nc.py`'s stored negative control mutated an anchor that a
later signature change had moved, so it passed forever while testing nothing. And the
shortened-quote advisory stopped exercising its own entity bug the moment N1's quote
was extended onto a clean sentence — so the clean output demonstrated nothing, and
citing it as proof would have been the frame error again, this time hiding in a
control instead of in a report.

Neither goes red when it stops testing anything, which is what makes it the same class
rather than a new one. The response both times: probe the **shipped artifact** rather
than the corpus, and assert the thing under test is present before reporting on it.

The habit that actually caught the worst of them is not automatable. Twice on this branch someone got a red result and went looking for the divergence instead of announcing it, and both times the announcement would have been wrong.

## Build-time validators — in the generator, not here

These abort `make_review_v2.py` (exit 1, writing nothing) and so cannot be skipped:

- `_validate_evidence_state()` — the evidence-button table must be total over the rubric.
- `_validate_term_bounds()` — a term marked substitutable must be measurably bounded in the corpus *this build ships*, and must not be an ordinary lower-case word.
- `_validate_caveat_quotes()` — every fragment of a quoted `ORACLE_CAVEAT` field must appear in that run's own text, and our own caveat fields may not assert the stage vocabulary as fact. It also prints a non-blocking note when a quote is verbatim but stops before a sentence the run continues.

  **Read that note against the quote, not on its own.** It prints the *source's* next sentence, not the difference between the source and the quote. So when a quote already contains the first clause of that sentence, the note overstates what is missing — which has already misled one reader. Computing a delta instead would invite a confident wrong number, which the same note has produced once already (it printed "774 more characters continue the same claim", having run past the sentence boundary into unrelated text). A true sentence you must compare beats a derived number you must trust.

They live in the generator deliberately: a check in this directory can be deleted by a
`git checkout --` along with the fix it protects, which has happened once. A check
inside the build cannot be skipped without the build failing.
