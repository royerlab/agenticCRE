"""SKILL.md loader for AgenticCRE role-based agents.

Each subdirectory contains a SKILL.md that is loaded into the
corresponding AgentDefinition's prompt (or referenced by name) at
session start. Frontmatter status field gates whether the skill
content is appended to the prompt:

- status: production            -> append full content
- status: scaffold-pending-curation -> do NOT append; the PI is curating
  the source-of-truth draft elsewhere (see ``docs/design/skill-drafts/``).
  ``load_skill()`` returns an empty string so the agent's base prompt
  in ``sdk_agents.py`` continues to govern behavior until curation lands.
- status: not-yet-integrated    -> do NOT append; documents an integration
  gap so reviewers see it at a glance (per D-3 in
  ``docs/design/role-based-agent-refactor-DECISIONS.md``).

Each SKILL.md begins with YAML frontmatter delimited by ``---`` lines:

    ---
    role: biologist-agent
    loaded_when: "..."
    status: production | scaffold-pending-curation | not-yet-integrated
    spec_anchors:
      - DECISIONS.md D-X
    ---

Body follows the frontmatter. ``load_skill()`` strips the frontmatter
and returns the body iff status == "production".

Wiring (per PR-D §G):

    from agenticcre.skills import load_skill
    extra = load_skill("biologist")
    if extra:
        prompt = prompt + "\\n\\n" + extra

This makes the SKILL.md content additive: when the PI flips a scaffold
to ``status: production``, ``load_skill`` immediately starts appending
the curated content to the agent's prompt. No code change required.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict

import yaml

SKILLS_DIR = Path(__file__).parent

# Status values that gate whether ``load_skill`` returns content.
_STATUS_PRODUCTION = "production"
_STATUS_SCAFFOLD = "scaffold-pending-curation"
_STATUS_NOT_INTEGRATED = "not-yet-integrated"
_VALID_STATUSES = frozenset(
    {_STATUS_PRODUCTION, _STATUS_SCAFFOLD, _STATUS_NOT_INTEGRATED}
)


def _split_frontmatter(text: str) -> tuple[dict, str]:
    """Split a SKILL.md text into (frontmatter_dict, body_str).

    Returns ``({}, text)`` if the file does not begin with ``---``.
    """
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    fm = yaml.safe_load(parts[1]) or {}
    body = parts[2].lstrip("\n")
    if not isinstance(fm, dict):
        fm = {}
    return fm, body


def load_skill(role: str) -> str:
    """Return the SKILL.md body for ``role`` iff status == 'production'.

    Args:
        role: Subdirectory name under ``src/agenticcre/skills/`` (e.g.
            ``"biologist"`` or ``"ai-ml-scientist"``). The trailing
            ``-agent`` suffix used in ``AgentDefinition`` keys is NOT
            included here — pass the directory name.

    Returns:
        The skill body with frontmatter stripped, or an empty string if:
        - the SKILL.md does not exist,
        - the file has no frontmatter, or
        - the status is not ``production``.

        Returning an empty string is the intended signal: the caller
        appends only if ``load_skill`` returned non-empty.
    """
    skill_path = SKILLS_DIR / role / "SKILL.md"
    if not skill_path.exists():
        return ""
    text = skill_path.read_text()
    fm, body = _split_frontmatter(text)
    if not fm:
        # No frontmatter — refuse to load by default. SKILL.md files
        # MUST declare a status; missing status is treated as
        # non-production for safety.
        return ""
    if fm.get("status") != _STATUS_PRODUCTION:
        return ""
    return body


def list_skills() -> Dict[str, Dict]:
    """List all SKILL.md files under ``skills/`` with their status.

    Returns a mapping ``{role: {status, path}}`` for every subdirectory
    that contains a SKILL.md. Directories with malformed frontmatter
    are reported with ``status: None``.
    """
    result: Dict[str, Dict] = {}
    for sub in sorted(SKILLS_DIR.iterdir()):
        if not sub.is_dir():
            continue
        skill_md = sub / "SKILL.md"
        if not skill_md.exists():
            continue
        text = skill_md.read_text()
        fm, _ = _split_frontmatter(text)
        result[sub.name] = {
            "status": fm.get("status") if fm else None,
            "path": str(skill_md),
        }
    return result


__all__ = ["load_skill", "list_skills", "SKILLS_DIR"]
