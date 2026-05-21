"""Unit tests for the SKILL.md loader (PR-D, D-2 / D-3)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from agenticcre.skills import SKILLS_DIR, list_skills, load_skill


# ---------------------------------------------------------------------------
# Constants from the PR-D spec
# ---------------------------------------------------------------------------

EXPECTED_ROLE_SKILLS = {
    "biologist",
    "ai-ml-scientist",
    "comp-biologist",
    "model-selection",
}

EXPECTED_PRODUCTION_MODEL_SKILLS = {
    "decima",
    "daniodecima",
    "grelu-borzoi",
    "grelu-catlas",
    "grelu-mpra-gosai",
}

EXPECTED_STUB_SKILLS = {
    "borzoi",
    "enformer",
    "alphagenome",
    "mammalian",
}

# All thirteen skill subdirectories.
EXPECTED_ALL_SKILLS = (
    EXPECTED_ROLE_SKILLS
    | EXPECTED_PRODUCTION_MODEL_SKILLS
    | EXPECTED_STUB_SKILLS
)


# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------


class TestListSkills:
    """``list_skills`` must enumerate every SKILL.md under skills/."""

    def test_returns_dict(self):
        result = list_skills()
        assert isinstance(result, dict)

    def test_finds_all_thirteen_skills(self):
        """Spec G plus mammalian Phase 6: 13 SKILL.md files."""
        result = list_skills()
        assert set(result.keys()) == EXPECTED_ALL_SKILLS, (
            f"Expected exactly {len(EXPECTED_ALL_SKILLS)} skills "
            f"({EXPECTED_ALL_SKILLS}), got {set(result.keys())}"
        )

    def test_each_entry_has_status_and_path(self):
        result = list_skills()
        for role, info in result.items():
            assert "status" in info, f"{role} missing status"
            assert "path" in info, f"{role} missing path"
            assert Path(info["path"]).exists(), f"{role} path does not exist"


# ---------------------------------------------------------------------------
# Status invariants (per PR-D spec)
# ---------------------------------------------------------------------------


class TestStatusInvariants:
    """The four role skills MUST be scaffold-pending-curation;
    the five production model skills MUST be production; the four
    stub/blueprint skills MUST be not-yet-integrated.
    """

    @pytest.mark.parametrize("role", sorted(EXPECTED_ROLE_SKILLS))
    def test_role_skills_are_scaffold(self, role):
        info = list_skills()[role]
        assert info["status"] == "scaffold-pending-curation", (
            f"{role} has status={info['status']!r}; expected "
            f"scaffold-pending-curation per PR-D spec section C."
        )

    @pytest.mark.parametrize("role", sorted(EXPECTED_PRODUCTION_MODEL_SKILLS))
    def test_production_model_skills_are_production(self, role):
        info = list_skills()[role]
        assert info["status"] == "production", (
            f"{role} has status={info['status']!r}; expected production "
            f"per PR-D spec section D."
        )

    @pytest.mark.parametrize("role", sorted(EXPECTED_STUB_SKILLS))
    def test_stub_skills_are_not_yet_integrated(self, role):
        info = list_skills()[role]
        assert info["status"] == "not-yet-integrated", (
            f"{role} has status={info['status']!r}; expected "
            f"not-yet-integrated per PR-D spec section E."
        )


# ---------------------------------------------------------------------------
# load_skill() behavior
# ---------------------------------------------------------------------------


class TestLoadSkill:
    """``load_skill`` returns content iff status == 'production'."""

    @pytest.mark.parametrize("role", sorted(EXPECTED_PRODUCTION_MODEL_SKILLS))
    def test_production_skills_load_non_empty(self, role):
        body = load_skill(role)
        assert body, f"{role} is status:production but loader returned empty"
        # Frontmatter must be stripped — body should not contain the
        # opening "---" delimiter.
        assert not body.lstrip().startswith("---"), (
            f"{role} body still has frontmatter delimiter — "
            f"frontmatter parsing is broken."
        )

    @pytest.mark.parametrize("role", sorted(EXPECTED_ROLE_SKILLS))
    def test_scaffold_skills_load_empty(self, role):
        """Loader returns "" for scaffold-pending-curation per the
        contract in src/agenticcre/skills/__init__.py.
        """
        assert load_skill(role) == ""

    @pytest.mark.parametrize("role", sorted(EXPECTED_STUB_SKILLS))
    def test_stub_skills_load_empty(self, role):
        """Loader returns "" for not-yet-integrated; the agent must
        NOT route to a stub model.
        """
        assert load_skill(role) == ""

    def test_unknown_role_returns_empty(self):
        assert load_skill("does-not-exist") == ""

    def test_load_skill_decima_mentions_zebrafish(self):
        """Sanity check that the production decima skill body actually
        contains the zebrafish-specific content we wrote.
        """
        body = load_skill("decima")
        assert "zebrafish" in body.lower()
        assert "danio" in body.lower()


# ---------------------------------------------------------------------------
# Scaffold structural invariants — TODO markers and 8-section template
# ---------------------------------------------------------------------------


class TestScaffoldStructure:
    """Each scaffold-pending-curation SKILL.md must have TODO markers
    so the PI knows what to curate.
    """

    @pytest.mark.parametrize("role", sorted(EXPECTED_ROLE_SKILLS))
    def test_scaffold_has_todo_markers(self, role):
        path = SKILLS_DIR / role / "SKILL.md"
        text = path.read_text()
        # Comp-biologist's pitfalls section is decision-grade and not
        # a TODO; other sections have TODO markers. We just require at
        # least one TODO somewhere in the file.
        assert "TODO" in text, (
            f"{role}/SKILL.md is a scaffold but has no TODO markers — "
            f"the PI won't know what to curate."
        )

    def test_comp_biologist_has_substantive_pitfalls(self):
        """Per spec: even though comp-biologist is a scaffold, its
        Pitfalls section MUST encode the §3.2 motif policy verbatim.
        """
        path = SKILLS_DIR / "comp-biologist" / "SKILL.md"
        text = path.read_text()
        # Three independent reasons (db / threshold / context).
        assert "Database incompleteness" in text
        assert "Threshold sensitivity" in text
        assert "Sequence context" in text
        # Phrasing rule must appear with both correct and incorrect
        # forms.
        assert "no [DB] motif hit at threshold" in text or \
               "no HOCOMOCO" in text.lower() or \
               "No HOCOMOCO" in text
        # MHB-driver TF families that have JASPAR coverage gaps.
        for fam in ("OTX", "EN", "GBX", "LMX", "DMBX"):
            assert fam in text, (
                f"comp-biologist Pitfalls missing MHB-driver family {fam} "
                f"per §3.3 propagation requirement."
            )


# ---------------------------------------------------------------------------
# bwrap safety — no !`backtick` patterns anywhere in the tree
# ---------------------------------------------------------------------------


class TestBwrapSafety:
    """Mirror the CI check locally so test failure is the first signal."""

    BANG_BACKTICK_RE = re.compile(r"!`[^`]+`")

    @pytest.mark.parametrize("role", sorted(EXPECTED_ALL_SKILLS))
    def test_no_bang_backtick_pattern(self, role):
        path = SKILLS_DIR / role / "SKILL.md"
        text = path.read_text()
        matches = self.BANG_BACKTICK_RE.findall(text)
        assert not matches, (
            f"{role}/SKILL.md contains !`backtick` pattern(s): {matches}. "
            f"These trigger bwrap pivot_root failures on RHEL8. "
            f"Use explicit Bash tool calls in a Step 0 instructions "
            f"block instead. See CLAUDE.md feedback_skill_bwrap.md."
        )


# ---------------------------------------------------------------------------
# Frontmatter validity — every SKILL.md must declare a status
# ---------------------------------------------------------------------------


class TestFrontmatterValidity:

    @pytest.mark.parametrize("role", sorted(EXPECTED_ALL_SKILLS))
    def test_has_frontmatter(self, role):
        path = SKILLS_DIR / role / "SKILL.md"
        text = path.read_text()
        assert text.startswith("---\n"), (
            f"{role}/SKILL.md must begin with YAML frontmatter "
            f"(--- delimited)."
        )

    @pytest.mark.parametrize("role", sorted(EXPECTED_ALL_SKILLS))
    def test_status_is_valid(self, role):
        info = list_skills()[role]
        assert info["status"] in {
            "production",
            "scaffold-pending-curation",
            "not-yet-integrated",
        }, f"{role} has invalid status {info['status']!r}"
