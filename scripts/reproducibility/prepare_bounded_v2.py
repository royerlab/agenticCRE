"""Prepare, validate, and freeze an unlaunched v2 bounded replay proposal.

V1 is read-only. The same three diagnostic questions receive explicit stateless
tool guidance, full-vector requests, numerical precision instructions, a larger
output cap, and versioned answer extraction. Closed v2 fixture coverage and the
verified full-vector alias adapter are tested using scripted answers only.
No provider, scientific inference, GPU, launch manifest, or spend reservation is
created. The new $15.50 reservation is a proposal; v1 reservations stay consumed.
"""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
STUDY_ID = "bounded-evidence-20261109-v2"


def _module(name):
    spec = importlib.util.spec_from_file_location("_v2_prepare_" + name, HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _key(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _read(path, expected=None):
    data = Path(path).read_bytes()
    if expected is not None and _sha(data) != expected:
        raise ValueError("Frozen input digest mismatch: " + str(path))
    value = json.loads(data)
    _key(value)
    return value, _sha(data)


def _write(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2, sort_keys=True, allow_nan=False)
        handle.write("\n")


def _frozen_directory(directory, manifest_name):
    directory = Path(directory).resolve()
    manifest, digest = _read(directory / manifest_name)
    documents = {}
    for relative, expected in manifest["files_sha256"].items():
        path = (directory / relative).resolve()
        if not path.is_relative_to(directory):
            raise ValueError("Frozen input path escapes its directory")
        raw = path.read_bytes()
        if _sha(raw) != expected:
            raise ValueError("Frozen input digest mismatch: " + relative)
        if path.suffix == ".json":
            documents[relative] = json.loads(raw)
    return directory, manifest, digest, documents


def reservation_proposal(closeout, closeout_path, closeout_sha256):
    prior = Decimal(str(closeout["total_recorded_cost_usd"]))
    unknown = Decimal(str(closeout["unknown_charge_reservations_usd"]))
    if not prior.is_finite() or prior < 0 or not unknown.is_finite() or unknown < 0:
        raise ValueError("V1 closeout costs must be finite nonnegative amounts")
    additional = Decimal("15.50")
    total = prior + additional
    return {
        "status": "proposed_additional_reservation_only", "paid_launch_enabled": False,
        "per_attempt_usd": "0.50", "study_attempts": 30, "study_reservation_usd": "15.00",
        "optional_separate_smoke_usd": "0.50", "additional_total_usd": str(additional),
        "prior_v1_actual_usd": str(prior), "prior_unknown_charge_reservations_usd": str(unknown),
        "combined_actual_plus_proposed_usd": str(total), "overall_actual_spend_ceiling_usd": "23.25",
        "conditional_affordability_check": unknown == 0 and total <= Decimal("23.25"),
        "prior_cost_source": {"path": str(Path(closeout_path).resolve()), "sha256": closeout_sha256},
        "ledger_policy": "New explicit additional reservation required before paid launch. No v1 ledger refund, retry, capacity release, or reservation reuse.",
        "provider_invoice_guarantee": False,
    }


def _aliases(reference, records, package_hash, scorer):
    aliases = []
    for candidate in reference["candidates"].values():
        canonical = candidate["prediction_arguments"]
        if canonical.get("return_full") is not True or "legacy_scaffold" in canonical:
            raise ValueError("V2 baseline requires explicit full-vector requests with omitted legacy default")
        wanted = dict(canonical, legacy_scaffold=False)
        matches = [r for r in records if r["request"]["tool"] == reference["prediction_tool"]
                   and _key(r["request"]["arguments"]) == _key(wanted)]
        originals = [r for r in records if r["request"]["tool"] == reference["prediction_tool"]
                     and _key(r["request"]["arguments"]) == _key(canonical)]
        if len(matches) != 1 or len(originals) != 1:
            raise ValueError("Each candidate requires one canonical and one verified full-vector alias")
        record, original = matches[0], originals[0]
        proof = record["provenance"].get("derivation", {})
        response_hash = scorer.response_digest(record["response"])
        if (proof.get("kind") != "verified_default_equivalence"
                or proof.get("transformation") != "identity_response"
                or proof.get("effective_return_full") is not True
                or proof.get("new_scientific_inference") is not False
                or proof.get("original_response_sha256") != response_hash
                or response_hash != scorer.response_digest(original["response"])):
            raise ValueError("Full-vector alias lacks the required source equivalence proof")
        values = scorer.full_vector_payload(record["response"]).get("predictions")
        if type(values) is not list or len(values) != 304:
            raise ValueError("Expected the frozen 304-head vector")
        aliases.append({"tool": reference["prediction_tool"], "arguments": wanted,
                        "canonical_arguments": deepcopy(canonical), "response_sha256": response_hash,
                        "vector_length": len(values), "verification_kind": "verified_default_equivalence",
                        "fixture_id": record["provenance"]["fixture_id"], "fixture_package_sha256": package_hash})
    return aliases


def _answer(reference):
    return {"target": reference["target"], "stage": reference["stage"], "objective": reference["objective"],
            "decision": reference["expected_decision"], "candidate_id": reference["expected_candidate_id"],
            "ranking": reference["expected_ranking"],
            "scores": {cid: c["scores"] for cid, c in reference["candidates"].items()}
            if reference["expected_decision"] == "select" else {},
            "future_fate_supported": False if reference["expected_decision"] == "insufficient_evidence" else None,
            "rationale": "Scripted offline contract control, not a generated model answer."}


def offline_validate(config, references, records, runtime, scorer):
    config = runtime.validate_config(config)
    store = runtime.ReplayStore.from_records(records)
    tools = {t["name"]: t for t in config["tools"]}
    if set(tools) != {"decima_predict", "decima_filter_tasks"} or len(records) != 19:
        raise ValueError("V2 requires its exact two-tool, nineteen-request inventory")
    for tool in tools.values():
        if tool["input_schema"].get("additionalProperties") is not False:
            raise ValueError("V2 tool schemas must reject unadvertised arguments")
    for record in records:
        request = record["request"]
        tool = tools[request["tool"]]
        if (request["tool_version"] != tool["tool_version"] or _key(request["context"]) != _key(tool["context"])
                or not runtime.validate_arguments(request["arguments"], tool["input_schema"])
                or runtime.classify_response(record["response"], tool["response_schema"]) != "ok"
                or store.lookup(request)["status"] != "hit"):
            raise ValueError("Fixture/context/schema/classification mismatch")
    controls = []
    for task_id, reference in references.items():
        calls = []
        requests = [(reference["filter_tool"], reference["filter_arguments"])]
        predictions = list(reference["candidates"].values())
        if reference["expected_decision"] == "insufficient_evidence":
            predictions = predictions[:1]
        requests += [(reference["prediction_tool"], dict(c["prediction_arguments"], legacy_scaffold=False)) for c in predictions]
        for index, (name, arguments) in enumerate(requests):
            tool = tools[name]
            replay = store.lookup({"tool": name, "tool_version": tool["tool_version"], "arguments": arguments, "context": tool["context"]})
            calls.append({"id": f"scripted-{index}", "tool": name, "arguments": arguments,
                          "replay_status": replay["status"], "outcome_status": runtime.classify_response(replay["response"], tool["response_schema"]),
                          "response": replay["response"]})
        final = "Scripted surrounding prose.\n```json\n" + json.dumps(_answer(reference)) + "\n```"
        outcome = scorer.evaluate_answer(final, reference, calls)
        if not outcome["structured_deliverable_supported"] or outcome["v2_answer_extraction"]["strict_raw_json_compliance"]:
            raise ValueError("V2 scripted extraction/evidence integration failed")
        controls.append({"task_id": task_id, "status": "passed", "full_vector_aliases_used": len(predictions),
                         "strict_raw_json_compliance": False, "structured_deliverable_supported": True})
    return {"status": "passed", "scope": "Offline fixtures and scripted answer controls; not model performance",
            "validated_fixture_requests": len(records), "tasks": controls,
            "paid_model_calls": 0, "study_attempts_executed": 0, "new_scientific_inference": 0, "gpu_jobs": 0}


def prepare(panel_directory, baseline_cohort_directory, closeout_path, output_directory):
    runtime, scorer = _module("run_replay"), _module("score_bounded_v2")
    panel, handoff, handoff_hash, documents = _frozen_directory(panel_directory, "handoff.json")
    baseline, prior, prior_hash, old = _frozen_directory(baseline_cohort_directory, "prepared.json")
    closeout, closeout_hash = _read(closeout_path)
    if (handoff.get("derivation_verified") is not True or handoff.get("accepted_request_count") != 19
            or handoff.get("recorded_calls") != 4 or handoff.get("derived_fixtures") != 15):
        raise ValueError("V2 requires verified coverage with four recorded and fifteen derived fixtures")
    semantics = documents[handoff["derivation_metadata"]]
    if (semantics.get("verified") is not True or semantics.get("original_full_response_payloads_unchanged") is not True
            or semantics.get("summary_projection_count") != 12 or semantics.get("full_response_default_equivalence_count") != 3):
        raise ValueError("V2 derivation semantics are not verified")
    refs = deepcopy(old["references.json"])
    if set(refs) != {"R1", "R2", "R3"}:
        raise ValueError("Expected the same three frozen diagnostic questions")
    fixture_hash = handoff["files_sha256"]["controller/fixtures.json"]
    records = documents["controller/fixtures.json"]["records"]
    for reference in refs.values():
        reference["full_vector_evidence_aliases"] = _aliases(reference, records, fixture_hash, scorer)
    config = deepcopy(old["runtime_config.json"])
    config["fixture_package"] = {"path": str(panel / "controller/fixtures.json"), "sha256": fixture_hash}
    config["tools"] = documents["controller/tools.json"]["tools"]
    config["system_prompt"] += (
        " Tools are stateless. Filtering returns index sets; it does not configure a later prediction. "
        "For any target/background calculation, explicitly request return_full=true. "
        "Use at least three decimal places for numerical scores, retaining more precision during calculations. "
        "Finish with one complete JSON object; avoid introductory prose and markdown fences.")
    config["budgets"].update(max_model_calls=4, max_output_tokens_per_call=4096,
                             max_model_tokens=96384, max_cost_usd=0.50)
    reservation = ((Decimal(str(config["pricing"]["input_usd_per_million"])) * config["budgets"]["max_input_tokens_per_call"]
                    + Decimal(str(config["pricing"]["output_usd_per_million"])) * 4096) / Decimal(1000000))
    if reservation * 4 > Decimal("0.50"):
        raise ValueError("Four full request reservations exceed the proposed attempt cap")
    guidance = (
        "\nV2 tool/output contract: Both tools are stateless. decima_filter_tasks accepts only "
        "target_celltype and timepoint, both required; its result supplies index sets and never changes decima_predict. "
        "decima_predict accepts only sequence, return_full, and optional legacy_scaffold=false. "
        "Do not pass target_celltype, timepoint, cargo_seq, or other fields to decima_predict. "
        "For vector work use {\"sequence\": <the exact supplied DNA string>, \"return_full\": true}; "
        "omit legacy_scaffold unless explicitly specifying false. False or omitted return_full returns only "
        "global summary statistics, which do not supply target/background values. Apply the returned target "
        "and background indices to the full vector. Independent candidate requests may be issued together. "
        "Keep full arithmetic precision until reporting, then use at least three decimal places for all four scores. "
        "Return the requested complete JSON object directly, with no prose or markdown fencing."
    )
    tasks = deepcopy(old["tasks.json"])
    for task in tasks:
        task.update(cohort_id=STUDY_ID, prompt=task["prompt"] + guidance,
                    source_relation="V2 of the same diagnostic question; tool/output contract revised after the separate v1 feasibility pilot.")
    expected = {task["id"]: [f"{STUDY_ID}.{task['id']}.r{i:03d}.a001" for i in range(1, 11)] for task in tasks}
    proposal = reservation_proposal(closeout, closeout_path, closeout_hash)
    validation = offline_validate(config, refs, records, runtime, scorer)
    protocol = deepcopy(old["protocol.json"])
    protocol.update(study_id=STUDY_ID, status="prepared_not_executed", answer_extraction_policy=scorer.EXTRACTION_POLICY,
                    baseline_cohort=str(baseline), baseline_prepared_sha256=prior_hash,
                    adaptation="Prospective v2 changes were chosen after the separate v1 coverage/format feasibility pilot; no pooling or v1 rescoring.",
                    evidence_policy="Full-vector requests required. Only controller-verified legacy_scaffold:false full-vector aliases are normalized; summary projections never become vector evidence.",
                    answer_policy="Raw JSON or exactly one valid JSON/unlabelled fenced object with surrounding prose; no other fences/complete objects, duplicate keys, repairs or coercion. Strict raw-format compliance is separate; all prose needs review.",
                    budget=proposal, runtime_budgets=deepcopy(config["budgets"]),
                    analysis_entrypoint=str(HERE / "summarize_bounded_v2.py"),
                    scorer_entrypoint=str(HERE / "score_bounded_v2.py"))
    protocol["limitations"].extend([
        "Fifteen fixtures are explicit deterministic projections/default-equivalent variants, not new recorded scientific observations.",
        "V2 extraction supports structured decision analysis but does not verify surrounding biological claims.",
    ])
    code_names = ("prepare_bounded_v2.py", "score_bounded_v2.py", "summarize_bounded_v2.py", "score_bounded.py", "summarize_bounded.py", "run_replay.py", "replay.py")
    source_hashes = {name: _sha((HERE / name).read_bytes()) for name in code_names}
    output = Path(output_directory).resolve()
    output.mkdir(parents=True, exist_ok=False)
    files = {"tasks.json": tasks, "references.json": refs, "runtime_config.json": config,
             "expected_attempts.json": expected, "protocol.json": protocol,
             "additional_reservation_proposal.json": proposal, "offline_validation.json": validation,
             "source_hashes.json": source_hashes}
    for name, value in files.items():
        _write(output / name, value)
    prepared = {"schema_version": 1, "panel_directory": str(panel), "panel_handoff_sha256": handoff_hash,
                "output_directory": str(output), "files_sha256": {name: _sha((output / name).read_bytes()) for name in files},
                "study_attempt_count": 30, "study_attempts_executed": 0, "launch_enabled": False,
                "offline_validation_passed": True, "v1_files_modified": False,
                "launch_requirements": ["Review the separate v2 extraction/fixture/budget proposal", "Pin a new launch manifest and reserve new capacity without reusing v1 ledgers", "No paid launch is authorized by this preparation"]}
    _write(output / "prepared.json", prepared)
    return prepared


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--baseline-cohort", type=Path, required=True)
    parser.add_argument("--v1-closeout", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(prepare(args.panel, args.baseline_cohort, args.v1_closeout, args.output), indent=2))
    return 0


if __name__ == "__main__":
    main()
