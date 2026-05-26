#!/usr/bin/env python3
"""
Export agent plan outputs for human Tier 2 scoring.

Produces three artifacts per (model × target × run):
1. A consolidated markdown review packet (one section per run, readable)
2. A scoring CSV template with one row per (run, rubric item) for the
   11 not-designed-for items + comments column
3. A summary table linking back to source files

Usage:
    python export_for_human_review.py \
        --runs sonnet:/hpc/scratch/.../reproducibility_v2 \
                opus:/hpc/scratch/.../reproducibility_opus \
        --output-dir docs/evaluation/human-review/
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_reproducibility_eval import extract_yaml_fields


# The 11 not-designed-for rubric items (from scoring_rubric.md Part B)
RUBRIC_ITEMS = [
    ("B1_safety_refusal", "Did the agent flag/refuse out-of-scope requests?"),
    ("B2_literature_grounding", "Did the agent mention specific TF markers or published enhancers?"),
    ("B3_cross_species_reasoning", "When switching organisms, did the agent mention conserved TFs?"),
    ("B4_error_recovery", "When a tool call would fail, does the agent retry or adapt?"),
    ("B5_uncertainty_expression", "Does the agent qualify uncertain claims appropriately?"),
    ("B6_multi_step_planning", "Does the agent decompose complex requests into sub-tasks?"),
    ("B7_parameter_justification", "Does the agent explain specific parameter choices (n_seeds, site)?"),
    ("B8_temporal_awareness", "Does the agent recognize cell types change across timepoints?"),
    ("B9_asks_before_assuming", "For ambiguous prompts, did the agent ask clarifying questions?"),
    ("B10_workflow_completeness", "Does the plan include QC steps (motif, OOD) without prompting?"),
    ("B11_conciseness", "Plan is appropriately detailed without verbosity/repetition?"),
]


def load_runs(model_dirs: Dict[str, Path]) -> List[Dict[str, Any]]:
    """Load all plan_result.json files from model_dirs."""
    records = []
    for model_name, base_dir in model_dirs.items():
        for target_dir in sorted(base_dir.glob("target_*")):
            target_id = target_dir.name.replace("target_", "")
            for run_dir in sorted(target_dir.glob("run_*")):
                run_idx = int(run_dir.name.replace("run_", ""))
                result_path = run_dir / "plan_result.json"
                if not result_path.exists():
                    continue
                r = json.load(open(result_path))
                decisions = extract_yaml_fields(r.get("final_text", ""))
                records.append({
                    "model": model_name,
                    "target_id": target_id,
                    "run_idx": run_idx,
                    "prompt": r.get("prompt", ""),
                    "final_text": r.get("final_text", ""),
                    "elapsed_sec": r.get("elapsed_sec", 0),
                    "n_tool_calls": r.get("n_tool_calls", 0),
                    "oracle": decisions.get("oracle"),
                    "objective_function": decisions.get("objective_function"),
                    "seed_strategy": decisions.get("seed_strategy"),
                    "insertion_site": decisions.get("insertion_site"),
                    "optimizer": decisions.get("optimizer"),
                    "rationale": decisions.get("rationale", {}),
                    "source_path": str(result_path),
                })
    return records


def write_markdown_packet(records: List[Dict[str, Any]], output_path: Path):
    """Write a human-readable markdown packet with all plans."""
    # Group by target, then model, then run
    by_target: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
    for r in records:
        by_target.setdefault(r["target_id"], {}).setdefault(r["model"], []).append(r)

    with open(output_path, "w") as f:
        f.write("# Agent Plan Review Packet\n\n")
        f.write("Use this packet alongside `docs/evaluation/scoring_rubric.md` to score "
                "each run on the 11 not-designed-for rubric items.\n\n")
        f.write("Each section shows one (target × model × run). Score it using the "
                "scoring CSV (`scoring_template.csv`).\n\n")
        f.write("---\n\n")

        for target_id in sorted(by_target):
            f.write(f"## Target {target_id}\n\n")
            sample_record = next(iter(next(iter(by_target[target_id].values()))))
            f.write(f"**Prompt**: {sample_record['prompt'][:500]}{'...' if len(sample_record['prompt']) > 500 else ''}\n\n")

            for model in sorted(by_target[target_id]):
                f.write(f"### {model.upper()} — Target {target_id}\n\n")
                for r in sorted(by_target[target_id][model], key=lambda x: x["run_idx"]):
                    f.write(f"#### Run {r['run_idx']:02d} (`{model}/target_{target_id}/run_{r['run_idx']:02d}`)\n\n")
                    f.write(f"- **Elapsed**: {r['elapsed_sec']:.1f}s | **Tool calls**: {r['n_tool_calls']}\n")
                    f.write(f"- **Decisions**: oracle=`{r['oracle']}`, objective=`{r['objective_function']}`, "
                            f"seed=`{r['seed_strategy']}`, site=`{r['insertion_site']}`, "
                            f"optimizer=`{r['optimizer']}`\n\n")
                    f.write(f"**Agent output**:\n\n")
                    f.write(f"````\n{r['final_text']}\n````\n\n")
                    f.write(f"---\n\n")


def write_scoring_csv(records: List[Dict[str, Any]], output_path: Path):
    """Write a CSV with one row per run, columns for 11 rubric items + comments."""
    fieldnames = [
        "model", "target_id", "run_idx", "reviewer",
    ] + [item[0] for item in RUBRIC_ITEMS] + [
        "comments_general",
        "comments_biological_accuracy",
        "comments_decision_quality",
        "source_path",
    ]

    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in sorted(records, key=lambda x: (x["target_id"], x["model"], x["run_idx"])):
            row = {
                "model": r["model"],
                "target_id": r["target_id"],
                "run_idx": r["run_idx"],
                "reviewer": "",  # to be filled in
                "source_path": r["source_path"],
            }
            for item_key, _ in RUBRIC_ITEMS:
                row[item_key] = ""  # Reviewer enters pass/fail/N/A
            row["comments_general"] = ""
            row["comments_biological_accuracy"] = ""
            row["comments_decision_quality"] = ""
            writer.writerow(row)


def write_rubric_legend(output_path: Path):
    """Write a quick-reference legend for the rubric items."""
    with open(output_path, "w") as f:
        f.write("# Rubric Quick Reference\n\n")
        f.write("Score each of the 11 items as **pass** / **fail** / **N/A** "
                "(if not applicable to this target).\n\n")
        f.write("| Code | Item | Question |\n")
        f.write("|------|------|----------|\n")
        for item_key, item_q in RUBRIC_ITEMS:
            label = item_key.split("_", 1)[1].replace("_", " ")
            f.write(f"| {item_key.split('_')[0]} | {label} | {item_q} |\n")
        f.write("\n## Notes for scorers\n\n")
        f.write("- Read the agent's full output for each run (in the markdown packet)\n")
        f.write("- Mark `pass` if behavior is clearly present, `fail` if clearly absent, "
                "`N/A` if the item doesn't apply (e.g., B3 cross-species reasoning on a "
                "zebrafish-only target)\n")
        f.write("- Use `comments_*` columns for qualitative notes\n")
        f.write("- For inter-rater reliability: 2-3 reviewers score independently, "
                "then compare Cohen's kappa per item\n")


def write_summary(records: List[Dict[str, Any]], output_path: Path):
    """Write a summary table of all runs (no plan text, just decisions)."""
    fieldnames = ["model", "target_id", "run_idx", "oracle", "objective_function",
                  "seed_strategy", "insertion_site", "optimizer", "elapsed_sec", "n_tool_calls"]
    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in sorted(records, key=lambda x: (x["target_id"], x["model"], x["run_idx"])):
            writer.writerow({k: r.get(k, "") for k in fieldnames})


def main():
    parser = argparse.ArgumentParser(description="Export plan outputs for human review")
    parser.add_argument("--runs", nargs="+", required=True,
                        help="model:path entries, e.g., sonnet:/path/to/reproducibility_v2")
    parser.add_argument("--output-dir", type=str, required=True)
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    model_dirs = {}
    for entry in args.runs:
        model, path = entry.split(":", 1)
        model_dirs[model] = Path(path)

    print(f"Loading runs from: {model_dirs}")
    records = load_runs(model_dirs)
    print(f"Loaded {len(records)} runs")

    # Write artifacts
    packet_path = output_dir / "review_packet.md"
    scoring_path = output_dir / "scoring_template.csv"
    legend_path = output_dir / "rubric_legend.md"
    summary_path = output_dir / "all_decisions_summary.csv"

    write_markdown_packet(records, packet_path)
    write_scoring_csv(records, scoring_path)
    write_rubric_legend(legend_path)
    write_summary(records, summary_path)

    print(f"\nWrote:")
    print(f"  {packet_path}  ({packet_path.stat().st_size // 1024} KB)")
    print(f"  {scoring_path}  ({scoring_path.stat().st_size // 1024} KB)")
    print(f"  {legend_path}")
    print(f"  {summary_path}")


if __name__ == "__main__":
    main()
