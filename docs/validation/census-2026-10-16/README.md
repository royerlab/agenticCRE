# Census expression profiling — 2026-10-16

This profile isolates latency in the Census expression path for issue #99 and preserves a small sample that can be audited offline. It does not establish a general cache speedup or validate the requested accuracy guarantee at 100,000 cells.

The run used base commit `18c9fb5275f44a18d1b66bbcc0b77f435e7d4940` and the current worktree's `src/agenticcre/tools/census_tools.py` (SHA-256 `9615624721d6e879689d72d91d0587f678c1928d871fd0569b4f20c0d1fe54b5`). Runtime: Python 3.11.13, `cellxgene-census` 1.18.0, `tiledbsoma` 2.3.0, NumPy 2.4.6, pandas 2.3.3, Census LTS `2025-11-08`. The existing clean validation environment was reused without installing or changing packages. The process set OMP, OpenBLAS, MKL, and NumExpr to two threads and removed inherited `LD_LIBRARY_PATH`, `PYTHONPATH`, `PYTHONHOME`, and `CONDA_PREFIX` before setting the worktree `src` path. No Danio pilot, model, or weights were run.

Each network-heavy process ran alone. The external watchdog stopped a process after 360 seconds or 6 GiB of that process's RSS. RSS was read from `/proc/<pid>/status`; this is a per-process limit, not a limit on the full subprocess tree or cgroup. A first call in a process is not a cold OS or S3 cache measurement. The complete machine-readable receipts are in [profile_receipts.json](profile_receipts.json).

## Findings

The 64-cell heart probe was a stage-by-stage reproduction of the current `CensusTools.validate_expression` internals, not a call through the SDK wrapper or the core method itself. The selected sample, seed, filter, version, and TileDB config matched the Oct 8 core probe. The metadata timing receipt contains four returned columns (`soma_joinid`, `is_primary_data`, `cell_type`, `tissue_general`); this phase timing should not be read as a direct production API benchmark. Its output matched the Oct 8 result, and an independent calculation from raw sparse counts confirmed the statistics. Do not compare this staged total directly with the Oct 8 88.392-second wrapper call.

| 64-cell heart/TNNT2 stage | Seconds |
| --- | ---: |
| Scientific imports | 71.83 |
| `open_soma` | 0.50 |
| `get_obs` for 496,299 matching rows | 7.27 |
| Sort and deterministic sampling | 0.10 |
| Axis query create + shape | 1.26 |
| Sparse stream and mean/variance | 12.36 |
| Gene metadata read | 1.00 |
| Join and output | 0.68 |

The total through result construction was 95.06 seconds, with a 1.80 GiB peak process RSS (1,932,111,872 bytes). The result was TNNT2 mean 20.68750000000001 and `ddof=1` variance 3995.5833333333335 over 64 cells from 496,299 matches. The sample selection SHA-256 is `acb3b823255e131239f9f2bd0e02404c772923ba7cd18d48327b01160c03b298`. The staged run's separate audit read initially reused live query state and failed under the production TileDB budget. A later raw-only process used a fresh context and the same production budget; it exported 62 stored nonzeros and 2 implicit zeros. The independent audit passed with mean absolute difference 1.07e-14 and identical variance. See [heart64_sparse_audit.json](heart64_sparse_audit.json), [heart64_sparse.npz](heart64_sparse.npz), [heart64_genes.json](heart64_genes.json), and [heart64_sample.json](heart64_sample.json). The selected sample and full-match count/hash are included; the 496,299 population IDs are not.

An exploratory core API call for atlas-wide T cells with a 1,000-cell cap and CD3D/CD3E/IL7R returned in 171.75 seconds, finding 1,267,019 matching cells. A same-process repeat did not return before the process reached the 360-second bound; peak RSS was 3.25 GiB (3,485,687,808 bytes). This exploratory gene list differs from the historical three-gene case and is labeled separately in the receipt.

The exact historical 100,000-cell atlas-wide T-cell query used CD3D (`ENSG00000167286`), CD3E (`ENSG00000198851`), and TRAC (`ENSG00000277734`). Its single core API call did not return before 360 seconds. Peak process RSS was 1.82 GiB (1,949,954,048 bytes), below the 6 GiB cap. No internal stage breakdown was captured for this call. The timeout reproduces the latency concern, but it does not establish which 100k stage dominates or justify changing production TileDB budgets.

The stage profile points to scientific import time and the metadata scan as meaningful costs even at small expression caps. The 100k call has no stage breakdown, so this work does not justify a production performance change yet. Keep #99 open for a bounded 100k sampling/accuracy design and separate stage instrumentation.

## Reproducing the bounded runs

Follow the [validation installation procedure](../../reference/installation-validation.md) with the [Python 3.11 dependency snapshot](../../../requirements/validation/2026-10-08/linux-x86_64-py311-danio.txt). The measured environment versions are pinned here: Python 3.11.13, cellxgene-census 1.18.0, tiledbsoma 2.3.0, NumPy 2.4.6, pandas 2.3.3. Set `CENSUS_PYTHON` to the isolated environment's Python; the source and dependency identities used for this run are recorded in `profile_receipts.json`. The watchdog sets thread limits and the worktree source path, and records per-process RSS.

From the worktree root, this command reruns the staged 64-cell heart timing and keeps only selected joinids plus the full match count/hash:

```bash
export CENSUS_PYTHON=/path/to/isolated/python
OUT=/path/to/scratch/census-performance
"$CENSUS_PYTHON" scripts/census_watchdog.py --timeout 360 --max-rss-gib 6 \
  --log "$OUT/heart64.log" -- \
  "$CENSUS_PYTHON" scripts/census_stage_profile.py --cells 64 \
  --case heart64_tnnt2 --target 'cardiac muscle cell' --tissue heart \
  --genes ENSG00000118194 --artifact-dir "$OUT"
```

Then run the raw-only capture in its own bounded process, using the selection from that profile:

```bash
"$CENSUS_PYTHON" scripts/census_watchdog.py --timeout 180 --max-rss-gib 6 \
  --log "$OUT/heart64_raw.log" -- \
  "$CENSUS_PYTHON" scripts/census_sparse_capture.py --case heart64_tnnt2 \
  --joinids-json "$OUT/heart64_tnnt2_joinids.json" \
  --profile-log "$OUT/heart64.log" --genes ENSG00000118194 \
  --artifact-dir "$OUT"
```

The exact historical 100k core API call is:

```bash
"$CENSUS_PYTHON" scripts/census_watchdog.py --timeout 360 --max-rss-gib 6 \
  --log "$OUT/tcell100k.log" -- \
  "$CENSUS_PYTHON" scripts/census_repeat_calls.py --cells 100000 \
  --case tcell100k_3genes --target 'T cell' \
  --genes ENSG00000167286 ENSG00000198851 ENSG00000277734 --repeats 1
```

The committed small sample can be recomputed offline with `scripts/census_sparse_audit.py` and NumPy, without Census access. This recomputes the sampled statistics and IDs; the full matching-population ID list is represented only by its recorded count and hash:

```bash
"$CENSUS_PYTHON" - <<'PY'
import hashlib, json
from pathlib import Path
import numpy as np
from scripts.census_sparse_audit import aggregate_sparse_stats, compare_gene_stats
root = Path('docs/validation/census-2026-10-16')
sample = json.loads((root/'heart64_sample.json').read_text())
genes = json.loads((root/'heart64_genes.json').read_text())
audit = json.loads((root/'heart64_sparse_audit.json').read_text())
with np.load(root/'heart64_sparse.npz', allow_pickle=False) as x:
    digest = hashlib.sha256(np.sort(x['obs_joinids']).astype('<i8').tobytes()).hexdigest()
    assert digest == sample['selected_joinids_sha256_little_endian_int64']
    assert digest == audit['provenance']['selected_joinids_sha256']
    expected = aggregate_sparse_stats(x['obs_joinids'], x['var_joinids'], x['soma_dim_0'], x['soma_dim_1'], x['soma_data'])
    mismatches = compare_gene_stats(expected, genes['var_metadata'], genes['tool_genes'])
    assert not mismatches, mismatches
print('offline sparse aggregation audit passed')
PY
```

The watchdog and result guards are covered by focused unit tests:

```bash
"$CENSUS_PYTHON" -m pytest -q \
  tests/unit/test_census_watchdog.py tests/unit/test_census_profile_validation.py
# 11 passed in 1.46s
```
