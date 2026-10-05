"""Fail CI when collection or execution silently loses scientific core tests."""

import argparse
from collections import Counter
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

# Core minimums retain the 2026-09-17 measured CI counts. The current
# gReLu worktree collected 2755 selected tests on 2026-10-01; CI's exact current count will be checked on PR.
# Minimums allow additions while detecting partial module loss.
CORE_MINIMUMS = {
    'tests/unit/test_decima_predict_celltype_guard.py': 5,
    'tests/unit/test_fastseqprop.py': 24,
    'tests/unit/test_grelu_tools.py': 29,
    'tests/unit/test_ledidi_encoding.py': 20,
    'tests/unit/test_ledidi_locus_selection.py': 6,
    'tests/unit/test_objective_strictness.py': 13,
    'tests/unit/test_optimizer_mock_probes.py': 36,
    'tests/unit/test_scaffold_placement.py': 6,
    'tests/integration/test_mcp_inventory_stdio.py': 8,
    'tests/integration/test_mcp_model_dispatch_stdio.py': 5,
    'tests/integration/test_mcp_data_dispatch_stdio.py': 5,
}
TOTAL_MINIMUM = 2700  # 55 below the measured local 2755 selected baseline

# These tests need optional Ledidi or a benchmark seed outside the package.
OPTIONAL_CORE_SKIPS = {
    ('tests.unit.test_ledidi_locus_selection', 'test_insertion_site_reaches_get_tools_instance'): 'ledidi',
    ('tests.unit.test_ledidi_locus_selection', 'test_benchmark_harness_pins_ledidi_to_the_matched_locus[legacy]'): 'start sequence',
    ('tests.unit.test_ledidi_locus_selection', 'test_benchmark_harness_pins_ledidi_to_the_matched_locus[real]'): 'start sequence',
}


def check_collection(output, total_minimum=TOTAL_MINIMUM, core_minimums=CORE_MINIMUMS):
    """Return actionable failures; an unparsable summary is never a pass."""
    match = re.search(r'^(\d+)(?:/\d+)? tests? collected\b', output, re.MULTILINE)
    if match is None:
        return ["pytest collection summary is missing or unparsable"]
    selected = int(match.group(1))
    node_ids = [line.strip() for line in output.splitlines()
                if line.strip().startswith('tests/') and '::' in line]
    counts = Counter(node.split('::', 1)[0] for node in node_ids)
    errors = []
    if selected < total_minimum:
        errors.append(f'{selected} selected tests, below CI minimum {total_minimum}')
    for module, minimum in core_minimums.items():
        if counts[module] < minimum:
            errors.append(f'{module}: {counts[module]} collected, minimum {minimum}')
    return errors


def check_runtime(xml_text, core_minimums=CORE_MINIMUMS):
    """Detect unexpected skips in protected modules, preserving optional skips."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        return [f'pytest JUnit XML is missing or unparsable: {exc}']
    errors = []
    seen = Counter()
    for case in root.iter('testcase'):
        classname = case.get('classname', '')
        module = next((path for path in core_minimums
                       if classname == path[:-3].replace('/', '.')
                       or classname.startswith(path[:-3].replace('/', '.') + '.')), None)
        if module is None:
            continue
        seen[module] += 1
        skipped = case.find('skipped')
        if skipped is None:
            continue
        key = (module[:-3].replace('/', '.'), case.get('name'))
        expected_reason = OPTIONAL_CORE_SKIPS.get(key)
        reason = ' '.join((skipped.get('message', ''), skipped.text or ''))
        if expected_reason is None or expected_reason not in reason:
            errors.append(f'unexpected core skip: {module}::{case.get("name")}: {reason[:180]}')
    for module, minimum in core_minimums.items():
        if seen[module] < minimum:
            errors.append(f'{module}: {seen[module]} runtime cases, minimum {minimum}')
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('collection', 'runtime'))
    parser.add_argument('artifact', type=Path)
    args = parser.parse_args(argv)
    try:
        output = args.artifact.read_text()
    except OSError as exc:
        parser.exit(1, f'FAIL: cannot read {args.artifact}: {exc}\n')
    errors = check_collection(output) if args.phase == 'collection' else check_runtime(output)
    if errors:
        parser.exit(1, 'FAIL: ' + '\nFAIL: '.join(errors) + '\n')
    print(f'OK: {args.phase} preserves the protected test modules')


if __name__ == '__main__':
    main()
