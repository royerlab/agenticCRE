"""Tests for Phase 6 mammalian workflow skill documents."""

from __future__ import annotations

import re
from pathlib import Path

from agenticcre.skills import SKILLS_DIR, list_skills, load_skill

MAMMALIAN_SKILL_DIR = SKILLS_DIR / "mammalian"
WORKFLOW_DOCS = {
    "design-human-cre.md": ["Human CRE design workflow", "AAVS1_human", "mammalian_known_cres"],
    "design-mouse-cre.md": ["Mouse CRE design workflow", "Rosa26_mouse", "borzoi"],
    "model-selection-mammalian.md": ["Decision tree", "mpra-gosai", "gReLu-decima-hf"],
}
BANG_BACKTICK_RE = re.compile(r"!`[^`]+`")


def test_mammalian_skill_overview_is_discovered_but_not_loaded() -> None:
    skills = list_skills()

    assert "mammalian" in skills
    assert skills["mammalian"]["status"] == "not-yet-integrated"
    assert load_skill("mammalian") == ""


def test_mammalian_workflow_docs_exist_and_have_expected_terms() -> None:
    for filename, required_terms in WORKFLOW_DOCS.items():
        path = MAMMALIAN_SKILL_DIR / filename
        assert path.exists(), f"missing {path}"
        text = path.read_text()
        for term in required_terms:
            assert term in text, f"{filename} missing {term!r}"


def test_mammalian_skill_docs_avoid_bang_backtick_prefetch_patterns() -> None:
    for path in [MAMMALIAN_SKILL_DIR / "SKILL.md", *MAMMALIAN_SKILL_DIR.glob("*.md")]:
        text = path.read_text()
        assert not BANG_BACKTICK_RE.findall(text), f"{path} contains bang-backtick pattern"
