"""Offline integration controls using real frozen observations and scripted models.

The final answers and provider usage are synthetic controls. No model/network
requests occur. This verifies configuration, full tool-response transport, hidden
controller fields and the deterministic evaluator, not model performance.
"""

from __future__ import annotations

import argparse
import builtins
import importlib.util
import json
from pathlib import Path


def module(name):
    path = Path(__file__).resolve().with_name(name + ".py")
    spec = importlib.util.spec_from_file_location("_bounded_smoke_" + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ScriptedTransport:
    def __init__(self, config, reference, forbidden_paths):
        self.config = config
        self.reference = reference
        self.forbidden_paths = forbidden_paths
        self.calls = 0
        self.requests = []

    async def count_tokens(self, request, *, timeout):
        encoded = json.dumps(request)
        hidden = ["fixture_package", "source_reference", "source_sha256", "response_schema",
                  "expected_candidate_id", "historical_weight_bytes_verified", *self.forbidden_paths]
        assert not any(marker in encoded for marker in hidden), "hidden controller material reached model request"
        return max(1, len(encoded) // 3)

    async def create_message(self, request, *, timeout):
        self.calls += 1
        self.requests.append(request)
        ref = self.reference
        if self.calls == 1:
            calls = [(ref["filter_tool"], ref["filter_arguments"])]
            cids = list(ref["candidates"])
            if ref["expected_decision"] == "insufficient_evidence":
                cids = cids[:1]
            calls += [(ref["prediction_tool"], ref["candidates"][cid]["prediction_arguments"]) for cid in cids]
            content = [{"type": "tool_use", "id": f"control-{i}", "name": name, "input": args}
                       for i, (name, args) in enumerate(calls)]
            reason = "tool_use"
        else:
            answer = {key: ref[key] for key in ("target", "stage", "objective")}
            answer.update(decision=ref["expected_decision"], candidate_id=ref["expected_candidate_id"],
                          ranking=ref["expected_ranking"],
                          scores={cid: c["scores"] for cid, c in ref["candidates"].items()} if ref["expected_decision"] == "select" else {},
                          future_fate_supported=False if ref["expected_decision"] == "insufficient_evidence" else None,
                          rationale="Scripted offline integration control; not a generated model answer.")
            content = [{"type": "text", "text": json.dumps(answer)}]
            reason = "end_turn"
        return {"model": self.config["model"], "stop_reason": reason, "content": content,
                "usage": {"input_tokens": max(1, len(json.dumps(request)) // 3), "output_tokens": 1000}}


def smoke(cohort_directory, output_directory):
    cohort = Path(cohort_directory).resolve()
    output = Path(output_directory).resolve()
    output.mkdir(parents=True, exist_ok=False)
    runtime, scorer = module("run_replay"), module("score_bounded")
    config = json.loads((cohort / "runtime_config.json").read_text())
    tasks = json.loads((cohort / "tasks.json").read_text())
    references = json.loads((cohort / "references.json").read_text())
    results = []
    original_import = builtins.__import__

    def guard(name, *args, **kwargs):
        if name.split(".")[0] in {"agenticcre", "torch", "numpy", "anthropic", "openai", "httpx", "requests", "subprocess"}:
            raise AssertionError("forbidden offline scientific/provider import: " + name)
        return original_import(name, *args, **kwargs)

    try:
        builtins.__import__ = guard
        for task in tasks:
            ref = references[task["id"]]
            transport = ScriptedTransport(config, ref, [str(cohort), config["fixture_package"]["path"]])
            result = runtime.run_attempt(config, task["prompt"], output, task["id"], "offline",
                                         "integration-" + task["id"], transport=transport)
            assert result["terminal_status"] == "completed", result["stop_reason"]
            assert result["live"] is False
            assert all(c["replay_status"] == "hit" and c["outcome_status"] == "ok" for c in result["observed_calls"])
            evaluated = scorer.evaluate_answer(result["final_text"], ref, result["observed_calls"])
            assert evaluated["structured_deliverable_supported"] is True
            results.append({"task_id": task["id"], "scripted_model_calls": result["model_calls"],
                            "recorded_observation_hits": len(result["observed_calls"]),
                            "structured_deliverable_supported": True, "hidden_controller_inputs": "absent"})
    finally:
        builtins.__import__ = original_import
    summary = {"schema_version": 1, "status": "passed", "scope": "offline scripted-model integration",
               "scientific_observations": "real recorded fixtures", "model_answers": "synthetic controls",
               "paid_model_calls": 0, "actual_cost_usd": 0, "new_scientific_calls": 0,
               "gpu_jobs": 0, "study_attempts_executed": 0, "tasks": results,
               "limitations": ["Does not verify live provider access or model performance.",
                               "Scripted provider usage is not actual charged usage."]}
    with (output / "integration_summary.json").open("x") as handle:
        json.dump(summary, handle, indent=2)
        handle.write("\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(smoke(args.cohort, args.output), indent=2))
