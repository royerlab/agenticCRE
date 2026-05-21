"""Phase-1 smoke tests for mammalian parallel-track skeleton."""

from __future__ import annotations

from pathlib import Path

import pytest


def test_mammalian_packages_import() -> None:
    import agenticcre.annotations as annotations
    import agenticcre.oracles as oracles
    import agenticcre.skills.mammalian as mammalian_skills

    assert annotations.KNOWN_CRE_COLUMNS
    assert oracles.MammalianDecimaLoader is not None
    assert mammalian_skills is not None


def test_decima_loader_fails_fast_outside_hf_env(monkeypatch: pytest.MonkeyPatch) -> None:
    from agenticcre.oracles import DecimaEnvUnavailable, MammalianDecimaLoader

    monkeypatch.setenv("CONDA_DEFAULT_ENV", "gReLu")
    with pytest.raises(DecimaEnvUnavailable, match="gReLu-decima-hf"):
        MammalianDecimaLoader().load()


def test_mammalian_skill_directory_registers_phase6_blueprint() -> None:
    """Phase 6 adds SKILL.md but keeps it not-yet-integrated."""
    import agenticcre.skills.mammalian as mammalian_skills
    from agenticcre.skills import list_skills, load_skill

    skill_dir = Path(mammalian_skills.__file__).parent
    assert (skill_dir / "SKILL.md").exists()
    assert list_skills()["mammalian"]["status"] == "not-yet-integrated"
    assert load_skill("mammalian") == ""
