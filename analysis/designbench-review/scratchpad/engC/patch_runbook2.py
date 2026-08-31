"""Runbook deltas D1, D2, D3, D4, D5, D6, D7. ASCII-safe, idempotent."""
import io
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'HOSTING-SETUP.md'
src = io.open(PATH, encoding='utf-8').read()

if 'Ignore the on-screen message' in src:
    print('already patched; nothing to do')
    raise SystemExit(0)

subs = []


def sub(old, new, label):
    subs.append((old, new, label))


# --- D1 + D5 + D6: Step 5 ---------------------------------------------------
sub("""Open the HTML locally, as `file://`, with `?rv=R1` on the URL.

1. Score **one** item.
2. **Refresh the page.** The mark must come back with a "restored" indicator.
   If it does not, stop. Nothing downstream matters until autosave works.
3. Click **Submit**. You want an explicit success that names a row count.
4. Open the Sheet. A `scores` tab and a `latest` tab now exist, each holding one
   data row.
5. Click Submit again. `scores` gains a second row. `latest` still holds one.

Step 5 item 5 is the idempotence check. Read the next section to understand why
the two tabs behave differently.

Then click **Export CSV** and confirm a real `.csv` file downloads.""",
    """Open the HTML locally, as `file://`, with `?rv=R1` on the URL.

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
from the real URL before treating it as a fault.""",
    'D1+D5+D6 step 5')

# --- D2: row-count expectations -------------------------------------------
sub("""`score` holds `Y`, `N`, `NA-item`, `NA-agent`, `ABSTAIN`, or empty. A row exists
only for an item that was answered or commented, so **a missing row is an
unanswered item**. Check completeness before you analyse: seven reviewers times
36 runs times 13 items is 3,276 rows in `latest` for a full round.""",
    """`score` holds `Y`, `N`, `NA`, `NA-item`, `NA-agent`, `ABSTAIN`, or empty. The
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
can actually lose a grade.""",
    'D2 row counts')

# --- D4 doc side: frontend contract + pre-analysis check -------------------
sub("""### Before you analyse, check that `latest` is current""",
    """### Before you analyse, check the score values

The endpoint refuses an unrecognised score, so a malformed value cannot reach the
Sheet. It cannot catch a value that is legal but wrong: a page that emits plain
`NA` where the rubric wanted `NA-item` or `NA-agent` produces a Sheet that looks
healthy and silently cannot answer the question that split was introduced to
answer.

So run one check on `latest` before analysing. Filter the `score` column and
confirm the distinct values are the ones you expect. If `NA` appears in bulk and
`NA-item` / `NA-agent` do not, the page is not emitting the split and the run
needs re-doing, not re-analysing.

### Before you analyse, check that `latest` is current""",
    'D4 doc check')

# --- D3: troubleshooting + Executions log ---------------------------------
sub("""| Symptom | Likely cause | Check |
|---|---|---|
| Submit reports success, Sheet stays empty | The page holds a stale `/exec` URL from a "New deployment" | Compare `ENDPOINT` in the page against the current deployment URL |""",
    """**Read this first.** The current page does not display or log the server's error
string, so every failure below looks identical from the browser: "submitted", and
an empty Sheet. Do not diagnose from the page. Open **Apps Script editor ->
Executions**, which lists every `doPost` with its status, duration and thrown
error. That is the only view of a failure the page hides, and it is where you
find which of the causes below actually fired.

| Symptom | Likely cause | Check |
|---|---|---|
| Submit reports success, Sheet stays empty | Any of: access not set to "Anyone"; `busy`; `header_mismatch`; `missing_build` / `missing_slot`; `bad_score`; `server_error`; or a stale `/exec` URL from a "New deployment" | **Executions** names the one that fired. Then compare `ENDPOINT` against the current deployment URL |""",
    'D3 troubleshooting')

sub("""| Accented characters render as `Ã¢â‚¬â€œ` | The page lost `<meta charset="utf-8">` | Restore the meta tag |""",
    """| `"error": "bad_score"` | The page sent a score outside the allowed set | The `detail` field names the offending value. The page needs fixing; the reviewer's marks are safe in their browser |
| Accented characters render as `Ã¢â‚¬â€œ` | The page lost `<meta charset="utf-8">` | Restore the meta tag |""",
    'D3 bad_score row')

sub("""To see what the server sees, open the Apps Script editor and run `selfTest()`.
It writes the `doGet` payload to the execution log. Use it when the browser shows
an error page instead of JSON.""",
    """Two views of the server, for different questions:

- **Executions** (Apps Script editor, left sidebar) — did a *submission* fail, and
  why. Use it for anything involving a missing row.
- **`selfTest()`** (Apps Script editor, run the function) — what does `doGet`
  report right now. Use it when the browser shows an error page instead of JSON.

`selfTest()` cannot show a failed submission. Reach for Executions first.""",
    'D3 selfTest vs executions')

# --- D7: reviewer instruction ---------------------------------------------
sub("""If Submit fails, tell them to click Export CSV and email the file. No marks are
lost, and the CSV columns match the Sheet.""",
    """**Tell every reviewer to click Export CSV at the end of every session, whatever
Submit says, and to keep the file until you confirm their rows are in the Sheet.**

Not only when Submit reports a failure. The current page only reports a failure
when the network drops, which is the case that loses nothing — their marks are
still in `localStorage` and they can retry. Every server-side rejection resolves
normally and renders as "submitted", so Submit looks fine in precisely the cases
where the data did not arrive. Until the page reads the server's reply, the
exported CSV is the only reviewer-side copy that does not depend on that signal
being honest.

The CSV columns match the Sheet, so a mailed file can be loaded directly.""",
    'D7 reviewer backstop')

for old, new, label in subs:
    n = src.count(old)
    assert n == 1, 'pattern %r matched %d times, expected 1' % (label, n)
    src = src.replace(old, new)
    print('  ok  %s' % label)

io.open(PATH, 'w', encoding='utf-8').write(src)
print('patched %d sites' % len(subs))
