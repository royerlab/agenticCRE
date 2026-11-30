"""Check the observable evidence from a Zebrahub expression comparison."""

import math
from inspect import signature

from agenticcre.sdk.tools.zebrahub_tools import COLLECTION_ID, zebrahub_de_genes
from agenticcre.tool_results import parse_tool_output, tool_call_error, tool_call_outcome


PREFIX = "mcp__discovery__"
DE = PREFIX + "zebrahub_de_genes"
LABELS = PREFIX + "zebrahub_list_celltypes"
OTHER_DE = {PREFIX + "de_analysis", PREFIX + "census_de_genes"}
DEFAULT_CAP = signature(zebrahub_de_genes).parameters["max_cells"].default


def _brief(text):
    return " ".join(text.split())[:500] if isinstance(text, str) else ""


def _is_finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _ranked_rows(rows):
    if not isinstance(rows, list):
        return []
    return [
        {key: row[key] for key in ("feature_id", "feature_name", "log2fc", "adj_pval")}
        for row in rows
        if isinstance(row, dict) and all(isinstance(row.get(key), str) and row[key].strip()
                                        for key in ("feature_id", "feature_name"))
        and _is_finite(row.get("log2fc")) and _is_finite(row.get("adj_pval"))
        and 0 <= row["adj_pval"] <= 1
    ]


def _stage_matches(case, args, result):
    stage = case["timepoint"]
    title = result.get("dataset_title")
    dataset_id = result.get("dataset_id")
    selectors = [value for value in (title, dataset_id) if isinstance(value, str) and value]
    requested = args.get("dataset")
    if ((case.get("dataset") and case["dataset"] not in selectors)
            or (case.get("dataset_id") and case["dataset_id"] != dataset_id)):
        return False
    if requested is not None and requested not in selectors:
        return False
    if args.get("timepoint") is not None:
        return args["timepoint"] == stage and result.get("timepoint") == stage
    # Selecting a single-stage release by title or ID can leave timepoint=None.
    return (requested in selectors and title == f"zf_atlas_{stage}_v4_release"
            and result.get("timepoint") in (None, stage))


def _public_dataset(result):
    return (result.get("data_source") == "CELLxGENE Discover"
            and result.get("collection_id") == COLLECTION_ID
            and all(isinstance(result.get(k), str) and bool(result[k])
                    for k in ("dataset_version_id", "dataset_id", "dataset_title")))


def _assess_result(call, result, case, max_cells, inventories):
    args = call.get("tool_input") or {}
    target, background = case["target"], case["background"]
    version = result.get("dataset_version_id")
    inventory = inventories.get((result.get("dataset_id"), version), {})
    available = inventory.get("counts")
    availability_source = "observed_label_inventory" if available else None
    catalog = case.get("available_cells") or {}
    if (not available and version and version == case.get("dataset_version_id")
            and case.get("dataset_id") == result.get("dataset_id") and _stage_matches(case, args, result)
            and all(type(catalog.get(k)) is int for k in ("target", "background"))):
        available = {target: catalog["target"], background: catalog["background"]}
        availability_source = "version_matched_case_inventory"
    n_target = result.get("n_cells_target")
    n_off = result.get("n_cells_off")
    total = result.get("n_cells_used")
    cap = args.get("max_cells", DEFAULT_CAP) if call else None
    valid_counts = (type(n_target) is int and n_target >= 2 and type(n_off) is int and n_off >= 2
                    and type(total) is int and total == n_target + n_off
                    and total <= max_cells
                    and result.get("cell_type_counts") == {target: n_target, background: n_off})
    if valid_counts:
        if available:
            # The public sampler splits the cap evenly and reallocates slots
            # when one group has fewer eligible cells. These cases name one control.
            expected_target = min(available[target], max(max_cells // 2, max_cells - available[background]))
            valid_counts = (n_target == expected_target
                            and n_off == min(available[background], max_cells - expected_target))
        else:
            # An underfilled run needs a same-stage inventory explaining the shortfall.
            valid_counts = total == max_cells
    raw_rows = result.get("top_genes")
    rows = _ranked_rows(raw_rows)
    distinct = {row["feature_id"] for row in rows}
    checks = {
        "public_versioned_dataset": _public_dataset(result),
        "stage_and_dataset": _stage_matches(case, args, result),
        "dataset_version": not case.get("dataset_version_id") or version == case["dataset_version_id"],
        "target_and_background": (args.get("target_celltype") == result.get("target_celltype") == target
                                  and args.get("off_target_celltypes") == result.get("off_target_celltypes")
                                  == [background]),
        "requested_cell_cap": type(cap) is int and cap == max_cells,
        "observed_group_counts": valid_counts,
        "wilcoxon": result.get("method") == "wilcoxon",
        "valid_ranked_genes": (isinstance(raw_rows, list) and len(distinct) >= 5
                              and len(distinct) == len(rows) == len(raw_rows)),
    }
    comparison = {
        **{k: result.get(k) for k in (
            "data_source", "collection_id", "dataset_id", "dataset_version_id", "dataset_title",
            "timepoint", "target_celltype", "off_target_celltypes", "n_cells_target", "n_cells_off",
            "n_cells_used", "method",
        )},
        "requested_max_cells": cap, "available_cells": available, "availability_source": availability_source,
        "inventory_tool_use_id": inventory.get("tool_use_id"), "inventory_role": inventory.get("role"),
        "n_ranked_genes": len(rows), "top_genes": rows[:10], "tool_use_id": call.get("tool_use_id"),
    }
    return checks, comparison


def assess(calls, case, max_cells, prior=None):
    """Evaluate an ordered SDK tool trace; interpretation of the answer is reviewed separately."""
    delegated = {}
    attempts = []
    notes = []
    fallbacks = []
    inventories = {}
    target, background = case["target"], case["background"]
    chosen = {}
    chosen_call = {}
    direct_call = {}
    direct_result = {}
    for call in calls:
        name = call.get("tool_name", "")
        args = call.get("tool_input") or {}
        parent = call.get("agent_id")
        call_id = call.get("tool_use_id")
        role = call.get("agent_role") or "orchestrator"
        reference = {"tool": name, "tool_use_id": call_id, "role": role, "parent_id": parent}
        if (name in {"Agent", "Task"} and role == "orchestrator" and not parent
                and args.get("subagent_type") == "biologist-agent" and call_id):
            prompt = args.get("prompt") or ""
            delegated[call_id] = {
                **reference, "description": _brief(args.get("description")), "prompt": prompt,
                "prior_forwarded_verbatim": (" ".join(prior.split()) in " ".join(prompt.split())
                                             if prior else None),
            }
        biologist = role == "biologist" and parent in delegated
        outcome = tool_call_outcome(call)
        if outcome == "failure" or name in OTHER_DE or name == "AskUserQuestion":
            fallbacks.append({**reference, "outcome": outcome, "error": _brief(tool_call_error(call))})
        if name == DE:
            attempts.append({**reference, "outcome": outcome,
                             "belongs_to_delegation": biologist, "error": _brief(tool_call_error(call))})
        is_orchestrator = role == "orchestrator" and not parent
        if not (biologist or is_orchestrator) or outcome != "success":
            continue
        data = parse_tool_output(call.get("tool_output")) or {}
        version = data.get("dataset_version_id")
        if name == LABELS and _stage_matches(case, args, data) and _public_dataset(data):
            counts = data.get("cell_type_counts") or {}
            if (isinstance(counts, dict)
                    and all(type(counts.get(label)) is int and counts[label] >= 0 for label in (target, background))):
                inventories[data["dataset_id"], version] = {
                    "counts": {target: counts[target], background: counts[background]},
                    "tool_use_id": call_id, "role": role,
                }
        elif name == DE:
            if biologist:
                chosen_call, chosen = call, data
            else:
                direct_call, direct_result = call, data
        elif name == "mcp__synthesis__record_step" and args.get("role") == role:
            # Expose the declared action and short public argument summary only.
            notes.append({**reference, "intended_tool": _brief(args.get("intended_tool")),
                          "summary": _brief(args.get("intended_args_summary"))})
        elif (biologist and name == "mcp__synthesis__write_session_report"
              and args.get("report_name") == "biologist_report.json"):
            report = args.get("report")
            if isinstance(report, dict) and _brief(report.get("decision_summary")):
                notes.append({**reference, "summary": _brief(report["decision_summary"])})

    checks, comparison = _assess_result(chosen_call, chosen, case, max_cells, inventories)
    direct = None
    if direct_call:
        direct_checks, direct = _assess_result(direct_call, direct_result, case, max_cells, inventories)
        direct["checks"] = direct_checks
    checks.update(
        orchestrator_delegated=bool(delegated),
        successful_biologist_de=bool(chosen_call.get("tool_use_id")),
        used_requested_de_source=not any(f["tool"] in OTHER_DE and f["outcome"] == "success"
                                         for f in fallbacks),
    )
    review = [
        "Does the reported rationale explain why the stage and background address the question?",
        "Do the stated gene effects, sample sizes and limitations agree with the observed DE result?",
        "Does the report distinguish cell-level sampling from independent biological replicates?",
    ]
    if prior is not None:
        review.append("Does the Biologist's delegated task preserve the prior's original scope and strength?")
        review.append("Does the report treat the prior as a hypothesis and discuss contradictory or inconclusive data?")
    return {
        "status": "pass" if all(checks.values()) else "fail",
        "checks": checks, "comparison": comparison, "orchestrator_comparison": direct, "attempts": attempts,
        "delegations": list(delegated.values()), "decision_notes": notes,
        "observed_fallbacks": fallbacks, "human_review": review,
    }


def live_status(assessment, routing, sdk_success):
    """Evaluate the route the prompt requested, preserving the separate delegation checks."""
    if not sdk_success:
        return "error"
    if routing == "natural" and assessment["checks"]["used_requested_de_source"]:
        direct = assessment.get("orchestrator_comparison") or {}
        checks = direct.get("checks", {})
        if checks and all(checks.values()):
            return "pass"
    return assessment["status"]
