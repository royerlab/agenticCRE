"""D19 regression: the canonical handoff schema must carry a sequence, and
``agenticcre.sdk.result`` must import without numpy.

Two failures in run3 trace back here:

* ``armA_C2_rep00`` recorded 17 of 23 candidates with ``motifs: []``,
  excused by "endogenous candidate sequence not carried in
  ml_prediction_report". The documented ``candidate_predictions`` shape
  listed ``candidate_index`` but no ``sequence``, and ``candidate_index``
  indexes a *different* file (biologist_report.json). The excuse was false
  either way: the bases were on disk in the same session directory
  (biologist_report.json, step1_forward_results.json) but unreachable from
  the documented input schema the comp-biologist was told to use, and the
  agent never looked outside it.
* The same missing-``sequence`` defect has a THIRD copy in this file:
  ``make_per_sequence_entry`` (the canonical builder for
  ``InterpretationReport.per_sequence``) and that dataclass's documented
  shape. That is the schema ``AgenticCREAgent._build_candidate_union``
  actually reads before ``_write_final_sequences`` — the branch that ran
  in the cited C2 session returned early on ``interp.per_sequence`` and
  never touched ``candidate_predictions``. Fixing only
  ``MLPredictionReport`` repairs the comp-biologist's input and leaves the
  wet-lab-facing FASTA still missing all 17 endogenous designs.
* ``armA_T4_rep00`` ran ``from agenticcre.sdk.result import
  CandidateSequence, BiologistReport`` and got
  ``ModuleNotFoundError: No module named 'numpy'`` out of
  ``agenticcre/sdk/__init__.py`` -> ``sdk.tools`` -> ``decima_tools``.
  T4 selected an interpreter outside the project environment (0 of 125
  T4 tool calls activated it); the eager import in ``sdk/__init__.py``
  turned that partially-usable interpreter into a total failure, because
  the stdlib-only ``sdk/result.py`` was unreachable through it. This test
  does not claim the fix repairs interpreter selection — only that the
  amplifier is removed.
"""

import os
import pathlib
import subprocess
import sys
import warnings

from agenticcre.sdk.result import MLPredictionReport, make_per_sequence_entry


def _src_root() -> str:
    """Directory that must be on PYTHONPATH for ``import agenticcre``."""
    import agenticcre

    return str(pathlib.Path(agenticcre.__file__).resolve().parents[1])


# ---------------------------------------------------------------------------
# Check 1 (armA_T4_rep00): the schema must be importable without numpy.
# Two arms: a sys.meta_path blocker under the current interpreter, and a
# real numpy-free interpreter, so the blocker is not the only thing making
# this red.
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
    """Second arm required by the ruling: prove this on a genuinely
    numpy-free interpreter, not only a meta_path blocker."""
    bare_python = "/usr/bin/python3.12"
    if not os.path.exists(bare_python):
        import pytest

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
        import pytest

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


# ---------------------------------------------------------------------------
# Check 2 (armA_C2_rep00, copy 1 of 2): candidate_predictions must carry the
# scored window.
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
            model_used="daniodecima",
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
            model_used="daniodecima",
            objective_function="log_gap",
            candidate_predictions=[_prediction(0, "ACGT" * 50)],
        )
    assert [w for w in caught if w.category is RuntimeWarning] == []


def test_warning_names_a_location_a_human_can_use():
    """Verification check 5: stacklevel=2 inside a dataclass-generated
    __init__ renders the warning as "<string>:8: RuntimeWarning: ...",
    naming no real file. Assert the recorded warning does not point at
    the synthesized init, or that the message itself carries the
    constructing location."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        MLPredictionReport(
            model_used="daniodecima",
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
        model_used="daniodecima",
        objective_function="log_gap",
        candidate_predictions=[_prediction(0, "A" * 200)],
    )
    restored = MLPredictionReport.from_json(report.to_json())
    assert restored.candidate_predictions[0]["sequence"] == "A" * 200


def test_documented_shape_names_sequence():
    """The docstring is the contract the sub-agents read before writing
    ml_prediction_report.json (armA_C2_rep00 tool call 107 ran
    inspect.getsource(MLPredictionReport) two calls before writing its
    report). Guard the field name so it cannot be dropped again again;
    `candidate_index` alone sent armA_C2 to the wrong file. This asserted
    token protects the presence of the `sequence` key in the documented
    shape — not any particular wording around it."""
    doc = MLPredictionReport.__doc__ or ""
    assert '"sequence": str' in doc


# ---------------------------------------------------------------------------
# Check (ruling item 1 / implementer_brief item 1): the THIRD copy of the
# same missing-`sequence` defect. make_per_sequence_entry is the canonical
# builder AgenticCREAgent._build_candidate_union actually reads (the branch
# that ran in the cited C2 session), and it must carry the bases through to
# final_sequences.fasta.
# ---------------------------------------------------------------------------


def test_make_per_sequence_entry_carries_sequence():
    entry = make_per_sequence_entry(
        sequence_id="cand_0",
        source="endogenous",
        target_mean=1.0,
        background_mean=0.2,
        sequence="A" * 200,
    )
    assert "sequence" in entry
    assert entry["sequence"] == "A" * 200


def test_make_per_sequence_entry_defaults_sequence_to_empty_string():
    """Backward compatible: existing call sites that don't pass `sequence`
    still get a well-formed entry (empty string, not a missing key)."""
    entry = make_per_sequence_entry(
        sequence_id="cand_0",
        source="ism",
        target_mean=1.0,
        background_mean=0.2,
    )
    assert entry["sequence"] == ""


def test_interpretation_report_documents_sequence():
    from agenticcre.sdk.result import InterpretationReport

    doc = InterpretationReport.__doc__ or ""
    assert '"sequence": str' in doc


# ---------------------------------------------------------------------------
# Check 3 (ruling.verification_required #3): the union-building branch that
# actually runs (interp.per_sequence non-empty) must propagate `sequence`.
# tests/unit/test_master_report_pareto.py::test_build_candidate_union_merges_streams
# passes interp=None and only exercises the ml-fallback branch, so it is not
# coverage for this — this test uses a NON-EMPTY interp.per_sequence.
# ---------------------------------------------------------------------------


def test_build_candidate_union_propagates_sequence_from_interp_branch():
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


# ---------------------------------------------------------------------------
# Check 4 (ruling.verification_required #4): end-to-end on the REAL run3 C2
# artifacts, not a fixture. BEFORE the fix (measured on the real files, no
# per_sequence fixture): union has 23 rows, 6 carry bases (the ism rows via
# `final_sequence`), and _write_final_sequences emits 6 FASTA records — this
# number is pinned so a future regression cannot pass by silently dropping
# rows. AFTER, with a per_sequence fixture carrying `sequence` on the 17
# endogenous rows (simulating a comp-biologist that now populates the field
# this patch documents): 23 records.
# ---------------------------------------------------------------------------

_C2_SESSION_DIR = pathlib.Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos/agenticCRE-cre-designbench"
    "/results/cre-designbench/run3/C2/rep0/session_20260802_013150_b7b34f1e"
)


def _load_real_c2_reports():
    import json

    from agenticcre.sdk.result import InterpretationReport, MLPredictionReport

    ml_path = _C2_SESSION_DIR / "ml_prediction_report.json"
    interp_path = _C2_SESSION_DIR / "interpretation_report.json"
    ml = MLPredictionReport.from_dict(json.loads(ml_path.read_text()))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        interp_data = json.loads(interp_path.read_text())
        interp = InterpretationReport(
            per_sequence=interp_data.get("per_sequence", []),
            naturalness_per_sequence=interp_data.get("naturalness_per_sequence", {}),
            has_blocking_issues=interp_data.get("has_blocking_issues", False),
            blocking_issues=interp_data.get("blocking_issues", []),
        )
    return ml, interp


def test_real_c2_artifact_still_yields_6_fasta_records_without_sequence():
    """BEFORE-equivalent: replaying the REAL C2 artifacts, as they were
    actually written (no `sequence` on any per_sequence row), must still
    produce exactly 6 FASTA records — the number measured on disk. This
    pins the pre-fix behaviour so a regression in the schema/union code
    cannot silently drop rows and still look green."""
    if not _C2_SESSION_DIR.exists():
        import pytest

        pytest.skip(f"real C2 session artifacts not present: {_C2_SESSION_DIR}")

    from agenticcre.agent import AgenticCREAgent

    ml, interp = _load_real_c2_reports()
    union = AgenticCREAgent._build_candidate_union(ml, interp)
    assert len(union) == 23

    with_bases = [r for r in union if r.get("sequence")]
    assert len(with_bases) == 6
    assert {r["source"] for r in with_bases} == {"ism"}

    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        session_dir = pathlib.Path(tmp)
        ranked = [dict(r, simple_gap=0.0, log_gap=0.0, on_pareto_simple=False,
                       on_pareto_log=False, below_floor=False, mhb_score=0.0)
                  for r in union]
        AgenticCREAgent._write_final_sequences(session_dir, ranked, final_picks=[])
        fasta_text = (session_dir / "final_sequences.fasta").read_text()
        n_records = fasta_text.count(">")
        assert n_records == 6, (
            "pinned regression check: the real C2 artifact (as written, "
            "with no `sequence` on any endogenous row) must still yield "
            "exactly 6 FASTA records"
        )


def test_real_c2_artifact_with_sequence_populated_yields_23_fasta_records():
    """AFTER: once the comp-biologist populates `sequence` on the 17
    endogenous per_sequence rows (what this patch's documentation change
    is intended to produce going forward), all 23 rows carry bases and
    final_sequences.fasta gets all 23 records."""
    if not _C2_SESSION_DIR.exists():
        import pytest

        pytest.skip(f"real C2 session artifacts not present: {_C2_SESSION_DIR}")

    from agenticcre.agent import AgenticCREAgent

    ml, interp = _load_real_c2_reports()
    for row in interp.per_sequence:
        if not row.get("sequence"):
            row["sequence"] = "A" * 200

    union = AgenticCREAgent._build_candidate_union(ml, interp)
    assert len(union) == 23
    assert all(r.get("sequence") for r in union)

    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        session_dir = pathlib.Path(tmp)
        ranked = [dict(r, simple_gap=0.0, log_gap=0.0, on_pareto_simple=False,
                       on_pareto_log=False, below_floor=False, mhb_score=0.0)
                  for r in union]
        AgenticCREAgent._write_final_sequences(session_dir, ranked, final_picks=[])
        fasta_text = (session_dir / "final_sequences.fasta").read_text()
        n_records = fasta_text.count(">")
        assert n_records == 23


# ---------------------------------------------------------------------------
# Principal review, 2026-08-31 — amendment 4, the instruction surfaces.
#
# The dataclass now documents and carries `sequence`, and
# make_per_sequence_entry accepts it. Neither makes the agent EMIT it. The
# agents write these reports as JSON from the field lists in their own
# prompts and SKILL.md files, and all three of those lists omitted
# `sequence`, so the schema change alone left the 6-vs-23 FASTA defect in
# place on the agent path.
#
# Both juniors declined this edit citing the other's file scope: D19's
# commit message defers it as "sdk_agents.py is explicitly D21's territory";
# D21's declines it as "a different defect's amendment". Neither owner
# applied it. Closed here.
# ---------------------------------------------------------------------------

def _collapse(text: str) -> str:
    return " ".join(text.split())


def test_comp_biologist_per_sequence_field_list_names_sequence():
    """The list the agent copies when it writes interpretation_report.json.

    Asserted on COMP_BIOLOGIST_AGENT_PROMPT, the live prompt
    (sdk_agents.py:1001 builds the AgentDefinition from it). _build_candidate_union
    prefers per_sequence over the ML-report streams, so this list is the one
    that decides how many records reach final_sequences.fasta.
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
    """The producing side. Without it candidate_predictions stays empty-sequenced
    and MLPredictionReport.__post_init__ warns on every entry, as it does on the
    real armA_C2 artifact (17 of 17)."""
    import pathlib

    body = (
        pathlib.Path(__file__).resolve().parents[2]
        / "src/agenticcre/skills/ai-ml-scientist/SKILL.md"
    ).read_text()
    flat = _collapse(body)

    assert "``sequence`` is REQUIRED on every entry" in flat
    # Protected token: names the actual failure mode the agent would see.
    assert "reported with an empty motif list" in flat


def test_comp_biologist_skill_forbids_empty_sequence_as_negative_evidence():
    """The consuming side, and the one reading that matters scientifically:
    an empty motif list from a missing sequence is not negative motif evidence.
    """
    import pathlib

    body = (
        pathlib.Path(__file__).resolve().parents[2]
        / "src/agenticcre/skills/comp-biologist/SKILL.md"
    ).read_text()
    flat = _collapse(body)

    assert "Every entry in BOTH streams carries a ``sequence`` field" in flat
    # Protected token: the §3.2 negative-evidence policy applied to THIS cause.
    assert "NOT report the resulting empty motif list as negative motif evidence" in flat
    # Protected token: carry-forward, which is what feeds final_sequences.fasta.
    assert "Carry ``sequence`` forward into your own" in flat
