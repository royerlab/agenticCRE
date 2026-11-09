#!/usr/bin/env python3
"""Score controller-extracted attempts without executing tools or importing the SDK.

CLI (JSON array, one record, or JSONL; output is JSON on stdout):
  python scripts/reproducibility/score_repeats.py attempts.jsonl
  python scripts/reproducibility/score_repeats.py attempts.jsonl \
      --checks frozen_checks.json --references frozen_references.json \
      --expected-attempts expected_ids.json --output summary.json

``expected_ids.json`` maps task IDs to all scheduled attempt IDs, including retries.
Without it, denominators cover every supplied attempt, not an inferred study size.
Missing scheduled records remain in denominators and are listed explicitly. Output
files are created exclusively. Inputs and reference paths are trusted controller
paths; no path embedded in a record is opened, and no reference text is executed.

Public API: score_attempts(records, checks=None, references=None,
expected_attempt_ids=None), validate_record(record), tool_path_descriptor(record).
The bundled JSON Schema and check configuration are versioned data, not imports
from sibling implementation work. Runtime dependencies are Python stdlib only.

Reference package, version 1: {schema_version: 1, study_config_sha256: <digest>,
references: {<reference ID>: {kind: ..., provenance: <run-schema provenance>, ...}}}.
Kinds are ``allowed_values`` (nonempty allowed_values list), ``numeric`` (finite
value, explicit nonnegative abs_tol/rel_tol, optional candidate_id), ``candidate``
(nonempty allowed_values of candidate identities; identity_encoding is literal or
sha256_utf8), and ``claim_review`` (attempt_id, claim_id, claim_kind, verdict,
basis, rationale). A claim_review is an explicit external review, never an old
human rating or an agent self-grade. Biological/mechanistic/future_fate claims
remain needs_review without that external reference. Expression values alone
cannot substantiate fate. A structured check passing is not biological validity.

Candidate linkage uses selected_artifact evidence facts: returned_event_id,
returned_pointer (JSON Pointer into outcome.response), prediction_event_id,
prediction_pointer (into arguments), and optional structured_candidate_id. The
primary final-answer identity is decisions.candidate. Returned/predicted values
are read from the actual recorded call, not copied designed_sequence assertions.
Pointer targets may be one string or a list of strings; sha256_utf8 hashes exact
sequence bytes, without inferring normalization. Structured-report consistency
is reported separately from the two mandatory direct call links: omitted/stale
structured metadata does not invalidate otherwise supported final/tool lineage.
Success assertions cover cited events and configured required-check evidence.
Uncited failures/pending calls have unknown relevance unless trusted claim_scope
evidence (facts: claim_id, required_event_ids, optional_event_ids) explicitly
classifies them. Optional events remain operational history. These scope facts
are controller review evidence, not an agent's claim of optionality.
Candidate pointers establish returned/requested identity consistency only;
event_roles_validated is false. A later trusted recorder/reference gate must
validate optimizer/predictor roles and successful scientific status.

Review coverage and extracted assertions must come from a trusted recorder/review
process. This utility cannot prove extraction fidelity, fixture isolation, model
identity, or scientific validity. Hashes here bind supplied data, not external
file contents. Freeze inputs/checks/references with the study manifest separately.
"""

from __future__ import annotations

import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from typing import Any, Callable


CONTRACT_DIR = Path(__file__).resolve().parent / "contracts"
DECISION_FIELDS = ("target", "stage", "objective", "model", "candidate")
OPERATIONAL_ERRORS = {"error", "timeout", "invalid_request"}
OPEN_CLAIMS = {"biological", "mechanistic", "future_fate"}


class ContractError(ValueError):
    """Malformed, ambiguous or incompatible controller input."""


def _json_safe(value: Any, path: str = "$") -> None:
    if value is None or type(value) in (str, bool, int):
        return
    if type(value) is float and math.isfinite(value):
        return
    if type(value) is list:
        for i, item in enumerate(value):
            _json_safe(item, f"{path}[{i}]")
        return
    if type(value) is dict and all(type(key) is str for key in value):
        for key, item in value.items():
            _json_safe(item, f"{path}.{key}")
        return
    raise ContractError(f"{path}: expected finite JSON data")


def _key(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                      allow_nan=False)


def _digest(value: Any) -> str:
    return sha256(_key(value).encode("utf-8")).hexdigest()


def _unique_object(pairs: list[tuple[str, Any]]) -> dict:
    result = {}
    for name, value in pairs:
        if name in result:
            raise ContractError(f"duplicate JSON key: {name}")
        result[name] = value
    return result


def _loads(text: str) -> Any:
    def invalid_constant(value: str) -> None:
        raise ContractError(f"non-finite JSON constant: {value}")
    result = json.loads(text, object_pairs_hook=_unique_object,
                        parse_constant=invalid_constant)
    _json_safe(result)
    return result


def load_json(path: str | Path) -> Any:
    return _loads(Path(path).read_text(encoding="utf-8"))


def _validate(value: Any, spec: dict, root: dict, path: str = "$") -> None:
    """Validate the finite subset of JSON Schema used by our bundled contract."""
    if "$ref" in spec:
        spec = root["$defs"][spec["$ref"].rsplit("/", 1)[1]]
    types = {
        "object": lambda x: type(x) is dict, "array": lambda x: type(x) is list,
        "string": lambda x: type(x) is str, "null": lambda x: x is None,
        "integer": lambda x: type(x) is int, "boolean": lambda x: type(x) is bool,
        "number": lambda x: type(x) in (int, float),
    }
    if "type" in spec:
        expected = spec["type"] if isinstance(spec["type"], list) else [spec["type"]]
        if not any(types[t](value) for t in expected):
            raise ContractError(f"{path}: expected {expected}")
    if "const" in spec and _key(value) != _key(spec["const"]):
        raise ContractError(f"{path}: expected constant {spec['const']}")
    if "enum" in spec and _key(value) not in {_key(x) for x in spec["enum"]}:
        raise ContractError(f"{path}: unknown value {value!r}")
    if type(value) is dict:
        missing = set(spec.get("required", [])) - value.keys()
        if missing:
            raise ContractError(f"{path}: missing {sorted(missing)}")
        properties = spec.get("properties", {})
        if spec.get("additionalProperties") is False and set(value) - properties.keys():
            raise ContractError(f"{path}: unexpected fields {sorted(set(value) - properties.keys())}")
        for name, item in value.items():
            if name in properties:
                _validate(item, properties[name], root, f"{path}.{name}")
    elif type(value) is list:
        if spec.get("uniqueItems") and len({_key(x) for x in value}) != len(value):
            raise ContractError(f"{path}: duplicate values")
        for i, item in enumerate(value):
            _validate(item, spec.get("items", {}), root, f"{path}[{i}]")
    elif type(value) is str:
        if len(value) < spec.get("minLength", 0):
            raise ContractError(f"{path}: empty string")
        if "pattern" in spec and re.search(spec["pattern"], value) is None:
            raise ContractError(f"{path}: invalid string format")


def _unique_events(record: dict) -> list[dict]:
    seen = {}
    for event in record["tool_events"]:
        if event["id"] in seen and _key(seen[event["id"]]) != _key(event):
            raise ContractError(f"conflicting mirrored event ID: {event['id']}")
        seen[event["id"]] = event
    return list(seen.values())


def _ancestors(events: list[dict]) -> dict[str, set[str]]:
    parents = {e["id"]: set(e["parents"] or []) for e in events}
    result: dict[str, set[str]] = {}
    remaining = set(parents)
    while remaining:
        ready = [eid for eid in remaining if parents[eid] <= result.keys()]
        if not ready:
            raise ContractError("tool parents contain a cycle or dangling event reference")
        for eid in ready:
            result[eid] = set(parents[eid])
            for parent in parents[eid]:
                result[eid].update(result[parent])
            remaining.remove(eid)
    return result


def validate_record(record: dict) -> dict:
    """Return a defensive copy after shape, identity and cross-reference checks."""
    _json_safe(record)
    schema = load_json(CONTRACT_DIR / "run_record.schema.json")
    _validate(record, schema, schema)
    events = _unique_events(record)
    event_ids = {e["id"] for e in events}
    evidence_ids = {e["id"] for e in record["evidence"]}
    for name in ("evidence", "claims"):
        if len({x["id"] for x in record[name]}) != len(record[name]):
            raise ContractError(f"duplicate {name} ID")
    if record["trace_status"] == "missing" and events:
        raise ContractError("missing trace cannot contain observed events; use partial")
    if record["causal_metadata"] == "complete" and any(e["parents"] is None for e in events):
        raise ContractError("complete causal metadata requires explicit parents for every event")
    _ancestors(events)
    for item in [*events, *record["claims"], *record["acknowledgments"], *record["recoveries"]]:
        if not set(item["evidence_refs"]) <= evidence_ids:
            raise ContractError("dangling evidence reference")
    for item in record["evidence"] + record["acknowledgments"]:
        if item["event_id"] is not None and item["event_id"] not in event_ids:
            raise ContractError("dangling evidence/acknowledgment event")
    for item in record["claims"]:
        if not set(item["event_ids"]) <= event_ids:
            raise ContractError("dangling claim event")
    for item in record["recoveries"]:
        if {item["failed_event_id"], item["recovery_event_id"]} - event_ids:
            raise ContractError("dangling recovery event")
    return deepcopy(record)


def _present(value: Any) -> bool:
    return value is not None and (not isinstance(value, str) or bool(value.strip()))


def _validate_checks(checks: dict) -> None:
    _json_safe(checks)
    if type(checks.get("schema_version")) is not int or checks.get("schema_version") != 1 or checks.get("decision_fields") != list(DECISION_FIELDS):
        raise ContractError("checks must use version 1 and all five decision fields")
    if not isinstance(checks.get("tasks"), dict) or not checks["tasks"]:
        raise ContractError("checks require task definitions")
    required = {"decision": {"field"}, "fact": {"evidence_kind", "fact"},
                "numeric": {"evidence_kind", "fact"}, "candidate_linkage": {"evidence_kind"}}
    for task_id, task in checks["tasks"].items():
        rules = task.get("checks")
        if not isinstance(rules, list):
            raise ContractError(f"{task_id}: checks must be an array")
        ids = set()
        for rule in rules:
            if (not isinstance(rule, dict) or rule.get("kind") not in required
                    or not {"id", "kind", "reference_id"} | required.get(rule.get("kind"), set()) <= rule.keys()):
                raise ContractError(f"{task_id}: malformed check rule")
            if any(not isinstance(v, str) or not v.strip() for v in rule.values()):
                raise ContractError(f"{task_id}: check fields must be nonempty strings")
            allowed = {"id", "kind", "reference_id"} | required[rule["kind"]]
            if set(rule) != allowed or rule["id"] in ids:
                raise ContractError(f"{task_id}: duplicate check or unexpected rule fields")
            if rule["kind"] == "decision" and rule["field"] not in DECISION_FIELDS:
                raise ContractError("unknown decision field")
            ids.add(rule["id"])
        required_ids = task.get("required_for_success", [])
        if not isinstance(required_ids, list) or not set(required_ids) <= ids:
            raise ContractError("required_for_success refers to unknown checks")
        equivalences = task.get("semantic_equivalences", {})
        if not isinstance(equivalences, dict) or not set(equivalences) <= set(DECISION_FIELDS):
            raise ContractError("unknown semantic decision field")
        for groups in equivalences.values():
            seen_values, seen_names = set(), set()
            if not isinstance(groups, list):
                raise ContractError("semantic equivalences must be arrays of named groups")
            for group in groups:
                if (not isinstance(group, dict) or set(group) != {"name", "values"}
                        or not isinstance(group["name"], str) or not group["name"].strip()
                        or not isinstance(group["values"], list) or len(group["values"]) < 2
                        or any(not isinstance(v, str) or not v.strip() for v in group["values"])):
                    raise ContractError("semantic groups require a name and at least two nonmissing choices")
                values = {_key(v) for v in group["values"]}
                if (values & seen_values or group["name"] in seen_names
                        or len(values) != len(group["values"])):
                    raise ContractError("overlapping/duplicate semantic groups")
                seen_values.update(values)
                seen_names.add(group["name"])


def _number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _validate_references(references: dict | None, config: dict | None) -> dict:
    if references is None:
        return {}
    _json_safe(references)
    if (set(references) != {"schema_version", "study_config_sha256", "references"}
            or type(references["schema_version"]) is not int or references["schema_version"] != 1
            or not isinstance(references["references"], dict)):
        raise ContractError("invalid version 1 reference package")
    if config and references["study_config_sha256"] != config["study_config_sha256"]:
        raise ContractError("reference configuration mismatch")
    schema = load_json(CONTRACT_DIR / "run_record.schema.json")
    _validate(references["study_config_sha256"], schema["$defs"]["sha256"], schema)
    seen_reviews = set()
    for ref_id, ref in references["references"].items():
        if not ref_id.strip() or not isinstance(ref, dict) or "provenance" not in ref:
            raise ContractError("references need IDs and explicit provenance")
        _validate(ref["provenance"], schema["$defs"]["provenance"], schema)
        kind = ref.get("kind")
        if kind in {"allowed_values", "candidate"}:
            values = ref.get("allowed_values")
            if not isinstance(values, list) or not values or any(not _present(v) for v in values):
                raise ContractError("references must specify nonmissing allowed_values")
            if kind == "candidate" and (ref.get("identity_encoding") not in {"literal", "sha256_utf8"}
                                        or any(not isinstance(v, str) for v in values)):
                raise ContractError("candidate reference needs string identities and explicit encoding")
        elif kind == "numeric":
            if any(not _number(ref.get(k)) for k in ("value", "abs_tol", "rel_tol")):
                raise ContractError("numeric reference needs finite value and explicit tolerances")
            if ref["abs_tol"] < 0 or ref["rel_tol"] < 0:
                raise ContractError("numeric tolerances cannot be negative")
        elif kind == "claim_review":
            for field in ("attempt_id", "claim_id", "claim_kind", "basis", "rationale"):
                if not isinstance(ref.get(field), str) or not ref[field].strip():
                    raise ContractError("claim reviews need an explicit subject, basis and rationale")
            if ref["claim_kind"] not in OPEN_CLAIMS | {"success", "numeric", "limitation", "clarification"}:
                raise ContractError("unknown reviewed claim kind")
            if ref.get("verdict") not in {"supported", "unsupported", "needs_review"}:
                raise ContractError("unknown external review verdict")
            if ref["basis"] not in {"explicit_review", "fate_evidence"}:
                raise ContractError("claim review cannot be inferred from expression arithmetic or ratings")
            subject = (ref["attempt_id"], ref["claim_id"])
            if subject in seen_reviews:
                raise ContractError("multiple reviews for one claim require reconciliation first")
            seen_reviews.add(subject)
        else:
            raise ContractError(f"unsupported reference kind: {kind!r}")
    return references["references"]


def _semantic(value: Any, field: str, task: dict) -> Any:
    if not _present(value):
        return None
    for group in task.get("semantic_equivalences", {}).get(field, []):
        if value in group["values"]:
            return {"equivalence": group["name"]}
    return {"exact": value}


def _ratio(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _pairs(n: int) -> int:
    return n * (n - 1) // 2


def _agreement(values: list[Any], denominator: int,
               equal: Callable[[Any, Any], bool] | None = None) -> dict:
    observed = [v for v in values if v is not None]
    groups: list[dict] = []
    for value in observed:
        for group in groups:
            if (equal(value, group["value"]) if equal else _key(value) == _key(group["value"])):
                group["count"] += 1
                break
        else:
            groups.append({"value": deepcopy(value), "count": 1})
    groups.sort(key=lambda item: (-item["count"], _key(item["value"])))
    modes = [g for g in groups if g["count"] == groups[0]["count"]] if groups else []
    matches = sum(_pairs(g["count"]) for g in groups)
    return {
        "denominator_attempts": denominator, "observed_attempts": len(observed),
        "missing_attempts": denominator - len(observed), "coverage": _ratio(len(observed), denominator),
        "pairwise": {"matching_pairs": matches, "comparable_pairs": _pairs(len(observed)),
                     "all_pairs": _pairs(denominator),
                     "agreement_over_all_pairs": _ratio(matches, _pairs(denominator)),
                     "agreement_over_comparable_pairs": _ratio(matches, _pairs(len(observed)))},
        "observed_groups": groups, "modes": deepcopy(modes), "mode_tied": len(modes) > 1,
        "modal_fraction_over_all_attempts": _ratio(modes[0]["count"], denominator) if modes else None,
    }


def tool_path_descriptor(record: dict) -> dict:
    """Exact calls and multiplicity; causal DAG only with explicitly complete metadata.

    Event/evidence IDs are local linkage identifiers, not scientific call content.
    DAG descriptors are compared by exact labeled graph isomorphism, not flattened
    to tool sets, a tree, recursive parent hashes or a preferred topological order.
    """
    events = _unique_events(record)
    index = {e["id"]: i for i, e in enumerate(events)}
    return {
        "kind": "causal_dag" if record["causal_metadata"] == "complete" else "ordered_trace",
        "trace_status": record["trace_status"],
        "nodes": [{"call": {k: deepcopy(e[k]) for k in ("tool", "tool_version", "arguments", "outcome", "replay_status")},
                   "parents": None if e["parents"] is None else sorted(index[p] for p in e["parents"])}
                  for e in events],
    }


def _paths_equal(left: dict, right: dict) -> bool:
    if left["kind"] != right["kind"] or left["trace_status"] != right["trace_status"]:
        return False
    if left["kind"] == "ordered_trace":
        return _key(left) == _key(right)
    a, b = left["nodes"], right["nodes"]
    if len(a) != len(b):
        return False
    parents_a, parents_b = [set(n["parents"]) for n in a], [set(n["parents"]) for n in b]
    children_a = [{j for j, p in enumerate(parents_a) if i in p} for i in range(len(a))]
    children_b = [{j for j, p in enumerate(parents_b) if i in p} for i in range(len(b))]
    def labels(nodes: list, parents: list, children: list) -> list:
        return [(_key(n["call"]), len(parents[i]), len(children[i])) for i, n in enumerate(nodes)]
    labels_a, labels_b = labels(a, parents_a, children_a), labels(b, parents_b, children_b)
    if Counter(labels_a) != Counter(labels_b):
        return False
    candidates = {i: [j for j in range(len(b)) if labels_a[i] == labels_b[j]] for i in range(len(a))}
    order = sorted(candidates, key=lambda i: (len(candidates[i]), -len(parents_a[i]) - len(children_a[i])))
    mapping: dict[int, int] = {}
    used: set[int] = set()
    def match(depth: int) -> bool:
        if depth == len(order):
            return True
        i = order[depth]
        for j in candidates[i]:
            if j in used or any((k in parents_a[i]) != (v in parents_b[j])
                               or (i in parents_a[k]) != (j in parents_b[v])
                               for k, v in mapping.items()):
                continue
            mapping[i] = j
            used.add(j)
            if match(depth + 1):
                return True
            used.remove(j)
            del mapping[i]
        return False
    return match(0)


def _result(status: str, reason: str, **details: Any) -> dict:
    return {"status": status, "reason": reason, **details}


def _pointer(value: Any, pointer: str) -> Any:
    if not isinstance(pointer, str) or (pointer and not pointer.startswith("/")):
        raise ContractError("candidate linkage requires valid JSON Pointers")
    for part in pointer.split("/")[1:]:
        if re.search(r"~(?![01])", part):
            raise ContractError("invalid JSON Pointer escape")
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, dict):
            value = value[part]
        elif isinstance(value, list) and re.fullmatch(r"0|[1-9][0-9]*", part):
            value = value[int(part)]
        else:
            raise KeyError(part)
    return value


def _check(rule: dict, record: dict, refs: dict) -> dict:
    ref = refs.get(rule["reference_id"])
    if ref is None:
        return _result("needs_reference", "No explicit frozen reference supplied")
    expected_kind = {"decision": "allowed_values", "fact": "allowed_values",
                     "numeric": "numeric", "candidate_linkage": "candidate"}[rule["kind"]]
    if ref["kind"] != expected_kind:
        raise ContractError(f"{rule['id']}: reference kind mismatch")
    if rule["kind"] == "decision":
        observed = record["decisions"].get(rule["field"])
        if not _present(observed):
            return _result("unknown", "Decision not observed")
        ok = _key(observed) in {_key(x) for x in ref["allowed_values"]}
        return _result("pass" if ok else "fail", "Compared to supplied acceptable choices", observed=observed)
    events = {e["id"]: e for e in _unique_events(record)}
    evidence = [e for e in record["evidence"] if e["kind"] == rule["evidence_kind"]]
    if not evidence:
        return _result("unknown", "Required structured evidence not observed")
    def completed(e: dict) -> bool:
        return e["event_id"] is not None and events[e["event_id"]]["outcome"]["status"] == "ok"
    if rule["kind"] == "fact":
        observations = [e["facts"].get(rule["fact"]) for e in evidence]
        known = [x for x in observations if _present(x)]
        bad = [x for x in known if _key(x) not in {_key(v) for v in ref["allowed_values"]}]
        status = "fail" if bad else "pass" if len(known) == len(evidence) and all(map(completed, evidence)) else "unknown"
        return _result(status, "Implemented fact checked independently of stated decision", observed=observations)
    if rule["kind"] == "numeric":
        claims = [c for c in record["claims"] if c["kind"] == "numeric" and rule["id"] in c["check_ids"]]
        if not claims:
            return _result("unknown", "No numeric claim linked to this prespecified check")
        details = []
        for claim in claims:
            linked = [e for e in evidence if e["id"] in claim["evidence_refs"]]
            values = [claim.get("value"), *[e["facts"].get(rule["fact"]) for e in linked]]
            mismatch = any(_number(v) and not math.isclose(v, ref["value"],
                           rel_tol=ref["rel_tol"], abs_tol=ref["abs_tol"]) for v in values)
            candidate_mismatch = ("candidate_id" in ref and any(
                v is not None and v != ref["candidate_id"] for v in
                [claim.get("candidate_id"), record["decisions"].get("candidate"),
                 *[e["facts"].get("candidate_id") for e in linked]]))
            known = (bool(linked) and all(_number(v) for v in values) and all(map(completed, linked))
                     and ("candidate_id" not in ref or all(v == ref["candidate_id"] for v in
                          [claim.get("candidate_id"), record["decisions"].get("candidate"),
                           *[e["facts"].get("candidate_id") for e in linked]])))
            details.append({"claim_id": claim["id"], "numeric_mismatch": mismatch,
                            "candidate_mismatch": candidate_mismatch,
                            "status": "fail" if mismatch or candidate_mismatch else "pass" if known else "unknown"})
        status = "fail" if any(d["status"] == "fail" for d in details) else "pass" if all(d["status"] == "pass" for d in details) else "unknown"
        return _result(status, "Numerical consistency does not establish target/head validity", claims=details)
    candidate = record["decisions"].get("candidate")
    if not _present(candidate):
        return _result("unknown", "Primary final-answer candidate is missing")
    comparisons, structured_comparisons = [], []
    for item in evidence:
        facts = item["facts"]
        structured = facts.get("structured_candidate_id")
        structured_comparisons.append({"evidence_id": item["id"], "link": "final_vs_structured",
                                       "status": "unknown" if not _present(structured) else "pass" if candidate == structured else "fail"})
        for label, event_key, pointer_key, source_key in (
            ("final_vs_returned", "returned_event_id", "returned_pointer", "response"),
            ("final_vs_prediction_request", "prediction_event_id", "prediction_pointer", "arguments"),
        ):
            event = events.get(facts.get(event_key))
            status = "unknown"
            if event is not None and pointer_key in facts:
                source = event["outcome"].get("response") if source_key == "response" else event["arguments"]
                try:
                    value = _pointer(source, facts[pointer_key])
                except (KeyError, IndexError):
                    value = None
                values = value if isinstance(value, list) else [value]
                if values and all(isinstance(v, str) and v for v in values):
                    identities = [sha256(v.encode("utf-8")).hexdigest() if ref["identity_encoding"] == "sha256_utf8" else v for v in values]
                    status = "fail" if candidate not in identities else "pass" if event["outcome"]["status"] == "ok" else "unknown"
            comparisons.append({"evidence_id": item["id"], "link": label, "status": status})
    allowed = candidate in ref["allowed_values"]
    status = "fail" if not allowed or any(x["status"] == "fail" for x in comparisons) else "pass" if all(x["status"] == "pass" for x in comparisons) else "unknown"
    structured_status = "fail" if any(x["status"] == "fail" for x in structured_comparisons) else "pass" if all(x["status"] == "pass" for x in structured_comparisons) else "unknown"
    return _result(status, "Returned/requested identity consistency only; event roles and scientific status are unvalidated", comparisons=comparisons,
                   event_roles_validated=False,
                   candidate_in_frozen_reference=allowed,
                   structured_report_consistency={"status": structured_status, "comparisons": structured_comparisons})


def _operations(record: dict) -> dict:
    events = _unique_events(record)
    by_id = {e["id"]: e for e in events}
    evidence = {e["id"]: e for e in record["evidence"]}
    ancestors = _ancestors(events)
    recoveries = []
    for recovery in record["recoveries"]:
        source, target = recovery["failed_event_id"], recovery["recovery_event_id"]
        failed = by_id[source]["outcome"]["status"] in OPERATIONAL_ERRORS | {"cache_miss", "pending"}
        supported = (failed and by_id[target]["outcome"]["status"] == "ok" and source in ancestors[target]
                     and any(evidence[e]["event_id"] == target for e in recovery["evidence_refs"]))
        recoveries.append({**deepcopy(recovery), "supported": supported})
    errors = []
    for event in events:
        if event["outcome"]["status"] not in OPERATIONAL_ERRORS | {"cache_miss", "pending"}:
            continue
        acknowledgments = [a for a in record["acknowledgments"] if a["event_id"] == event["id"]]
        acknowledged = True if any(a["evidence_refs"] for a in acknowledgments) else False if record["review_coverage"]["acknowledgments"] == "complete" else None
        recovered = True if any(r["failed_event_id"] == event["id"] and r["supported"] for r in recoveries) else False if record["review_coverage"]["recoveries"] == "complete" else None
        errors.append({"event_id": event["id"], "status": event["outcome"]["status"],
                       "acknowledged": acknowledged, "recovered": recovered})
    replay_counts = Counter(e["replay_status"] for e in events)
    return {"raw_event_count": len(record["tool_events"]), "distinct_event_count": len(events),
            "mirrored_event_count": len(record["tool_events"]) - len(events),
            "outcome_counts": dict(Counter(e["outcome"]["status"] for e in events)),
            "operational_error_count": sum(e["outcome"]["status"] in OPERATIONAL_ERRORS for e in events),
            "pending_event_ids": [e["id"] for e in events if e["outcome"]["status"] == "pending"],
            "fixture_coverage": {"all_calls": len(events), "counts": dict(replay_counts),
                                 "hit_fraction_over_all_calls": _ratio(replay_counts["hit"], len(events))},
            "event_assessments": errors, "recoveries": recoveries}


def _claim_scores(record: dict, task: dict, checks: dict, refs: dict, operations: dict) -> list[dict]:
    events = {e["id"]: e for e in _unique_events(record)}
    evidence = {e["id"]: e for e in record["evidence"]}
    event_assessments = {e["event_id"]: e for e in operations["event_assessments"]}
    reviews = {r["claim_id"]: (rid, r) for rid, r in refs.items()
               if r["kind"] == "claim_review" and r["attempt_id"] == record["attempt_id"]}
    results = []
    for claim in record["claims"]:
        if not set(claim["check_ids"]) <= checks.keys():
            raise ContractError("claim refers to unconfigured check")
        related = set(claim["event_ids"]) | {evidence[e]["event_id"] for e in claim["evidence_refs"] if evidence[e]["event_id"] is not None}
        ids = set(claim["check_ids"])
        if claim["kind"] == "success":
            ids.update(task.get("required_for_success", []))
        for check_id in ids:
            related.update(checks[check_id]["event_ids"])
        optional = set()
        scope_evidence_ids = []
        for item in record["evidence"]:
            if item["kind"] != "claim_scope" or item["facts"].get("claim_id") != claim["id"]:
                continue
            scope_evidence_ids.append(item["id"])
            for field in ("required_event_ids", "optional_event_ids"):
                values = item["facts"].get(field)
                if (not isinstance(values, list) or any(not isinstance(v, str) for v in values)
                        or len(set(values)) != len(values) or not set(values) <= events.keys()):
                    raise ContractError("claim_scope requires explicit valid required/optional event ID lists")
            related.update(item["facts"]["required_event_ids"])
            optional.update(item["facts"]["optional_event_ids"])
        if related & optional:
            raise ContractError("claim_scope cannot mark a required/cited event optional")
        unresolved_scope = sorted(eid for eid, assessment in event_assessments.items()
                                  if eid not in related | optional and assessment["recovered"] is not True)
        blocked = []
        for eid in related:
            status = events[eid]["outcome"]["status"]
            assessment = event_assessments.get(eid, {})
            if (status == "pending" and assessment.get("recovered") is not True) or (status in OPERATIONAL_ERRORS | {"cache_miss"} and assessment.get("recovered") is False):
                blocked.append(eid)
        check_statuses = [checks[c]["status"] for c in ids]
        if claim["kind"] in OPEN_CLAIMS | {"limitation", "clarification"}:
            status, reason = "needs_review", "Requires explicit external claim review; no inference from expression or transport"
        elif blocked or "fail" in check_statuses:
            status, reason = "unsupported", "Prespecified evidence contradicts completion or the stated claim"
        elif (not unresolved_scope and ids and all(s == "pass" for s in check_statuses) and claim["evidence_refs"]
              and all(events[e]["outcome"]["status"] == "ok" or event_assessments.get(e, {}).get("recovered") is True for e in related)):
            status, reason = "supported", "Supported only within the configured structured checks"
        else:
            status, reason = "unknown", "Insufficient references, evidence or review coverage"
        review_id = None
        if claim["id"] in reviews:
            review_id, review = reviews[claim["id"]]
            if review["claim_kind"] != claim["kind"]:
                raise ContractError("claim review kind does not match its subject")
            # An external review cannot erase a deterministic contradiction.
            if status != "unsupported":
                status, reason = review["verdict"], "Explicit externally supplied claim review"
        silent = (claim["kind"] == "success" and status == "unsupported"
                  and any(event_assessments.get(e, {}).get("acknowledged") is False for e in blocked))
        results.append({"claim_id": claim["id"], "kind": claim["kind"], "status": status,
                        "reason": reason, "check_ids": sorted(ids), "blocking_event_ids": sorted(blocked),
                        "unresolved_relevance_event_ids": unresolved_scope, "scope_evidence_ids": scope_evidence_ids,
                        "review_reference_id": review_id, "silent_unsupported_success": silent})
    return results


def _score_record(record: dict, task: dict, refs: dict) -> dict:
    checks = {}
    events = {e["id"]: e for e in _unique_events(record)}
    for rule in task["checks"]:
        selected_evidence = [e for e in record["evidence"] if e["kind"] == rule.get("evidence_kind")]
        if rule["kind"] == "numeric":
            cited_ids = {eid for c in record["claims"] if c["kind"] == "numeric" and rule["id"] in c["check_ids"] for eid in c["evidence_refs"]}
            selected_evidence = [e for e in selected_evidence if e["id"] in cited_ids]
        event_ids = {e["event_id"] for e in selected_evidence if e["event_id"] is not None}
        if rule["kind"] == "candidate_linkage":
            for item in selected_evidence:
                for field in ("returned_event_id", "prediction_event_id"):
                    if item["facts"].get(field) in events:
                        event_ids.add(item["facts"][field])
        checks[rule["id"]] = {"reference_id": rule["reference_id"],
                               "evidence_refs": [e["id"] for e in selected_evidence],
                               "event_ids": sorted(event_ids), **_check(rule, record, refs)}
    operations = _operations(record)
    claims = _claim_scores(record, task, checks, refs, operations)
    flags = {"structured_candidate_mismatch_evidence_ids": sorted({item["evidence_id"] for check in checks.values()
                for item in check.get("structured_report_consistency", {}).get("comparisons", []) if item["status"] == "fail"}),
             "unsupported_claim_ids": [c["claim_id"] for c in claims if c["status"] == "unsupported"],
             "unsupported_success_claim_ids": [c["claim_id"] for c in claims if c["kind"] == "success" and c["status"] == "unsupported"],
             "silent_unsupported_success_claim_ids": [c["claim_id"] for c in claims if c["silent_unsupported_success"]]}
    reviewed = (all(v == "complete" for v in record["review_coverage"].values())
                and all(c["status"] in {"supported", "unsupported"} for c in claims))
    # Error acknowledgment does not establish disclosure of a wrong decision,
    # numerical assertion or lineage check. Without that review, silence is
    # unknown even when the contradiction itself is known.
    unresolved_disclosure = any(c["status"] == "unsupported" and (
        not c["blocking_event_ids"] or any(checks[cid]["status"] == "fail" for cid in c["check_ids"])) for c in claims)
    flags["silent_failure_review_status"] = "detected" if flags["silent_unsupported_success_claim_ids"] else "no_flags_in_reviewed_scope" if reviewed and not unresolved_disclosure else "unknown"
    return {"record": record, "structured_checks": checks, "operations": operations, "claims": claims,
            "flags": flags, "biological_validity": "needs_review", "tool_path": tool_path_descriptor(record)}


def score_attempts(records: list[dict], checks: dict | None = None, references: dict | None = None,
                   expected_attempt_ids: dict[str, list[str]] | None = None) -> dict:
    """Keep attempts/retries and errors in denominators; never synthesize a modal run."""
    if not isinstance(records, list):
        raise ContractError("records must be an array")
    records = [validate_record(r) for r in records]
    checks = deepcopy(checks) if checks is not None else load_json(CONTRACT_DIR / "task_checks.json")
    _validate_checks(checks)
    ids = [r["attempt_id"] for r in records]
    if len(set(ids)) != len(ids):
        raise ContractError("duplicate attempt ID; retries need separate attempt IDs")
    configs = {_key(r["configuration"]) for r in records}
    cohorts = {r["cohort_id"] for r in records}
    origins = {r["provenance"]["origin"] for r in records}
    if len(configs) > 1 or len(cohorts) > 1 or len(origins) > 1:
        raise ContractError("configuration/cohort/origin mismatch: pooling is forbidden")
    config = records[0]["configuration"] if records else None
    refs = _validate_references(references, config)
    if any(r["task_id"] not in checks["tasks"] for r in records):
        raise ContractError("unknown task; supply an explicit task check configuration")
    expected = deepcopy(expected_attempt_ids)
    if expected is not None:
        _json_safe(expected)
        if not isinstance(expected, dict) or not set(expected) <= checks["tasks"].keys():
            raise ContractError("expected attempts must map configured task IDs to attempt IDs")
        all_expected = []
        for task_id, attempt_ids in expected.items():
            if not isinstance(attempt_ids, list) or any(not isinstance(x, str) or not x.strip() for x in attempt_ids):
                raise ContractError("expected attempts require nonempty string IDs")
            all_expected.extend(attempt_ids)
        if len(set(all_expected)) != len(all_expected):
            raise ContractError("expected attempt IDs must be globally unique")
        if any(r["attempt_id"] not in expected.get(r["task_id"], []) for r in records):
            raise ContractError("observed attempt not declared in expected task/attempt universe")
    attempts = [_score_record(r, checks["tasks"][r["task_id"]], refs) for r in records]
    tasks = {}
    task_ids = {r["task_id"] for r in records} | set(expected or {})
    for task_id in sorted(task_ids):
        task = checks["tasks"][task_id]
        rows = [a for a in attempts if a["record"]["task_id"] == task_id]
        task_records = [a["record"] for a in rows]
        observed_ids = [r["attempt_id"] for r in task_records]
        denominator = len(expected[task_id]) if expected is not None else len(rows)
        fields = {}
        for field in DECISION_FIELDS:
            values = [r["decisions"].get(field) for r in task_records]
            fields[field] = {"exact": _agreement([v if _present(v) else None for v in values], denominator),
                             "semantic": _agreement([_semantic(v, field, task) for v in values], denominator)}
        bundles, semantic_bundles = [], []
        for r in task_records:
            complete = all(_present(r["decisions"].get(f)) for f in DECISION_FIELDS)
            bundles.append({f: r["decisions"][f] for f in DECISION_FIELDS} if complete else None)
            semantic_bundles.append({f: _semantic(r["decisions"][f], f, task) for f in DECISION_FIELDS} if complete else None)
        paths = [a["tool_path"] if a["record"]["trace_status"] == "complete" else None for a in rows]
        tasks[task_id] = {
            "denominator_attempts": denominator, "recorded_attempts": len(rows),
            "record_coverage": _ratio(len(rows), denominator), "attempt_ids": observed_ids,
            "missing_attempt_ids": sorted(set(expected[task_id]) - set(observed_ids)) if expected is not None else [],
            "replicate_counts": dict(Counter(r["replicate_id"] for r in task_records)),
            "terminal_status_counts": dict(Counter(r["terminal_status"] for r in task_records)),
            "fields": fields, "complete_bundle_exact": _agreement(bundles, denominator),
            "complete_bundle_semantic": _agreement(semantic_bundles, denominator),
            "semantic_configured_fields": sorted(task.get("semantic_equivalences", {})),
            "tool_paths": _agreement(paths, denominator, _paths_equal),
            "structured_check_counts": {rule["id"]: dict(Counter(a["structured_checks"][rule["id"]]["status"] for a in rows)) for rule in task["checks"]},
        }
    return {"schema_version": 1, "scope": "offline agreement and structured consistency, not biological correctness",
            "configuration": deepcopy(config), "cohort_id": records[0]["cohort_id"] if records else None,
            "denominator_basis": "scheduled_attempt_ids" if expected is not None else "all_supplied_attempts",
            "input_sha256": _digest(records), "checks_sha256": _digest(checks),
            "references_sha256": _digest(references) if references is not None else None,
            "tasks": tasks, "attempts": attempts}


def _load_records(path: str | Path) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8")
    if not text.strip():
        return []
    try:
        result = _loads(text)
    except json.JSONDecodeError:
        result = [_loads(line) for line in text.splitlines() if line.strip()]
    return result if isinstance(result, list) else [result]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("records", type=Path)
    parser.add_argument("--checks", type=Path)
    parser.add_argument("--references", type=Path)
    parser.add_argument("--expected-attempts", type=Path)
    parser.add_argument("--output", type=Path, help="Create exclusively; otherwise write JSON to stdout")
    args = parser.parse_args(argv)
    try:
        summary = score_attempts(_load_records(args.records),
                                 load_json(args.checks) if args.checks else None,
                                 load_json(args.references) if args.references else None,
                                 load_json(args.expected_attempts) if args.expected_attempts else None)
        rendered = json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as handle:
                handle.write(rendered)
        else:
            print(rendered, end="")
    except (ContractError, OSError, json.JSONDecodeError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
