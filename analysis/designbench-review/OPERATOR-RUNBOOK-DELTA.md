# Runbook delta — where `HOSTING-SETUP.md` still tells the operator something the review contradicts

**Reviewed:** `designbench-prototype/HOSTING-SETUP.md`, 12,273 bytes · 293 lines ·
mtime 2026-08-26 12:51:28
**Against:** `designbench-prototype/apps-script-endpoint.gs`, 21,297 bytes ·
md5 `ca7114856e60c54cb54e0425f70a1aa7` · mtime 2026-08-26 12:47:17

I do not own either file and have edited neither. Route these to eng-backend.

**Read the "already closed" section first.** Both files moved twice while I was reviewing
them, and eng-backend has already fixed most of what I would have reported an hour ago.
Seven items remain. **D1, D2 and D7 are the three worth doing before reviewers touch
this**; the rest is tidying.

---

## Open

Grouped by area rather than strictly by severity, so related edits land together.
D7 is MEDIUM despite its position: it shares a root cause with D1 and D3 and reads
best alongside the reviewer-facing text it concerns.

### D1 · MEDIUM · Step 5 item 3 trains the operator to trust a worthless signal

**The doc says** (Step 5, item 3): *"Click **Submit**. You want an explicit success that
names a row count."*

**The code says** the reference client (`_inject.js:280`) does
`.then(r => r.text()).then(() => flash('submitted — ' + rs.length + ' marks'))`. It never
parses the body. The row count in that message is the *client's* own `rs.length`. So "an
explicit success that names a row count" is exactly what you also get when the write
returned `busy`, `header_mismatch`, `missing_build`, or `server_error` and **nothing
reached the Sheet**.

**Why it matters.** Step 5 is the one gate before seven reviewers are turned loose. It
currently teaches the operator that the on-screen message is evidence. Item 4 ("Open the
Sheet") is the real evidence and is already there — the wording just points at the wrong
one.

**Suggested fix.** Demote item 3 and promote item 4: *"Click Submit. Ignore the on-screen
message — the current page generates it without reading the server's reply. The Sheet is
the evidence: open it and confirm one row in `scores` and one in `latest`."* Revisit once
the frontend parses `ok`.

---

### D2 · MEDIUM · No expectation is given for how large `scores` gets

**The doc says** (line 196): *"Check completeness before you analyse: seven reviewers times
36 runs times 13 items is 3,276 rows in `latest` for a full round."* Correct for `latest`,
and it is the only row-count expectation in the document.

**The code says**, in its own header: the client submits once per run — 36 times per
reviewer — resending the whole answer set each time, so one clean pass is
`13 × sum(1..36)` = **8,658 rows per reviewer, 60,606 for seven**.

**Why it matters.** The operator's only stated expectation is 3,276. They will open
`scores` and see roughly **60,606**. The natural reading of an 18× overshoot is "something
duplicated my data", and the natural response is to try to clean it up — on an append-only
audit log whose row order and `seq` the de-dupe rule depends on.

**Suggested fix.** Give both numbers where the 3,276 already appears: *"`latest` holds at
most 3,276 rows for a full round. `scores` holds far more — up to about 60,606 — because
every Mark-complete resends the reviewer's whole answer set. That growth is expected. Do
not delete from `scores`."*

---

### D3 · LOW-MED · Four of seven troubleshooting rows key off an error string nobody can see

**The doc says** the Troubleshooting table rows for `"error": "busy"`,
`"error": "header_mismatch"`, `"error": "missing_build"` / `"missing_slot"`, and the
"Submit reports success, Sheet stays empty" row (one listed cause: a stale `/exec` URL).

**The review found** that with the current client none of those strings is ever displayed
or logged, and that at least six conditions produce the identical symptom "Submit reports
success, Sheet stays empty": `busy`, `header_mismatch`, `missing_build`, `missing_slot`,
`server_error`, and access not set to "Anyone". The table offers one.

**Why it matters.** It is the highest-cost symptom in the document and the entry sends the
operator to check one URL and stop.

**Suggested fix.** Two changes. Expand that row's causes to the list above. And add the
channel that does exist: **Apps Script editor → Executions** shows every `doPost`, its
status, its duration, and the thrown error. The doc currently mentions only `selfTest()`,
which dumps `doGet` and cannot show a failed submission. This is the operator's only view
of a failure the client hides — `latest_stale` covers staleness, nothing covers `busy`.

---

### D4 · LOW-MED · The `score` vocabulary is asserted but not enforced

**The doc says** (line 193): *"`score` holds `Y`, `N`, `NA-item`, `NA-agent`, `ABSTAIN`,
or empty."*

**The code says** nothing — `doPost` writes `r['score']` verbatim with no validation.

**Why it matters.** The analysis plan's rule that `NA-agent` counts as No, and reports its
rate, depends on the distinction surviving. A frontend that emits plain `NA` produces a
Sheet that looks fine and silently cannot answer the question spec §9 H1 exists to answer.

**Suggested fix.** Say it is a frontend contract, not a server guarantee, and give the
operator a one-line pre-analysis check: filter `latest` on `score` and confirm the distinct
values are exactly the six listed. Or ask eng-backend to reject unknown values — but that
couples the endpoint to the rubric, so the check is probably better.

---

### D5 · LOW · "Idempotence check" names something the system deliberately is not

**The doc says** *"Step 5 item 5 is the idempotence check."* The step itself is right —
resubmit, `scores` gains a row, `latest` does not.

**Why it matters.** Only that the label contradicts the design the next section explains:
the endpoint is append-only precisely so it is *not* idempotent, and the doc's own table
says `scores` is "never edited, never deleted". An operator who reads "idempotent" and
then sees `scores` growing has been told to expect the opposite.

**Suggested fix.** Call it "the de-dupe check".

---

### D6 · LOW · A `file://` Submit failure at Step 5 is not diagnostic

**The doc says** Step 5 is run at `file://`, and Step 6 correctly adds *"Re-run Step 5
against the hosted URL once. A local `file://` test does not prove the cross-origin POST
works."* That instruction is right and worth keeping.

**Why it matters.** The asymmetry is not stated. `file://` sends `Origin: null`, which is
stricter than the hosted page will be. So a Submit that fails at `file://` may be fine
hosted, and an operator following the steps in order can spend time chasing a deployment
problem that does not exist.

**Suggested fix.** One sentence at Step 5: *"If Submit fails here, do not debug it yet —
`file://` is stricter than the hosted page. Finish Step 6 and re-test from the real URL
before treating it as a fault."*

---

### D7 · MEDIUM · The reviewer-facing data-loss backstop is unreachable

**The doc says** (line 274, "What to tell the reviewers"): *"If Submit fails, tell them to
click Export CSV and email the file. No marks are lost, and the CSV columns match the
Sheet."*

**The code says** the reference client only reaches its failure branch on a rejected
`fetch` — a dropped network. Every *server-side* rejection resolves the fetch normally and
renders as "submitted", so Submit does not appear to fail in precisely the cases where it
did: `busy` under concurrent submission, `header_mismatch`, a `server_error`, or an
endpoint URL pointing at a dead deployment.

**Why it matters.** This is the graceful-degradation path — the one instruction that
prevents a reviewer's fortnight from being lost. It fires on the failure mode that loses
nothing (their marks are still in `localStorage` and they can retry) and stays silent on
the ones that do. It belongs with D1 and D3 as a single root cause, but the harm lands on
the reviewer rather than the operator, so it needs its own line in whatever gets fixed.

**Suggested fix.** No doc change is sufficient on its own — the frontend must surface
server rejections. In the meantime the runbook can say: tell reviewers to Export CSV at the
end of **every session** regardless of what Submit reports, and keep the file until the
operator confirms their rows are in the Sheet.

---

### Conditional — depends on a pre-flight measurement

**D8 · the completeness check may not be readable from `latest_rows`.** The doc has the
operator compare against 3,276. If `getLastRow()` does **not** collapse after
`clearContents` (Step 2 of `REAL-SHEET-PREFLIGHT.md` settles this), then `doGet`'s
`latest_rows` over-reports for ever once `latest` has been large, and the completeness
check silently passes over a truncated `latest`. **Do not change the doc until Step 2 is
run.** If it over-reports, the doc must say to count rows in the tab rather than read
`latest_rows`.

---

## Already closed by eng-backend — do not re-route these

I would have reported all of these. Each is fixed in the 12:47 / 12:51 versions, verified
by executing the current `.gs`.

| Was | Now |
|---|---|
| `latest` documented as 13 columns; code wrote 13 | Both files agree on **sixteen** — the 13 standard plus `submission_id`, `seq`, `client_saved_at` (doc line 173, verified in the running code) |
| Sorting `scores` silently inverted a grade (measured: revision `N` → `latest` reported the superseded `Y`) | `_isNewer` decides the winner from `seq`, not row position. **Re-tested: a sort no longer inverts.** And the doc now says "**Never sort either tab**" (line 164) and explains why |
| A stale second tab's resend overwrote newer marks | `client_saved_at` takes precedence over `seq`. **Re-tested: with it in the envelope the older tab loses; without it the stale tab still wins** — so this is closed server-side and now depends on the frontend sending it. Doc line 191 and the reviewer instruction "use one browser on one machine" (line 269) both cover it |
| `latest` dropped the audit columns, so an analyst could not see a mark had been revised | Both sheets carry all three audit columns |
| `_rebuildLatest` cleared the body before writing, so a throw left `latest` empty behind `ok:true` | Writes header, then survivors, then trims the surplus tail. Worst case is stale rows at the bottom, not an empty sheet |
| `doGet` read the whole log with no guard | `MAX_LOG_ROWS_FOR_CENSUS = 20000`; above it, `census_skipped` is reported and the census is skipped |
| Staleness was only in a submission's `warnings`, which nobody reads | `latest_stale` persists in script properties and is reported by `doGet`; new doc section "Before you analyse, check that `latest` is current". **Re-tested: it appears with a timestamp and reason on a skipped rebuild and clears after `rebuildLatestNow`** |
| Rebuild ceiling sized in "rounds of re-submission" — wrong unit, would have tripped on the study's final run | Sized in cells: `MAX_REBUILD_CELLS = 1500000`, so the threshold is `floor(1500000/16)` = **93,750 rows**, against a 60,606-row floor case — 65% of budget at the end of the study. The header now quotes the 8,658 / 60,606 arithmetic |

---

## One process note, not a finding

Both files changed twice during this review. At 12:46 I caught
`apps-script-endpoint.gs` in a state where `KEY_SEP` was used at line 359 and declared
nowhere — `_rebuildLatest` threw `ReferenceError` on every submission, `latest` was never
built, and the response was still `ok: true`. It was fixed by 12:47, before I could report
it. I mention it only because it is the reason this document and
`REAL-SHEET-PREFLIGHT.md` both pin an md5: an expected-value protocol written against a
moving file sends the operator to check numbers that no longer exist. My first draft of the
pre-flight quoted a 60,000-row threshold that had already been replaced by 93,750.
