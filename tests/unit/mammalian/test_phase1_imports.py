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


def test_mammalian_skill_directory_does_not_register_yet() -> None:
    """Avoid breaking exact skill-loader invariants before Phase 6."""
    import agenticcre.skills.mammalian as mammalian_skills

    skill_dir = Path(mammalian_skills.__file__).parent
    assert not (skill_dir / "SKILL.md").exists()
