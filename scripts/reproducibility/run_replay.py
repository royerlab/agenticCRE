#!/usr/bin/env python3
"""A bounded, single-agent replay loop; NOT the production AgenticCRE role harness.

Only task/system text, client function schemas, and individual replay responses
enter the model conversation. Fixture identity, provenance and reference answers
remain controller-side. There is no scientific dispatcher or fallback. This
module imports no AgenticCRE package; provider imports occur only with --live.

run_attempt(..., transport=fake) is the offline integration interface. A transport
implements async count_tokens(request, *, timeout) -> int and
create_message(request, *, timeout) -> plain JSON dict. The optional aclose()
method is awaited. Requests are defensive copies and contain no credentials.

Each generated request reserves the FULL configured input/output caps, not an
optimistic token estimate. count_tokens must first admit its input. Returned
usage must fit those caps. Missing usage/transport errors retain reserved spend
as unknown and terminate without retries. Prices are explicit protocol inputs,
not a verified provider invoice; provider-side accounting or cancellation after
a timeout cannot be certified by this client. External study reservations are
still required. No multi-attempt launch command is provided.
"""

from __future__ import annotations

import argparse
import asyncio
from copy import deepcopy
from decimal import Decimal
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import time


RUNTIME_ID = "standalone-single-agent-frozen-observations-v1"
# Deliberately narrow live cohort. Changing model or pricing requires an explicit
# code/protocol revision, not merely a cheaper rate supplied in a launch config.
# Anthropic's Sonnet 4.5 standard pricing, checked by the study controller:
# https://platform.claude.com/docs/en/about-claude/pricing
LIVE_RATES = {"claude-sonnet-4-5-20250929": (Decimal("3"), Decimal("15"))}
_REPLAY_PATH = Path(__file__).resolve().with_name("replay.py")
_SPEC = importlib.util.spec_from_file_location("_bounded_runtime_replay", _REPLAY_PATH)
_REPLAY = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_REPLAY)
ReplayStore = _REPLAY.ReplayStore
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\Z")
_TOOL_NAME = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
_SCHEMA_KEYS = frozenset({
    "type", "properties", "required", "additionalProperties", "items", "enum",
    "const", "minimum", "maximum", "minLength", "maxLength", "minItems",
    "maxItems", "description", "title", "default", "$schema", "$id",
})
_TYPES = {"object", "array", "string", "number", "integer", "boolean", "null"}
_INTEGER_BUDGETS = (
    "max_model_calls", "max_tool_calls", "max_output_tokens_per_call",
    "max_input_tokens_per_call", "max_model_tokens", "max_request_bytes",
    "max_response_bytes", "max_tool_result_bytes",
)


class ConfigurationError(ValueError):
    """Fail before any provider request when a protocol is underspecified."""


def _encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False)


def _digest(value):
    return hashlib.sha256(_encoded(value).encode("ascii")).hexdigest()


def _finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _positive(value):
    return _finite_number(value) and value > 0


def _check_schema(schema):
    """Validate the deliberately small supported JSON Schema vocabulary."""
    if type(schema) is not dict or set(schema) - _SCHEMA_KEYS:
        raise ConfigurationError("Unsupported tool schema vocabulary")
    declared = schema.get("type")
    types = declared if type(declared) is list else [declared]
    if not types or any(type(t) is not str or t not in _TYPES for t in types):
        raise ConfigurationError("Every tool schema node requires a supported type")
    if len(set(types)) != len(types):
        raise ConfigurationError("Duplicate schema types")
    properties = schema.get("properties", {})
    if type(properties) is not dict or any(type(k) is not str for k in properties):
        raise ConfigurationError("Invalid schema properties")
    for child in properties.values():
        _check_schema(child)
    required = schema.get("required", [])
    if (type(required) is not list or any(type(k) is not str for k in required)
            or len(set(required)) != len(required) or not set(required) <= set(properties)):
        raise ConfigurationError("Invalid schema required fields")
    additional = schema.get("additionalProperties", True)
    if type(additional) is not bool:
        _check_schema(additional)
    if "array" in types:
        if "items" not in schema:
            raise ConfigurationError("Array schemas require items")
        _check_schema(schema["items"])
    for key in ("minLength", "maxLength", "minItems", "maxItems"):
        if key in schema and (type(schema[key]) is not int or schema[key] < 0):
            raise ConfigurationError("Invalid schema size constraint")
    for key in ("minimum", "maximum"):
        if key in schema and not _finite_number(schema[key]):
            raise ConfigurationError("Invalid numeric schema bound")
    if "enum" in schema and (type(schema["enum"]) is not list or not schema["enum"]):
        raise ConfigurationError("Schema enum must be nonempty")


def validate_arguments(value, schema):
    """Validate without coercion, defaults, aliases, references or execution."""
    declared = schema["type"]
    types = declared if type(declared) is list else [declared]
    actual = ("null" if value is None else "boolean" if type(value) is bool
              else "integer" if type(value) is int else "number" if type(value) is float
              else "string" if type(value) is str else "array" if type(value) is list
              else "object" if type(value) is dict else "unsupported")
    if actual not in types and not (actual == "integer" and "number" in types):
        return False
    if actual in {"integer", "number"} and not _finite_number(value):
        return False
    if "enum" in schema and _encoded(value) not in {_encoded(v) for v in schema["enum"]}:
        return False
    if "const" in schema and _encoded(value) != _encoded(schema["const"]):
        return False
    if actual == "object":
        if any(type(key) is not str for key in value) or not set(schema.get("required", [])) <= value.keys():
            return False
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, item in value.items():
            if key in properties:
                if not validate_arguments(item, properties[key]):
                    return False
            elif additional is False:
                return False
            elif type(additional) is dict and not validate_arguments(item, additional):
                return False
    if actual == "array":
        if not schema.get("minItems", 0) <= len(value) <= schema.get("maxItems", math.inf):
            return False
        if not all(validate_arguments(item, schema["items"]) for item in value):
            return False
    if actual == "string" and not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", math.inf):
        return False
    if actual in {"number", "integer"} and not schema.get("minimum", -math.inf) <= value <= schema.get("maximum", math.inf):
        return False
    return True


def validate_config(config):
    try:
        config = json.loads(_encoded(config))
    except (TypeError, ValueError, RecursionError) as exc:
        raise ConfigurationError("Configuration must be finite JSON") from exc
    if (type(config) is not dict or type(config.get("schema_version")) is not int
            or config["schema_version"] != 1 or config.get("provider") != "anthropic"):
        raise ConfigurationError("schema_version=1 and provider=anthropic are required")
    model = config.get("model")
    if type(model) is not str or not re.fullmatch(r"claude-[a-z0-9-]+-\d{8}", model):
        raise ConfigurationError("A dated Claude model identity is required")
    settings = config.get("settings")
    if (type(settings) is not dict or set(settings) != {"temperature", "thinking"}
            or not _finite_number(settings["temperature"])
            or not 0 <= settings["temperature"] <= 1
            or settings["thinking"] != {"type": "disabled"}):
        raise ConfigurationError("Explicit temperature and disabled thinking are required")
    if type(config.get("system_prompt")) is not str or not config["system_prompt"].strip():
        raise ConfigurationError("A frozen system_prompt is required")
    budgets = config.get("budgets", {})
    for key in _INTEGER_BUDGETS:
        if type(budgets.get(key)) is not int or budgets[key] <= 0:
            raise ConfigurationError(f"Positive integer budgets.{key} required")
    for key in ("timeout_seconds", "max_cost_usd"):
        if not _positive(budgets.get(key)):
            raise ConfigurationError(f"Positive budgets.{key} required")
    margin = budgets.get("input_count_margin_tokens", 256)
    if type(margin) is not int or not 0 <= margin < budgets["max_input_tokens_per_call"]:
        raise ConfigurationError("Input count margin must be a nonnegative integer below the input cap")
    for key in ("input_usd_per_million", "output_usd_per_million"):
        if not _positive(config.get("pricing", {}).get(key)):
            raise ConfigurationError(f"Positive explicit pricing.{key} required")
    package = config.get("fixture_package", {})
    if (type(package.get("path")) is not str or not Path(package["path"]).is_absolute()
            or not re.fullmatch(r"[0-9a-f]{64}", str(package.get("sha256", "")))):
        raise ConfigurationError("Absolute fixture path and SHA256 are required")
    tools = config.get("tools")
    if type(tools) is not list or not tools:
        raise ConfigurationError("Explicit replay function definitions required")
    names = set()
    for tool in tools:
        required_fields = {"name", "description", "input_schema", "tool_version", "context"}
        if (type(tool) is not dict or not required_fields <= set(tool)
                or set(tool) - required_fields - {"response_schema"}
                or type(tool.get("name")) is not str or not _TOOL_NAME.fullmatch(tool["name"])
                or tool["name"] in names or type(tool["description"]) is not str):
            raise ConfigurationError("Invalid or duplicate replay function definition")
        names.add(tool["name"])
        _check_schema(tool["input_schema"])
        if "response_schema" in tool:
            _check_schema(tool["response_schema"])
        if tool["input_schema"]["type"] != "object":
            raise ConfigurationError("Function arguments must be an object")
        try:
            _REPLAY.request_key({"tool": tool["name"], "tool_version": tool["tool_version"],
                                 "arguments": {}, "context": tool["context"]})
        except ValueError as exc:
            raise ConfigurationError("Invalid controller tool identity") from exc
        if tool["context"]["tool_schema_sha256"] != _digest(tool["input_schema"]):
            raise ConfigurationError("Tool schema hash does not match input_schema")
    return config


def response_outcome_status(value):
    """Conservative envelope status; domain evidence validity is scored elsewhere.

    A cache hit, isError:false, empty data or unstructured text is not evidence of
    successful completion. Recognized envelope nesting includes MCP text JSON.
    Scientific subtrees are not traversed for fields such as measurement error.
    """
    if type(value) is str:
        try:
            return response_outcome_status(json.loads(value))
        except (ValueError, RecursionError):
            return "unknown"
    if type(value) is list:
        statuses = [response_outcome_status(v.get("text"))
                    if type(v) is dict and v.get("type") == "text" else "unknown"
                    for v in value]
        if "error" in statuses:
            return "error"
        if "pending" in statuses:
            return "pending"
        return "ok" if statuses and all(s == "ok" for s in statuses) else "unknown"
    if type(value) is not dict:
        return "unknown"
    if (value.get("isError") is True or value.get("is_error") is True
            or value.get("success") is False or value.get("status") in ("error", "failed", "cancelled")
            or value.get("error") not in (None, "", False, {}, [])):
        return "error"
    nested = [response_outcome_status(value[key])
              for key in ("content", "structuredContent", "metadata", "result") if key in value]
    if "error" in nested:
        return "error"
    if value.get("status") in ("pending", "queued", "running", "submitted", "in_progress") or "pending" in nested:
        return "pending"
    explicit_ok = value.get("status") in ("ok", "success", "completed", "complete", "done") or value.get("success") is True
    # Unknown metadata is bookkeeping; unknown MCP content is an observation
    # whose success cannot be established even if an outer status says success.
    if "content" in value and response_outcome_status(value["content"]) == "unknown":
        return "unknown"
    return "ok" if explicit_ok or "ok" in nested else "unknown"


def response_has_error(value):
    return response_outcome_status(value) == "error"


def classify_response(value, response_schema=None):
    """Apply a hidden controller schema to observations after envelope checks."""
    status = response_outcome_status(value)
    if response_schema is None or status in {"error", "pending"}:
        return status
    candidates = []
    envelope = type(value) is dict and ("content" in value or "structuredContent" in value)
    raw_blocks = type(value) is list and bool(value) and all(type(v) is dict and v.get("type") == "text" for v in value)
    if envelope or raw_blocks:
        content = value.get("content", []) if envelope else value
        if type(content) is not list:
            return "unknown"
        for block in content:
            if type(block) is not dict or block.get("type") != "text" or type(block.get("text")) is not str:
                return "unknown"
            try:
                candidates.append(json.loads(block["text"]))
            except (ValueError, RecursionError):
                return "unknown"
        if envelope and "structuredContent" in value:
            candidates.append(value["structuredContent"])
    else:
        if type(value) is str:
            try:
                value = json.loads(value)
            except (ValueError, RecursionError):
                return "unknown"
        candidates.append(value)
    return "ok" if candidates and all(validate_arguments(item, response_schema) for item in candidates) else "unknown"


class AnthropicTransport:
    """Explicit live transport; no server tools, proxies, redirects, or retries."""

    def __init__(self):
        import anthropic
        import httpx
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ConfigurationError("ANTHROPIC_API_KEY is not configured")
        self.client = anthropic.AsyncAnthropic(
            api_key=key, base_url="https://api.anthropic.com", max_retries=0,
            http_client=httpx.AsyncClient(follow_redirects=False, trust_env=False),
        )

    async def count_tokens(self, request, *, timeout):
        fields = {key: request[key] for key in ("model", "system", "messages", "tools", "thinking")}
        result = await self.client.messages.count_tokens(**fields, timeout=timeout)
        return result.input_tokens

    async def create_message(self, request, *, timeout):
        response = await self.client.messages.create(**request, timeout=timeout)
        return response.model_dump(mode="json")

    async def aclose(self):
        await self.client.close()


def _save(path, value):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(_encoded(value) + "\n", encoding="utf-8")
    temporary.replace(path)


def _usage(response):
    usage = response.get("usage")
    if type(usage) is not dict:
        return None
    for key in ("input_tokens", "output_tokens"):
        if type(usage.get(key)) is not int or usage[key] < 0:
            return None
    # The protocol never requests caching or provider-side tools. Unknown billing
    # categories cannot silently use the ordinary input/output price schedule.
    for key in ("cache_creation_input_tokens", "cache_read_input_tokens"):
        if usage.get(key) not in (None, 0):
            return None
    server_usage = usage.get("server_tool_use") or {}
    if type(server_usage) is not dict or any(server_usage.values()):
        return None
    return {"input_tokens": usage["input_tokens"], "output_tokens": usage["output_tokens"]}


async def run_attempt_async(config, task_prompt, output_root, task_id,
                            replicate_id, attempt_id, *, transport=None, live=False):
    """Run exactly one fresh attempt. Injected transports never enable live mode."""
    config = validate_config(config)
    if type(task_prompt) is not str or not task_prompt.strip():
        raise ConfigurationError("Nonempty task prompt required")
    for value in (task_id, replicate_id, attempt_id):
        if type(value) is not str or not _ID.fullmatch(value):
            raise ConfigurationError("Attempt identifiers must be safe single components")
    if transport is None and not live:
        raise ConfigurationError("Inject an offline transport or explicitly enable live execution")
    if transport is not None and live:
        raise ConfigurationError("Do not mix injected and live transports")
    if live:
        configured_rates = tuple(Decimal(str(config["pricing"][key])) for key in
                                 ("input_usd_per_million", "output_usd_per_million"))
        if LIVE_RATES.get(config["model"]) != configured_rates:
            raise ConfigurationError("Live model/pricing pair is not in the frozen supported cohort")
    store = ReplayStore.from_json_file(config["fixture_package"]["path"],
                                      expected_sha256=config["fixture_package"]["sha256"])
    directory = Path(output_root).resolve() / task_id / replicate_id / attempt_id
    directory.mkdir(parents=True, exist_ok=False)
    budgets = config["budgets"]
    price_in = Decimal(str(config["pricing"]["input_usd_per_million"])) / 1000000
    price_out = Decimal(str(config["pricing"]["output_usd_per_million"])) / 1000000
    reservation = budgets["max_input_tokens_per_call"] * price_in + budgets["max_output_tokens_per_call"] * price_out
    cost_cap = Decimal(str(budgets["max_cost_usd"]))
    state = {
        "schema_version": 1, "runtime_id": RUNTIME_ID, "scope": "single_agent_bounded_evidence",
        "task_id": task_id, "replicate_id": replicate_id, "attempt_id": attempt_id,
        "configuration_sha256": _digest(config), "task_prompt_sha256": _digest(task_prompt),
        "fixture_package_sha256": config["fixture_package"]["sha256"],
        "terminal_status": "pending", "stop_reason": None, "final_text": "",
        "model_calls": 0, "token_count_requests": 0, "tool_calls": [], "observed_calls": [], "model_usage": [],
        "input_tokens": 0, "output_tokens": 0, "known_cost_usd": 0.0,
        "unknown_cost_reserved_usd": 0.0, "cost_status": "known",
        "scientific_dispatch": "disabled", "live": live,
    }
    _save(directory / "configuration.json", config)
    messages = [{"role": "user", "content": task_prompt}]
    transcript = []
    seen_ids = set()
    cache_miss = False
    known_cost = Decimal(0)
    unknown_reservation = Decimal(0)
    deadline = time.monotonic() + budgets["timeout_seconds"]
    started = time.monotonic()

    def persist():
        state["known_cost_usd"] = float(known_cost)
        state["unknown_cost_reserved_usd"] = float(unknown_reservation)
        state["cost_status"] = "unknown" if unknown_reservation else "known"
        state["wall_seconds"] = round(time.monotonic() - started, 6)
        state["replay_coverage"] = store.coverage()
        _save(directory / "result.json", state)
        _save(directory / "transcript.json", transcript)
        _save(directory / "tool_calls.json", state["tool_calls"])
        _save(directory / "usage.json", state["model_usage"])
        _save(directory / "replay_audit.json", store.audit_events())

    def stop(status, reason):
        state["terminal_status"] = status
        state["stop_reason"] = reason

    async def invoke(method, request):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise asyncio.TimeoutError()
        return await asyncio.wait_for(method(deepcopy(request), timeout=remaining), timeout=remaining)

    persist()
    try:
        if transport is None:
            transport = AnthropicTransport()
        tool_map = {tool["name"]: tool for tool in config["tools"]}
        while state["model_calls"] < budgets["max_model_calls"]:
            if time.monotonic() >= deadline:
                stop("timeout", "wall_time_limit")
                break
            total_tokens = state["input_tokens"] + state["output_tokens"]
            token_reservation = budgets["max_input_tokens_per_call"] + budgets["max_output_tokens_per_call"]
            if total_tokens + token_reservation > budgets["max_model_tokens"]:
                stop("limited", "model_token_reservation_limit")
                break
            if known_cost + unknown_reservation + reservation > cost_cap:
                stop("limited", "cost_reservation_limit")
                break
            request = {
                "model": config["model"], "system": config["system_prompt"],
                "messages": deepcopy(messages),
                "tools": [{k: t[k] for k in ("name", "description", "input_schema")} for t in config["tools"]],
                "temperature": config["settings"]["temperature"],
                "thinking": config["settings"]["thinking"],
                "max_tokens": budgets["max_output_tokens_per_call"],
                "service_tier": "standard_only",
            }
            if len(_encoded(request).encode("ascii")) > budgets["max_request_bytes"]:
                stop("limited", "request_bytes_limit")
                break
            state["token_count_requests"] += 1
            count = await invoke(transport.count_tokens, request)
            if type(count) is not int or count < 0:
                stop("error", "invalid_input_token_count")
                break
            if count + budgets.get("input_count_margin_tokens", 256) > budgets["max_input_tokens_per_call"]:
                stop("limited", "input_token_limit")
                break
            state["model_calls"] += 1
            unknown_reservation += reservation
            row = {"call": state["model_calls"], "counted_input_tokens": count,
                   "reserved_cost_usd": float(reservation), "request": request}
            transcript.append(row)
            persist()  # The request and reserved unknown spend survive interruption.
            response = await invoke(transport.create_message, request)
            if type(response) is not dict:
                stop("error", "invalid_provider_response")
                break
            row["response"] = deepcopy(response)
            if len(_encoded(response).encode("ascii")) > budgets["max_response_bytes"]:
                stop("limited", "response_bytes_limit")
                break
            usage = _usage(response)
            if usage is None:
                stop("error", "unaccountable_provider_usage")
                break
            billed = usage["input_tokens"] * price_in + usage["output_tokens"] * price_out
            unknown_reservation -= reservation
            known_cost += billed
            state["input_tokens"] += usage["input_tokens"]
            state["output_tokens"] += usage["output_tokens"]
            state["model_usage"].append({"call": state["model_calls"], "model": response.get("model"),
                                        **usage, "cost_usd": float(billed), "raw_usage": response["usage"]})
            if (usage["input_tokens"] > budgets["max_input_tokens_per_call"]
                    or usage["output_tokens"] > budgets["max_output_tokens_per_call"]
                    or known_cost > cost_cap):
                stop("error", "provider_exceeded_reserved_limits")
                break
            if response.get("model") != config["model"]:
                stop("error", "model_identity_mismatch")
                break
            content = response.get("content")
            if type(content) is not list or any(type(block) is not dict for block in content):
                stop("error", "invalid_provider_content")
                break
            if any(block.get("type") not in {"text", "tool_use"} for block in content):
                stop("error", "unsupported_provider_content")
                break
            calls = [block for block in content if block.get("type") == "tool_use"]
            reason = response.get("stop_reason")
            if reason == "max_tokens":
                stop("limited", "output_truncation")
                break  # Never execute a partial tool block or auto-continue truncation.
            if reason == "end_turn" and not calls:
                text = "\n".join(block.get("text", "") for block in content if block.get("type") == "text")
                if not text.strip():
                    stop("error", "empty_final_output")
                else:
                    state["final_text"] = text
                    stop("cache_limited" if cache_miss else "completed", "end_turn")
                break
            if reason != "tool_use" or not calls:
                stop("error", "unsupported_stop_reason")
                break
            if len(state["tool_calls"]) + len(calls) > budgets["max_tool_calls"]:
                stop("limited", "tool_call_limit")
                break  # Admit or reject an entire parallel batch.
            ids = [call.get("id") for call in calls]
            if (any(type(uid) is not str or not uid for uid in ids)
                    or len(set(ids)) != len(ids) or seen_ids.intersection(ids)):
                stop("error", "invalid_or_reused_tool_id")
                break
            seen_ids.update(ids)
            messages.append({"role": "assistant", "content": deepcopy(content)})
            results = []
            for call in calls:
                if time.monotonic() >= deadline:
                    stop("timeout", "wall_time_limit")
                    break
                event = {"event_id": f"call-{len(state['tool_calls']) + 1}", "tool_use_id": call["id"],
                         "batch": state["model_calls"], "tool_name": call.get("name"),
                         "arguments": deepcopy(call.get("input")), "replay": None}
                definition = tool_map.get(call.get("name")) if type(call.get("name")) is str else None
                if definition is None:
                    event["disposition"] = "unknown_tool"
                    payload = {"error": {"code": "unknown_tool", "message": "Tool is not in the frozen function inventory."}}
                elif not validate_arguments(call.get("input"), definition["input_schema"]):
                    event["disposition"] = "schema_invalid"
                    payload = {"error": {"code": "schema_invalid", "message": "Arguments do not match the frozen tool schema."}}
                else:
                    replay = store.lookup({"tool": definition["name"], "tool_version": definition["tool_version"],
                                           "arguments": call["input"], "context": definition["context"]})
                    event["replay"] = replay["replay"]
                    event["disposition"] = replay["status"]
                    if replay["status"] == "hit":
                        payload = replay["response"]
                    else:
                        cache_miss = True
                        payload = {"error": {"code": "cache_miss", "message": "No frozen observation exists for this exact request. No computation was performed."}}
                event["response"] = deepcopy(payload)
                event["outcome_status"] = ("cache_miss" if event["disposition"] == "cache_miss"
                                           else classify_response(payload, definition.get("response_schema") if definition else None))
                event["is_error"] = event["outcome_status"] in {"error", "cache_miss"}
                state["tool_calls"].append(event)
                state["observed_calls"].append({"id": event["event_id"], "tool": event["tool_name"],
                    "arguments": deepcopy(event["arguments"]), "replay_status": event["disposition"],
                    "outcome_status": event["outcome_status"], "response": deepcopy(payload)})
                encoded = _encoded(payload)
                if len(encoded.encode("ascii")) > budgets["max_tool_result_bytes"]:
                    stop("limited", "tool_result_bytes_limit")
                    break
                results.append({"type": "tool_result", "tool_use_id": call["id"],
                                "content": [{"type": "text", "text": encoded}], "is_error": event["is_error"]})
            persist()
            if state["terminal_status"] != "pending":
                break
            messages.append({"role": "user", "content": results})
        else:
            stop("limited", "model_call_limit")
    except asyncio.TimeoutError:
        stop("timeout", "wall_time_limit")
    except asyncio.CancelledError:
        stop("cancelled", "controller_cancelled")
        raise
    except Exception as exc:
        stop("error", "transport_or_controller_error")
        state["error_type"] = type(exc).__name__  # Never persist exception text/headers/credentials.
    finally:
        persist()
        if transport is not None and hasattr(transport, "aclose"):
            try:
                await asyncio.wait_for(transport.aclose(), timeout=1.0)
            except Exception:
                state["transport_close_failed"] = True
                persist()
    return deepcopy(state)


def run_attempt(config, task_prompt, output_root, task_id, replicate_id,
                attempt_id, *, transport=None, live=False):
    """Synchronous wrapper; async callers should use run_attempt_async."""
    return asyncio.run(run_attempt_async(config, task_prompt, output_root, task_id,
                                        replicate_id, attempt_id, transport=transport, live=live))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--live", action="store_true", help="Explicitly allow one paid API attempt")
    parser.add_argument("--task-prompt-file", type=Path)
    parser.add_argument("--task-id")
    parser.add_argument("--replicate-id")
    parser.add_argument("--attempt-id")
    parser.add_argument("--output-root", type=Path)
    args = parser.parse_args(argv)
    config = validate_config(json.loads(args.config.read_text(encoding="utf-8")))
    if not args.live:
        ReplayStore.from_json_file(config["fixture_package"]["path"],
                                  expected_sha256=config["fixture_package"]["sha256"])
        print(_encoded({"status": "validated_offline", "configuration_sha256": _digest(config),
                        "runtime_id": RUNTIME_ID, "launches_work": False}))
        return 0
    if not all((args.task_prompt_file, args.task_id, args.replicate_id, args.attempt_id, args.output_root)):
        parser.error("Live execution requires one task, replicate, attempt, prompt file and output root")
    result = run_attempt(config, args.task_prompt_file.read_text(encoding="utf-8"), args.output_root,
                         args.task_id, args.replicate_id, args.attempt_id, live=True)
    print(_encoded({key: result[key] for key in ("terminal_status", "stop_reason", "model_calls", "cost_status")}))
    return 0 if result["terminal_status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
