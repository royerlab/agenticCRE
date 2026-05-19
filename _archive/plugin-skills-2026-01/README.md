# Plugin-Skills Snapshot (January 2026)

**Status:** archived, not loaded by current code. Preserved for reference.

## What this is

A snapshot of the Claude Code plugin distribution path as it stood on 2026-01-28. Contains:

- `plugin-manifest.json` — the CC plugin marketplace manifest (22 task-typed skills, name/version/keywords/categories).
- `skills/` — 19 task-typed `SKILL.md` files (`cre-design`, `decima-optimize`, `decima-predict`, `atac-peaks`, `atlas-search`, etc.) registered in the manifest.

This was the first iteration of agenticCRE-as-a-Claude-Code-plugin, designed for marketplace distribution where users would type `/cre-design` etc. as slash commands.

## Why it's archived

As of 2026-05-19 audit, no Python code, SDK, agent, test, CI workflow, or script reads from this directory:

- The SDK `AgenticCREAgent` loads role-based skills from `src/agenticcre/skills/` (different file set, actively developed).
- The CC plugin CI workflow (`.github/workflows/skill-bwrap-check.yml`) only inspects `src/agenticcre/skills/**/SKILL.md`.
- The installed CC plugin manifest at `.claude-plugin/plugin.json` is minimal (name/description/version only) and does not reference any skill paths.
- `plugin-manifest.json` was last touched 2026-01-28; the marketplace publication path it was built for was never activated.

The active development surface has been `src/agenticcre/skills/` (12 role/model skills, last touched 2026-05-08, 14+ commits in May 2026 alone).

## How to revive

If you want to resume the CC marketplace distribution path:

1. `git mv _archive/plugin-skills-2026-01/skills ./skills`
2. `git mv _archive/plugin-skills-2026-01/plugin-manifest.json ./plugin-manifest.json`
3. Re-sync the task-typed SKILL.md content with newer SDK conventions (motif-DB organism defaults, role-based reasoning protocol, etc.).
4. Add the marketplace publishing flow to the build.

## What's still in active use

- `src/agenticcre/skills/` — 12 role-based SDK skills (biologist, comp-biologist, ai-ml-scientist + per-model: decima, daniodecima, borzoi, grelu-*, alphagenome, enformer, model-selection). Loaded by `AgenticCREAgent` via `SkillRegistry`. **This is the live path.**
- `.claude-plugin/plugin.json` — minimal CC plugin manifest (no skill references).
