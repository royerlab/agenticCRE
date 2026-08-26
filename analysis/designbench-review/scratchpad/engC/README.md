# Workstream C evidence — score endpoint

    ./run_all.sh          # everything; exits non-zero on any failure

Target under test: `../../designbench-prototype/apps-script-endpoint.gs`
(resolved relative to this directory, so it runs from any checkout).

| File | What it does |
|---|---|
| `run_all.sh` | Entry point. Integrity checks, behaviour suite, mutations, purge sims. |
| `run_all.log` | Output of the last full run. |
| `harness.js` | Executes the REAL `.gs` under a stubbed Apps Script runtime. 68 checks, T0-T21. |
| `mutate.sh` | Breaks each guard on purpose; every one must turn the suite red. 11 mutations. |
| `orig_purge_test.js` | The disputed original `_purge`, transcribed verbatim, on 3,276 rows. |
| `sim_purge.py` | Four purge readings, row-level outcomes and API-call counts. |
| `sim_lock.py` | Fragmentation cost (measured) and lock contention (modelled). |
| `check_globals.js` | Static scan for identifiers used but declared nowhere. `node --check` CANNOT catch these; commit 463b9dc shipped one. |
| `check_doc_sync.js` | Checks `HOSTING-SETUP.md` against the endpoint: score vocabulary, every error code, all 16 columns, row-count expectations. |
| `mutate_docs.sh` | Mutations for the doc/code check. 6 mutations. |
| `check_reviewer_claims.py` | Checks the reviewer-facing text: stage vocabulary, head/label totals, run set, rubric, legend, H7 derived counts. Also tracks 3 OPEN findings owned by other workstreams. |
| `mutate_reviewer.sh` | Mutations for the above. 18 mutations, including footnote regression guards and a self-test that the STALE path names itself. |
| `audit_run_headers.py` | Recomputes all 36 per-run header figures from raw artifacts, and reports which duration definition each printed wall matches. |
| `audit_stage_vocab.py` | Verifies the stage vocabulary against the Zebrahub Decima checkpoint h5ad. NOT in `run_all.sh` (20 GB, needs the gReLu env). Source of the pinned constants. |
| `patch_*.py` | The idempotent patches that produced the current endpoint and runbook. |

## Measured vs modelled

**Measured** — every row-level outcome and API-call count. These execute the
shipped file, not a description of it.

**Modelled** — `sim_lock.py`'s contention probabilities are Monte Carlo.

**Gates, and what each one cannot see.** `node --check` catches syntax only: it
passes on an identifier that is declared nowhere, which is how commit 463b9dc
shipped an endpoint that threw on every submission behind `ok: true`. The NUL scan
catches a byte that makes the file non-text and silences grep. `check_globals.js`
catches the 463b9dc class statically but does not understand scope.
`check_doc_sync.js` catches a runbook that contradicts the code on any mechanical
fact, but cannot tell whether the prose gives correct ADVICE — two of the seven
runbook deltas were wrong about what a signal MEANS, and no scan finds that.

**Not verified at all** — no Apps Script ever ran. There is no network to Google
from this host. Per-call latency, quota behaviour and the 6-minute execution
limit are unmeasured; the cell-volume figures count cells, not seconds.

## Stale mutations report as STALE, not as a traceback

All three mutation harnesses use a `need(pattern)` helper instead of a bare
`assert`. When a patch target has been edited away the harness prints

    STALE <name>: the patch target no longer exists in the file
    STALE_TARGET found 0 occurrence(s), expected 1, of: '...'
    This mutation cannot be applied, so the guard it covers is UNTESTED.

and fails the run, because an un-appliable mutation means an untested guard.
`mutate_reviewer.sh` carries a self-test that PASSES only when that path exits 3,
names the missing pattern, and throws no traceback.

This exists because `footnote_fixed` went stale when eng-frontend corrected the
reasoning_trace footnote: the harness was correctly red and the diagnosis was an
AssertionError stack trace. Same shape as a KeyError standing in for a real
failure — right answer, useless message.

## Reviewer-facing audit — what was pinned

Audited at these md5s (the page is being actively rebuilt, so these matter):

| File | md5 | bytes |
|---|---|---|
| `designbench-review-v2.html` | `a49ba3bfef4b434af528077b59125df6` | 4,491,539 |
| `REVIEWER-GUIDE.md` | `a797c2e7cf8c5df69fcabfa4cb112ca0` | 30,920 |

`REVIEWER-GUIDE.md` was edited by eng-data DURING this audit (13:18, from
`c99fcfb6...` / 26,232 bytes). Every guide check was re-run against the new
version and still passes. The md5 above is the one the findings apply to.
| `make_review_v2.py` | `52de6252c55f4e6c723a0a06e62a398e` | 151,500 |
| `runs.json` | `d91c40d450460fcebd513572aa37a961` | 4,856,004 |

Stage constants were verified against the checkpoint h5ad on 2026-08-26, not
against CLAUDE.md or any doc: `n_obs=304`, 154 anatomy labels, 10 stages,
per-stage 12/23/25/25/27/32/41/36/38/45, no 18hpf, 19.7% occupancy. The task-axis
columns (`zebrafish_anatomy_ontology_class_fine` + `timepoint`) confirm this is
Zebrahub V2 and not DanioCell V3.

## Caveat on the `_purge` finding

`designbench-prototype/` has no tracked files in git, and the original endpoint
was overwritten in place. The loop in `orig_purge_test.js` is a verbatim
transcription made while the original was open, and it is the only surviving
copy. It cannot be diffed against a committed baseline.
