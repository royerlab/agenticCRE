# Test run — sending the page out and getting the marks back

This directory rehearses the whole loop: reviewer gets the page, grades, returns a file,
you run one command. Everything here works today with no external service.

## The loop, in four steps

1. **You serve the page.** `./testrun/serve.sh` prints one link per reviewer slot.
2. **A reviewer opens their own link** and grades. Marks save in that browser as they go.
3. **They press Export** and get one `.csv`. They send it back however they like.
4. **You drop the files in `inbox/` and run** `./testrun/collect.sh`.

## What the reviewer needs to know

- **Open your own link.** `?rv=R3` locks you to slot R3 and hides the reviewer picker, so
  nobody can grade as someone else and nobody sees anyone else's marks.
- **Marks save in your browser as you make them.** Closing the tab is safe. Clearing site
  data, a private window, or a different machine is not — those lose the marks.
- **Export before you finish for the day** if you want a copy you can hold.
- **Comments are optional.** Y, N and both n/a values all go through with an empty box.

## What comes back

One CSV per reviewer, twelve columns:

```
slot, name, build, run, item, score, comment, flag_false_premise,
quote, first_touch, last_touch, secs_on_item
```

Plus one `_META` row carrying `PRESCORE_MODE`. That row is provenance, not a mark — the
reader pulls it out before counting, so it can never reach the run set or the agreement
figure. A file without it is read as "mode not recorded" rather than assumed.

`first_touch`, `last_touch` and `secs_on_item` are recorded per item, so time-per-run is
measured rather than estimated.

## Verified end to end, without a browser

Two synthetic scorecards in the page's exact export shape round-trip cleanly:

```
468 marks each, provenance read as "prescore: display",
completeness 100%, agreement computed, comments counted
```

The join that matters is the column names: the reader resolves by name and needs
`run`, `item`, `score`, `comment`. All four are in the export. **One real mismatch was
found this way** — `_META` uses the key `PRESCORE_MODE`, upper case. A lower-case key is
carried but not interpreted, and the file is then read as provenance-unknown. If you ever
hand-edit a scorecard, keep that key exactly as the page writes it.

## Returning the file: what actually happens

Nothing automatic. The reviewer saves a CSV and sends it to you. With 5–7 reviewers that
is 5–7 emails or Drive drops over two weeks. There is a second route that removes this
step — see below — but it needs a deployment and it sends marks to Google.

## The Google route, not yet wired

`designbench-prototype/apps-script-endpoint.gs` is a working `doPost` backend that appends
to a Sheet, and the page already has the client half. It is **not active**: `ENDPOINT` in
the built page is still the literal `__ENDPOINT__`.

Turning it on needs three things, and the first two are yours: deploy the Apps Script as a
Web App, paste its URL into the generator, rebuild. After that the page posts marks as they
are made and you watch one Sheet instead of collecting files.

Trade-off, stated plainly: it removes the collection step, and it means every reviewer's
marks travel to a Google service under your account.

## Files here

| path | what it does |
|---|---|
| `serve.sh` | serves the page, prints the seven reviewer links |
| `collect.sh` | reads every CSV in `inbox/` and prints the report; exit 2 if the inbox is empty |
| `inbox/` | drop returned scorecards here |
