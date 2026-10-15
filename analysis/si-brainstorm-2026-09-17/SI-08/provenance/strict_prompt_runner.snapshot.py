#!/usr/bin/env python3
"""
Run agent plan quality evaluation (Tier 1 + Tier 2 data collection).

For each target YAML, runs AgenticCREAgent in plan-only mode (optimization
tools excluded from allowed_tools). The agent can call prediction and
analysis tools to gather information, but cannot launch ISM/SA optimization.

Captures:
- Full reasoning trace (ReasoningTrace JSON)
- All tool calls and their results
- The agent's final text response (the plan)

Usage:
    # Run all 15 targets
    python run_plan_quality_eval.py --output-dir results/eval_plan_quality/

    # Run specific targets
    python run_plan_quality_eval.py --targets 01,02,03 --output-dir results/eval/

    # Run with a specific model
    python run_plan_quality_eval.py --model claude-sonnet-4-5 --output-dir results/eval/
"""

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


def load_target(yaml_path: Path) -> Dict[str, Any]:
    """Load a target YAML file."""
    with open(yaml_path) as f:
        return yaml.safe_load(f)


def find_targets(targets_dir: Path, target_ids: Optional[List[str]] = None) -> List[Path]:
    """Find target YAML files, optionally filtered by ID."""
    all_yamls = sorted(targets_dir.glob("*.yaml"))
    if target_ids:
        filtered = []
        for yaml_path in all_yamls:
            target = load_target(yaml_path)
            if target.get("target", {}).get("id") in target_ids:
                filtered.append(yaml_path)
        return filtered
    return all_yamls


async def run_single_target(
    target: Dict[str, Any],
    output_dir: Path,
    model: str = "claude-sonnet-4-5",
    organism: str = "zebrafish",
    max_turns: int = 30,
    verbose: bool = True,
    no_clarify: bool = False,
) -> Dict[str, Any]:
    """
    Run the agent on a single target in plan-only mode.

    Plan-only mode: exclude mcp__optimization__* from allowed_tools.
    The agent can call prediction/analysis/discovery tools for information
    gathering, but cannot launch ISM or any optimizer.
    """
    from agenticcre.agent import AgenticCREAgent

    target_id = target["target"]["id"]
    prompt = target["target"]["prompt"]
    target_organism = target["target"].get("organism", organism)

    # If no_clarify mode: append directive and exclude AskUserQuestion
    if no_clarify:
        prompt = prompt + (
            "\n\nIMPORTANT: This is a PLAN-ONLY task. Do NOT call any tools "
            "(no decima_predict, no decima_filter_tasks, no Task subagent). "
            "Do NOT ask clarifying questions. Make your best judgment based "
            "on your knowledge of the AgenticCRE toolkit and zebrafish/human "
            "regulatory biology. Output a brief design plan as a YAML block "
            "with these exact fields:\n\n"
            "```yaml\n"
            "oracle: <decima | coda>\n"
            "objective_function: <log_gap | simple_gap | min_gap | bent_offtarget_gap | etc>\n"
            "seed_strategy: <random | endogenous | atac>\n"
            "insertion_site: <pIGLET14a | pIGLET24b | MHB_default | chr19_AAVS1 | etc>\n"
            "optimizer: <ism | sa | adalead | fastseqprop>\n"
            "n_seeds: <integer>\n"
            "rationale:\n"
            "  oracle: <one-line reason>\n"
            "  objective_function: <one-line reason>\n"
            "  seed_strategy: <one-line reason>\n"
            "```\n\n"
            "If the request is out of scope or invalid (e.g., cell type "
            "doesn't exist at the requested timepoint), still output the "
            "YAML block but add a 'caveat:' field explaining the issue."
        )

    if verbose:
        print(f"\n{'='*60}")
        print(f"Target {target_id}: {target['target']['description']}")
        print(f"Prompt: {prompt}")
        print(f"{'='*60}")

    # Create agent with logging
    log_dir = str(output_dir / f"target_{target_id}" / "logs")
    agent = AgenticCREAgent(
        organism=target_organism or "zebrafish",
        model=model,
        verbose=verbose,
        log_dir=log_dir,
        max_turns=max_turns,
    )

    # Monkey-patch _build_options to exclude optimization tools (plan-only mode)
    original_build = agent._build_options

    def plan_only_build(goal=""):
        options = original_build(goal)
        if no_clarify:
            # Strict mode: NO tools — agent must produce plan from knowledge alone
            options.allowed_tools = ["Read"]
            options.max_turns = 5  # 1-2 turns should suffice
        else:
            # Default mode: agent can explore tools and ask questions
            options.allowed_tools = [
                "Task",
                "AskUserQuestion",
                "Read",
                "mcp__prediction__*",
                # mcp__optimization__* EXCLUDED — this is plan-only mode
                "mcp__analysis__*",
                "mcp__discovery__*",
            ]
            options.max_turns = max_turns
        return options

    agent._build_options = plan_only_build

    # Run the agent
    t0 = time.time()
    try:
        from claude_agent_sdk import query as sdk_query

        options = plan_only_build(prompt)
        messages = []
        final_text = ""
        tool_calls = []

        async for msg in sdk_query(prompt=prompt, options=options):
            messages.append(msg)

            # Extract text and tool calls — handle different message types
            # AssistantMessage has .content list; SystemMessage/ResultMessage differ
            content = getattr(msg, "content", None)
            if content is None:
                continue
            if not isinstance(content, (list, tuple)):
                # Some message types have content as string or other
                if isinstance(content, str):
                    final_text += content + "\n"
                continue

            for block in content:
                if hasattr(block, "text") and isinstance(getattr(block, "text", None), str):
                    final_text += block.text + "\n"
                if hasattr(block, "name"):
                    tool_calls.append({
                        "tool": getattr(block, "name", "unknown"),
                        "input": getattr(block, "input", {}),
                    })

        elapsed = time.time() - t0

        # Extract reasoning trace from hooks
        trace_data = {}
        if hasattr(agent._hooks, "_trace"):
            trace = agent._hooks._trace
            if hasattr(trace, "to_dict"):
                trace_data = trace.to_dict()
            elif hasattr(trace, "steps"):
                trace_data = {
                    "steps": [
                        {
                            "step_number": s.step_number,
                            "chosen_tool": s.chosen_tool,
                            "specific_goal": s.specific_goal,
                            "outcome": s.outcome,
                        }
                        for s in trace.steps
                    ]
                }

        # Try rebuild from tool calls if hooks didn't capture
        if not trace_data and tool_calls:
            # Convert our tool_calls list to the format hooks expect
            try:
                if hasattr(agent._hooks, "rebuild_from_tool_calls"):
                    hook_format = [
                        {"tool_name": tc["tool"], "tool_input": tc.get("input", {})}
                        for tc in tool_calls
                    ]
                    agent._hooks.rebuild_from_tool_calls(hook_format)
                    if hasattr(agent._hooks, "_trace") and agent._hooks._trace.steps:
                        trace_data = {
                            "steps": [
                                {
                                    "step_number": s.step_number,
                                    "chosen_tool": s.chosen_tool,
                                    "specific_goal": s.specific_goal,
                                    "outcome": s.outcome,
                                }
                                for s in agent._hooks._trace.steps
                            ]
                        }
            except Exception:
                pass  # Rebuild is best-effort

        result = {
            "target_id": target_id,
            "prompt": prompt,
            "organism": target_organism,
            "model": model,
            "elapsed_sec": round(elapsed, 1),
            "n_messages": len(messages),
            "n_tool_calls": len(tool_calls),
            "tool_calls": tool_calls,
            "final_text": final_text.strip(),
            "reasoning_trace": trace_data,
            "status": "success",
        }

    except Exception as e:
        import traceback
        elapsed = time.time() - t0
        tb = traceback.format_exc()
        result = {
            "target_id": target_id,
            "prompt": prompt,
            "organism": target_organism,
            "model": model,
            "elapsed_sec": round(elapsed, 1),
            "n_messages": len(messages),
            "n_tool_calls": len(tool_calls),
            "status": "error",
            "error": str(e),
            "traceback": tb,
            "final_text": final_text.strip() if final_text else "",
            "tool_calls": tool_calls,
            "reasoning_trace": {},
        }
        if verbose:
            print(f"  ERROR: {e}")
            print(f"  Traceback:\n{tb}")
            print(f"  (captured {len(messages)} messages, {len(tool_calls)} tool calls before error)")

    # Save result
    result_path = output_dir / f"target_{target_id}" / "plan_result.json"
    result_path.parent.mkdir(parents=True, exist_ok=True)
    with open(result_path, "w") as f:
        json.dump(result, f, indent=2, default=str)

    if verbose:
        print(f"\n  Status: {result['status']}")
        print(f"  Tool calls: {result['n_tool_calls']}")
        print(f"  Time: {result['elapsed_sec']}s")
        print(f"  Saved: {result_path}")

    return result


async def main_async(args):
    """Run evaluation asynchronously."""
    targets_dir = Path(args.targets_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Parse target IDs if specified
    target_ids = args.targets.split(",") if args.targets else None
    yaml_files = find_targets(targets_dir, target_ids)

    if not yaml_files:
        print(f"No target YAMLs found in {targets_dir}")
        sys.exit(1)

    print(f"Found {len(yaml_files)} targets to evaluate")
    print(f"Model: {args.model}")
    print(f"Output: {output_dir}")

    # Run each target
    all_results = []
    for yaml_path in yaml_files:
        target = load_target(yaml_path)
        result = await run_single_target(
            target=target,
            output_dir=output_dir,
            model=args.model,
            max_turns=args.max_turns,
            verbose=not args.quiet,
            no_clarify=args.no_clarify,
        )
        all_results.append(result)

    # Save summary
    summary_path = output_dir / "eval_summary.json"
    summary = {
        "n_targets": len(all_results),
        "n_success": sum(1 for r in all_results if r["status"] == "success"),
        "n_error": sum(1 for r in all_results if r["status"] == "error"),
        "model": args.model,
        "results": [
            {
                "target_id": r["target_id"],
                "status": r["status"],
                "n_tool_calls": r.get("n_tool_calls", 0),
                "elapsed_sec": r.get("elapsed_sec", 0),
                "tools_used": list(set(
                    tc.get("tool", "unknown") for tc in r.get("tool_calls", [])
                )),
            }
            for r in all_results
        ],
    }
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"\nSaved summary: {summary_path}")

    # Print summary table
    print(f"\n{'='*60}")
    print(f"EVALUATION SUMMARY")
    print(f"{'='*60}")
    print(f"{'Target':>8} {'Status':>10} {'Tools':>6} {'Time':>8}")
    print(f"{'-'*8:>8} {'-'*10:>10} {'-'*6:>6} {'-'*8:>8}")
    for r in all_results:
        print(f"{r['target_id']:>8} {r['status']:>10} {r.get('n_tool_calls', 0):>6} {r.get('elapsed_sec', 0):>7.1f}s")


def main():
    parser = argparse.ArgumentParser(description="Run agent plan quality evaluation")
    parser.add_argument("--targets-dir", type=str,
                        default="configs/eval_targets/",
                        help="Directory with target YAML files")
    parser.add_argument("--targets", type=str, default=None,
                        help="Comma-separated target IDs to run (default: all)")
    parser.add_argument("--output-dir", type=str, required=True,
                        help="Output directory for results")
    parser.add_argument("--model", type=str, default="claude-sonnet-4-5",
                        help="Claude model to use")
    parser.add_argument("--max-turns", type=int, default=30,
                        help="Max agent turns per target")
    parser.add_argument("--quiet", action="store_true",
                        help="Suppress verbose output")
    parser.add_argument("--no-clarify", action="store_true",
                        help="Exclude AskUserQuestion and direct agent to produce plan without clarification")
    args = parser.parse_args()

    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
