# Real-Sheet pre-flight — close the six unverifiable findings

**Who:** one person with a browser and a Google account.
**Time:** about 20 minutes, plus 4 minutes for the throwaway Sheet in Step 0.
**Why:** six review findings are stuck because the reviewing agents have no network to
Google. Every one is cheap to settle by hand.

**Verified against a specific version of the endpoint.** The numbers below were derived by
executing this exact file:

| | |
|---|---|
| `apps-script-endpoint.gs` | 21,297 bytes · 546 lines · mtime 2026-08-26 12:47:17 |
| md5 | `ca7114856e60c54cb54e0425f70a1aa7` |
| `ENDPOINT_REV` | `2026-08-26` |

Check the md5 before you start. **If it differs, stop and ask for a refreshed protocol** —
the expected values in Steps 5 and 6 are computed from `MAX_REBUILD_CELLS`, `LOG_COLS`
and `MAX_LOG_ROWS_FOR_CENSUS`, and all three moved once already during the review. An
earlier draft of this document quoted a 60,000-row threshold that no longer exists.

Each step names the finding it closes and what a failure means. A step whose result
changes nothing is not in this list.

---

## Read this first — what this pre-flight does NOT cover

Accept these as risk, or design a separate check. None is settled by anything below.

1. **Real reviewer cadence.** The 60,606-row figure is a floor under an assumed pattern:
   each reviewer marks each of the 36 runs complete exactly once, never revises, never
   presses Submit explicitly. Reviewers who revisit runs produce more. The real number is
   unknown until the study runs.
2. **The frontend.** Two findings live in code that **is not written yet** — a client that
   reports success without reading the response, and a payload whose key names can drift
   silently. No test here can exercise code that does not exist. Both must be closed by a
   frontend contract and a frontend test.
3. **`client_saved_at`.** The endpoint's stale-second-tab protection works **only if the
   client sends `client_saved_at` in the envelope**. Verified: with it, the older tab
   loses; without it, the stale tab still overwrites the good marks. That is a frontend
   requirement this pre-flight cannot check.
4. **Concurrent human editing.** Nobody tests the operator typing in the Sheet while a
   rebuild runs.
5. **Drift over two weeks.** This is a point-in-time measurement. Google can change
   quotas, redirect behaviour, or CORS handling between now and the study.
6. **Whether the rubric measures anything.** Out of scope entirely.

---

## Step 0 — Build a throwaway Sheet, and do everything here

**Do not run Steps 1–7 against the production Sheet.** Step 5 writes 60,000 junk rows,
Step 6 lowers a constant, and Step 4b breaks `doPost` on purpose.

1. Create a Google Sheet named `PREFLIGHT scratch — delete me`.
2. **Extensions → Apps Script**, delete the stub, paste all of
   `apps-script-endpoint.gs`, save.
3. **Deploy → New deployment → Web app**, Execute as **Me**, Who has access
   **Anyone**, Deploy, authorise, pass the "unverified app" warning.
4. Copy the `/exec` URL. Call it `$URL`.

This is deliberately not "lower a constant on production and restore it afterwards". A
restore that gets forgotten is the exact failure this protocol exists to prevent. A
throwaway Sheet makes "production is unaltered" true by construction rather than by
remembering, and reduces teardown to one deletion.

---

## Step 1 — Health check baseline

Paste `$URL` into the address bar.

**Expected, exactly:** `"ok": true`, `"log_exists": false`, `"log_rows": 0`,
`"header_ok": null`, and `"spreadsheet": "PREFLIGHT scratch — delete me"`.

**If `spreadsheet` names anything else**, you pasted the script into the wrong file and
every later measurement would describe the wrong Sheet. Stop and fix Step 0.

*Closes: nothing. This is the guard that makes the other measurements trustworthy.*

---

## Step 2 — `getLastRow()` after `clearContents`

`_rebuildLatest` writes the survivors, then trims the surplus tail from
`out.length + 2` to `oldLast`. Whether `getLastRow()` collapses after `clearContents` was
**modelled, never measured**.

New function in the editor; run it; read **View → Logs**.

```js
function preflight_getLastRow() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.insertSheet('preflight_tmp');
  sh.getRange(1, 1, 5, 3).setValues([[1,1,1],[2,2,2],[3,3,3],[4,4,4],[5,5,5]]);
  SpreadsheetApp.flush();
  var before = sh.getLastRow();
  sh.getRange(2, 1, 4, 3).clearContents();
  SpreadsheetApp.flush();
  var after = sh.getLastRow();
  Logger.log('before=%s after=%s', before, after);
  ss.deleteSheet(sh);
}
```

**Expected if the model holds:** `before=5 after=1`.
**Expected if the model is wrong:** `before=5 after=5`.

**Record which.** If `after=5`:

- The rebuild is still **correct** — the trim range is computed from `oldLast`, so an
  over-reported `oldLast` clears more empty rows than needed, which is harmless.
- But `doGet` reports `latest_rows: lat.getLastRow() - 1`, so once `latest` has ever been
  large it **over-reports for ever**. The completeness check in the runbook ("expect 3,276
  rows in `latest`") would then pass over a truncated `latest`, losing the one backstop
  that catches a silently-blank or collapsed submission at analysis time.
- **Action if wrong:** count rows in the tab by hand, not from `latest_rows`, and ask
  eng-backend to report `latest_rows` from the rebuild's return value instead.

*Closes: the `getLastRow()`/`clearContents` model.*

---

## Step 3 — One small submission: latency floor and response shape

Open any page on **`http://` or `https://`** and use its console. Not `file://` — Step 4
explains why.

```js
const URL='PASTE_$URL_HERE';
const row={name:'preflight',run:'F2',item:'BIO-1',score:'Y',comment:'',
  flag_false_premise:'',quote:'',first_touch:'',last_touch:'',secs_on_item:1};
const t0=performance.now();
const res=await fetch(URL,{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8'},
  body:JSON.stringify({build:'preflight',slot:'R1',client_saved_at:new Date().toISOString(),
                       rows:[row]})});
const txt=await res.text();
console.log('wall_ms', Math.round(performance.now()-t0), 'status', res.status);
console.log(txt);
```

**Expected:** `status 200`, body containing `"ok":true`, `"rows_written":1`,
`"log_rows":1`, `"latest_rows":1`, `"warnings":[]`.

**Record `wall_ms`.** This is the empty-log floor, the baseline for Step 5.

Then open the `latest` tab. **Expected: 16 columns**, ending
`submission_id, seq, client_saved_at`. If you see 13, the deployed script is an older
revision than the md5 above and the rest of this protocol does not apply.

*Closes: per-call latency floor; confirms the response contract and the column count.*

---

## Step 4 — Access-Control-Allow-Origin on an ERROR response

This decides whether the frontend's parse-failure path is reachable or merely defensive.

**Methodology correction, stated deliberately.** The task asked for this from a `file://`
page. Do not use that as the primary test. `file://` sends `Origin: null`, which is
*stricter* than reality — the reviewers' page will be served over `https` from Netlify or
GitHub Pages. A `file://` failure would be a false alarm and a `file://` pass tells you
nothing you needed. Serve over HTTP instead:

```bash
cd $(mktemp -d) && printf '<!doctype html><meta charset=utf-8><title>preflight</title>\n' > index.html
python3 -m http.server 8765
# open http://localhost:8765/ and use its console
```

### 4a — a `ContentService` error (`ok:false`, HTTP 200)

An empty body forces `{ok:false, error:'empty_body'}`.

```js
try {
  const r = await fetch('PASTE_$URL_HERE', {method:'POST'});
  console.log('status', r.status, 'body', await r.text());
} catch (e) { console.log('BLOCKED:', e.name, e.message); }
```

**Expected pass:** `status 200`, body contains `"error":"empty_body"`.
**Expected fail:** `BLOCKED: TypeError Failed to fetch`, or an opaque response.

### 4b — a genuine uncaught exception (the HTML error page)

`doPost` wraps everything in try/catch, so this should be nearly unreachable. Confirm it,
because it is the one case where Apps Script serves HTML with a non-200 status and may
omit ACAO.

Temporarily add as the **first line inside** `doPost`:

```js
throw new Error('preflight forced failure');   // REMOVE IN STEP 8
```

Save, **Manage deployments → edit → Version: New version → Deploy**, re-run 4a.

**Expected:** either readable 200 JSON `{"ok":false,"error":"server_error",...}` — the
try/catch caught even this, so the HTML path is unreachable — or `BLOCKED:` / non-200
HTML, meaning it is reachable.

**Record both. Consequence:**

- **4a readable** → the frontend can and must parse the body. Insist on it.
- **4a blocked** → the frontend *cannot* read error detail cross-origin, so the blind-client
  finding cannot be fixed by parsing alone: the frontend must treat an unreadable response
  as failure rather than success. This is the single most decision-relevant result here.
- **4b blocked** → acceptable provided 4a is readable, since the try/catch keeps 4b off
  the normal path.

*Closes: real ACAO on error responses.*

---

## Step 5 — Load to the real end-state: the 6-minute limit and worst-case rebuild

At the end of the study the log holds about **60,606** rows. With 16 columns a rebuild then
reads 60,606 × 16 = **969,696 cells**, which is **65% of the 1,500,000-cell budget** — so
the guard should *not* trip in production. This step verifies that headroom and measures
the time it costs.

Three calls reach 60,000 rows — within 1% of the real end state. Rows cycle the real key
space (36 runs × 13 items = 468 distinct keys per slot) so `latest` grows as it will in
production instead of collapsing to one row.

```js
const URL='PASTE_$URL_HERE';
const RUNS=['C1','C2','C3','C4','F1','F2','F3','L1','L2','L3','L4','L5','L6','N1','N2','P1',
 'P2','P3','P4','P5','S1','S3','S5','T1','T2','T3','T4','X1','X2','X3','X4','X5','X6','Z2','Z3','Z4'];
const ITEMS=['BIO-1','BIO-2','BIO-3','BIO-4a','BIO-4b','BIO-5','BIO-6','DEC-1','DEC-2',
 'DEC-3','DEC-4','DEC-5','VER-1'];
function bulk(n){const out=[];for(let i=0;i<n;i++){out.push({name:'preflight',
  run:RUNS[i%36],item:ITEMS[i%13],score:'Y',comment:'x'.repeat(40),
  flag_false_premise:'',quote:'',first_touch:'',last_touch:'',secs_on_item:1});}return out;}
for (const slot of ['R1','R2','R3']) {
  const t0=performance.now();
  const r=await fetch(URL,{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8'},
    body:JSON.stringify({build:'preflight',slot:slot,
      client_saved_at:new Date().toISOString(),rows:bulk(20000)})});
  const j=JSON.parse(await r.text());
  console.log(slot,'wall_s',((performance.now()-t0)/1000).toFixed(1),
    'log_rows',j.log_rows,'latest_rows',j.latest_rows,'warnings',j.warnings.length);
}
```

**Expected, exactly:**

| after slot | `log_rows` | `latest_rows` | `warnings` |
|---|---|---|---|
| R1 | 20000 | 468 | 0 |
| R2 | 40000 | 936 | 0 |
| R3 | 60000 | 1404 | 0 |

`latest_rows` of 468 per slot is the check that the key space cycled. **If it returns 1 or
13 the generator is wrong and every timing figure below is meaningless.** (468 = lcm(36,13),
because `i % 36` and `i % 13` only repeat as a pair every 468 rows.)

**Then read the real server duration.** Client `wall_s` includes network. The number that
matters against the 6-minute limit is server execution time: Apps Script editor →
**Executions** → the three `doPost` rows → **Duration**.

**Record all three.** Decision rule:

- **Any duration > 180 s** (half the limit): the endpoint will time out before the study
  ends. `MAX_REBUILD_CELLS` must come down to where the rebuild fits.
- **Climbing steeply R1 → R3**: confirms the rebuild dominates and scales with log size,
  not submission size.
- **All three under ~30 s**: the current budget is defensible on time.

Also note `doGet` now skips its per-slot census above `MAX_LOG_ROWS_FOR_CENSUS = 20000`.
Load `$URL` and confirm: **expected** `"submissions_by_slot": null` plus
`"census_skipped": "log has 60000 rows, over the 20000 row census budget"`. Read that
call's Executions Duration too — this is the health check the operator hits when the log is
largest, and it is the one read path with a guard as of this revision.

*Closes: the 6-minute limit, latency under load, the census guard; converts cells to
seconds.*

---

## Step 6 — Trip the rebuild guard and record what the operator sees

Reaching 93,750 rows for real would take five more bulk calls and prove nothing extra. The
guard is a function of `MAX_REBUILD_CELLS`, so lower it **on the throwaway** — which is
discarded in Step 8, so there is nothing to restore.

In the editor, change:

```js
var MAX_REBUILD_CELLS = 1500000;      //  ->  var MAX_REBUILD_CELLS = 160;
```

`MAX_LOG_ROWS_FOR_AUTO_REBUILD` is `floor(160 / 16)` = **10 rows**. Save, **Manage
deployments → edit → Version: New version → Deploy**. Then, on a *fresh* Sheet or after
deleting the `scores` tab, submit 11 rows and watch the eleventh trip it:

```js
const URL='PASTE_$URL_HERE';
const R=(it,c)=>({name:'preflight',run:'F2',item:it,score:'Y',comment:c||'',
  flag_false_premise:'',quote:'',first_touch:'',last_touch:'',secs_on_item:1});
for (let i=0;i<5;i++) await fetch(URL,{method:'POST',
  headers:{'Content-Type':'text/plain;charset=utf-8'},
  body:JSON.stringify({build:'p',slot:'R1',rows:[R('I'+i),R('J'+i)]})});
const r=await fetch(URL,{method:'POST',headers:{'Content-Type':'text/plain;charset=utf-8'},
  body:JSON.stringify({build:'p',slot:'R1',rows:[R('VER-1','THE TRIPWIRE MARK')]})});
console.log(await r.text());
```

**Expected on that last call, exactly:**

```
"ok": true
"rows_written": 1
"log_rows": 11
"latest_rows": null
"warnings": ["latest_rebuild_skipped: log has 11 rows (limit 10). Run
              rebuildLatestNow() from the Apps Script editor. The log is complete."]
```

Open `latest` and search `THE TRIPWIRE MARK`. **Expected: absent.** The analysis tab is
stale and the response said `ok: true`.

**Now the part that matters — the durable channel.** Load `$URL` in the address bar.

**Expected:** a `latest_stale` field carrying a timestamp and a reason, e.g.
`"2026-08-26T19:50:12.102Z log has 11 rows, over the 10 row rebuild budget"`.

This is the finding's real answer. A `warnings` entry in a submission response is useless,
because nobody reads submission responses. `doGet.latest_stale` persists in script
properties and is visible to the operator on a URL they already know. **Confirm it is
there.** If it is missing, staleness is invisible again and the guard is a silent failure.

Then confirm recovery: editor → function dropdown → `rebuildLatestNow` → Run.
**Expected:** `latest rebuilt: 11 rows`; `THE TRIPWIRE MARK` now present in `latest`; and
`$URL` now reports `"latest_stale": null`.

**Judge the instruction while you are here.** You have just done what the runbook tells the
operator to do. Is "open the Apps Script editor, pick a function from a dropdown, run it"
something the person operating this study can do unprompted? Write down yes or no. If no,
recovery needs a time-driven trigger instead.

*Closes: the rebuild threshold, its observable behaviour, the durable staleness channel,
and the realism of the recovery instruction.*

---

## Step 7 — Lock overlap: one observation instead of a Monte Carlo

The contention figures in the review are simulated. Only one fact matters: what the second
of two concurrent submissions sees. **Restore `MAX_REBUILD_CELLS` to `1500000`, redeploy,
and reload the 60,000 rows from Step 5** — contention is likeliest when the critical
section is longest, and a 160-cell budget skips the rebuild entirely.

`Promise.all` guarantees the overlap two humans clicking cannot.

```js
const URL='PASTE_$URL_HERE';
const one=(slot)=>fetch(URL,{method:'POST',
  headers:{'Content-Type':'text/plain;charset=utf-8'},
  body:JSON.stringify({build:'preflight',slot:slot,rows:[{name:'preflight',run:'N1',
    item:'BIO-1',score:'Y',comment:'concurrent '+slot,flag_false_premise:'',quote:'',
    first_touch:'',last_touch:'',secs_on_item:1}]})}).then(r=>r.text());
console.log(await Promise.all([one('R6'), one('R7')]));
```

**Three possible results. Record which, verbatim.**

1. **Both `"ok":true`** — the first finished inside the 30 s `tryLock` wait. Contention is
   a non-issue at production log size.
2. **One `"ok":true`, one `{"ok":false,"error":"busy"}`** — contention is real. Nothing was
   written for the second reviewer. With a client that does not parse the response, that
   reviewer sees success and loses the submission silently. This makes the blind-client
   finding a hard blocker and argues for a client-side retry on `busy`.
3. **One `"ok":true`, one timeout or 5xx** — worse: the second call exceeded a platform
   limit while waiting. `tryLock(30000)` must come down, or the rebuild must move out of
   `doPost`.

Then check `scores`: **expected** exactly as many new rows as there were `ok:true`
responses — one or two, never a partial row.

*Closes: lock overlap, replacing simulation with the observation that changes a decision.*

---

## Step 8 — Quota arithmetic

Two numbers: one from Google, one from Step 5.

1. Open <https://developers.google.com/apps-script/guides/services/quotas>. Record
   **Script runtime / day** (sometimes "Total script runtime") and **Simultaneous
   executions** **for your account type** — consumer Gmail and Workspace differ, and the
   values change, which is why they are not written into this document.
2. `T` = the largest server Duration from Step 5, in seconds.

| Quantity | Formula | Value |
|---|---|---|
| Submissions across the study (floor) | 36 runs × 7 reviewers | **252** |
| Worst plausible single day | 3 reviewers finish a full pass | 108 |
| Runtime that day | 108 × `T` | |
| Fraction of the daily quota | that ÷ documented limit | |

**Decision rule.** If the worst-day figure exceeds **50%** of the documented daily runtime
quota, the study cannot absorb a day when several reviewers push through, and the rebuild
must move out of the request path — a time-driven trigger rebuilding `latest` every few
minutes, with `doPost` only appending.

*Closes: quota behaviour.*

---

## Step 9 — Teardown. This is a step, not a footnote.

Confirm each line before ticking it.

1. **Remove the forced throw from Step 4b.** Delete the line, save, **Manage deployments →
   edit → Version: New version → Deploy**, then load `$URL` and confirm `"ok": true`.
   *Skip only if 4b was skipped — say which in the results.*
2. **Delete the throwaway Sheet.** Drive → `PREFLIGHT scratch — delete me` → Move to bin →
   **then empty the bin.** Deleting the Sheet deletes its bound script and its deployment,
   so no orphan `/exec` URL is left accepting POSTs. This also discards the lowered
   `MAX_REBUILD_CELLS` from Step 6, which is why it never needs restoring.
3. **Confirm production is untouched.** Load the *production* `/exec` URL. **Expected:**
   `log_rows` and `latest_rows` unchanged from before this pre-flight, `latest_stale` null,
   and no row anywhere with `build: "preflight"` or `build: "p"`.
4. **Confirm no constant was changed in the repo.** `git diff` on
   `apps-script-endpoint.gs` must be empty, and its md5 must still be
   `ca7114856e60c54cb54e0425f70a1aa7`. Nothing here edits the repo copy; a non-empty diff
   means someone edited by hand.
5. **Stop the local server** and delete the temp dir from Step 4.

If any step was run against production by mistake, **say so in the results** rather than
quietly fixing it. A silent repair is how the next person inherits a mystery.

---

## Results template — paste this back filled in

```
md5 of deployed .gs matched ................ yes / no
Step 1  spreadsheet name matched ........... yes / no
Step 2  before=____  after=____           -> collapses / does not collapse
Step 3  wall_ms=____  ok:true ............. yes / no   latest columns = ____ (expect 16)
Step 4a status=____  body readable ........ yes / no
Step 4b readable JSON / blocked HTML ...... ______      (skipped? ____)
Step 5  log_rows 20000/40000/60000 ........ yes / no
        latest_rows 468/936/1404 .......... yes / no
        server Duration R1/R2/R3 = __/__/__ s
        census_skipped present at 60k ..... yes / no    doGet Duration = ____ s
Step 6  latest_rows=null + warning ........ yes / no
        tripwire absent from latest ....... yes / no
        doGet.latest_stale present ........ yes / no  ("____________________")
        rebuildLatestNow -> 11 rows ....... yes / no
        latest_stale cleared afterwards ... yes / no
        recovery realistic for operator ... yes / no
Step 7  outcome = 1 (both ok) / 2 (busy) / 3 (timeout)
        scores rows added = ____ (must equal the ok:true count)
Step 8  documented daily runtime = ____
        108 x T = ____ s = ____% of quota
Step 9  all five teardown items done ...... yes / no
        anything run against production? .. ____________________
```
