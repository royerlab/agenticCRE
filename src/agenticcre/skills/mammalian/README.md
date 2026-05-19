# Mammalian skill drafts

Placeholder for Phase 6 mammalian skill content.

Important: this directory intentionally does **not** contain a `SKILL.md` yet.
The current SDK skill loader treats every immediate `src/agenticcre/skills/*/SKILL.md`
as a loadable role/model skill, and `tests/unit/test_skills_loader.py` currently
asserts the exact existing set of 12 skills. Adding a mammalian `SKILL.md` should
be paired with the Phase 6 loader/test policy update.
