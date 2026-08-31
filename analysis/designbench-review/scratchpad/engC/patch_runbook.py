"""Update HOSTING-SETUP.md for F3/F4/F6/F8. ASCII-safe, idempotent."""
import io
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'HOSTING-SETUP.md'
src = io.open(PATH, encoding='utf-8').read()

if 'Never sort either tab' in src:
    print('already patched; nothing to do')
    raise SystemExit(0)

subs = []


def sub(old, new, label):
    subs.append((old, new, label))


sub("""**Do not hand-edit either tab.** An edit to `latest` is erased by the next
submission. An edit to `scores` corrupts the audit trail and propagates into
`latest`. To correct a mark, have the reviewer re-submit.

`scores` carries two audit columns after the thirteen standard ones:
`submission_id` and `seq`. `latest` carries the thirteen standard columns only:

```
received_at, build, slot, name, run, item, score, comment,
flag_false_premise, quote, first_touch, last_touch, secs_on_item
```""",
    """**Do not hand-edit either tab.** An edit to `latest` is erased by the next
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
| `client_saved_at` | When the reviewer's browser saved that answer set. Empty if the page does not send it. Takes precedence over `seq`, so a stale second tab resending an old set does not overwrite a newer answer. |""",
    'columns + sorting')

sub("""### If a submission reports a warning

A response can carry `warnings` and still say `ok: true`. That combination means
the log write succeeded and the `latest` rebuild did not. The marks are safe.

Open the Apps Script editor, select `rebuildLatestNow` from the function
dropdown, and run it. That regenerates `latest` from the log.""",
    """### Before you analyse, check that `latest` is current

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
Run `rebuildLatestNow` as above.""",
    'staleness check')

sub("""| `latest` looks stale | A rebuild failed earlier | Run `rebuildLatestNow()` from the editor |""",
    """| `latest` looks stale | A rebuild failed or was skipped | Check `latest_stale` in `doGet`, then run `rebuildLatestNow()` |
| A reviewer's older answer overwrote a newer one | Two tabs open, and the page does not send `client_saved_at` | Check for two `submission_id`s close together in `scores`; the log holds both answers |""",
    'troubleshooting')

for old, new, label in subs:
    n = src.count(old)
    assert n == 1, 'pattern %r matched %d times, expected 1' % (label, n)
    src = src.replace(old, new)
    print('  ok  %s' % label)

io.open(PATH, 'w', encoding='utf-8').write(src)
print('patched %d sites' % len(subs))
