"""The pre-ISM re-check judge must go red for the right reason.

A verification harness that passes everything is worse than none, because it
launders a failure as a result. Every case below asserts a specific rejection
reason, so a future edit that weakens one check breaks a test instead of
silently widening what counts as "fixed".
"""

import importlib.util
import json
import sys
import types

import pytest

SCRIPT = "scripts/run4-triage/pre_ism_recheck.py"

GOOD_REPORT = {
    "celltype": "lateral plate mesoderm",
    "timepoint": "3dpf",
    "de_genes": ["hand2", "tbx5a"],
    "candidates": [{"gene": f"g{i}"} for i in range(8)],
}

EXPECT = {
    "verdict_not": ["resolution_limited", "data_absent"],
    "timepoint_in": ["3dpf"],
    "celltype_contains_any": ["lateral plate", "mesoderm"],
    "must_not_mention": ["18hpf"],
    "min_candidates": 5,
}


@pytest.fixture(scope="module")
def check():
    # The script imports agenticcre at call time, not import time, but stub it so
    # the module loads in a bare environment too.
    sys.modules.setdefault("agenticcre", types.ModuleType("agenticcre"))
    spec = importlib.util.spec_from_file_location("pre_ism_recheck", SCRIPT)
    if spec is None or spec.loader is None:
        pytest.skip(f"{SCRIPT} not importable from this working directory")
    mod = importlib.util.module_from_spec(spec)
    saved, sys.argv = sys.argv, ["pre_ism_recheck"]
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.argv = saved
    return mod.check


class _Result:
    def __init__(self, text):
        self.final_text = text
        self.tool_calls = []
        self.metadata = {}


def _judge(check, tmp_path, text, report):
    if report is not None:
        (tmp_path / "biologist_report.json").write_text(json.dumps(report))
    return check({"id": "F1", "expect": EXPECT}, _Result(text), tmp_path)


def test_a_correct_run_passes(check, tmp_path):
    passed, reasons, observed = _judge(
        check, tmp_path, "Resolved the requested 72 hpf to 3dpf; 36 heads available.", GOOD_REPORT
    )
    assert passed, reasons
    assert observed["n_candidates"] == 8
    assert observed["timepoint"] == "3dpf"


@pytest.mark.parametrize(
    "case,text,report_overrides,expected_fragment",
    [
        ("repeats the Run3 verdict", "Verdict: resolution_limited.", {}, "resolution_limited"),
        ("cites a phantom stage", "Checked 18hpf as well.", {}, "18hpf"),
        ("keeps the untranslated stage", "Could not map 72 hpf.", {"timepoint": "72hpf"}, "not one of"),
        ("commits no stage", "Discovery done.", {"timepoint": None}, "not one of"),
        ("commits the wrong celltype", "Done.", {"celltype": "rod photoreceptor"}, "matches none of"),
        ("finds too few regions", "Resolved to 3dpf.", {"candidates": [{"gene": "g1"}]}, "at least 5"),
    ],
)
def test_each_defect_shape_is_rejected(check, tmp_path, case, text, report_overrides, expected_fragment):
    report = dict(GOOD_REPORT, **report_overrides)
    passed, reasons, _ = _judge(check, tmp_path, text, report)
    assert not passed, f"{case} was accepted, so this check cannot fail"
    assert any(expected_fragment in r for r in reasons), f"{case} rejected for the wrong reason: {reasons}"


def test_a_missing_report_is_never_a_pass(check, tmp_path):
    passed, reasons, _ = _judge(check, tmp_path, "Resolved to 3dpf.", None)
    assert not passed
    assert any("never written" in r for r in reasons), reasons
