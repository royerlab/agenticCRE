# How to build the review page, send it out, and get the marks back

Written for the organiser. Every command runs from
`analysis/designbench-review` in the `agenticCRE-cre-designbench` worktree.

---

## 1. Which worktree and branch

| | |
|---|---|
| Worktree | `/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench` |
| Local branch | `designbench-rail-13rows` |
| Pushed to | `designbench-review-run4` |
| Pull request | #321 |

⚠ **The local branch and the remote branch have different names.** The local
branch is still called `designbench-rail-13rows` from an earlier round. Push
with an explicit refspec, or you will create a second branch:

```bash
git push origin HEAD:designbench-review-run4
```

⚠ **This worktree cannot rebase or merge.** It holds 63 modified and untracked
files from other efforts, and both commands abort on untracked paths that
`main` also adds. `git push` works, because push does not need a clean tree.

Point Claude Code at this worktree. Do not switch its branch while an agent
works in it.

---

## 2. Build the page

```bash
python3 make_review_v2.py
```

That writes `designbench-review-v2.html` (about 15 MB), `runs-run4b.json` and
`scores_template.csv`. It takes under a minute. The run export is named for
the build, so a scorecard is never read against another corpus's metadata.

The build **aborts and writes nothing** if any of seven validators fail. An
abort is the build protecting you, not a problem to work around.

### Choose a different run set

| Variable | Default | What it does |
|---|---|---|
| `DBRV2_BUILD` | `run4` | Names the run set. Also namespaces reviewer storage. |
| `DBRV2_RUN_DIR` | the run4 path | Reads a run directory directly. |
| `DBRV2_OUT` | `designbench-review-v2.html` | Output filename. |
| `DBRV2_EXCLUDE` | `X4,X5` on run4 | Drops tasks. Refuses an unknown id. |
| `DBRV2_ENDPOINT` | the deployed URL | Set to `__ENDPOINT__` for export-only. |

Run3 still builds:

```bash
DBRV2_BUILD=run3 DBRV2_OUT=designbench-review-run3.html python3 make_review_v2.py
```

Drop or restore tasks:

```bash
DBRV2_EXCLUDE=X4,X5,S1 python3 make_review_v2.py    # drop three
DBRV2_EXCLUDE= python3 make_review_v2.py            # keep everything
```

---

## 3. Check the build

```bash
for c in check_static check_sticky check_vocab check_one_writer; do
  python3 scratchpad/engB/verify/$c.py designbench-review-v2.html
done
```

Read the exit code, not the words:

| Exit | Meaning |
|---|---|
| 0 | The check ran and passed. |
| 1 | The check ran and something failed. |
| 2 | **The check did not run.** Not a pass. |

`check_terms` exits 2 today. The terms strip is deferred, so it has nothing to
check.

**No check here can tell you whether the rail fits on screen.** Headless Chrome
times out on this node. The page reports it instead: a red bar names how many
rows sit below the fold, and a grey line at the top of the panel gives the
window size. Open the page and read that line.

---

## 4. Build the folder for reviewers

```bash
./testrun/build_bundle.sh
```

That rebuilds the page, wraps the instructions into a real document, and writes
both into `testrun/dist/`. It prints the build md5. **Record that md5.** Each
reviewer holds their own copy and nothing tells them a newer one exists.

It also runs the drift guard and refuses to declare the bundle ready when the
copies disagree.

---

## 5. Send it out

Put **both files in one Google Drive folder**. The page links to the
instructions by relative path, so separating them breaks the link.

Tell each reviewer three things.

1. **Download both files.** Drive cannot preview a 10 MB file. A preview
   attempt looks like a broken page.
2. **Open the downloaded page.** Any current browser works.
3. **Type your name in the top bar.** There are no slots to pick any more. The
   name identifies the reviewer and names the exported file, and Export refuses
   until it is filled in, so two reviewers cannot send back the same filename.

The page opens on a how-to-grade guide. One button dismisses it.

---

## 6. Collect the marks

Each mark goes to the Sheet as the reviewer makes it. **Reviewers send you
nothing.**

Read the `latest` tab. It holds one row per build, slot, run and item. The
`scores` tab is an append-only log and keeps every submission.

If a reviewer reports that the page could not save or send, ask them to press
**Export CSV** and mail the file. Then:

```bash
cp ~/wherever/scores_*.csv testrun/inbox/
./testrun/collect.sh
```

That prints completeness per reviewer, agreement, and the disagreements worst
first. `testrun/inbox/*.csv` is gitignored: reviewer marks are people's data
and must not reach a public repository.

---

## 7. Simulate the grading yourself

Build the page, serve it, and grade under a name nobody else will use.

```bash
bash testrun/serve.sh
```

Then open `http://localhost:8903/designbench-review-v2.html` and type a name
such as `dry-run` in the top bar. Use `serve.sh` rather than plain
`http.server`: it sends `Cache-Control: no-store`, and without that a browser
serves a stale copy of a 10 MB page without revalidating.

Your marks are stored under the same browser key as a real reviewer's, so clear
the storage afterwards (below) before grading for real.

**To start over**, clear the page's storage for that build. Open the browser
console and run:

```js
localStorage.removeItem('designbench:run4:R7')
localStorage.removeItem('dbrv2.guide.run4')
```

The second line makes the guide appear again.

⚠ **Your test marks reach the real Sheet.** Delete those rows before the study
starts, or set `DBRV2_ENDPOINT=__ENDPOINT__` and rebuild to grade offline.

---

## 8. Known limits

**The name is a text box, not a login.** A reviewer types whatever they like,
and nothing checks it. Anyone holding the endpoint URL can post
marks. For named colleagues this is the trade
`designbench-prototype/HOSTING-SETUP.md` recommends. It is not identity.

**Two evidence blocks are absent.** The marker block and the turn grouping are
not built. BIO-6, BIO-4a, BIO-4b and VER-1 rest on thinner evidence than
designed. Reviewers are told to abstain and flag rather than guess, so where the
abstentions land tells you which block to finish first. See
`PASS-2-HANDOFF.md`.

**Whether the rail fits is unmeasured.** It was measured for 13 items and now
carries 14.
