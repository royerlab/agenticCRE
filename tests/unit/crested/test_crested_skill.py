"""The CREsted skill must stay inert (not-yet-integrated) until graduated."""
from __future__ import annotations


def test_crested_skill_is_not_yet_integrated():
    from agenticcre.skills import list_skills, load_skill

    skills = list_skills()
    assert "crested" in skills
    assert skills["crested"]["status"] == "not-yet-integrated"
    # load_skill returns "" for anything that is not status: production,
    # so even if added to an agent's skill list it stays inert.
    assert load_skill("crested") == ""
