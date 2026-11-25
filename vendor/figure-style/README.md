# Vendored: figure-style helpers

`figure_helpers.py` applies the publication figure style used by the figure scripts under
`analysis/` and `scripts/`. It is not on PyPI. It ships inside a Claude Code plugin,
`yangjun9095/claude-plugins`, under `plugins/figure-style/scripts/`.

This directory holds a copy of that module so the repository builds and tests itself without
fetching another repository.

## Why the copy exists

`.github/workflows/CI.yaml` used to check out `yangjun9095/claude-plugins` at a pinned commit
and put its `scripts/` directory on `PYTHONPATH`. That made the test suite depend on a personal
account outside the `royerlab` organisation. The pinned commit was removed when that repository
was squashed, and CI then ran no tests at all between 2026-11-24 and 2026-11-25. Every workflow
run died at the checkout step, and every later step was reported as skipped.

A public scientific repository must be able to run its own tests. The copy removes the
dependency.

## What the copy buys

Without `figure_helpers`, 19 of the 45 tests in these three files skip:

| file | tests | skipped without the module |
|---|---|---|
| `tests/unit/test_si3_panel.py` | 17 | 17 |
| `tests/unit/test_si3_specificity.py` | 19 | 1 |
| `tests/unit/test_optimizer_benchmark_harmonize.py` | 9 | 1 |

Measured on 2026-11-25 with `HOME` pointed at an empty directory, so the plugin loader found
nothing: `26 passed, 19 skipped`.

## Provenance

| field | value |
|---|---|
| upstream | https://github.com/yangjun9095/claude-plugins |
| path upstream | `plugins/figure-style/scripts/` |
| commit | `dd6533f52f41ad23046ea0df4d6640dab7bd829b`, 2026-11-15 |
| author | Yang Joon Kim |
| license | MIT, copied verbatim to `LICENSE` |

SHA-256 of the copied files:

```
29022e203100b9deba39a7f85870575201e7ab5c800515b836660d07d2277a95  figure_helpers.py
3751e79cc05db88f6f1d2f5fba63edab672b82326961fcf7dae29184a9f3c763  publication.mplstyle
```

Both files are unmodified. The two hashes also match the snapshot in
`analysis/si-brainstorm-2026-09-17/style/`, which that theme keeps as its own record of the
style it used. This directory is the copy that CI reads.

## How a script finds the module

Each figure script globs `~/.claude/plugins` first and falls through to `sys.path`. CI puts
this directory on `PYTHONPATH`, so the fall-through resolves here. A developer with the plugin
installed keeps using the installed copy.

To run a figure script outside CI without the plugin:

```bash
PYTHONPATH=vendor/figure-style python analysis/mhb-optimizer-benchmark/make_si3_panel.py
```

## How to take a newer version

1. Clone `yangjun9095/claude-plugins` and read `plugins/figure-style/scripts/`.
2. Copy `figure_helpers.py` and `publication.mplstyle` over the files here.
3. Record the new commit and the new SHA-256 values in the table above.
4. Run `pytest tests/unit/test_si3_panel.py tests/unit/test_si3_specificity.py
   tests/unit/test_optimizer_benchmark_harmonize.py` and confirm nothing skips.

Do the copy in its own commit, so that commit is what CI tests.
