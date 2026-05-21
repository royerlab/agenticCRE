# Mammalian skills

Phase 6 workflow documents for the human/mouse parallel track.

Files:

- `SKILL.md` — loader-discovered overview, marked `not-yet-integrated` so it is
  not appended to any active agent prompt yet.
- `design-human-cre.md` — human design workflow.
- `design-mouse-cre.md` — mouse design workflow.
- `model-selection-mammalian.md` — Borzoi vs CATlas vs MPRA-Gosai vs Decima
  decision tree.

These docs intentionally avoid Claude skill prefetch patterns such as bang-
backtick commands; those patterns fail under the RHEL8 bwrap sandbox.
