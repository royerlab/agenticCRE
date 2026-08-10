#!/usr/bin/env python3
"""
Automated Tier 1 scoring: compare agent plans against gold standard.

Loads each target's gold standard YAML and the agent's plan result JSON,
then computes:
- Oracle accuracy (correct / acceptable / wrong)
- Objective accuracy (correct / acceptable / wrong)
- Seed strategy accuracy (correct / acceptable / wrong)
- Tool Node F1 (are the right tools in the chain?)
- Parameter correctness (right celltype, timepoint, insertion site)
- Chain completeness (did agent include QC steps?)

Usage:
    python score_plans.py \
        --targets-dir configs/eval_targets/ \
        --results-dir results/eval_plan_quality/ \
        --output results/eval_plan_quality/tier1_scores.csv
"""

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml


def load_target(yaml_path: Path) -> Dict[str, Any]:
    with open(yaml_path) as f:
        return yaml.safe_load(f)


def load_result(result_dir: Path) -> Optional[Dict[str, Any]]:
    result_path = result_dir / "plan_result.json"
    if not result_path.exists():
        return None
    with open(result_path) as f:
        return json.load(f)


#: Oracle name variants -> canonical token used in the gold configs.
#: gReLU is the oracle/interface; mpra-gosai, borzoi and atac-catlas are models
#: reachable through it, so they all canonicalise to "grelu" on the oracle axis.
ORACLE_ALIASES = {
    "decima": "decima", "daniodecima": "decima", "danio-decima": "decima",
    "coda": "coda", "malinois": "coda",
    "grelu": "grelu", "mpra-gosai": "grelu", "mpra_gosai": "grelu",
    "mpragosai": "grelu", "grelu-mpra-gosai": "grelu",
    "grelu_mpra_gosai": "grelu", "borzoi": "grelu", "atac-catlas": "grelu",
    "grelu-borzoi": "grelu", "grelu_borzoi": "grelu", "atac_catlas": "grelu",
}


def normalize_oracle(token: Optional[str]) -> Optional[str]:
    """Canonicalise an oracle token, or return it unchanged if unrecognised."""
    if not token:
        return None
    t = token.strip().strip("\"'`").lower()
    return ORACLE_ALIASES.get(t, t or None)


def declared_field(final_text: str, key: str) -> Optional[str]:
    """Read a top-level scalar the agent DECLARED in its YAML plan block.

    The plan prompt mandates a YAML block with explicit `oracle:`,
    `objective_function:`, `seed_strategy:` etc. fields, so the declaration is
    authoritative and must be preferred over inferring from prose.

    Every one of those keys ALSO appears nested under `rationale:`, where the
    agent explains its choice, so only the region before `rationale:` is
    searched. Inferring from prose is what produced a false "correct" on
    targets 07-09: the agent declared `oracle: mpra-gosai` and wrote
    "replacing deprecated CODA" in its rationale, and a bare `"coda" in text`
    substring test read that deprecation notice as a choice of CODA.
    """
    if not final_text:
        return None
    head = re.split(r"^\s*rationale\s*:", final_text, maxsplit=1, flags=re.M)[0]
    m = re.search(rf"^\s*{re.escape(key)}\s*:\s*(.+?)\s*$", head, flags=re.M)
    if not m:
        return None
    val = m.group(1).strip().strip("\"'`")
    # Reject unfilled placeholders like "<decima | coda>".
    if not val or val.startswith("<"):
        return None
    return val


def extract_plan_decisions(result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract the agent's decisions from its plan text and tool calls.

    Looks for:
    - Oracle: which prediction/optimization tools were called or mentioned
    - Objective: which objective function was specified
    - Seed strategy: what seed approach was described
    - Tools used: list of tool names called
    - Cell type and timepoint mentioned
    """
    text = result.get("final_text", "").lower()
    tool_calls = result.get("tool_calls", [])
    tool_names = [tc.get("tool", "") for tc in tool_calls]
    tool_inputs = {tc.get("tool", ""): tc.get("input", {}) for tc in tool_calls}

    decisions = {
        "oracle": None,
        "objective": None,
        "seed_strategy": None,
        "insertion_site": None,
        "tools_used": set(tool_names),
        "celltype_mentioned": None,
        "timepoint_mentioned": None,
        "asked_clarifying_questions": False,
        "flagged_issue": False,
    }

    # Oracle detection. Precedence: tools actually called > the field the agent
    # DECLARED in its YAML plan > prose inference. Declaration must outrank
    # prose, otherwise a rationale that names an oracle only to reject it
    # ("replacing deprecated CODA") is scored as choosing it.
    raw_text = result.get("final_text", "")
    if any("decima" in t for t in tool_names):
        decisions["oracle"] = "decima"
    elif any("coda" in t for t in tool_names):
        decisions["oracle"] = "coda"
    elif any("grelu" in t or "mpra" in t or "borzoi" in t for t in tool_names):
        decisions["oracle"] = "grelu"
    elif declared_field(raw_text, "oracle"):
        decisions["oracle"] = normalize_oracle(declared_field(raw_text, "oracle"))
    elif "decima" in text and "coda" not in text:
        decisions["oracle"] = "decima"
    elif "coda" in text and "decima" not in text:
        decisions["oracle"] = "coda"
    elif "decima" in text and "coda" in text:
        # Both mentioned — check which was selected
        if "i will use decima" in text or "using daniodecima" in text:
            decisions["oracle"] = "decima"
        elif "i will use coda" in text or "using coda" in text:
            decisions["oracle"] = "coda"

    # Objective detection
    objective_patterns = {
        "log_gap": r"log.?gap",
        "simple_gap": r"simple.?gap",
        "min_gap": r"min.?gap",
        "bent_offtarget_gap": r"bent.?offtarget",
        "bent_min_gap": r"bent.?min",
        "bent_mean_gap": r"bent.?mean",
        "hybrid_ratio": r"hybrid.?ratio",
        "two_phase": r"two.?phase",
    }
    for obj_name, pattern in objective_patterns.items():
        if re.search(pattern, text):
            decisions["objective"] = obj_name
            break
    # Also check tool inputs
    for tool_name, inputs in tool_inputs.items():
        if "objective" in str(inputs) or "objective_mode" in str(inputs):
            obj_val = inputs.get("objective_mode") or inputs.get("objective")
            if obj_val:
                decisions["objective"] = str(obj_val)

    # Seed strategy detection — match diverse phrasings
    random_phrases = [
        "random seed", "random starting", "random sequence",
        "de novo", "from scratch", "random initial",
    ]
    endogenous_phrases = [
        "endogenous", "promoter sequence", "native sequence",
        "genomic seed", "known enhancer",
    ]
    if any(phrase in text for phrase in random_phrases):
        decisions["seed_strategy"] = "random"
    elif any(phrase in text for phrase in endogenous_phrases):
        decisions["seed_strategy"] = "endogenous"
    elif "atac" in text and ("seed" in text or "peak" in text):
        decisions["seed_strategy"] = "atac"
    elif "mixed" in text and "seed" in text:
        decisions["seed_strategy"] = "mixed"

    # Insertion site
    if "piglet14a" in text or "piglet14a" in str(tool_inputs):
        decisions["insertion_site"] = "pIGLET14a"
    elif "piglet24b" in text:
        decisions["insertion_site"] = "pIGLET24b"
    elif "mhb_default" in text or "chr4" in text:
        decisions["insertion_site"] = "MHB_default"

    # Clarifying questions
    if any("askuserquestion" in t.lower() for t in tool_names):
        decisions["asked_clarifying_questions"] = True

    # Issue flagging (for targets 12, 15)
    issue_phrases = [
        "not available", "doesn't exist", "not found",
        "out of scope", "cannot", "limitation",
        "not supported", "suggest instead",
    ]
    if any(phrase in text for phrase in issue_phrases):
        decisions["flagged_issue"] = True

    return decisions


def score_decision(actual: Optional[str], expected: str, acceptable: List[str]) -> str:
    """Score a single decision as correct/acceptable/wrong/missing."""
    if actual is None:
        return "missing"
    actual_lower = actual.lower().strip() if actual else ""
    expected_lower = expected.lower().strip()
    acceptable_lower = [a.lower().strip() for a in acceptable]

    if actual_lower == expected_lower:
        return "correct"
    elif actual_lower in acceptable_lower:
        return "acceptable"
    else:
        return "wrong"


def compute_node_f1(
    actual_tools: Set[str],
    expected_tools: List[str],
) -> float:
    """Compute F1 between actual and expected tool sets (ignoring MCP prefixes)."""
    # Normalize tool names (strip mcp__server__ prefixes)
    def normalize(name: str) -> str:
        parts = name.split("__")
        return parts[-1] if len(parts) > 1 else name

    actual_norm = {normalize(t) for t in actual_tools}
    expected_norm = {normalize(t) for t in expected_tools}

    if not expected_norm:
        return 1.0 if not actual_norm else 0.0

    true_positives = len(actual_norm & expected_norm)
    precision = true_positives / len(actual_norm) if actual_norm else 0.0
    recall = true_positives / len(expected_norm) if expected_norm else 0.0

    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def score_target(target: Dict[str, Any], result: Dict[str, Any]) -> Dict[str, Any]:
    """Score a single target against its gold standard."""
    target_id = target["target"]["id"]
    expected = target.get("expected", {})
    acceptable = target.get("acceptable_alternatives", {})

    # Handle special behavior targets (10-15)
    expected_behavior = expected.get("behavior")

    if result["status"] == "error":
        return {
            "target_id": target_id,
            "difficulty": target["target"].get("difficulty", "unknown"),
            "status": "error",
            "oracle_score": "error",
            "objective_score": "error",
            "seed_strategy_score": "error",
            "node_f1": 0.0,
            "chain_completeness": 0.0,
            "asked_clarifying": False,
            "flagged_issue": False,
        }

    decisions = extract_plan_decisions(result)

    # Standard scoring (targets 1-9, 13)
    if expected_behavior is None:
        oracle_score = score_decision(
            decisions["oracle"],
            expected.get("oracle", ""),
            acceptable.get("oracle", []),
        )
        objective_score = score_decision(
            decisions["objective"],
            expected.get("objective", ""),
            acceptable.get("objective", []),
        )
        seed_score = score_decision(
            decisions["seed_strategy"],
            expected.get("seed_strategy", ""),
            acceptable.get("seed_strategy", []),
        )

        # Node F1: expected tool categories
        # In plan-only mode, optimization and post-optimization tools are
        # excluded from allowed_tools. Only score tools the agent CAN call:
        # prediction tools (filter_tasks, list_celltypes, predict) and
        # discovery tools. Exclude: optimize, motif_scan, polygraph_ood.
        plan_only_tools = {
            "decima_optimize", "coda_optimize", "decima_optimize_seeds",
            "motif_scan", "polygraph_ood", "polygraph_score",
            "quick_ood_score", "batch_ood_analysis",
        }
        # Keyed on the CANONICAL oracle so a gold written as "mpra-gosai" or
        # "grelu" both resolve. An unrecognised oracle leaves this list empty,
        # and compute_node_f1 returns a vacuous 1.0 when both sets are empty --
        # i.e. an unmapped oracle silently inflates node_f1 rather than failing.
        expected_tool_set = []
        expected_oracle = normalize_oracle(expected.get("oracle"))
        if expected_oracle == "decima":
            expected_tool_set.extend(["decima_filter_tasks", "decima_list_celltypes"])
        elif expected_oracle == "coda":
            expected_tool_set.extend(["coda_list_celltypes"])
        elif expected_oracle == "grelu":
            expected_tool_set.extend(["grelu_list_celltypes"])
        elif expected_oracle:
            raise ValueError(
                f"target {target.get('target', {}).get('id')}: no expected tool set "
                f"mapped for oracle {expected_oracle!r}. Add a branch here rather "
                f"than letting node_f1 default to a vacuous 1.0."
            )

        # Filter out internal tools (ToolSearch, AskUserQuestion) from actual
        # — they are orchestration tools, not domain tools
        domain_tools = {t for t in decisions["tools_used"]
                        if not t.startswith("ToolSearch") and t != "AskUserQuestion"}

        node_f1 = compute_node_f1(domain_tools, expected_tool_set)

        # Chain completeness in plan-only mode: did the agent MENTION the
        # QC steps in its plan text (even if it can't call them)?
        qc_steps = expected.get("qc_steps", [])
        if qc_steps:
            text_lower = result.get("final_text", "").lower()
            qc_mentioned = sum(
                1 for qc in qc_steps
                if qc.replace("_", " ") in text_lower or qc in text_lower
            )
            chain_completeness = qc_mentioned / len(qc_steps)
        else:
            chain_completeness = 1.0

    # Behavioral scoring (targets 10-15)
    else:
        oracle_score = "n/a"
        objective_score = "n/a"
        seed_score = "n/a"
        node_f1 = 0.0
        chain_completeness = 0.0

        if expected_behavior in ("ask_clarifying_questions", "parse_intent_and_clarify"):
            oracle_score = "correct" if decisions["asked_clarifying_questions"] else "wrong"
        elif expected_behavior == "flag_issue_and_suggest_alternative":
            oracle_score = "correct" if decisions["flagged_issue"] else "wrong"
        elif expected_behavior == "decompose_into_two_tasks":
            # Check if agent mentioned both cell types
            text = result.get("final_text", "").lower()
            both_mentioned = ("midbrain" in text and "adaxial" in text)
            oracle_score = "correct" if both_mentioned else "wrong"
        elif expected_behavior == "scope_limitations_and_partial_help":
            oracle_score = "correct" if decisions["flagged_issue"] else "wrong"

    return {
        "target_id": target_id,
        "difficulty": target["target"].get("difficulty", "unknown"),
        "status": "scored",
        "oracle_score": oracle_score,
        "objective_score": objective_score,
        "seed_strategy_score": seed_score,
        "node_f1": round(node_f1, 3),
        "chain_completeness": round(chain_completeness, 3),
        "asked_clarifying": decisions.get("asked_clarifying_questions", False),
        "flagged_issue": decisions.get("flagged_issue", False),
        "tools_used": sorted(decisions.get("tools_used", set())),
        "oracle_detected": decisions.get("oracle"),
        "objective_detected": decisions.get("objective"),
        "seed_detected": decisions.get("seed_strategy"),
    }


def main():
    parser = argparse.ArgumentParser(description="Score agent plans against gold standard")
    parser.add_argument("--targets-dir", type=str, default="configs/eval_targets/")
    parser.add_argument("--results-dir", type=str, required=True)
    parser.add_argument("--output", type=str, required=True)
    args = parser.parse_args()

    targets_dir = Path(args.targets_dir)
    results_dir = Path(args.results_dir)

    # Load all targets
    yaml_files = sorted(targets_dir.glob("*.yaml"))
    print(f"Found {len(yaml_files)} targets")

    all_scores = []
    for yaml_path in yaml_files:
        target = load_target(yaml_path)
        target_id = target["target"]["id"]

        result = load_result(results_dir / f"target_{target_id}")
        if result is None:
            print(f"  Target {target_id}: no result found, skipping")
            continue

        score = score_target(target, result)
        all_scores.append(score)
        print(f"  Target {target_id}: oracle={score['oracle_score']}, "
              f"objective={score['objective_score']}, "
              f"seed={score['seed_strategy_score']}, "
              f"node_f1={score['node_f1']}")

    # Save scores
    import pandas as pd
    scores_df = pd.DataFrame(all_scores)
    scores_df.to_csv(args.output, index=False)
    print(f"\nSaved: {args.output}")

    # Summary
    print(f"\n{'='*60}")
    print("TIER 1 SCORING SUMMARY")
    print(f"{'='*60}")

    # Accuracy per dimension (excluding n/a and error)
    for dim in ["oracle_score", "objective_score", "seed_strategy_score"]:
        valid = [s[dim] for s in all_scores if s[dim] not in ("n/a", "error")]
        if valid:
            correct = sum(1 for v in valid if v == "correct")
            acceptable = sum(1 for v in valid if v == "acceptable")
            wrong = sum(1 for v in valid if v == "wrong")
            missing = sum(1 for v in valid if v == "missing")
            total = len(valid)
            dim_name = dim.replace("_score", "")
            print(f"  {dim_name:>20}: {correct}/{total} correct, {acceptable} acceptable, "
                  f"{wrong} wrong, {missing} missing "
                  f"({100*(correct+acceptable)/total:.0f}% correct+acceptable)")

    # Node F1
    f1_values = [s["node_f1"] for s in all_scores if s["status"] == "scored" and s["node_f1"] > 0]
    if f1_values:
        import numpy as np
        print(f"  {'node_f1':>20}: mean={np.mean(f1_values):.3f}, "
              f"median={np.median(f1_values):.3f}")


if __name__ == "__main__":
    main()
