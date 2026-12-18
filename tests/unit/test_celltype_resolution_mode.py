"""Unit tests for mode-aware mammalian celltype-resolution strategy.

`apply_celltype_resolution_mode(interactive)` swaps the grounding block in
ORGANISM_CONTEXT:
  - interactive=True  -> "substring" block (start targeted; on ambiguity fire
    AskUserQuestion with the real candidate Census labels as options)
  - interactive=False -> "fetch_all" block (one broad vocabulary fetch + map)
  - AGENTICCRE_CELLTYPE_RESOLUTION env var overrides either way.

The function mutates module-global ORGANISM_CONTEXT, so each test sets the mode
it asserts; a fixture restores the headless default afterward.
"""

from __future__ import annotations

import pytest

from agenticcre.sdk import prompts as P

_FETCH_ALL_MARK = "fetch-all-then-map"
_SUBSTRING_MARK = "Build the options"  # distinctive, non-wrapped phrase
_DOWNSTREAM = "### Picking a model"     # human section after the grounding block


@pytest.fixture(autouse=True)
def _restore_default():
    yield
    P.apply_celltype_resolution_mode(interactive=False)


def _human():
    return P.ORGANISM_CONTEXT["human"]["context"]


def test_headless_block_has_commitment_rule():
    # fetch_all (headless) must forbid prose-asks/deferral and require committing
    # to a single grounded target under sub-type ambiguity (pneumocyte fix).
    P.apply_celltype_resolution_mode(interactive=False)
    h = _human()
    assert "Commit, never defer" in h
    assert "do NOT pose the question as plain prose" in h
    assert "type II pneumocyte" in h  # the AT1/AT2 worked example


def test_substring_block_escalates_rather_than_stopping_at_prose():
    # substring (interactive) must route disambiguation through the escalation
    # token (not a prose question) and commit if non-interactive. The token
    # renders to AskUserQuestion for the orchestrator and to a hand-back for a
    # sub-agent, which holds no question tool (issue #737).
    P.apply_celltype_resolution_mode(interactive=True)
    h = _human()
    assert "Escalate, never stop at prose" in h
    assert P.CLARIFY_ROUTE_TOKEN in h
    assert "COMMIT to the single most-defensible target" in h


def test_interactive_uses_substring_with_candidate_options():
    mode = P.apply_celltype_resolution_mode(interactive=True)
    assert mode == "substring"
    h = _human()
    assert _SUBSTRING_MARK in h          # candidate-label options instruction
    assert _FETCH_ALL_MARK not in h
    assert _DOWNSTREAM in h               # downstream section preserved


def test_headless_uses_fetch_all():
    mode = P.apply_celltype_resolution_mode(interactive=False)
    assert mode == "fetch_all"
    h = _human()
    assert _FETCH_ALL_MARK in h
    assert _SUBSTRING_MARK not in h
    assert _DOWNSTREAM in h


def test_reversible_and_idempotent():
    P.apply_celltype_resolution_mode(interactive=False)
    P.apply_celltype_resolution_mode(interactive=True)
    P.apply_celltype_resolution_mode(interactive=True)  # twice
    assert _SUBSTRING_MARK in _human()
    assert _FETCH_ALL_MARK not in _human()


def test_env_override_wins_over_interactive(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_CELLTYPE_RESOLUTION", "fetch_all")
    mode = P.apply_celltype_resolution_mode(interactive=True)  # interactive would be substring
    assert mode == "fetch_all"
    assert _FETCH_ALL_MARK in _human()


def test_env_override_substring_in_headless(monkeypatch):
    monkeypatch.setenv("AGENTICCRE_CELLTYPE_RESOLUTION", "substring")
    mode = P.apply_celltype_resolution_mode(interactive=False)  # headless would be fetch_all
    assert mode == "substring"
    assert _SUBSTRING_MARK in _human()


def test_mouse_context_also_switches():
    P.apply_celltype_resolution_mode(interactive=False)
    assert _FETCH_ALL_MARK in P.ORGANISM_CONTEXT["mouse"]["context"]
    P.apply_celltype_resolution_mode(interactive=True)
    assert _SUBSTRING_MARK in P.ORGANISM_CONTEXT["mouse"]["context"]
