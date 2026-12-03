"""Run the live SDK agent against a generated reporter and a local CPU scoring fixture.

Requires Claude API access and the optimizer's Python runtime. The output
directory must be new. The scripted operator answers the agent's actual
AskUserQuestion calls; the scientific worker has no production model.
"""

import argparse
import asyncio
import json
import os
from pathlib import Path
import tempfile

from claude_agent_sdk import ClaudeSDKClient

from agenticcre.agent import AgenticCREAgent
from agenticcre.cli.main import _save_results
from agenticcre.cli.stream import StreamingUI
from agenticcre.construct import build_scaffold, load_reporter_cassette
from agenticcre.tool_results import parse_tool_output, tool_call_outcome


WORKER = Path(__file__).resolve().parents[2] / "tests/integration/cassette_dryrun_worker.py"
# Restore "ism" before launch and re-run the acceptance check on that default.
INTERNAL_TEST_OPTIMIZER = "ledidi"


class FixtureOperator(StreamingUI):
    def _handle_question(self, tool_input):
        answers = {}
        for item in self._question_items(tool_input):
            question = item["question"]
            topics = self._startup_topics([item])
            if self._is_plan_question(item):
                answer = "Proceed"
            elif topics == {"organism"}:
                answer = "Zebrafish"
            elif topics == {"target_timepoint"}:
                answer = "Notochord at 16hpf"
            elif topics == {"experiment"}:
                answer = "Transgenic reporter"
            elif topics == {"specificity"}:
                answer = "Balanced"
            else:
                raise ValueError(f"Unexpected fixture question: {question}")
            answers[question] = answer
            self._user_answers.append({"question": question, "answer": answer})
            print(f"Fixture answer to {question!r}: {answer}", flush=True)
        return answers


async def run(output, optimizer, model, cassette_ledidi_objective=None):
    output.mkdir(parents=True, exist_ok=False)
    scaffold = build_scaffold()
    fasta = output / "fixture.fa"
    # Four fixed upstream bases, eight editable bases, and three fixed bases
    # before the registered promoter. The input is reproducible and public.
    fasta.write_text(">artificial_reporter\nGCCTCCCCCCCCTGC" + scaffold.minimal_promoter_seq
                     + scaffold.transcript_body + "\n")
    cassette = load_reporter_cassette(fasta, "5-12", "pIGLET14a")
    operator = FixtureOperator(interactive=True)
    agent = AgenticCREAgent(
        reporter_cassette=cassette, cassette_optimizer=optimizer,
        cassette_ledidi_objective=cassette_ledidi_objective,
        model=model, role_agent_model=model, interactive=True,
        can_use_tool=operator._can_use_tool, max_turns=32, effort="low",
        thinking={"type": "disabled"}, log_dir=str(output), verbose=False,
    )
    operator._agent = agent
    expected_ledidi_score = cassette_ledidi_objective or "simple"
    arm = (f"one ledidi_optimize call with n_restarts=1, max_iter=60 and objective_mode={expected_ledidi_score}"
           if optimizer == "ledidi" else "one single-start ISM run with max_iterations=1")
    goal = (
        "Design a zebrafish notochord reporter at 16hpf from the imported editable "
        f"interval. This is a software acceptance run with a simulated CPU oracle. Use {arm}. "
        "First ask the four standard clarification questions in one AskUserQuestion call "
        "(headers Organism, Target and stage, Experiment, Specificity). Separately ask for "
        "plan approval using options Proceed, Modify and Decline. Delegate the approved "
        "design to the AI/ML Scientist. The fixture has only prediction, optimization and "
        "scoped report tools. Verify the seed prediction, the optimizer result and a "
        "prediction of the edited element. Report only fixture measurements, with no "
        "optional motif, discovery or real-data analysis. Use the exact tool-returned "
        "editable sequence in the final response."
    )
    options = agent._build_options(goal)
    operator._allowed_tools = list(options.allowed_tools)
    # Replace every production server. The fixture explicitly allows only
    # local scoring, real CPU optimization, and session-scoped reporting.
    options.mcp_servers = {name: {**options.mcp_servers[name], "args": [str(WORKER), name]}
                           for name in ("prediction", "optimization", "synthesis")}
    for server in options.mcp_servers.values():
        server["env"].update(AGENTICCRE_EXECUTION_MODE="direct", CUDA_VISIBLE_DEVICES="",
                             AGENTICCRE_SLURM_OUTPUT_DIR=str(output))
    options.cwd = output
    options.setting_sources = []
    options.extra_args["strict-mcp-config"] = None
    options.max_budget_usd = 4.0
    # API-key auth can run with a clean CLI config, independent of user MCP servers.
    with tempfile.TemporaryDirectory(prefix="cassette-claude-") as config_dir:
        if os.getenv("ANTHROPIC_API_KEY"):
            options.env["CLAUDE_CONFIG_DIR"] = config_dir
        async with ClaudeSDKClient(options=options) as client:
            await client.query(goal)
            async for msg in client.receive_response():
                agent._ingest_message(msg)
    result = agent.get_design_result(user_goal=goal)
    result.metadata["fixture_operator_answers"] = operator._user_answers
    result.metadata["simulated_oracle"] = True
    _save_results(result, output)
    produced = output / "optimized_cassette.fasta"
    edited = produced.read_text().splitlines()[1] if produced.exists() else ""
    captured = [
        {"role": c.get("agent_role"), "tool": c["tool_name"], "outcome": tool_call_outcome(c)}
        for c in result.tool_calls
    ]
    expected = {"ledidi_optimize"} if optimizer == "ledidi" else {
        "decima_optimize", "optimize_sequence", "decima_optimize_seeds_wait"
    }
    designed = any(c["role"] == "ai-ml-scientist" and c["tool"].split("__")[-1] in expected
                   and c["outcome"] == "success"
                   for c in captured)
    predictions = {}
    for call in result.tool_calls:
        if (call["tool_name"].split("__")[-1] in {"predict_activity", "decima_predict"}
                and tool_call_outcome(call) == "success"):
            scores = parse_tool_output(call.get("tool_output")) or {}
            if (scores.get("reporter_cassette") == cassette.metadata
                    and (scores.get("checkpoint_provenance") or {}).get("source") == "simulated"):
                predictions[call.get("tool_input", {}).get("sequence")] = {
                    key: scores.get(key) for key in ("target_mean", "background_mean", "log_gap")
                }
    baseline = cassette.element in predictions
    rescored = bool(result.designed_sequence and result.designed_sequence in predictions)
    approved = (result.metadata.get("user_clarification_complete") is True
                and result.metadata.get("user_approved_plan") is True
                and result.metadata.get("approved_cassette_optimizer") == optimizer
                and result.metadata.get("approved_cassette_sha256") == cassette.metadata["cassette_sha256"])
    report_path = Path(result.metadata["session_dir"]) / "master_report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    ranked = [row for row in report.get("ranked_candidates", [])
              if row.get("sequence") == result.designed_sequence and row.get("source") == optimizer]
    ranked_row = ranked[0] if len(ranked) == 1 else {}
    objective = ranked_row.get("objective")
    approved_objective = result.metadata.get("approved_cassette_objective_mode")
    checkpoint = ranked_row.get("checkpoint_provenance") or {}
    objective_verified = (bool(objective) and objective in result.metadata.get("cassette_objective_modes", [])
                          and (optimizer != "ledidi" or objective == approved_objective == expected_ledidi_score))
    verified = bool(edited and result.designed_sequence and
                    edited == cassette.with_element(result.designed_sequence))
    passed = bool(result.success and approved and designed and baseline and rescored and objective_verified
                  and checkpoint.get("source") == "simulated"
                  and verified and result.designed_sequence != cassette.element)
    evidence = {
        "passed": passed, "optimizer": optimizer, "agent_model": model, "oracle": "simulated",
        "approved": approved, "ml_scientist_executed": designed, "baseline_scored": baseline,
        "approved_objective": approved_objective, "executed_objective": objective,
        "checkpoint_provenance": checkpoint,
        "rescored": rescored, "fixed_bases_verified": verified,
        "input_scores": predictions.get(cassette.element),
        "output_scores": predictions.get(result.designed_sequence),
        "total_cost_usd": result.metadata.get("total_cost_usd"),
        "editable_bp": len(cassette.element), "protected_bp": len(cassette.sequence) - len(cassette.element),
        "changes": sum(a != b for a, b in zip(edited, cassette.sequence)) if verified else None,
        "status": result.status, "error": result.error_message, "calls": captured,
    }
    (output / "dry_run_evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps({k: v for k, v in evidence.items() if k != "calls"}, indent=2), flush=True)
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="New artifact directory")
    parser.add_argument("--optimizer", choices=["ledidi", "ism"], default=INTERNAL_TEST_OPTIMIZER)
    parser.add_argument("--cassette-ledidi-objective", choices=("simple", "log_gap"),
                        help="Score to use for Ledidi training (default: simple)")
    parser.add_argument("--model", default="sonnet", help="Live Claude model")
    args = parser.parse_args()
    if args.cassette_ledidi_objective and args.optimizer != "ledidi":
        parser.error("--cassette-ledidi-objective requires --optimizer ledidi")
    os.environ["AGENTICCRE_ZEBRAFISH_CHECKPOINT"] = "zebrahub"
    passed = asyncio.run(run(args.output.resolve(), args.optimizer, args.model, args.cassette_ledidi_objective))
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
