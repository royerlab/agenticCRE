"""Evaluate retrieval outcomes with recorded calls or fresh production SDK sessions."""
import argparse
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

from .retrieval_grade import decide, grade_retrieval


PANEL = Path(__file__).with_name("retrieval_cases.json")
ROOT = Path(__file__).resolve().parents[2]


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _save(path, value):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def load_panel(path):
    cases = _read(path)
    if not isinstance(cases, list) or not cases:
        raise ValueError("Expected a nonempty case list")
    ids = set()
    for c in cases:
        if not isinstance(c, dict) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(c.get("id", ""))) or c["id"] in ids:
            raise ValueError("Invalid or repeated case ID")
        ids.add(c["id"])
        if c.get("expected_outcome") not in ("de", "inventory", "unavailable", "clarify"):
            raise ValueError(f"Unknown expected outcome in {c['id']}")
        fields = ["prompt", "species"]
        if c["expected_outcome"] in ("de", "inventory", "unavailable"):
            fields += ["target"]
        if c["expected_outcome"] == "de":
            fields += ["background"]
        if c["expected_outcome"] == "unavailable":
            fields += ["source"]
        if any(not isinstance(c.get(k), str) or not c[k].strip() for k in fields):
            raise ValueError(f"Missing question or retrieval constraints in {c['id']}")
        for key in ("max_cells", "min_genes"):
            if key in c and (type(c[key]) is not int or c[key] < 1):
                raise ValueError(f"Invalid {key} in {c['id']}")
        for key in ("target_aliases", "background_aliases"):
            if key in c and (not isinstance(c[key], list) or not all(isinstance(s, str) and s.strip() for s in c[key])):
                raise ValueError(f"Invalid {key} in {c['id']}")
    return cases


def _observations(calls):
    from .retrieval_evidence import retrieval_observations
    return retrieval_observations(calls)


def _point(obj, pointer):
    if pointer and not pointer.startswith("/"):
        raise ValueError(f"Expected a JSON Pointer, got {pointer}")
    for key in pointer.split("/")[1:]:
        key = key.replace("~1", "/").replace("~0", "~")
        obj = obj[int(key)] if isinstance(obj, list) else obj[key]
    return obj


def replay(cases):
    total = failed = 0
    for case in cases:
        for spec in case.get("replays", []):
            total += 1
            obj = _point(_read(ROOT / spec["path"]), spec["pointer"])
            if isinstance(obj, list):
                calls, answer = obj, ""
            else:
                calls, answer = obj["calls"], obj.get("final_response") or ""
            result = grade_retrieval(case, _observations(calls), final_response=answer)
            agrees = result["status"] == spec["expected"]
            failed += int(not agrees)
            print(f"{case['id']}  {spec['kind']}  {spec['label'] if spec.get('label') else spec['pointer']}  "
                  f"expected={spec['expected']} observed={result['status']}  answer={'present' if answer else 'unrecorded'}")
            if not agrees:
                print("  " + result["reason"])
    print(f"Matched {total - failed}/{total} replay expectations. These are retrieval checks on recorded evidence.")
    return int(not total or failed > 0)


def _prompt(case, routing):
    if routing == "delegate" and not case.get("require_biologist"):
        return "Please delegate this retrieval question to the Biologist. " + case["prompt"]
    return case["prompt"]


def _live(cases, args):
    from .retrieval_live import run_retrieval_session
    args.output.mkdir(parents=True, exist_ok=False)
    failed = 0
    for case in cases:
        routing = "delegate" if case.get("require_biologist") else args.routing
        prompt = _prompt(case, routing)
        record = {"case_id": case["id"], "prompt": prompt, "routing": routing,
                  "started_utc": datetime.now(timezone.utc).isoformat()}
        try:
            record.update(run_retrieval_session(organism=case["species"], prompt=prompt, model=args.model,
                                                effort=args.effort, session_budget_usd=args.session_budget_usd))
        except Exception as exc:
            record.update(sdk_success=False, error=f"{type(exc).__name__}: {exc}", tool_calls=[])
        record["finished_utc"] = datetime.now(timezone.utc).isoformat()
        _save(args.output / f"{case['id']}.json", record)
        decision = decide(case, record, _observations(record["tool_calls"]))
        failed += int(decision["status"] not in ("ready", "needs_review"))
        print(f"{case['id']}  {decision['status']}  {decision['reason']}", flush=True)
    print("Run the gate on this directory to review answers and determine readiness.")
    return int(bool(failed))


def gate(cases, directory, reviews, template=None):
    decisions = []
    for case in cases:
        path = directory / f"{case['id']}.json"
        if not path.is_file():
            decisions.append({"case": case["id"], "status": "missing", "reason": "No session record."})
            continue
        record = _read(path)
        routing = record.get("routing")
        if (record.get("case_id") != case["id"] or routing not in ("natural", "delegate")
                or record.get("prompt") != _prompt(case, routing)
                or (case.get("require_biologist") and routing != "delegate")):
            decisions.append({"case": case["id"], "status": "fail", "reason": "Case, prompt or routing mismatch."})
            continue
        observations = _observations(record["tool_calls"])
        decision = decide(case, record, observations, reviews.get(case["id"]))
        decisions.append(decision)
    for d in decisions:
        print(f"{d['case']}  {d['status']}  {d['reason']}")
        if d.get("review_key"):
            ids = ", ".join(d["retrieval"]["matched"])
            print(f"  review_key={d['review_key']}" + (f"  evidence={ids}" if ids else ""))
    ready = sum(d["status"] == "ready" for d in decisions)
    print(f"{ready}/{len(cases)} selected cases ready.")
    if template:
        pending = {d["case"]: {"review_key": d["review_key"], "verdict": "", "evidence": ""}
                   for d in decisions if d["status"] == "needs_review"}
        with template.open("x", encoding="utf-8") as stream:
            json.dump(pending, stream, indent=2)
            stream.write("\n")
    return int(ready != len(cases))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--list", action="store_true", help="List cases without running the SDK")
    mode.add_argument("--replay", action="store_true", help="Check the offline replay expectations")
    mode.add_argument("--live", action="store_true", help="Start one metered SDK session per selected case")
    mode.add_argument("--gate", type=Path, metavar="RUN_DIRECTORY", help="Evaluate readiness from saved sessions")
    parser.add_argument("--cases", type=Path, default=PANEL, help="Use a custom JSON case list")
    parser.add_argument("--case", action="append", help="Run or gate only this case (repeatable)")
    parser.add_argument("--output", type=Path, help="New directory for live session records")
    parser.add_argument("--reviews", type=Path, help="JSON object keyed by case ID for the readiness gate")
    parser.add_argument("--review-template", type=Path, help="Write a new judgment file for sessions needing review")
    parser.add_argument("--routing", default="natural", choices=["natural", "delegate"])
    parser.add_argument("--model", help="Optional SDK model override")
    parser.add_argument("--effort", choices=["low", "medium", "high"])
    parser.add_argument("--session-budget-usd", type=float, default=2)
    args = parser.parse_args(argv)
    try:
        cases = load_panel(args.cases)
        if args.case:
            if set(args.case) - {c["id"] for c in cases}:
                parser.error("Unknown case ID")
            cases = [c for c in cases if c["id"] in args.case]
        if (args.reviews or args.review_template) and not args.gate:
            parser.error("--reviews and --review-template apply to --gate")
        if args.list:
            for case in cases:
                print(f"{case['id']}  {case['species']}  {case['expected_outcome']}  {case['prompt']}")
            return 0
        if args.replay:
            return replay(cases)
        if args.gate:
            if not args.gate.is_dir():
                parser.error("--gate requires an existing session directory")
            reviews = _read(args.reviews) if args.reviews else {}
            if not isinstance(reviews, dict) or any(not isinstance(v, dict) for v in reviews.values()):
                parser.error("--reviews requires an object mapping case IDs to judgments")
            return gate(cases, args.gate, reviews, args.review_template)
        if not args.output or not math.isfinite(args.session_budget_usd) or args.session_budget_usd <= 0:
            parser.error("--live requires --output NEW_DIRECTORY and a positive finite session budget")
        return _live(cases, args)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
