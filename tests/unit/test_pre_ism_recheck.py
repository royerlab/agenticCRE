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


# ---------------------------------------------------------------------------
# The expectations themselves are the thing most likely to be silently wrong.
# A typo in an expectation makes a correct run report FAIL, which is the worst
# outcome: it looks like the fix did not work. Check them against the measured
# checkpoint vocabulary rather than against intent.
# ---------------------------------------------------------------------------

CONFIG = "scripts/run4-triage/recheck_tasks.json"
VOCAB = "data/atlases/zebrahub_head_vocabulary.json"


@pytest.fixture(scope="module")
def config():
    import pathlib
    p = pathlib.Path(CONFIG)
    if not p.exists():
        pytest.skip(f"{CONFIG} not present")
    return json.loads(p.read_text())


@pytest.fixture(scope="module")
def vocab():
    import pathlib
    p = pathlib.Path(VOCAB)
    if not p.exists():
        pytest.skip(f"{VOCAB} not present")
    return json.loads(p.read_text())


def test_every_task_has_a_prompt_a_class_and_an_expectation(config):
    assert config, "config is empty"
    for t in config:
        assert t.get("prompt"), f"{t.get('id')} has no prompt"
        assert t.get("class") in {
            "false_negative", "false_negative_on_label", "method_defect", "verdict_was_correct",
        }, f"{t.get('id')} has an unrecognised class {t.get('class')!r}"
        assert t.get("expect"), f"{t.get('id')} has no expectation, so it can never fail"


def test_expected_timepoints_exist_in_the_measured_vocabulary(config, vocab):
    real = set(vocab["timepoints"])
    for t in config:
        for stage in t["expect"].get("timepoint_in") or []:
            assert stage in real, f"{t['id']} expects stage {stage!r}, absent from the checkpoint {sorted(real)}"


def test_expected_celltype_is_reachable_at_an_expected_stage(config, vocab):
    """An expectation that no head can satisfy would fail a correctly-fixed run."""
    label_to_tps = vocab["label_to_timepoints"]
    for t in config:
        wanted = t["expect"].get("celltype_contains_any")
        stages = t["expect"].get("timepoint_in")
        if not wanted or not stages:
            continue
        reachable = [
            (lab, tps) for lab, tps in label_to_tps.items()
            if any(w.lower() in lab.lower() for w in wanted) and set(tps) & set(stages)
        ]
        assert reachable, (
            f"{t['id']} expects a celltype matching {wanted} at one of {stages}, "
            f"but no head in the checkpoint satisfies both"
        )


def test_a_task_whose_run3_verdict_was_right_does_not_demand_designs(config):
    """F1's requested label/stage pair has no head, so demanding candidates would be wrong."""
    for t in config:
        if t.get("class") == "verdict_was_correct":
            assert t["expect"].get("min_candidates", 0) == 0, (
                f"{t['id']} was correct to decline, so it must not be required to produce designs"
            )
            assert not t["expect"].get("verdict_not"), (
                f"{t['id']} was correct to decline, so its verdict must not be forbidden"
            )
