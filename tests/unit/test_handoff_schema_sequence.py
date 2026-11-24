"""D19 regression: the handoff schema must carry the scored window, and
``agenticcre.sdk.result`` must import without numpy.

Two failures trace back here:

* ``armA_C2_rep00`` recorded 17 of 23 candidates with ``motifs: []``,
  excused by "endogenous candidate sequence not carried in
  ml_prediction_report". The documented ``candidate_predictions`` shape
  listed ``candidate_index`` but no ``sequence``, and ``candidate_index``
  indexes a *different* file (``biologist_report.json``). The bases were on
  disk in the same session directory but unreachable from the documented
  input schema the comp-biologist was told to use.
  ``make_per_sequence_entry`` — the canonical builder for
  ``InterpretationReport.per_sequence``, and the schema
  ``AgenticCREAgent._build_candidate_union`` actually reads before
  ``_write_final_sequences`` — had the same gap.
* ``armA_T4_rep00`` ran ``from agenticcre.sdk.result import
  CandidateSequence, BiologistReport`` and got ``ModuleNotFoundError: No
  module named 'numpy'`` out of ``agenticcre/sdk/__init__.py`` ->
  ``sdk.tools`` -> ``decima_tools``. numpy is a declared hard dependency,
  so needing it is not the defect; T4 selected an interpreter outside the
  project environment. The eager import was the amplifier that turned a
  partially-usable interpreter into a total failure, because the
  stdlib-only ``sdk/result.py`` became unreachable through it. These tests
  claim only that the amplifier is gone.
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import warnings

import pytest

from agenticcre.sdk.result import MLPredictionReport, make_per_sequence_entry


def _src_root() -> str:
    """Directory that must be on PYTHONPATH for ``import agenticcre``."""
    import agenticcre

    return str(pathlib.Path(agenticcre.__file__).resolve().parents[1])


# ---------------------------------------------------------------------------
# Check 1 (armA_T4_rep00): the schema must be importable without numpy.
# Two arms: a sys.meta_path blocker under the current interpreter, and a real
# numpy-free interpreter, so the blocker is not the only thing making this red.
# ---------------------------------------------------------------------------

_NUMPY_FREE_IMPORT = '''
import sys


class _NumpyBlocker:
    """Reproduce the environment of armA_T4_rep00: no numpy."""

    def find_spec(self, name, path=None, target=None):
        if name == "numpy" or name.startswith("numpy."):
            raise ModuleNotFoundError("No module named 'numpy'")
        return None


sys.meta_path.insert(0, _NumpyBlocker())
assert "numpy" not in sys.modules, "numpy already imported; blocker is inert"
from agenticcre.sdk.result import (
    BiologistReport,
    CandidateSequence,
    MLPredictionReport,
)

print("IMPORT_OK", BiologistReport.__name__, CandidateSequence.__name__,
      MLPredictionReport.__name__)
'''


def test_result_schema_imports_without_numpy_blocker():
    env = dict(os.environ)
    env["PYTHONPATH"] = _src_root()
    proc = subprocess.run(
        [sys.executable, "-c", _NUMPY_FREE_IMPORT],
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert proc.returncode == 0, (
        "importing agenticcre.sdk.result must not require numpy.\n"
        f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    assert "IMPORT_OK" in proc.stdout


def test_result_schema_imports_under_real_numpy_free_interpreter():
    """Second arm: prove this on a genuinely numpy-free interpreter, not only
    a meta_path blocker."""
    bare_python = "/usr/bin/python3"
    if not os.path.exists(bare_python):
        pytest.skip(f"{bare_python} not present on this host")
    env = dict(os.environ)
    env["PYTHONPATH"] = _src_root()
    check = subprocess.run(
        [bare_python, "-c", "import numpy"],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if check.returncode == 0:
        pytest.skip(f"{bare_python} has numpy available; not a valid numpy-free arm")
    proc = subprocess.run(
        [
            bare_python,
            "-c",
            "from agenticcre.sdk.result import ("
            "BiologistReport, CandidateSequence, MLPredictionReport); "
            "print('IMPORT_OK')",
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, (
        "importing agenticcre.sdk.result under a real numpy-free interpreter "
        f"must not fail.\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    assert "IMPORT_OK" in proc.stdout


def test_sdk_package_still_exposes_tool_helpers():
    """The lazy move must not drop the three symbols __all__ promises."""
    import agenticcre.sdk as sdk

    assert callable(sdk.get_all_tool_schemas)
    assert callable(sdk.handle_tool_call)
    assert callable(sdk.get_available_tool_names)
    # get_available_tools stays the agent_definitions one, not the registry one.
    assert sdk.get_available_tools.__module__ == "agenticcre.sdk.agent_definitions"
    # The removed eager import used to set this attribute as a side effect.
    assert sdk.tools.__name__ == "agenticcre.sdk.tools"


# ---------------------------------------------------------------------------
# Check 2 (armA_C2_rep00): candidate_predictions must carry the scored window.
# ---------------------------------------------------------------------------


def _prediction(index: int, sequence: str = "") -> dict:
    entry = {
        "candidate_index": index,
        "target_mean": 1.0,
        "background_mean": 0.2,
        "log_gap": 1.6,
        "top_off_targets": [("forebrain_neuron", 0.3)],
    }
    if sequence:
        entry["sequence"] = sequence
    return entry


def test_candidate_prediction_without_sequence_warns():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        MLPredictionReport(
            model_used="decima",
            objective_function="log_gap",
            candidate_predictions=[_prediction(0), _prediction(1, "ACGT" * 50)],
        )
    messages = [str(w.message) for w in caught if w.category is RuntimeWarning]
    assert messages, (
        "a candidate_predictions entry with no `sequence` must warn — "
        "otherwise the comp-biologist silently reports motifs: [] and "
        "blames the biologist stream (armA_C2_rep00)"
    )
    joined = "\n".join(messages)
    assert "sequence" in joined
    # The index of the offending entry, so a reviewer can find it.
    assert "[0]" in joined, joined


def test_candidate_prediction_with_sequence_is_silent():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        MLPredictionReport(
            model_used="decima",
            objective_function="log_gap",
            candidate_predictions=[_prediction(0, "ACGT" * 50)],
        )
    assert [w for w in caught if w.category is RuntimeWarning] == []


def test_warning_names_a_location_a_human_can_use():
    """``stacklevel=2`` inside a dataclass-generated ``__init__`` renders the
    warning as ``<string>:8: RuntimeWarning: ...``, naming no real file."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        MLPredictionReport(
            model_used="decima",
            objective_function="log_gap",
            candidate_predictions=[_prediction(0)],
        )
    rt = [w for w in caught if w.category is RuntimeWarning]
    assert rt, "expected a RuntimeWarning for a sequence-less entry"
    w = rt[0]
    filename = os.path.basename(str(w.filename))
    assert filename != "<string>", (
        f"warning points at the dataclass-synthesized __init__ ({w.filename}:"
        f"{w.lineno}), not a location a reviewer can use"
    )


def test_sequence_survives_json_round_trip():
    report = MLPredictionReport(
        model_used="decima",
        objective_function="log_gap",
        candidate_predictions=[_prediction(0, "A" * 200)],
    )
    restored = MLPredictionReport.from_json(report.to_json())
    assert restored.candidate_predictions[0]["sequence"] == "A" * 200


def test_documented_shape_names_sequence():
    """The docstring is the contract the sub-agents read before writing
    ml_prediction_report.json: armA_C2_rep00 tool call 107 ran
    ``inspect.getsource(MLPredictionReport)`` two calls before writing its
    report. This token protects the presence of the ``sequence`` key in the
    documented shape, not any particular wording around it."""
    doc = MLPredictionReport.__doc__ or ""
    assert '"sequence": str' in doc


# ---------------------------------------------------------------------------
# Check 3: the second copy of the same defect. make_per_sequence_entry is the
# builder AgenticCREAgent._build_candidate_union actually reads, and the one
# that feeds final_sequences.fasta.
# ---------------------------------------------------------------------------


def test_make_per_sequence_entry_emits_the_sequence_key_by_default():
    """A value assertion, not an API-surface guard: an entry built with no
    ``sequence`` argument must still carry the key, so a consumer can tell
    "no bases recorded" from "this schema has no such field"."""
    entry = make_per_sequence_entry(
        sequence_id="cand_0",
        source="ism",
        target_mean=1.0,
        background_mean=0.2,
    )
    assert "sequence" in entry
    assert entry["sequence"] == ""


def test_make_per_sequence_entry_carries_sequence():
    entry = make_per_sequence_entry(
        sequence_id="cand_0",
        source="endogenous",
        target_mean=1.0,
        background_mean=0.2,
        sequence="A" * 200,
    )
    assert entry["sequence"] == "A" * 200


def test_interpretation_report_documents_sequence():
    from agenticcre.sdk.result import InterpretationReport

    doc = InterpretationReport.__doc__ or ""
    assert '"sequence": str' in doc


def test_build_candidate_union_propagates_sequence_from_interp_branch():
    """The union-building branch that actually runs (``interp.per_sequence``
    non-empty) must carry the bases through. The existing
    ``test_build_candidate_union_merges_streams`` passes ``interp=None`` and
    only exercises the ml fallback, so it is not coverage for this."""
    from agenticcre.agent import AgenticCREAgent
    from agenticcre.sdk.result import InterpretationReport

    interp = InterpretationReport(
        per_sequence=[
            make_per_sequence_entry(
                sequence_id="cand_0",
                source="endogenous",
                target_mean=1.0,
                background_mean=0.2,
                sequence="A" * 200,
            )
        ]
    )
    union = AgenticCREAgent._build_candidate_union(ml=None, interp=interp)
    assert len(union) == 1
    assert union[0]["source"] == "endogenous"
    assert union[0]["sequence"] == "A" * 200
    assert not union[0].get("sequence_error")


# ---------------------------------------------------------------------------
# Check 4: end to end on the REAL run3 C2 artifacts, not a fixture.
#
# Measured on main (2026-11-23) with the artifacts as they were written, with
# no `sequence` on any per_sequence row: _build_candidate_union yields 23 rows,
# 6 of them carrying bases (the ism rows, via `final_sequence`), and
# _write_final_sequences FAILS CLOSED — it raises, deletes any FASTA and writes
# final_sequences.MISSING naming each endogenous row. So the missing field
# costs all 23 designs their FASTA, not 17 of them.
# ---------------------------------------------------------------------------

# Set AGENTICCRE_RUN3_C2_SESSION to point at it. The fallback is DERIVED from
# this worktree's own location — the sibling worktree beside it — so no account
# name is written into this repository, which is going public (#461). The two
# checks below skip when the artifacts are absent, which is every host but this
# lab's filesystem.
_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
_SIBLING_C2 = (
    _REPO_ROOT.parent
    / "agenticCRE-cre-designbench"
    / "results"
    / "cre-designbench"
    / "run3"
    / "C2"
    / "rep0"
    / "session_20260802_013150_b7b34f1e"
)
_C2_SESSION_DIR = pathlib.Path(
    os.environ.get("AGENTICCRE_RUN3_C2_SESSION", _SIBLING_C2)
)

requires_c2 = pytest.mark.skipif(
    not _C2_SESSION_DIR.exists(),
    reason="real run3 C2 session artifacts not present on this host",
)


def _load_real_c2_reports():
    from agenticcre.sdk.result import InterpretationReport, MLPredictionReport

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        ml = MLPredictionReport.from_dict(
            json.loads((_C2_SESSION_DIR / "ml_prediction_report.json").read_text())
        )
    interp_data = json.loads(
        (_C2_SESSION_DIR / "interpretation_report.json").read_text()
    )
    interp = InterpretationReport(
        per_sequence=interp_data.get("per_sequence", []),
        naturalness_per_sequence=interp_data.get("naturalness_per_sequence", {}),
        has_blocking_issues=interp_data.get("has_blocking_issues", False),
        blocking_issues=interp_data.get("blocking_issues", []),
    )
    return ml, interp


def _rank(union):
    return [
        dict(r, simple_gap=0.0, log_gap=0.0, on_pareto_simple=False,
             on_pareto_log=False, below_floor=False, mhb_score=0.0)
        for r in union
    ]


@requires_c2
def test_real_c2_artifact_without_sequence_loses_the_whole_fasta():
    """BEFORE-equivalent, pinned on the real files: 23 union rows, 6 with
    bases, and no FASTA at all because the writer fails closed."""
    from agenticcre.agent import AgenticCREAgent

    ml, interp = _load_real_c2_reports()
    union = AgenticCREAgent._build_candidate_union(ml, interp)
    assert len(union) == 23
    with_bases = [r for r in union if r.get("sequence")]
    assert len(with_bases) == 6
    assert {r["source"] for r in with_bases} == {"ism"}

    with tempfile.TemporaryDirectory() as tmp:
        session_dir = pathlib.Path(tmp)
        with pytest.raises(ValueError) as exc:
            AgenticCREAgent._write_final_sequences(
                session_dir, _rank(union), final_picks=[]
            )
        assert "no DNA for exact sequence ID" in str(exc.value)
        assert not (session_dir / "final_sequences.fasta").exists()
        assert (session_dir / "final_sequences.MISSING").exists()


@requires_c2
def test_real_c2_artifact_with_sequence_populated_yields_23_fasta_records():
    """AFTER: once the comp-biologist populates ``sequence`` on the 17
    endogenous per_sequence rows — what this schema change exists to produce —
    all 23 rows carry bases and final_sequences.fasta gets all 23 records."""
    from agenticcre.agent import AgenticCREAgent

    ml, interp = _load_real_c2_reports()
    # Only the 17 endogenous rows. The 6 ism rows already recover their bases
    # from the ml stream's `final_sequence`, and `recover_sequences` fails
    # closed on two different strings for one id, so writing over them would
    # measure the conflict guard instead of this fix.
    endogenous = [r for r in interp.per_sequence if r.get("source") == "endogenous"]
    assert len(endogenous) == 17
    for row in endogenous:
        row["sequence"] = "A" * 200

    union = AgenticCREAgent._build_candidate_union(ml, interp)
    assert len(union) == 23
    assert all(r.get("sequence") for r in union)

    with tempfile.TemporaryDirectory() as tmp:
        session_dir = pathlib.Path(tmp)
        AgenticCREAgent._write_final_sequences(
            session_dir, _rank(union), final_picks=[]
        )
        fasta_text = (session_dir / "final_sequences.fasta").read_text()
        assert fasta_text.count(">") == 23


# ---------------------------------------------------------------------------
# Check 5 — the instruction surfaces (source commit 58ed103e).
#
# The dataclass documents and carries `sequence`, and make_per_sequence_entry
# accepts it. Neither makes an agent EMIT it. The agents write these reports as
# JSON from the field lists in their own prompt and SKILL.md text, and all
# three of those lists omitted `sequence`, so the schema change alone left the
# defect in place on the agent path.
#
# These assertions pin prompt tokens, so they cannot detect an agent that reads
# the instruction and ignores it. The real-artifact replay above is the
# evidence that a populated field produces 23 records.
# ---------------------------------------------------------------------------


def _collapse(text: str) -> str:
    return " ".join(text.split())


def test_comp_biologist_per_sequence_field_list_names_sequence():
    """The list the agent copies when it writes interpretation_report.json.

    Asserted on COMP_BIOLOGIST_AGENT_PROMPT, the live prompt.
    _build_candidate_union prefers per_sequence over the ML-report streams, so
    this list decides how many records reach final_sequences.fasta.
    """
    from agenticcre import sdk_agents

    flat = _collapse(sdk_agents.COMP_BIOLOGIST_AGENT_PROMPT)

    # Protected token: `sequence` inside the enumerated record shape, next to
    # `source`, so a reordering of the list cannot drop it silently.
    assert "``source``, ``sequence``, ``motifs``" in flat
    # Protected token: the requirement, not just the name. A field listed but
    # marked optional would leave the defect reachable.
    assert "``sequence`` is REQUIRED and must be non-empty" in flat
    # Protected token: the reason sequence_id cannot stand in. This is the
    # substitution the agent would otherwise make.
    assert "``sequence_id`` is not a substitute" in flat


def test_ml_scientist_skill_requires_sequence_on_candidate_predictions():
    """The producing side. Without it candidate_predictions stays
    empty-sequenced and MLPredictionReport.__post_init__ warns on every
    entry, as it does on the real armA_C2 artifact (17 of 17)."""
    from agenticcre.skills import SKILLS_DIR

    flat = _collapse(
        (SKILLS_DIR / "ai-ml-scientist" / "SKILL.md").read_text(encoding="utf-8")
    )

    assert "``sequence`` is REQUIRED on every entry" in flat
    # Protected token: names the actual failure mode the agent would see.
    assert "reported with an empty motif list" in flat


def test_comp_biologist_skill_forbids_empty_sequence_as_negative_evidence():
    """The consuming side, and the reading that matters scientifically: an
    empty motif list caused by a missing sequence is not negative motif
    evidence."""
    from agenticcre.skills import SKILLS_DIR

    flat = _collapse(
        (SKILLS_DIR / "comp-biologist" / "SKILL.md").read_text(encoding="utf-8")
    )

    assert "Every entry in BOTH streams carries a ``sequence`` field" in flat
    # Protected token: the negative-evidence policy applied to THIS cause.
    assert "NOT report the resulting empty motif list as negative motif evidence" in flat
    # Protected token: carry-forward, which is what feeds final_sequences.fasta.
    assert "Carry ``sequence`` forward into your own" in flat
