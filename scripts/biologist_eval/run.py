"""Compare production Orchestrator/Biologist behavior on published Zebrahub RNA contrasts."""
import argparse
import json
import math
import multiprocessing
import re
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_CASES = Path(__file__).with_name("cases.json")


def load_cases(path):
    cases = json.loads(Path(path).read_text())
    if not isinstance(cases, list) or not cases:
        raise ValueError("Expected a nonempty JSON list of cases")
    seen = set()
    for case in cases:
        for key in ("id", "timepoint", "dataset", "dataset_id", "dataset_version_id",
                    "target", "background", "prior", "reference"):
            if not isinstance(case.get(key), str) or not case[key].strip():
                raise ValueError(f"Missing or empty case field {key!r}")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", case["id"]) or case["id"] in seen:
            raise ValueError(f"Invalid or repeated case ID {case['id']!r}")
        if case["target"] == case["background"]:
            raise ValueError(f"Identical groups in {case['id']}")
        seen.add(case["id"])
    return cases


def make_prompt(case, arm, cap, routing):
    delegation = "Delegate the expression comparison to the Biologist. " if routing == "delegate" else ""
    prompt = (
        f"{delegation}In public Zebrahub RNA dataset {case['dataset']} at {case['timepoint']}, "
        f"compare annotated '{case['target']}' cells against '{case['background']}' cells. "
        f"Check label availability. Use the available cells up to {cap} total across the two groups. "
        "Report the counts used and the top five genes with their log2 fold changes and adjusted "
        "p-values. Give a brief scientific explanation of the comparison, the observed result, "
        "and one limitation. If a hypothesis is supplied, state whether the measurements support "
        "it, contradict it, or leave it unresolved. Use the observed rankings. If the requested "
        "contrast cannot be run, explain why. Stop after expression analysis."
    )
    if arm == "prior":
        prompt += "\n\nBiological prior to evaluate: " + case["prior"]
    return prompt


def cell_cap(case, max_cells, all_eligible):
    if not all_eligible:
        return max_cells
    counts = case.get("available_cells") or {}
    if any(type(counts.get(k)) is not int or counts[k] < 2 for k in ("target", "background")):
        raise ValueError(f"--all-eligible needs measured counts for both groups in {case['id']}")
    total = counts["target"] + counts["background"]
    if total > 50000:
        raise ValueError(f"{case['id']} has {total} eligible cells; the DE tool supports a 50000-cell total cap")
    return total


def _one(case, arm, settings, output):
    prompt = make_prompt(case, arm, settings["max_cells"], settings["routing"])
    result = dict(case=case, arm=arm, prompt=prompt, **settings)
    result["started_utc"] = datetime.now(timezone.utc).isoformat()
    try:
        from .sdk_session import run_session
        result.update(run_session(case, arm, prompt, settings))
    except Exception as exc:
        result.update(status="error", error=f"{type(exc).__name__}: {exc}", cost_usd=None)
    result["finished_utc"] = datetime.now(timezone.utc).isoformat()
    path = output / f"{case['id']}.{arm}.json"
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    pending.replace(path)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES, help="JSON panel, including biological priors")
    parser.add_argument("--case", action="append", help="Select a case ID (repeatable)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list", action="store_true", help="List cases and observed counts without starting the SDK")
    mode.add_argument("--review-only", type=Path, metavar="RUN_DIRECTORY",
                      help="Rebuild the review from recorded runs without starting the SDK")
    parser.add_argument("--arm", choices=["both", "baseline", "prior"], default="both")
    parser.add_argument("--routing", choices=["delegate", "natural"], default="delegate",
                        help="Request Biologist delegation or leave routing to the orchestrator")
    sampling = parser.add_mutually_exclusive_group()
    sampling.add_argument("--max-cells", type=int, default=1000, help="Total per comparison, from 4 to 50000")
    sampling.add_argument("--all-eligible", action="store_true",
                          help="Use both groups in full, based on their pinned dataset counts")
    parser.add_argument("--model", default="claude-opus-4-7", help="Model ID for both roles")
    parser.add_argument("--effort", choices=["low", "medium", "high"], default="medium")
    parser.add_argument("--session-budget-usd", type=float, default=2, help="SDK budget setting for each live session")
    parser.add_argument("--jobs", type=int, default=1, help="Maximum simultaneous independent SDK processes")
    parser.add_argument("--output", type=Path, help="New directory for the paired review and individual run records")
    args = parser.parse_args(argv)
    if args.review_only:
        from .review import write_review
        try:
            records = [json.loads(path.read_text()) for path in sorted(args.review_only.glob("*.json"))
                       if path.name.endswith((".baseline.json", ".prior.json"))]
            if not records:
                parser.error("No baseline or prior session records in the review directory")
            write_review(records, args.review_only)
        except (OSError, ValueError, KeyError) as exc:
            parser.error(str(exc))
        return 0
    try:
        cases = load_cases(args.cases)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    if args.case:
        unknown = set(args.case) - {c["id"] for c in cases}
        if unknown:
            parser.error("Unknown cases: " + ", ".join(sorted(unknown)))
        cases = [c for c in cases if c["id"] in args.case]
    if args.list:
        for c in cases:
            counts = c.get("available_cells", {})
            print(f"{c['id']}\t{c['timepoint']}\t{c['target']} ({counts.get('target', '?')})"
                  f" vs {c['background']} ({counts.get('background', '?')})")
        return 0
    if (not 4 <= args.max_cells <= 50000 or args.jobs < 1 or
            not math.isfinite(args.session_budget_usd) or args.session_budget_usd <= 0):
        parser.error("Check the total cell cap (4–50000), positive job count and positive finite session budget")
    if not args.output:
        parser.error("A live run requires --output NEW_DIRECTORY")
    settings = {key: getattr(args, key) for key in ("routing", "max_cells", "model", "effort", "session_budget_usd")}
    tasks = []
    for i, case in enumerate(cases):
        try:
            cap = cell_cap(case, args.max_cells, args.all_eligible)
        except ValueError as exc:
            parser.error(str(exc))
        # Alternate first arm across cases; both arms start from independent sessions.
        arms = (("baseline", "prior") if i % 2 == 0 else ("prior", "baseline")) if args.arm == "both" else (args.arm,)
        tasks.extend((case, arm, {**settings, "max_cells": cap, "all_eligible": args.all_eligible}) for arm in arms)
    try:
        args.output.mkdir(parents=True, exist_ok=False)
    except OSError as exc:
        parser.error(str(exc))
    print(f"Running {len(tasks)} live sessions; SDK budget setting ${args.session_budget_usd:g} per session.", flush=True)
    results = []
    with ProcessPoolExecutor(max_workers=min(args.jobs, len(tasks)),
                             mp_context=multiprocessing.get_context("spawn")) as pool:
        futures = [pool.submit(_one, case, arm, config, args.output) for case, arm, config in tasks]
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(result["case"]["id"], result["arm"], result["status"], flush=True)
    from .review import write_review
    write_review(sorted(results, key=lambda r: (r["case"]["id"], r["arm"])), args.output)
    print(args.output / "review.md")
    return int(any(r["status"] != "pass" for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
