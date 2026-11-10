"""Maintained v2 boundary adapter; frozen study scorers remain byte unchanged.

The versioned compatibility policy limits final-answer containers to depth 64,
counting the outer object as depth 1. An iterative check runs before any frozen
JSON parser or deepcopy. It covers raw/fenced text, surrounding candidate
containers, and controller-supplied objects. JSON string contents do not count.
Malformed syntax is still handled by the frozen parser; nothing is repaired.
Rejected text is retained verbatim with shallow invalid extraction metadata.
An unsafe controller object has no original text and is explicitly not retained.

For inputs within this boundary the frozen extraction, field, numeric, evidence,
and agreement rules run unchanged. This is a maintained analysis entrypoint,
never a replacement for the archived primary analysis or its source hashes.
"""

from __future__ import annotations

import hashlib
import importlib.util
import math
from pathlib import Path


HERE = Path(__file__).resolve().parent
FROZEN_PATH = HERE / "score_bounded_v2.py"
SPEC = importlib.util.spec_from_file_location("_bounded_compat_frozen_v2", FROZEN_PATH)
frozen = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(frozen)
_frozen_extract = frozen.extract_answer
MAX_ANSWER_DEPTH = 64
COMPATIBILITY_POLICY = "bounded-v2-answer-depth64-compat-v1"
EXTRACTION_POLICY = frozen.EXTRACTION_POLICY
v1 = frozen.v1


def compatibility_metadata():
    return {"policy": COMPATIBILITY_POLICY, "max_answer_container_depth": MAX_ANSWER_DEPTH,
            "adapter_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "frozen_scorer_sha256": hashlib.sha256(FROZEN_PATH.read_bytes()).hexdigest(),
            "scope": "Versioned input boundary; frozen scientific and scoring rules unchanged"}


def check_text_depth(text):
    """Bound candidate containers without recursive parsing or string coercion.

Quotes are JSON string delimiters only inside a candidate container, so an
unmatched quotation mark in surrounding prose cannot hide a deep candidate.
The frozen parser remains responsible for delimiter matching and all syntax.
"""
    depth, quoted, escaped = 0, False, False
    for char in text:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif depth and char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            if depth > MAX_ANSWER_DEPTH:
                raise ValueError("Answer container nesting exceeds the explicit depth limit of 64")
        elif char in "]}" and depth:
            depth -= 1


def check_object_depth(value, limit=MAX_ANSWER_DEPTH):
    """Validate plain finite JSON iteratively, including cycles and depth."""
    stack, active = [(value, 0, False)], set()
    while stack:
        item, parent_depth, leaving = stack.pop()
        if leaving:
            active.remove(id(item))
            continue
        if type(item) in (dict, list):
            depth = parent_depth + 1
            if depth > limit:
                raise ValueError("Answer container nesting exceeds the explicit depth limit")
            if id(item) in active:
                raise ValueError("Cyclic controller object is not JSON")
            if type(item) is dict and any(type(key) is not str for key in item):
                raise ValueError("Controller object keys must be JSON strings")
            active.add(id(item))
            stack.append((item, depth, True))
            values = item.values() if type(item) is dict else item
            stack.extend((child, depth, False) for child in values)
        elif item is None or type(item) in (str, bool, int):
            continue
        elif type(item) is float and math.isfinite(item):
            continue
        else:
            raise ValueError("Controller answer must contain plain finite JSON data")


def _boundary_error(answer):
    try:
        if type(answer) is str:
            check_text_depth(answer)
        elif answer is not None:
            check_object_depth(answer)
    except ValueError as exc:
        return str(exc)
    return None


def _invalid_extraction(error):
    return {"policy": EXTRACTION_POLICY, "status": "invalid", "strict_raw_json_compliance": False,
            "answer": None, "surrounding_prose": None, "prose_review": "needs_review",
            "errors": [error]}


def extract_answer(answer):
    error = _boundary_error(answer)
    if error:
        return _invalid_extraction(error)
    result = _frozen_extract(answer)
    if result["answer"] is not None:
        try:
            check_object_depth(result["answer"])
        except ValueError as exc:
            return _invalid_extraction(str(exc))
    return result


def _parse_object(text):
    """Guard a parsed object too; lexical scanning is not the trust boundary."""
    check_text_depth(text)
    result = frozen._parse_object(text)
    check_object_depth(result)
    return result


# Injection is scoped to this adapter's private module instance, never its file
# or another import. This keeps the frozen evaluate_answer implementation intact.
frozen.extract_answer = extract_answer


def evaluate_answer(answer, reference, observed_calls):
    error = _boundary_error(answer)
    unsafe_object = type(answer) is not str and error is not None
    supplied = "INVALID_COMPAT_CONTROLLER_OBJECT" if unsafe_object else answer
    result = frozen.evaluate_answer(supplied, reference, observed_calls)
    if unsafe_object:
        result["raw_final_answer"] = None
        result["v2_answer_extraction"] = _invalid_extraction(error)
        result["controller_object_retention"] = "Omitted unsafe object; no original final text was supplied"
    result["compatibility_boundary"] = compatibility_metadata()
    return result


def summarize(outcomes, expected_attempt_ids):
    # Maintained evaluations are shallow enough for the frozen recursive data
    # validator. Reject arbitrary legacy/deep outcome objects with a clear error
    # rather than allowing a second uncontrolled interpreter recursion boundary.
    check_object_depth(outcomes, limit=128)
    result = frozen.summarize(outcomes, expected_attempt_ids)
    result["compatibility_boundary"] = compatibility_metadata()
    return result


def __getattr__(name):
    """Expose frozen reference/evidence helpers without duplicating their rules."""
    return getattr(frozen, name)
