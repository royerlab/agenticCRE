"""V2-only evidence alias adapter; v1 accuracy and numerical rules are unchanged.

The controller may register a verified full-vector request differing only by an
explicit legacy_scaffold:false default. Such a successful request is normalized
for evidence matching only when its observed response has the frozen full-vector
response digest. Summary-only return_full:false/omitted requests are never
promoted to vector evidence. Raw calls and a normalization audit are retained;
raw tool traces must use raw_observed_calls, not the evidence-normalized requests.
References and alias proofs are trusted frozen controller inputs, never agent
assertions. This module does not certify their external source provenance.

V2 extraction accepts a raw JSON object or exactly one line-delimited ```json
(or unlabelled) fenced object with surrounding prose. No other code fence or
complete JSON object may appear outside that block. There is no repair/coercion;
duplicate keys and nonfinite numbers are invalid. Strict raw-format compliance
is reported separately. All surrounding prose remains ungraded and needs review.
"""

from __future__ import annotations

from copy import deepcopy
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re


V1_SCORER_PATH = Path(__file__).resolve().with_name("score_bounded.py")
SPEC = importlib.util.spec_from_file_location("_bounded_v2_original_scorer", V1_SCORER_PATH)
v1 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v1)
EXTRACTION_POLICY = "bounded-v2-single-json-object-or-fence-v1"


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("Nonfinite JSON number")


def _parse_object(text):
    value = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    _key(value)
    if type(value) is not dict:
        raise ValueError("Final JSON must be an object")
    return value


def extract_answer(answer):
    """Deterministic v2 extraction, independent of answer correctness."""
    base = {"policy": EXTRACTION_POLICY, "status": "invalid", "strict_raw_json_compliance": False,
            "answer": None, "surrounding_prose": None, "prose_review": "needs_review", "errors": []}
    if answer is None or (type(answer) is str and not answer.strip()):
        return {**base, "status": "missing", "strict_raw_json_compliance": None}
    if type(answer) is dict:
        # A controller-supplied object has no observable original text format.
        return {**base, "status": "structured_object", "strict_raw_json_compliance": None,
                "answer": deepcopy(answer)}
    if type(answer) is not str:
        return {**base, "errors": ["Final answer is neither text nor an object"]}
    try:
        return {**base, "status": "raw_json", "strict_raw_json_compliance": True,
                "answer": _parse_object(answer)}
    except RecursionError:
        return {**base, "errors": ["JSON nesting exceeds the parser limit"]}
    except (ValueError, TypeError):
        pass
    pattern = re.compile(r"^[ \t]*```(?:json)?[ \t]*\r?\n(.*?)^[ \t]*```[ \t]*$", re.MULTILINE | re.DOTALL | re.IGNORECASE)
    matches = list(pattern.finditer(answer))
    delimiter_lines = re.findall(r"^[ \t]*```[^\r\n]*$", answer, re.MULTILINE)
    if len(matches) != 1 or len(delimiter_lines) != 2:
        return {**base, "errors": ["Expected raw JSON or exactly one complete JSON code fence"]}
    match = matches[0]
    try:
        extracted = _parse_object(match.group(1))
    except (ValueError, TypeError, RecursionError) as exc:
        return {**base, "errors": [str(exc)]}
    surrounding = answer[:match.start()] + answer[match.end():]
    decoder = json.JSONDecoder(object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    for index, char in enumerate(surrounding):
        if char != "{":
            continue
        try:
            other, _ = decoder.raw_decode(surrounding[index:])
            if type(other) is dict:
                return {**base, "errors": ["Additional JSON object outside the selected fence"]}
        except RecursionError:
            return {**base, "errors": ["Surrounding JSON nesting exceeds the parser limit"]}
        except (ValueError, TypeError):
            continue
    return {**base, "status": "fenced_json", "answer": extracted,
            "surrounding_prose": surrounding.strip()}


def _key(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def response_digest(response):
    return hashlib.sha256(_key(response).encode("ascii")).hexdigest()


def full_vector_payload(response):
    """Decode only the two explicitly supported frozen response envelopes."""
    if type(response) is dict:
        return response
    if (type(response) is list and len(response) == 1 and type(response[0]) is dict
            and response[0].get("type") == "text" and type(response[0].get("text")) is str):
        return _parse_object(response[0]["text"])
    raise ValueError("Unsupported frozen full-vector response envelope")


def validate_aliases(reference):
    """Check the closed, explicit alias proof format; no guessed equivalences."""
    aliases = reference.get("full_vector_evidence_aliases")
    if type(aliases) is not list:
        raise ValueError("V2 reference requires a full_vector_evidence_aliases list")
    canonical = {_key(c["prediction_arguments"]) for c in reference["candidates"].values()}
    seen = set()
    for alias in aliases:
        required = {"tool", "arguments", "canonical_arguments", "response_sha256", "vector_length",
                    "verification_kind", "fixture_id", "fixture_package_sha256"}
        if type(alias) is not dict or set(alias) != required:
            raise ValueError("Malformed full-vector alias proof")
        args, target = alias["arguments"], alias["canonical_arguments"]
        if (alias["tool"] != reference["prediction_tool"] or type(args) is not dict
                or type(target) is not dict or _key(target) not in canonical
                or target.get("return_full") is not True or "legacy_scaffold" in target
                or set(args) != set(target) | {"legacy_scaffold"}
                or args.get("legacy_scaffold") is not False
                or _key({k: v for k, v in args.items() if k != "legacy_scaffold"}) != _key(target)):
            raise ValueError("Only explicit false legacy defaults on canonical full-vector requests may be aliased")
        if (alias["verification_kind"] != "verified_default_equivalence"
                or type(alias["vector_length"]) is not int or alias["vector_length"] <= 0
                or type(alias["fixture_id"]) is not str or not alias["fixture_id"].strip()
                or any(type(alias[field]) is not str or not re.fullmatch(r"[0-9a-f]{64}", alias[field])
                       for field in ("response_sha256", "fixture_package_sha256"))):
            raise ValueError("Alias proof requires explicit verified provenance and response identity")
        key = _key({"tool": alias["tool"], "arguments": args})
        if key in seen:
            raise ValueError("Duplicate evidence alias")
        seen.add(key)
    return deepcopy(aliases)


def _vector_matches(response, alias):
    try:
        payload = full_vector_payload(response)
        values = payload.get("predictions")
        if type(values) is not list:
            return False
        finite = all(type(v) in (int, float) and math.isfinite(v) for v in values)
        return (len(values) == alias["vector_length"] and finite
                and response_digest(response) == alias["response_sha256"])
    except (ValueError, TypeError, OverflowError):
        return False


def evaluate_answer(answer, reference, observed_calls):
    """Delegate accuracy to v1, adding only verified full-vector evidence aliases."""
    extracted = extract_answer(answer)
    aliases = validate_aliases(reference)
    if type(observed_calls) is not list:
        raise ValueError("observed_calls must be a list")
    normalized, audit = deepcopy(observed_calls), []
    raw_ids = {}
    for call in observed_calls:
        if type(call) is dict and type(call.get("id")) is str:
            try:
                raw_ids.setdefault(call["id"], set()).add(_key(call))
            except (ValueError, TypeError, RecursionError):
                continue
    raw_conflicts = {call_id for call_id, versions in raw_ids.items() if len(versions) > 1}
    index = {_key({"tool": a["tool"], "arguments": a["arguments"]}): a for a in aliases}
    for position, call in enumerate(normalized):
        if type(call) is not dict or call.get("replay_status") != "hit" or call.get("outcome_status") != "ok":
            continue
        if call.get("id") in raw_conflicts:
            audit.append({"call_index": position, "call_id": call["id"], "status": "rejected",
                          "reason": "Conflicting raw call ID; normalization must not merge distinct observations"})
            continue
        try:
            alias = index.get(_key({"tool": call.get("tool"), "arguments": call.get("arguments")}))
        except (ValueError, TypeError):
            continue
        if alias is None:
            continue
        if not _vector_matches(call.get("response"), alias):
            audit.append({"call_index": position, "call_id": call.get("id"),
                          "status": "rejected", "reason": "Observed response does not match the verified full-vector response"})
            continue
        before = deepcopy(call["arguments"])
        call["arguments"] = deepcopy(alias["canonical_arguments"])
        audit.append({"call_index": position, "call_id": call.get("id"), "status": "normalized",
                      "reason": "verified_default_equivalence", "raw_arguments": before,
                      "evidence_arguments": deepcopy(call["arguments"]), "fixture_id": alias["fixture_id"],
                      "fixture_package_sha256": alias["fixture_package_sha256"],
                      "response_sha256": alias["response_sha256"]})
    scoring_answer = (extracted["answer"] if extracted["status"] in {"raw_json", "fenced_json", "structured_object"}
                      else None if extracted["status"] == "missing" else "INVALID_V2_FINAL_ANSWER")
    result = v1.evaluate_answer(scoring_answer, reference, normalized)
    result.update(v2_evidence_normalization=audit, raw_observed_calls=deepcopy(observed_calls),
                  raw_conflicting_call_ids=sorted(raw_conflicts),
                  raw_final_answer=deepcopy(answer), v2_answer_extraction=extracted,
                  normalization_scope="Evidence matching only; raw tool-request traces must use raw_observed_calls",
                  v1_scorer_sha256=hashlib.sha256(V1_SCORER_PATH.read_bytes()).hexdigest(),
                  v2_scorer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    return result


def summarize(outcomes, expected_attempt_ids):
    """Use unchanged v1 denominator/decision-agreement rules on v2 outcomes."""
    result = v1.summarize(outcomes, expected_attempt_ids)
    result["evidence_scoring_version"] = "v2_verified_full_vector_default_aliases"
    result["answer_extraction_policy"] = EXTRACTION_POLICY
    for task_id, task in result["tasks"].items():
        rows = [row for row in outcomes if row["task_id"] == task_id]
        task["strict_raw_json_compliant_answers"] = sum(
            row.get("v2_answer_extraction", {}).get("strict_raw_json_compliance") is True for row in rows)
    return result
