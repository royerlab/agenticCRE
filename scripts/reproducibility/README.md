# Reproducibility scripts

This directory holds the scripts for the bounded-evidence replay studies.

## Current entrypoints

Use the `_v2` scripts for a new study:

- `prepare_bounded_v2.py` prepares a cohort from a validated recorded panel.
- `score_bounded_v2.py` scores the recorded runs.
- `summarize_bounded_v2.py` summarizes the scores.
- `sensitivity_bounded_v2.py` runs the sensitivity analysis.

## Frozen scripts

The `*_v2_compat.py` scripts and the variants without `_v2` in the name stay
frozen. They keep the recorded hashes reproducible. Do not edit them.

## Inputs that are not distributed

`freeze_panel.py`, `derive_panel_v2.py` and the `prepare_bounded*.py` scripts
read a recorded `raw_tool_calls.json` archive and cohort directories. The
repository does not distribute these inputs. You cannot rerun these stages from
a clean clone.
