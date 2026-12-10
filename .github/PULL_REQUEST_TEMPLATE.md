## Summary

<!-- One or two sentences: what the pull request changes and why. -->

## Linked issue

Closes #

## What changed

<!-- List the files or modules you changed and the behaviour before and after. -->

## Verification

<!--
Paste the commands you ran and their output.
State which tree the tests ran against: run ./scripts/assert_agenticcre_tree.sh
in the same shell as the tests and paste its output.
-->

## Checklist

- [ ] The branch name follows `<type>/<slug>-<issue>`.
- [ ] `git diff --cached --name-only` matched the files this description names.
- [ ] Tests pass with `pytest tests/ -m "not e2e and not slow"`.
- [ ] No raw run logs were added under `examples/` or `analysis/` (`*.jsonl`, `reasoning_trace.json`, `transcript.md`).
- [ ] No personal name was added outside `AUTHORS` and `CITATION.cff`.
- [ ] Documentation is updated where behaviour changed.
