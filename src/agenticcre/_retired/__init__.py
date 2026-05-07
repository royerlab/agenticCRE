"""Retired modules preserved for reference and backward-compat tests.

Per `docs/design/role-based-agent-refactor-DECISIONS.md` D-3, the old
task-typed specialists (design / analysis / validation) were superseded by
the role-based agents (biologist / ai-ml-scientist / comp-biologist) on
2026-05-07. The original definitions live here so:

1. Reviewers can compare old vs new designs.
2. Legacy callers that still import the old factories continue to work
   (with a DeprecationWarning) until the next major release.

Do **not** add new code to this package. New work goes in
`agenticcre.sdk_agents`.
"""
