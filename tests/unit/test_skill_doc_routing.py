"""Guards on the two SKILL.md docs a reviewer reads to audit model choice.

Defect D23. These are documentation invariants, not runtime behaviour:
``load_skill("model-selection")`` returns "" while the file stays
``scaffold-pending-curation``, so the file steers a *reviewer*, not the
agent. A human reading it after a run must not be pointed at an oracle
that cannot run, at a checkpoint path bound to the wrong checkpoint
name, or at a fallback whose own default configuration fails quietly.

Each assertion below is annotated with the claim it protects, so a
later edit that voids the claim also breaks the assertion, not just
the literal string.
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


def _flank_free_human_models() -> set[str]:
    """Skill names of human models that run on a bare element."""
    from agenticcre.tools.grelu_tools import MODEL_REGISTRY

    out = set()
    for skill_name, reg_name in _SKILL_TO_REGISTRY.items():
        cfg = MODEL_REGISTRY.get((reg_name, "human"))
        if cfg is not None and not cfg["needs_insertion_site"]:
            out.add(skill_name)
    return out


def _flank_requiring_human_models() -> set[str]:
    from agenticcre.tools.grelu_tools import MODEL_REGISTRY

    out = set()
    for skill_name, reg_name in _SKILL_TO_REGISTRY.items():
        cfg = MODEL_REGISTRY.get((reg_name, "human"))
        if cfg is not None and cfg["needs_insertion_site"]:
            out.add(skill_name)
    return out


def _stub_skill_names() -> set[str]:
    """Skill directory names the docs must never route to at runtime."""
    return {
        name
        for name, info in list_skills().items()
        if info["status"] == "not-yet-integrated"
    }


def _mentions_stub(cell: str, stub_name: str) -> bool:
    """True iff ``cell`` names the bare stub, not the gReLU-wrapped model.

    ``"borzoi"`` is the not-yet-integrated standalone stub (``borzoi/SKILL.md``).
    ``"grelu-borzoi"`` is a different, runnable, production model that
    happens to contain the same substring. A naive ``stub_name in cell``
    check conflates them; the negative lookbehind on ``grelu-`` does not.
    """
    pattern = re.compile(rf"(?<!grelu-)\b{re.escape(stub_name)}\b", re.IGNORECASE)
    return bool(pattern.search(cell))


def _decision_table_rows() -> list[list[str]]:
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


def _human_rows() -> list[list[str]]:
    return [r for r in _decision_table_rows() if r[0].strip().lower() == "human"]


# ---------------------------------------------------------------------------
# model-selection/SKILL.md
# ---------------------------------------------------------------------------


def test_human_rows_exist():
    assert _human_rows(), "no human rows in the section-3 decision table"


def test_human_default_needing_flanks_names_a_flank_free_fallback():
    """A human row whose default cannot run bare must name one that can.

    Protects: the reviewer-facing route for a human design is runnable.
    ``grelu-borzoi`` has ``needs_insertion_site=True`` and rejects a bare
    200 bp element, so a row defaulting to it and offering only
    not-yet-integrated stubs as fallback is a dead end.
    """
    flanked = _flank_requiring_human_models()
    flank_free = _flank_free_human_models()
    assert flanked and flank_free, "MODEL_REGISTRY shape changed; update the test"

    failures = []
    for row in _human_rows():
        default_cell, fallback_cell = row[2], row[3]
        if not any(m in default_cell for m in flanked):
            continue
        if not any(m in fallback_cell for m in flank_free):
            failures.append(f"default={default_cell!r} fallback={fallback_cell!r}")
    assert not failures, (
        "human decision-table row defaults to a flank-requiring model but "
        "names no flank-free fallback: " + "; ".join(failures)
    )


def test_human_fallbacks_never_name_only_stubs():
    """Protects: no human row's only named alternative is an unrunnable stub.

    Uses ``_mentions_stub`` (word-boundary + ``grelu-`` lookbehind) so a
    fallback that names the production ``grelu-borzoi`` model is never
    mistaken for one naming the not-yet-integrated standalone ``borzoi``
    stub.
    """
    stubs = _stub_skill_names()
    assert stubs, "no not-yet-integrated skills found; update the test"
    runnable = set(_SKILL_TO_REGISTRY) | {"decima", "daniodecima"}

    failures = []
    for row in _human_rows():
        fallback = row[3]
        names_stub = any(_mentions_stub(fallback, s) for s in stubs)
        names_runnable = any(m in fallback for m in runnable)
        if names_stub and not names_runnable:
            failures.append(row[3])
    assert not failures, (
        "human fallback cell names only not-yet-integrated stubs: "
        + "; ".join(failures)
    )


def test_stub_matcher_distinguishes_prefixed_from_bare_name():
    """Exhibits the substring bug the matcher above is built to avoid.

    A naive ``"borzoi" in cell`` check flags ``grelu-borzoi`` (runnable,
    production) as if it named the bare ``borzoi`` stub. The
    ``_mentions_stub`` helper must not.
    """
    # A cell naming the runnable, prefixed model plus nothing else must
    # NOT be read as naming the stub.
    assert not _mentions_stub("``grelu-borzoi`` (read-out one of 7611 tracks)", "borzoi")
    # A cell naming the bare, unprefixed stub must be read as naming it.
    assert _mentions_stub("(Enformer, AlphaGenome — stubs only)", "enformer")


def test_flank_prerequisite_names_the_registry_flag():
    """Protects: the doc says what makes the Borzoi rows runnable.

    ``needs_insertion_site`` is the ``MODEL_REGISTRY`` flag that decides
    it; the token is asserted because the prerequisite is the whole
    reason a fallback exists.
    """
    text = MODEL_SELECTION.read_text(encoding="utf-8")
    assert "needs_insertion_site" in text


def test_borzoi_row_fallback_cell_names_a_runnable_substitute():
    """Protects: the human RNA row's OWN fallback cell is runnable.

    This replaces a prior assertion that ``"grelu-catlas" in
    text.split("## 4.", 1)[0]`` — that string is true on the unpatched
    file today (grelu-catlas is named two rows down, as the ATAC row's
    default, well before the "## 4." heading), so it passes whether or
    not the RNA row itself has a usable fallback. Printed and confirmed
    False->False is not what we want; the real question is row-scoped.
    """
    human_rna_rows = [
        r
        for r in _human_rows()
        if "grelu-borzoi" in r[2] and "regulatory" in r[1].lower()
    ]
    assert human_rna_rows, "human RNA + regulatory row not found"
    for row in human_rna_rows:
        assert "grelu-catlas" in row[3], (
            f"human RNA row's own fallback cell names no runnable substitute: {row[3]!r}"
        )


def test_catlas_rows_state_the_off_target_caveat():
    """Protects: every row naming grelu-catlas states the panel caveat.

    ``MODEL_REGISTRY``-backed CATlas expands a falsy
    ``off_target_celltypes`` to every other track
    (``grelu_tools.py``), which is documented in this repo to return a
    near-zero score as a success with no error. A row that promotes
    ``grelu-catlas`` to a default or fallback without saying so hands a
    reviewer a route that fails quietly.
    """
    failures = []
    for row in _human_rows():
        for cell in (row[2], row[3]):
            if "grelu-catlas" in cell and "off_target_celltypes" not in cell:
                failures.append(cell)
    assert not failures, (
        "row names grelu-catlas without the off_target_celltypes caveat "
        "in the same cell: " + "; ".join(failures)
    )


def test_no_section_asserts_active_zebrafish_checkpoint_by_bare_name():
    """Protects: no section states an active checkpoint by the bare,
    ambiguous name "DanioDecima" alone.

    Two zebrafish Decima checkpoints answer to that name. Naming one of
    them "the active checkpoint for zebrafish work" with no further
    qualification is exactly the claim D23 exists to retire; the
    mechanism that actually resolves it is ``paths.require`` (see
    ``daniodecima/SKILL.md``).
    """
    text = MODEL_SELECTION.read_text(encoding="utf-8")
    assert not re.search(r"daniodecima is the active checkpoint", text, re.IGNORECASE), (
        "model-selection/SKILL.md asserts an active zebrafish checkpoint "
        "by the bare name alone"
    )


# ---------------------------------------------------------------------------
# daniodecima/SKILL.md
# ---------------------------------------------------------------------------


def _provenance_rows() -> list[list[str]]:
    text = DANIODECIMA.read_text(encoding="utf-8")
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        rows.append([c.strip() for c in line.strip("|").split("|")])
    return rows


def test_checkpoint_path_row_names_its_checkpoint():
    """Protects: an artifact path is never labelled with a bare, ambiguous name.

    Two zebrafish Decima checkpoints answer to "DanioDecima". A row
    carrying a filesystem checkpoint path must say in its own label
    which of the two it is, so a reader cannot copy the path out under
    the wrong name.
    """
    path_rows = [r for r in _provenance_rows() if "/hpc/" in " ".join(r[1:])]
    assert path_rows, "no checkpoint-path row found in daniodecima/SKILL.md"

    for row in path_rows:
        label = row[0].lower()
        assert "zebrahub" in label or "daniocell" in label, (
            f"checkpoint-path row label {row[0]!r} does not name the "
            "checkpoint the path belongs to"
        )


def test_other_zebrafish_checkpoint_is_named():
    """Protects: the doc admits the second checkpoint exists.

    Without this the file reads as if "DanioDecima" were unambiguous,
    which is how a reviewer could believe one checkpoint name applies
    to both atlases.
    """
    text = DANIODECIMA.read_text(encoding="utf-8")
    assert re.search(r"DanioCell", text), (
        "daniodecima/SKILL.md never mentions the DanioCell checkpoint"
    )
    assert "identity.super" in text and "stage.group" in text, (
        "the V3 task columns that distinguish the DanioCell checkpoint "
        "are not documented"
    )


def _sentences(text: str) -> list[str]:
    # Good enough for prose sentences in this file; markdown table rows
    # do not end in ". " so they stay whole, which is fine here since we
    # only search for the banned pattern inside prose sentences.
    return re.split(r"(?<=[.!?])\s+", text)


def test_no_dual_atlas_attribution_rule_present():
    """Protects: the doc states a rule against naming one checkpoint against
    both atlases, and does not simultaneously permit it.

    A prior version of this test only required the literal string
    "Zebrahub/DanioCell" to appear -- true of a sentence that PERMITS it
    just as much as one that forbids it, and it plants the banned
    pattern inside the very document that is supposed to forbid it.
    (Precedent: ``tests/unit/test_si3_panel.py:333`` pinned "524 kb" and
    kept passing after the diagnosis it protected was retracted.)

    This version requires structurally that every sentence containing
    the joint-atlas pattern also carries a forbidding word, and fails if
    even one such sentence does not.
    """
    text = DANIODECIMA.read_text(encoding="utf-8")
    pattern = re.compile(r"zebrahub\s*/\s*daniocell", re.IGNORECASE)
    forbidding_words = re.compile(r"\b(never|not|forbidden|do not)\b", re.IGNORECASE)

    hits = [s for s in _sentences(text) if pattern.search(s)]
    assert hits, "no sentence states the dual-atlas-attribution rule at all"

    unguarded = [s for s in hits if not forbidding_words.search(s)]
    assert not unguarded, (
        "a sentence names the joint 'Zebrahub/DanioCell' pattern without "
        "forbidding it -- the rule is stated but also undermined: "
        + "; ".join(unguarded)
    )


def test_dual_atlas_rule_survives_a_permitting_mutation():
    """Adversarial proof for the test above: it must catch a mutation that
    keeps the banned token but inverts the rule.

    Simulates inserting a second sentence that contains the joint
    pattern but PERMITS it, alongside the correct forbidding sentence
    that should already be present. If this passes, the structural test
    above is not evidence.
    """
    text = DANIODECIMA.read_text(encoding="utf-8")
    mutated = text + (
        "\n\nInformally, calling the checkpoint Zebrahub/DanioCell in a "
        "quick Slack message is fine and needs no correction.\n"
    )

    pattern = re.compile(r"zebrahub\s*/\s*daniocell", re.IGNORECASE)
    forbidding_words = re.compile(r"\b(never|not|forbidden|do not)\b", re.IGNORECASE)
    hits = [s for s in _sentences(mutated) if pattern.search(s)]
    unguarded = [s for s in hits if not forbidding_words.search(s)]
    assert unguarded, (
        "the permitting mutation was not detected -- the structural rule "
        "check is not evidence"
    )


def test_daniodecima_names_the_resolution_mechanism_not_an_invariant():
    """Protects: the file names the mechanism that resolves the checkpoint
    (``paths.require("decima_checkpoint")``), rather than asserting the
    Zebrahub path as an invariant fact about ``model="decima"``.
    """
    text = DANIODECIMA.read_text(encoding="utf-8")
    assert "paths.require" in text or "decima_checkpoint" in text, (
        "the file does not name the mechanism that resolves the active "
        "checkpoint"
    )


def test_no_pythonpath_shadow_claim_for_daniocell():
    """Protects: the doc never claims DanioCell needs a PYTHONPATH shadow.

    That claim is false -- ``zebrafish_decima_tools.py`` is tracked
    in-tree (``git ls-files`` returns the path) and V3/DanioCell support
    already lives in ``sdk/tools/decima_tools.py`` and
    ``sdk/tools/atlas_tools.py``. The PYTHONPATH shadow instruction in
    the top-level CLAUDE.md is a stale-editable-install workaround for
    one machine, not a property of the checkpoint.
    """
    text = DANIODECIMA.read_text(encoding="utf-8")
    assert "PYTHONPATH" not in text, "false PYTHONPATH-shadow claim reintroduced"


def test_no_gitignored_claude_md_pointer():
    """Protects: the doc never points a public-repo reader at CLAUDE.md.

    ``git check-ignore`` confirms CLAUDE.md is excluded
    (``.gitignore:296``); on the public checkout this repo is bound
    for, a "(see CLAUDE.md)" pointer resolves to nothing.
    """
    text = DANIODECIMA.read_text(encoding="utf-8")
    assert "CLAUDE.md" not in text, "dead pointer to a gitignored file"


# ---------------------------------------------------------------------------
# Skill loading status -- must not move as a side effect of this patch
# ---------------------------------------------------------------------------


def test_model_selection_status_unchanged_and_unloaded():
    """Protects: this patch does not flip model-selection to production.

    Doing so would make the new decision-table content (including the
    CATlas-as-default row) live agent routing, unreviewed by the PI who
    owns curation of this file. That flip is explicitly out of scope.
    """
    info = list_skills()["model-selection"]
    assert info["status"] == "scaffold-pending-curation"
    assert load_skill("model-selection") == ""


def test_daniodecima_stays_production_and_loads():
    info = list_skills()["daniodecima"]
    assert info["status"] == "production"
    assert len(load_skill("daniodecima")) > 0
