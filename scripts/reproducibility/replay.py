"""Controller-side, exact-request replay of frozen JSON tool observations.

This module uses only the standard library and has no backend, dispatcher, or
fallback. It measures fixture coverage, not scientific validity or tool success.
In particular, a ``hit`` can contain an empty result or a nested MCP error.

Requests contain exactly ``tool``, ``tool_version``, ``arguments`` (an object),
and ``context`` (an object). All six CONTEXT_FIELDS are mandatory; checkpoint,
construct, head map, and data version may be explicitly null when inapplicable.
Identity strings are opaque, nonblank strings supplied by the controller; their
scientific meaning is not inferred or verified here. Additional context fields
participate in identity. No defaults, tool aliases, sequence normalization, or
head/stage substitutions are applied. Object key order is immaterial; array
order, absent/null, strings, and JSON numeric types remain distinct.

``request_key(request)`` is SHA-256 of REQUEST_KEY_ALGORITHM + a newline + the
canonical JSON (ASCII escapes, sorted object keys, compact separators, finite
numbers). This is a versioned Python JSON convention, not RFC 8785. It preserves
the distinction between 1, 1.0, true, and "1", and between -0.0 and 0.0.

``ReplayStore.from_records(records)`` accepts records of the following form::

    {"schema_version": 1, "request": request, "response": mcp_json_payload,
     "provenance": {"fixture_id": "synthetic-control-1", "origin": "synthetic",
                    "source_sha256": "<64 lowercase hexadecimal characters>",
                    "source_reference": "synthetic:test-case-1"}}

``origin`` must be ``synthetic`` or ``recorded``. Additional provenance fields
are preserved as inert JSON. Source references and archived paths are never
opened; source_sha256 is a recorded attribution, not independent authentication.
Conflicting responses OR provenance for the same key are rejected. Fully
identical records are idempotent. Fixture IDs must identify one record uniquely.

``ReplayStore.from_json_file(absolute_controller_path, expected_sha256=...)``
reads only the explicitly supplied JSON package, with exactly ``schema_version``
and ``records`` fields. The expected digest, if supplied, binds the raw file
bytes. There is no directory scanning, reference resolution, or data execution.

``store.lookup(request)`` returns ``status``, untouched ``response``, ``error``,
and separate ``replay`` metadata. Status is hit, cache_miss, or invalid_request;
the latter two have response=null, distinguishable from a hit containing null.
Invalid means malformed replay identity/JSON, not validation against a tool's
scientific argument schema. Unknown tool names or arguments with a well-formed
identity are coverage misses. Every lookup gets a monotonically increasing
event_id, including repeated calls. ``audit_events()`` returns defensive copies
with complete valid requests and response digests; invalid inputs are not
serialized into the audit. ``coverage()`` reports both full-call and valid-call
denominators, with null rates for zero denominators.

Use one store per serialized controller audit stream. Returned data and input
records share no mutable objects with the store. Keep the store, fixtures,
references, grader, and audit metadata outside the agent-readable filesystem,
tools, and context; only the preserved response belongs on a tool response
channel. This utility does not provide or certify SDK/MCP runtime isolation,
same-run stateful report tools, scientific replication, or biological efficacy.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any, Iterable

FIXTURE_SCHEMA_VERSION = 1
REPLAY_SCHEMA_VERSION = 1
REQUEST_KEY_ALGORITHM = "agenticcre-replay-request-v1"
CONTEXT_FIELDS = (
    "tool_schema_sha256",
    "checkpoint_sha256",
    "construct_sha256",
    "head_map_sha256",
    "data_version",
    "defaults_sha256",
)
_NULLABLE_CONTEXT = frozenset(CONTEXT_FIELDS[1:5])


class InvalidRequestError(ValueError):
    """The request cannot identify an exact frozen observation."""


class FixtureValidationError(ValueError):
    """The fixture package is malformed or contains ambiguous observations."""


def _json_copy(value: Any, ancestors: set[int] | None = None) -> Any:
    """Copy only plain JSON types, without invoking conversion/copy hooks."""
    value_type = type(value)
    if value is None or value_type in (str, bool, int):
        return value
    if value_type is float:
        if not math.isfinite(value):
            raise ValueError("JSON numbers must be finite")
        return value
    if value_type not in (dict, list):
        raise ValueError("Only plain JSON types are allowed")
    if ancestors is None:
        ancestors = set()
    if id(value) in ancestors:
        raise ValueError("Circular JSON containers are not allowed")
    ancestors.add(id(value))
    try:
        if value_type is list:
            return [_json_copy(item, ancestors) for item in value]
        if any(type(key) is not str for key in value):
            raise ValueError("JSON object keys must be strings")
        return {key: _json_copy(item, ancestors) for key, item in value.items()}
    finally:
        ancestors.remove(id(value))


def _encode(value: Any) -> str:
    """Encode an already validated JSON snapshot."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _nonblank_string(value: Any, field: str) -> None:
    if type(value) is not str or not value.strip():
        raise ValueError(f"{field} must be a nonblank string")


def _digest_string(value: Any, field: str) -> None:
    if (type(value) is not str or len(value) != 64
            or any(char not in "0123456789abcdef" for char in value)):
        raise ValueError(f"{field} must be a lowercase SHA-256 hex digest")


def _fields(value: Any, required: set[str], name: str, *, extra: bool = False) -> None:
    if type(value) is not dict:
        raise ValueError(f"{name} must be a JSON object")
    missing = required - value.keys()
    if missing:
        raise ValueError(f"{name} missing fields: {', '.join(sorted(missing))}")
    if not extra and value.keys() - required:
        raise ValueError(f"{name} contains unsupported fields")


def _request_json(request: Any) -> str:
    try:
        snapshot = _json_copy(request)
        _fields(snapshot, {"tool", "tool_version", "arguments", "context"}, "request")
        _nonblank_string(snapshot["tool"], "tool")
        _nonblank_string(snapshot["tool_version"], "tool_version")
        if type(snapshot["arguments"]) is not dict:
            raise ValueError("arguments must be a JSON object")
        context = snapshot["context"]
        _fields(context, set(CONTEXT_FIELDS), "context", extra=True)
        for field in CONTEXT_FIELDS:
            if context[field] is None and field in _NULLABLE_CONTEXT:
                continue
            _nonblank_string(context[field], f"context.{field}")
        return _encode(snapshot)
    except (ValueError, RecursionError) as exc:
        raise InvalidRequestError(str(exc)) from exc


def _key(canonical_request: str) -> str:
    return _sha256((REQUEST_KEY_ALGORITHM + "\n" + canonical_request).encode("ascii"))


def request_key(request: Any) -> str:
    """Return the exact request's digest, or raise InvalidRequestError."""
    return _key(_request_json(request))


def _fixture_json(record: Any) -> tuple[str, str]:
    try:
        snapshot = _json_copy(record)
        _fields(snapshot, {"schema_version", "request", "response", "provenance"},
                "fixture record")
        version = snapshot["schema_version"]
        if type(version) is not int or version != FIXTURE_SCHEMA_VERSION:
            raise ValueError("Unsupported fixture schema_version")
        key = request_key(snapshot["request"])
        provenance = snapshot["provenance"]
        _fields(provenance, {"fixture_id", "origin", "source_sha256", "source_reference"},
                "provenance", extra=True)
        _nonblank_string(provenance["fixture_id"], "provenance.fixture_id")
        if provenance["origin"] not in ("synthetic", "recorded"):
            raise ValueError("provenance.origin must be synthetic or recorded")
        _digest_string(provenance["source_sha256"], "provenance.source_sha256")
        _nonblank_string(provenance["source_reference"], "provenance.source_reference")
        return key, _encode(snapshot)
    except (ValueError, RecursionError) as exc:
        raise FixtureValidationError(str(exc)) from exc


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_constant(value: str) -> Any:
    raise ValueError(f"Non-finite JSON constant: {value}")


class ReplayStore:
    """Frozen exact-match observations and a serialized controller audit stream."""

    def __init__(self, records: Iterable[dict[str, Any]] = ()) -> None:
        if isinstance(records, (dict, str, bytes)):
            raise FixtureValidationError("records must be an iterable of fixture objects")
        try:
            iterator = iter(records)
        except TypeError as exc:
            raise FixtureValidationError("records must be an iterable of fixture objects") from exc
        self._records: dict[str, str] = {}
        self._events: list[str] = []
        self._package_sha256: str | None = None
        fixture_ids: dict[str, str] = {}
        for record in iterator:
            key, encoded = _fixture_json(record)
            if key in self._records and self._records[key] != encoded:
                raise FixtureValidationError(f"Conflicting fixture for request key {key}")
            fixture_id = json.loads(encoded)["provenance"]["fixture_id"]
            if fixture_id in fixture_ids and fixture_ids[fixture_id] != key:
                raise FixtureValidationError("fixture_id reused for a different request")
            fixture_ids[fixture_id] = key
            self._records[key] = encoded

    @classmethod
    def from_records(cls, records: Iterable[dict[str, Any]]) -> ReplayStore:
        """Validate and snapshot supplied records; no live callable is accepted."""
        return cls(records)

    @classmethod
    def from_json_file(
        cls, trusted_path: str | Path, *, expected_sha256: str | None = None
    ) -> ReplayStore:
        """Load an explicit absolute controller path; never resolve fixture references.

        File access errors remain OSError. Malformed JSON, conflicts, unsupported
        schemas, and digest mismatches raise FixtureValidationError. A digest
        checks integrity only when the controller supplies a trusted expectation.
        """
        path = Path(trusted_path)
        if not path.is_absolute():
            raise FixtureValidationError("trusted_path must be an explicit absolute path")
        if not path.is_file():
            raise OSError("trusted_path must name a regular JSON file")
        raw = path.read_bytes()
        digest = _sha256(raw)
        try:
            if expected_sha256 is not None:
                _digest_string(expected_sha256, "expected_sha256")
                if digest != expected_sha256:
                    raise ValueError("Fixture package SHA-256 mismatch")
            package = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object,
                                 parse_constant=_reject_constant)
            _fields(package, {"schema_version", "records"}, "fixture package")
            version = package["schema_version"]
            if type(version) is not int or version != FIXTURE_SCHEMA_VERSION:
                raise ValueError("Unsupported fixture package schema_version")
            if type(package["records"]) is not list:
                raise ValueError("fixture package records must be a JSON array")
            store = cls.from_records(package["records"])
        except (ValueError, RecursionError) as exc:
            raise FixtureValidationError(str(exc)) from exc
        store._package_sha256 = digest
        return store

    def lookup(self, request: Any) -> dict[str, Any]:
        """Record one hit/miss/invalid request and return a detached JSON envelope."""
        key = None
        snapshot = None
        record = None
        encoded_record = None
        error = None
        try:
            canonical = _request_json(request)
            key = _key(canonical)
            snapshot = json.loads(canonical)
        except InvalidRequestError as exc:
            status = "invalid_request"
            error = {"code": "invalid_request", "message": str(exc)}
        else:
            encoded_record = self._records.get(key)
            if encoded_record is None:
                status = "cache_miss"
                error = {"code": "fixture_not_found",
                         "message": "No frozen observation for this exact request."}
            else:
                status = "hit"
                record = json.loads(encoded_record)
        response = record["response"] if record is not None else None
        metadata = {
            "schema_version": REPLAY_SCHEMA_VERSION,
            "origin": "frozen_replay",
            "mode": "frozen_observations",
            "event_id": len(self._events) + 1,
            "request_key_algorithm": REQUEST_KEY_ALGORITHM,
            "request_key": key,
            "fixture_schema_version": FIXTURE_SCHEMA_VERSION if record is not None else None,
            "fixture_provenance": record["provenance"] if record is not None else None,
            "fixture_sha256": _sha256(encoded_record.encode("ascii"))
            if encoded_record is not None else None,
            "response_sha256": _sha256(_encode(response).encode("ascii"))
            if record is not None else None,
            "package_sha256": self._package_sha256,
        }
        self._events.append(_encode({"status": status, "request": snapshot,
                                     "replay": metadata, "error": error}))
        return {"status": status, "response": response, "replay": metadata, "error": error}

    def audit_events(self) -> list[dict[str, Any]]:
        """Return independent snapshots of every lookup, in observed call order."""
        return [json.loads(event) for event in self._events]

    def coverage(self) -> dict[str, Any]:
        """Report lookup coverage; rates are null before their denominator is nonzero."""
        events = self.audit_events()
        hits = sum(event["status"] == "hit" for event in events)
        misses = sum(event["status"] == "cache_miss" for event in events)
        invalid = len(events) - hits - misses
        hit_keys = {event["replay"]["request_key"] for event in events
                    if event["status"] == "hit"}
        miss_keys = {event["replay"]["request_key"] for event in events
                     if event["status"] == "cache_miss"}
        return {
            "total_calls": len(events),
            "valid_calls": hits + misses,
            "hits": hits,
            "cache_misses": misses,
            "invalid_requests": invalid,
            "hit_fraction": hits / len(events) if events else None,
            "valid_request_hit_fraction": hits / (hits + misses) if hits + misses else None,
            "fixture_count": len(self._records),
            "fixtures_used": len(hit_keys),
            "unique_valid_requests": len(hit_keys | miss_keys),
            "unique_missed_requests": len(miss_keys),
        }
