"""D23 regression: the two SKILL.md docs a reviewer reads to audit a run's
model choice must not mislead.

These are documentation invariants, not runtime behaviour.
``load_skill("model-selection")`` returns "" while the file stays
``scaffold-pending-curation``, and no code ever passes "daniodecima" to
``load_skill``, so both files steer a *reviewer*, not the agent. A human
reading them after a run must not be pointed at an oracle that cannot run,
at a checkpoint path bound to the wrong checkpoint name, or at a fallback
whose own default configuration fails quietly.

Each assertion is annotated with the claim it protects, so a later edit that
voids the claim breaks the assertion rather than leaving a token guarding
nothing.
"""

from __future__ import annotations

import re

from agenticcre.skills import SKILLS_DIR, list_skills, load_skill

MODEL_SELECTION = SKILLS_DIR / "model-selection" / "SKILL.md"
DANIODECIMA = SKILLS_DIR / "daniodecima" / "SKILL.md"

# gReLU skill name -> MODEL_REGISTRY key. The registry is the authority on
# which models need a flanked genomic window.
_SKILL_TO_REGISTRY = {
    "grelu-borzoi": "borzoi",
    "grelu-catlas": "catlas",
    "grelu-mpra-gosai": "mpra-gosai",
}


def _human_models_by_flank_need(needs_flank: bool) -> set:
    from agenticcre.tools.grelu_tools import MODEL_REGISTRY

    out = set()
    for skill_name, reg_name in _SKILL_TO_REGISTRY.items():
        cfg = MODEL_REGISTRY.get((reg_name, "human"))
        if cfg is not None and bool(cfg["needs_insertion_site"]) is needs_flank:
            out.add(skill_name)
    return out


def _stub_skill_names() -> set:
    """Skill directory names the docs must never route to at runtime."""
    return {
        name
        for name, info in list_skills().items()
        if info["status"] == "not-yet-integrated"
    }


def _mentions_stub(cell: str, stub_name: str) -> bool:
    """True iff ``cell`` names the bare stub, not the gReLU-wrapped model.

    ``borzoi`` is the not-yet-integrated standalone stub. ``grelu-borzoi`` is
    a different, runnable, production model that contains the same substring.
    A naive ``stub_name in cell`` check conflates them; the negative
    lookbehind does not.
    """
    pattern = re.compile(rf"(?<!grelu-)\b{re.escape(stub_name)}\b", re.IGNORECASE)
    return bool(pattern.search(cell))


def _decision_table_rows() -> list:
    """Parse the section-3 decision table into cell lists."""
    text = MODEL_SELECTION.read_text(encoding="utf-8")
    section = text.split("## 3. Decision questions", 1)
    assert len(section) == 2, "section 3 heading moved; update the parser"
    body = section[1].split("\n## ", 1)[0]

    rows = []
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(set(c) <= {"-", ":"} and c for c in cells):
            continue  # separator
        if cells and cells[0].lower() == "organism":
            continue  # header
        rows.append(cells)
    assert rows, "section 3 decision table not found"
    return rows


def _human_rows() -> list:
    return [r for r in _decision_table_rows() if r[0].strip().lower() == "human"]


# ---------------------------------------------------------------------------
# The parser and the registry must both be alive, or the checks below are
# vacuous.
# ---------------------------------------------------------------------------


def test_human_rows_exist():
    assert _human_rows(), "no human rows in the section-3 decision table"


def test_the_stub_list_is_not_empty():
    """If nothing is 'not-yet-integrated' any longer, the stub checks below
    pass for the wrong reason."""
    assert _stub_skill_names(), "no not-yet-integrated skills; stub checks are vacuous"


def test_the_flank_registry_split_is_real():
    """Both sides must be non-empty, or 'names a flank-free fallback' is
    trivially satisfiable."""
    assert _human_models_by_flank_need(True), "no human model needs flanks"
    assert _human_models_by_flank_need(False), "no human model runs on a bare element"


# ---------------------------------------------------------------------------
# model-selection/SKILL.md
# ---------------------------------------------------------------------------


def test_no_human_row_offers_only_stubs_as_its_fallback():
    """Protects: the reviewer-facing route for a human design is runnable.

    The human RNA row's only fallback was "(Enformer, AlphaGenome — stubs
    only)", two oracles section 8 of the same file forbids routing to.
    """
    stubs = _stub_skill_names()
    for row in _human_rows():
        fallback = row[3]
        runnable = [
            name for name in _SKILL_TO_REGISTRY if name.lower() in fallback.lower()
        ]
        if runnable:
            continue
        named_stubs = [s for s in stubs if _mentions_stub(fallback, s)]
        assert not named_stubs, (
            f"row {row[1]!r} offers only not-yet-integrated stubs "
            f"{named_stubs} as its fallback: {fallback!r}"
        )


def test_a_row_naming_a_stub_also_says_not_to_route_to_it():
    stubs = _stub_skill_names()
    for row in _human_rows():
        for cell in row[2:4]:
            named = [s for s in stubs if _mentions_stub(cell, s)]
            if not named:
                continue
            assert "never route to them" in cell or "not-yet-integrated" in cell, (
                f"cell names stub(s) {named} without saying not to route: {cell!r}"
            )


def test_every_catlas_cell_carries_the_off_target_panel_caveat():
    """Protects: grelu-catlas with off_target_celltypes=None silently expands
    the background to every other track and returns a near-zero score as an
    apparent success."""
    for row in _decision_table_rows():
        for cell in row[2:4]:
            if "grelu-catlas" in cell:
                assert "off_target_celltypes" in cell, (
                    f"grelu-catlas offered with no panel caveat: {cell!r}"
                )


def test_a_flank_needing_default_names_the_prerequisite():
    """Borzoi rejects a bare 200 bp element. A row defaulting to it must say
    so in the row, not only in section 5."""
    needs_flank = _human_models_by_flank_need(True)
    for row in _human_rows():
        default = row[2]
        if any(name in default for name in needs_flank):
            assert "flank" in default.lower(), (
                f"row {row[1]!r} defaults to a flank-requiring model with no "
                f"prerequisite note: {default!r}"
            )


def test_the_catlas_substitution_is_declared_as_a_policy_change():
    """An accessibility oracle standing in for an expression readout is a
    substitution, not a free fallback."""
    text = MODEL_SELECTION.read_text(encoding="utf-8")
    assert "Decision-policy note" in text
    assert "CATlas predicts chromatin accessibility, not RNA expression" in text
    assert 'MLPredictionReport.notes' in text


def test_the_scaffold_status_is_not_flipped_by_this_doc_change():
    """The CATlas row stays scaffold-only: the status is
    scaffold-pending-curation and the skill loads as empty text."""
    info = list_skills()["model-selection"]
    assert info["status"] == "scaffold-pending-curation"
    assert load_skill("model-selection") == ""
    assert "not yet live agent routing" in MODEL_SELECTION.read_text(encoding="utf-8")


def test_the_scaffold_note_says_where_runtime_routing_really_comes_from():
    """Protects against reading a run's model choice as compliance with this
    file, which never enters any agent's prompt at this status."""
    text = MODEL_SELECTION.read_text(encoding="utf-8")
    assert "routing at runtime therefore comes from the" in text
    assert "NOT from section 3 below" in text


def test_section_4_does_not_call_daniodecima_the_active_checkpoint():
    """Protects: the bare, ambiguous name this change exists to retire. It
    named a checkpoint without saying which of the two."""
    text = MODEL_SELECTION.read_text(encoding="utf-8")
    assert "DanioDecima is the active checkpoint for zebrafish work" not in text
    assert 'paths.require("decima_checkpoint")' in text


# ---------------------------------------------------------------------------
# daniodecima/SKILL.md
# ---------------------------------------------------------------------------


def test_the_checkpoint_path_row_names_which_checkpoint_it_is():
    """Protects: a bare "Lab artifact path" row under a file titled
    "daniodecima" reads as the path of whichever checkpoint the reader has in
    mind."""
    text = DANIODECIMA.read_text(encoding="utf-8")
    assert "**Lab artifact path (Zebrahub checkpoint)**" in text


def test_the_two_checkpoints_are_compared_by_their_task_columns():
    """The task-column pair is how a reader confirms which checkpoint
    loaded."""
    text = DANIODECIMA.read_text(encoding="utf-8")
    assert "Do not conflate the two zebrafish checkpoints" in text
    assert "zebrafish_anatomy_ontology_class_fine" in text
    assert "identity.super" in text
    assert "stage.group" in text


def test_every_sentence_naming_the_joint_atlas_string_forbids_it():
    """A structural check, not a token check. A permitting sentence
    containing the same string would satisfy a bare substring assertion."""
    text = DANIODECIMA.read_text(encoding="utf-8")
    forbidding = ("never", "not", "do not", "don't", "must not")
    hits = 0
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if "Zebrahub/DanioCell" not in sentence:
            continue
        hits += 1
        lowered = sentence.lower()
        assert any(word in lowered for word in forbidding), (
            f"sentence names the joint atlas string without forbidding it: "
            f"{sentence!r}"
        )
    assert hits, "the joint-atlas rule is gone; nothing names Zebrahub/DanioCell"


def test_the_pythonpath_shadow_claim_is_gone():
    """It was false: the V3 column branches are tracked in-tree."""
    text = DANIODECIMA.read_text(encoding="utf-8")
    assert "PYTHONPATH" not in text


def test_the_v3_support_claim_matches_the_tree():
    """The doc says DanioCell needs no extra setup because the V3 branches
    are in-tree. Read that back from the source, not from the doc."""
    import agenticcre.sdk.tools.decima_tools as dt
    from agenticcre.data.stage_vocabularies import DANIOCELL_STAGE_GROUPS
    from pathlib import Path

    source = Path(dt.__file__).read_text(encoding="utf-8")
    assert "identity.super" in source
    assert "stage.group" in source
    assert DANIOCELL_STAGE_GROUPS


def test_the_daniocell_entry_really_ships_no_local_artifact():
    """The comparison table says so. Read it from the registry."""
    import json
    from pathlib import Path

    import agenticcre

    registry = json.loads(
        (Path(agenticcre.__file__).resolve().parents[2]
         / "data" / "atlases" / "atlas_registry.json").read_text(encoding="utf-8")
    )
    assert registry["zebrafish"]["daniocell"]["local_paths"] == {}


def test_no_dead_claude_md_pointer():
    """The installed package ships the SKILL.md files but not CLAUDE.md, so a
    skill doc that points at CLAUDE.md sends an installed user to a file
    they do not have."""
    for path in (DANIODECIMA, MODEL_SELECTION):
        assert "CLAUDE.md" not in path.read_text(encoding="utf-8"), path.name


def test_the_tool_integration_section_does_not_claim_one_checkpoint():
    text = DANIODECIMA.read_text(encoding="utf-8")
    assert "the project's only Decima checkpoint is DanioDecima" not in text
    assert 'paths.require("decima_checkpoint")' in text


def test_the_daniodecima_alias_is_described_as_an_alias_not_a_selector():
    """model="daniodecima" dispatches the same way; it does not pick between
    the two zebrafish checkpoints."""
    text = DANIODECIMA.read_text(encoding="utf-8")
    assert "does NOT select between the two" in text
