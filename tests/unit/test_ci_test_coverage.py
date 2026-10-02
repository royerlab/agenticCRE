"""Regression tests for CI's collection and runtime loss gate."""

import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[2] / '.github/scripts/check_test_coverage.py'
SPEC = importlib.util.spec_from_file_location('check_test_coverage', SCRIPT)
GATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATE)


def test_partial_module_loss_fails_even_above_global_floor():
    minimums = {'tests/unit/test_core.py': 5}
    output = '\n'.join([
        'tests/unit/test_core.py::test_one',
        'tests/unit/test_core.py::test_two',
        '1800 tests collected in 1.0s',
    ])
    assert GATE.check_collection(output, 1776, minimums) == [
        'tests/unit/test_core.py: 2 collected, minimum 5'
    ]


def test_unparseable_collection_fails_closed():
    assert GATE.check_collection('pytest output changed', 0, {}) == [
        'pytest collection summary is missing or unparsable'
    ]


def test_legitimate_optional_skip_and_unexpected_core_skip():
    core = {'tests/unit/test_ledidi_locus_selection.py': 2}
    xml = '''<testsuite>
      <testcase classname="tests.unit.test_ledidi_locus_selection"
        name="test_insertion_site_reaches_get_tools_instance">
        <skipped message="could not import ledidi" />
      </testcase>
      <testcase classname="tests.unit.test_ledidi_locus_selection" name="test_other">
        <skipped message="grelu unexpectedly unavailable" />
      </testcase>
      <testcase classname="tests.unit.test_gpu_optional" name="test_gpu">
        <skipped message="GPU unavailable" />
      </testcase>
    </testsuite>'''
    errors = GATE.check_runtime(xml, core)
    assert len(errors) == 1
    assert 'unexpected core skip' in errors[0]
    assert 'test_other' in errors[0]


def test_class_based_core_cases_are_counted_and_skips_checked():
    core = {'tests/unit/test_fastseqprop.py': 1}
    xml = '''<testsuite><testcase classname="tests.unit.test_fastseqprop.TestOptimizer"
      name="test_gradient"><skipped message="unexpected grelu skip" /></testcase></testsuite>'''
    assert 'unexpected core skip' in GATE.check_runtime(xml, core)[0]


def test_unparseable_runtime_and_missing_core_cases_fail():
    core = {'tests/unit/test_core.py': 1}
    assert 'unparsable' in GATE.check_runtime('<broken', core)[0]
    assert GATE.check_runtime('<testsuite/>', core) == [
        'tests/unit/test_core.py: 0 runtime cases, minimum 1'
    ]
