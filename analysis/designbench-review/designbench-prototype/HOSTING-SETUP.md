# Operator runbook — deploy the review page and the score endpoint

**Files:** the review HTML (the page) · `apps-script-endpoint.gs` (score collection)
**Time:** about 25 minutes.
**Audience:** the person doing the deploy. No coding needed beyond pasting one URL.

The steps are ordered so that the cheapest check catches the most likely mistake.
Do them in order. Step 3 verifies the backend in a browser **before** you touch the
HTML, because a wrong deployment setting looks exactly like a broken page.

---

## Step 1 — Create the collection Sheet

1. Create a new Google Sheet. Name it `CRE-DesignBench scores`.
2. Open **Extensions → Apps Script**.
3. Delete the stub in `Code.gs`. Paste all of `apps-script-endpoint.gs`. Save.

Do not create the tabs by hand. The script creates `scores` and `latest` on the
first submission, with the correct headers.

## Step 2 — Deploy the web app

1. Click **Deploy → New deployment → Web app**.
2. Set **Execute as: Me**.
3. Set **Who has access: Anyone**.
4. Click Deploy. Authorise when prompted.
5. Copy the **Web app URL**. It ends in `/exec`.

**"Who has access" must be "Anyone".** Reviewers are not signed in to your Google
account. "Anyone with a Google account" fails for them, and it fails silently: the
POST returns an HTML sign-in page instead of JSON, so the page can report a
success that never reached the Sheet.

You will pass an "unverified app" warning. That is expected for a personal script.

> Anyone with the URL can POST to it. For seven reviewers and rubric marks that is
> an acceptable trade. To lock it down, add a shared secret to the payload and
> check it at the top of `doPost`.

## Step 3 — Verify the backend in a browser. Do not skip this

Paste the `/exec` URL into a browser address bar and press Enter. You are looking
at `doGet`.

You want JSON that starts with `"ok": true`. Abridged below; the real response
also lists `expected_columns`, `timezone`, and the current row counts. Extra
fields are not a problem.

```json
{
  "ok": true,
  "service": "cre-designbench-scores",
  "endpoint_rev": "2026-08-26",
  "spreadsheet": "CRE-DesignBench scores",
  "log_sheet": "scores",
  "latest_sheet": "latest",
  "log_exists": false,
  "log_rows": 0,
  "header_ok": null,
  "note": "No scores sheet yet. It is created on the first POST."
}
```

Check two fields:

- **`spreadsheet`** names the Sheet you just created. If it names a different
  Sheet, you pasted the script into the wrong file.
- **`ok`** is `true`. If `ok` is `false`, read `error`.

| What you see | Cause | Fix |
|---|---|---|
| A Google sign-in page | Access is not set to "Anyone" | Step 2, item 3 |
| `"ok": false, "error": "header_mismatch"` | The `scores` tab has columns from an older revision | Rename the old tab and let the script recreate it |
| A generic Apps Script error page | The paste is incomplete or the file did not save | Re-paste, save, then **redeploy** (see below) |
| Nothing, or a download prompt | You used the `/dev` URL | Use the `/exec` URL |

`log_exists: false` at this point is correct. Nothing has been submitted yet.

## Step 4 — Wire the endpoint into the page

Open the review HTML. Find this line near the top of the script block:

```js
var ENDPOINT = '__ENDPOINT__';
```

Replace the placeholder with your `/exec` URL. That is the only edit. While you
are there, confirm the two neighbouring knobs:

```js
var SLOTS = 7;        // reviewer slots R1..R7
var BUILD = 'run3';   // bump on ANY rubric or run-set change
```

## Step 5 — Prove the path end to end with one mark

Open the HTML locally, as `file://`, with `?rv=R1` on the URL.

1. Score **one** item.
2. **Refresh the page.** The mark must come back with a "restored" indicator.
   If it does not, stop. Nothing downstream matters until autosave works.
3. Click **Submit**, then **ignore what the page says.** The current page writes
   that message without reading the server's reply, so it says "submitted" just
   the same when nothing reached the Sheet. Do not treat it as evidence.
4. **Open the Sheet. This is the evidence.** A `scores` tab and a `latest` tab
   now exist, each holding exactly one data row. If they do not, go to
   Troubleshooting and read the Executions log.
5. Click Submit again. `scores` gains a second row. `latest` still holds one.

Item 5 is the **de-dupe check**, not an idempotence check: the endpoint is
deliberately not idempotent. It keeps every submission in `scores` and collapses
them in `latest`. The next section explains why the two tabs differ.

Then click **Export CSV** and confirm a real `.csv` file downloads.

**If Submit appears to fail at this step, do not start debugging.** A `file://`
page sends `Origin: null`, which is stricter than the hosted page will be, so a
failure here does not predict a failure once hosted. Finish Step 6 and re-test
from the real URL before treating it as a fault.

## Step 6 — Host the page

Any static host works. The page needs no server.

**Netlify Drop** needs no account to start. Drag the folder onto
<https://app.netlify.com/drop> for an instant URL.

**GitHub Pages:**

```bash
git init && git add index.html && git commit -m "review page"
# push to a repo, then Settings -> Pages -> deploy from main / root
```

Name the file `index.html` for a shorter URL.

Re-run Step 5 against the hosted URL once. A local `file://` test does not prove
the cross-origin POST works.

## Step 7 — Send personal links

Give each reviewer their own slot:

```
https://YOUR-URL/?rv=R1     -> Reviewer-A
https://YOUR-URL/?rv=R2     -> ...
                            -> up to ?rv=R7
```

`?rv=` locks the reviewer to their column. The other slot pickers are disabled and
"Reveal all" is hidden. Keep a private note of who holds which slot. The Sheet
records the slot, and the name only if the reviewer types it.

---

## Which tab to analyse

The endpoint writes two tabs, and they answer different questions.

| Tab | Contents | Use it for |
|---|---|---|
| `scores` | **Append-only log.** Every submission, including re-submissions. Never edited, never deleted. | Audit. Who changed which mark, and when. |
| `latest` | **Derived view.** One row per `(build, slot, run, item)`. | Analysis. This is the tab the analysis plan expects. |

`latest` is rebuilt from `scores` on every submission. The rule is: for each
`(build, slot, run, item)`, keep the last row in log order.

**Do not hand-edit either tab.** An edit to `latest` is erased by the next
submission. An edit to `scores` corrupts the audit trail and propagates into
`latest`. To correct a mark, have the reviewer re-submit.

**Never sort either tab.** Clicking a column header to sort is not what most
people would call editing, and it does not change a single cell, so it is worth
naming separately. Sorting `scores` reorders the log. The de-dupe resolves which
mark is current from the `seq` column rather than from row position, so a sort no
longer changes the result, but two things still argue against it: it destroys the
submission grouping that makes the log readable, and it removes the property that
made the old positional rule debuggable. Read with a filter view instead, which
leaves the underlying order alone.

Both tabs carry the same sixteen columns: the thirteen standard ones, then three
audit columns.

```
received_at, build, slot, name, run, item, score, comment,
flag_false_premise, quote, first_touch, last_touch, secs_on_item,
submission_id, seq, client_saved_at
```

`latest` carries the audit columns too, so you can see from the analysis tab
alone that a mark was revised and which submission it came from. Columns 1 to 13
are unchanged and in the documented order, so anything reading those by name or
position is unaffected.

| Audit column | Meaning |
|---|---|
| `submission_id` | Identifies one submission. Every row from the same click shares it. |
| `seq` | Server-side monotonic counter. Higher means later. Decides which mark is current. |
| `client_saved_at` | When the reviewer's browser saved that answer set. Empty if the page does not send it. Takes precedence over `seq`, so a stale second tab resending an old set does not overwrite a newer answer. |

`score` holds `Y`, `N`, `NA`, `NA-item`, `NA-agent`, `ABSTAIN`, or empty. The
endpoint rejects any other value outright, with `bad_score`, and writes nothing.
A row exists only for an item that was answered or commented, so **a missing row
is an unanswered item**.

### How many rows to expect

The two tabs differ by more than an order of magnitude, and only one of these
numbers is a completeness check.

| Tab | Full round, seven reviewers | Why |
|---|---|---|
| `latest` | **3,276** rows (7 x 36 runs x 13 items) | One row per mark. This is the completeness check. |
| `scores` | **up to about 60,606** rows | Every Mark-complete resends the reviewer's whole answer set, once per run. 13 x sum(1..36) = 8,658 per reviewer. |

**That 18x difference is expected. Do not try to clean up `scores`.** It is an
append-only audit log, and the de-dupe rule reads its `seq` column to decide
which mark is current. Deleting or reordering rows there is the one action that
can actually lose a grade.

### Why the log is append-only

The obvious design deletes a reviewer's old rows before writing their new ones.
Apps Script has no transaction across Sheets calls, so that design has a window in
which the old rows are gone and the new ones are not yet written. A timeout in
that window leaves the reviewer with no rows at all, and the Sheet cannot recover
what it deleted. Appending has no such window. The worst case is a duplicate row,
which `latest` collapses and a human can see.

### Before you analyse, check the score values

The endpoint refuses an unrecognised score, so a malformed value cannot reach the
Sheet. It cannot catch a value that is legal but wrong: a page that emits plain
`NA` where the rubric wanted `NA-item` or `NA-agent` produces a Sheet that looks
healthy and silently cannot answer the question that split was introduced to
answer.

So run one check on `latest` before analysing. Filter the `score` column and
confirm the distinct values are the ones you expect. If `NA` appears in bulk and
`NA-item` / `NA-agent` do not, the page is not emitting the split and the run
needs re-doing, not re-analysing.

### Before you analyse, check that `latest` is current

Open the `/exec` URL and look at one field:

```json
"latest_stale": null
```

`null` means `latest` matches the log. A string means it does not, and the string
says when and why. The marks are still safe in `scores`; only the derived view is
behind.

To fix it, open the Apps Script editor, choose `rebuildLatestNow` from the
function dropdown, and run it. Then re-check `doGet`.

This check exists because a submission that fails to rebuild `latest` still
returns `ok: true` with a warning, and the person harmed by a stale view is the
analyst, who never sees that response. So the staleness is recorded on the server
and reported here, rather than only in one submission's reply.

### If a submission reports a warning

A response can carry `warnings` and still say `ok: true`. That combination means
the log write succeeded and the `latest` rebuild did not. The marks are safe.
Run `rebuildLatestNow` as above.

---

## Redeploying after you edit the script

**Use Manage deployments → edit (the pencil) → Version: New version → Deploy.**

Do not click "New deployment". That mints a **new** `/exec` URL, which leaves the
hosted page posting to the old deployment. Reviewers see success and their marks
land in a deployment you are no longer reading.

After any redeploy, re-run Step 3. It takes five seconds and catches a failed
save.

## When to bump `BUILD`

Bump `BUILD` whenever you change the rubric text, the item set, or the run set.

`BUILD` namespaces two things: each reviewer's `localStorage`, and the de-dupe key
in the Sheet. Bumping it keeps rounds separable and stops a reviewer's saved
answers from reloading into items whose meaning changed. Changing the rubric
without bumping `BUILD` silently maps old answers onto new questions, and nothing
in the data will show you that it happened.

Bumping `BUILD` means reviewers start from an empty page. Tell them.

---

## What to tell the reviewers

1. Open your personal link. Your slot is already selected. Type your name once.
2. Score at your own pace. Every click saves.
3. Click **Mark complete** when you finish a run.
4. Click **Submit** at the end. Export the CSV as your own backup.

Say these two things explicitly:

- **Use one browser on one machine throughout.** Storage is per-browser. A second
  device starts empty. This is what keeps each reviewer's marks private from the
  others.
- **Do not use a private or incognito window.** It clears storage on close.

**Tell every reviewer to click Export CSV at the end of every session, whatever
Submit says, and to keep the file until you confirm their rows are in the Sheet.**

Not only when Submit reports a failure. The current page only reports a failure
when the network drops, which is the case that loses nothing — their marks are
still in `localStorage` and they can retry. Every server-side rejection resolves
normally and renders as "submitted", so Submit looks fine in precisely the cases
where the data did not arrive. Until the page reads the server's reply, the
exported CSV is the only reviewer-side copy that does not depend on that signal
being honest.

The CSV columns match the Sheet, so a mailed file can be loaded directly.

---

## Troubleshooting

**Read this first.** The current page does not display or log the server's error
string, so every failure below looks identical from the browser: "submitted", and
an empty Sheet. Do not diagnose from the page. Open **Apps Script editor ->
Executions**, which lists every `doPost` with its status, duration and thrown
error. That is the only view of a failure the page hides, and it is where you
find which of the causes below actually fired.

| Symptom | Likely cause | Check |
|---|---|---|
| Submit reports success, Sheet stays empty | Any of: access not set to "Anyone"; `busy`; `header_mismatch`; `missing_build` / `missing_slot`; `bad_score`; `server_error`; or a stale `/exec` URL from a "New deployment" | **Executions** names the one that fired. Then compare `ENDPOINT` against the current deployment URL |
| `"error": "busy"` | Two reviewers submitted at the same moment. Nothing was written. | Retry. It is safe to retry, because the log appends. |
| `"error": "header_mismatch"` | A `scores` tab from an older column layout | Rename that tab. The script recreates a correct one. |
| `"error": "missing_build"` or `"missing_slot"` | The page posted without a reviewer slot | The reviewer opened the page without `?rv=` and did not pick a slot |
| `latest` looks stale | A rebuild failed or was skipped | Check `latest_stale` in `doGet`, then run `rebuildLatestNow()` |
| A reviewer's older answer overwrote a newer one | Two tabs open, and the page does not send `client_saved_at` | Check for two `submission_id`s close together in `scores`; the log holds both answers |
| `"error": "bad_score"` | The page sent a score outside the allowed set | The `detail` field names the offending value. The page needs fixing; the reviewer's marks are safe in their browser |
| `"error": "no_rows"` | The reviewer clicked Submit with nothing scored | Harmless. No action |
| `"error": "empty_body"` or `"bad_json"` | The request arrived with no body or a malformed one. Usually a half-edited page, or something other than the review page posting to the URL | Check `ENDPOINT` is the `/exec` URL and that the page's script block is intact |
| `"error": "too_many_rows"` | One submission carried more than 20,000 rows | A page bug. No reviewer can produce this by hand |
| Accented characters render as `Ã¢â‚¬â€œ` | The page lost `<meta charset="utf-8">` | Restore the meta tag |

Two views of the server, for different questions:

- **Executions** (Apps Script editor, left sidebar) — did a *submission* fail, and
  why. Use it for anything involving a missing row.
- **`selfTest()`** (Apps Script editor, run the function) — what does `doGet`
  report right now. Use it when the browser shows an error page instead of JSON.

`selfTest()` cannot show a failed submission. Reach for Executions first.
