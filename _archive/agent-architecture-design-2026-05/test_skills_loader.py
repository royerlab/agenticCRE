"""Tests for `agenticcre.skills_loader.SkillRegistry`."""

from __future__ import annotations

from pathlib import Path

import pytest

from agenticcre.skills_loader import Skill, SkillRegistry


@pytest.fixture
def tmp_skills(tmp_path: Path) -> Path:
    """Create a tmp skills/ tree mirroring the real layout."""
    skills_dir = tmp_path / "skills"

    decima = skills_dir / "decima-optimize"
    decima.mkdir(parents=True)
    (decima / "SKILL.md").write_text(
        """---
name: decima-optimize
description: Optimize sequences with greedy ISM for cell-type specificity
tags:
  - optimization
  - ism
---

# Decima Optimize

Use `decima_optimize` to run iterative ISM. Then validate with
`jaspar_scan` and `validate_motifs`. Save outputs to `save_path`.
"""
    )

    panel = skills_dir / "atlas-search"
    panel.mkdir(parents=True)
    (panel / "SKILL.md").write_text(
        """---
name: atlas-search
description: Search single-cell atlases for relevant celltype expression
---

# Atlas Search

Call `atlas_search` then `de_analysis` to find marker genes.
"""
    )

    return skills_dir


def test_load_returns_all_skills(tmp_skills: Path) -> None:
    reg = SkillRegistry(skills_dir=tmp_skills)
    skills = reg.load()
    assert set(skills.keys()) == {"decima-optimize", "atlas-search"}


def test_skill_parsing_keeps_description_and_body(tmp_skills: Path) -> None:
    reg = SkillRegistry(skills_dir=tmp_skills)
    skill = reg.get("decima-optimize")
    assert skill is not None
    assert "greedy ISM" in skill.description
    assert "iterative ISM" in skill.body
    # Tools extracted from backticks (filter applied: save_path is excluded)
    assert "decima_optimize" in skill.tools
    assert "jaspar_scan" in skill.tools
    assert "validate_motifs" in skill.tools
    assert "save_path" not in skill.tools


def test_match_picks_relevant_skill(tmp_skills: Path) -> None:
    reg = SkillRegistry(skills_dir=tmp_skills)
    match = reg.match("optimize a sequence with ISM for myotome specificity")
    assert match is not None
    assert match.name == "decima-optimize"


def test_match_returns_none_for_unrelated(tmp_skills: Path) -> None:
    reg = SkillRegistry(skills_dir=tmp_skills)
    match = reg.match("what is the weather today")
    assert match is None


def test_context_block_includes_workflow_template(tmp_skills: Path) -> None:
    reg = SkillRegistry(skills_dir=tmp_skills)
    skill = reg.get("atlas-search")
    block = skill.context_block()
    assert "Workflow Template: atlas-search" in block
    assert "atlas_search" in block


def test_match_caches_repeat_query(tmp_skills: Path) -> None:
    reg = SkillRegistry(skills_dir=tmp_skills)
    q = "find atlas data and run de_analysis"
    a = reg.match(q)
    b = reg.match(q)
    assert a is b  # Cached → same Skill instance returned


def test_llm_matcher_overrides_default(tmp_skills: Path) -> None:
    reg = SkillRegistry(skills_dir=tmp_skills)
    forced = reg.get("decima-optimize")

    def matcher(query: str, candidates: list[Skill]) -> Skill:
        # Always returns decima even for unrelated queries
        return forced

    reg.set_llm_matcher(matcher)
    assert reg.match("totally unrelated text").name == "decima-optimize"


def test_match_with_full_repo_skills() -> None:
    """Smoke test against the real `skills/` tree in this repo."""
    repo_root = Path(__file__).resolve().parents[2]
    skills_dir = repo_root / "skills"
    if not skills_dir.exists():
        pytest.skip("Real skills/ not present (running outside repo).")

    reg = SkillRegistry(skills_dir=skills_dir)
    skills = reg.load()
    assert len(skills) > 0
    # decima-optimize is one of our flagship skills; it must load cleanly.
    assert "decima-optimize" in skills

    # A clearly-decima query must match decima.
    match = reg.match(
        "Design a myotome-specific enhancer at 16hpf using ISM optimization"
    )
    assert match is not None
    assert "decima" in match.name or "design" in match.name or "optim" in match.name
