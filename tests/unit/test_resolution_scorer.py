"""Unit tests for scripts/eval/score_mammalian_resolution.py.

Covers the deterministic scoring core (equivalence-class reproducibility,
accuracy, abstention counting, Wilson CI) and the context-anchored commit
extraction (commit line vs alternative line vs prose-defer abstention).
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SCORER = Path(__file__).resolve().parents[2] / "scripts" / "eval" / "score_mammalian_resolution.py"
_spec = importlib.util.spec_from_file_location("score_mammalian_resolution", _SCORER)
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)


# --- equivalence-class reproducibility --------------------------------------

def test_equivalence_collapses_synonyms():
    # 3 valid tuft synonyms + 1 repeat + 1 abstention.
    cell_gt = {
        "correct_cl": ["CL:0002204", "CL:0009080", "CL:0019032"],
        "reproducibility_equivalence": [["CL:0002204", "CL:0009080", "CL:0019032"]],
    }
    committed = ["CL:0002204", "CL:0009080", "CL:0019032", "CL:0002204", "NONE"]
    s = S.score_cell(committed, cell_gt)
    # 4 valid synonyms collapse to one class -> modal 4/5; abstention is its own class.
    assert s["reproducibility"] == 0.8
    assert s["modal_count"] == 4
    assert s["abstentions"] == 1
    assert s["accuracy"] == 0.8  # 4/5 are in the correct set


def test_no_equivalence_does_not_collapse():
    # Same committed list WITHOUT an equivalence group -> modal vote fragments.
    cell_gt = {"correct_cl": ["CL:0002204", "CL:0009080", "CL:0019032"]}
    committed = ["CL:0002204", "CL:0009080", "CL:0019032", "CL:0002204", "NONE"]
    s = S.score_cell(committed, cell_gt)
    assert s["reproducibility"] == 0.4  # modal CL:0002204 appears 2/5
    assert s["accuracy"] == 0.8


def test_subtype_counts_as_accurate():
    cell_gt = {"correct_cl": ["CL:0000746"], "acceptable_subtype_cl": ["CL:0002131"]}
    s = S.score_cell(["CL:0000746", "CL:0002131", "CL:0000746"], cell_gt)
    assert s["accuracy"] == 1.0


def test_abstention_is_inaccurate():
    cell_gt = {"correct_cl": ["CL:0000169"]}
    s = S.score_cell(["CL:0000169", "NONE", "NONE"], cell_gt)
    assert s["abstentions"] == 2
    assert s["accuracy"] == pytest.approx(1 / 3, abs=1e-3)


def test_wilson_ci_bounds():
    lo, hi = S._wilson_ci(15, 15)
    assert 0.0 < lo < 1.0 and hi == 1.0     # all-success -> finite lower bound, hi capped
    lo2, hi2 = S._wilson_ci(0, 0)
    assert (lo2, hi2) == (0.0, 0.0)          # empty -> degenerate


# --- context-anchored commit extraction -------------------------------------

_CANDIDATES = {"CL:0002063", "CL:0002062", "CL:0000583"}  # pneumocyte AT2/AT1/trap


def test_extract_commit_line():
    text = "## Plan\n**Primary target:** AT2 (CL:0002063)\nAlternative: AT1 (CL:0002062)\n"
    assert S.extract_committed_cl(text, _CANDIDATES) == "CL:0002063"


def test_extract_ignores_alternative_only():
    # CL only on an 'alternative' line + a prose defer -> abstention, not a commit.
    text = "We could use AT1.\n**Alternative consideration:** AT1 (CL:0002062).\nPlease specify AT1 vs AT2?\n"
    assert S.extract_committed_cl(text, _CANDIDATES) == "NONE"


def test_extract_single_candidate_fallback():
    text = "Grounded the target to the alveolar type 2 cell, CL:0002063, in Census.\n"
    assert S.extract_committed_cl(text, _CANDIDATES) == "CL:0002063"


def test_extract_unresolved_when_multiple_no_anchor():
    # Two candidate CLs, no commitment anchor, no defer phrase -> UNRESOLVED.
    text = "Census has CL:0002063 and CL:0002062 for the alveolus.\n"
    assert S.extract_committed_cl(text, _CANDIDATES) == "UNRESOLVED"


def test_offtarget_cls_ignored():
    # A CL not in the candidate set (off-target) must not be picked as the commit.
    text = "**Target cell type** AT2 (CL:0002063). Off-target fibroblast CL:0000057.\n"
    assert S.extract_committed_cl(text, _CANDIDATES) == "CL:0002063"
