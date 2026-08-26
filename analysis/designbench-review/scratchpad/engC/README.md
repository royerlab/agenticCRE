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
| `patch_*.py` | The idempotent patches that produced the current endpoint and runbook. |

## Measured vs modelled

**Measured** — every row-level outcome and API-call count. These execute the
shipped file, not a description of it.

**Modelled** — `sim_lock.py`'s contention probabilities are Monte Carlo.

**Not verified at all** — no Apps Script ever ran. There is no network to Google
from this host. Per-call latency, quota behaviour and the 6-minute execution
limit are unmeasured; the cell-volume figures count cells, not seconds.

## Caveat on the `_purge` finding

`designbench-prototype/` has no tracked files in git, and the original endpoint
was overwritten in place. The loop in `orig_purge_test.js` is a verbatim
transcription made while the original was open, and it is the only surviving
copy. It cannot be diffed against a committed baseline.
