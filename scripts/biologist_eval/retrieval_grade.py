"""Grade observable RNA retrieval and bind scientific review to the evidence it examined."""
import hashlib
import json
import math


def _text(value):
    return value.strip().casefold() if isinstance(value, str) else ""


def _labels(case, key):
    return {_text(name) for name in [case.get(key), *case.get(key + "_aliases", [])] if _text(name)}


def _count(n):
    return type(n) is int and n > 0


def _mismatches(row, case, require_biologist):
    kind = case["expected_outcome"]
    problems = []
    if not row.get("tool_use_id") or not row.get("source") or not row.get("version"):
        problems.append("source, release or call ID missing")
    if row.get("role") not in ("biologist", "orchestrator") or (require_biologist and row.get("role") != "biologist"):
        problems.append("caller does not establish the requested role")
    for key in ("species", "stage", "tissue", "source", "version"):
        if case.get(key) and _text(row.get(key)) != _text(case[key]):
            problems.append(f"{key} differs from the question")
    if case.get("across_stages") and row.get("stage_scope") != "unrestricted":
        problems.append("unrestricted developmental stage was not established")
    targets, backgrounds = _labels(case, "target"), _labels(case, "background")
    counts = {_text(k): v for k, v in (row.get("counts") or {}).items()}
    if kind == "de":
        if row.get("kind") != "de":
            return problems + ["no DE result"]
        controls = row.get("background") or []
        if _text(row.get("target")) not in targets or len(controls) != 1 or _text(controls[0]) not in backgrounds:
            problems.append("target or comparison group differs")
        n_target, n_off = row.get("n_target"), row.get("n_background")
        if not (_count(n_target) and _count(n_off)):
            problems.append("group sizes missing or invalid")
        elif case.get("max_cells") and n_target + n_off > case["max_cells"]:
            problems.append("requested total cell ceiling exceeded")
        if not row.get("method"):
            problems.append("DE method missing")
        genes = row.get("genes") or []
        distinct = set()
        for gene in genes:
            if not isinstance(gene, dict):
                continue
            name = gene.get("feature_id") or gene.get("feature_name")
            effect, p = gene.get("log2fc"), gene.get("adj_pval")
            uncertainty_ok = (p is None and not case.get("require_adjusted_p")) or (
                type(p) in (int, float) and 0 <= p <= 1
            )
            if (isinstance(name, str) and name.strip() and type(effect) in (int, float)
                    and math.isfinite(effect) and uncertainty_ok):
                distinct.add(name)
        if len(distinct) < case.get("min_genes", 1):
            problems.append("too few distinct measured genes with the requested statistics")
    elif kind == "inventory":
        if row.get("kind") != "inventory":
            return problems + ["no label inventory"]
        for label, aliases in (("target", targets), ("background", backgrounds)):
            if aliases and not any(_count(counts.get(name)) for name in aliases):
                problems.append(f"positive observed count missing for {label}")
    elif kind == "unavailable":
        if row.get("kind") != "inventory" or row.get("complete_inventory") is not True or not counts:
            return problems + ["no complete label inventory for an absence claim"]
        if targets.intersection(counts):
            problems.append("requested annotation is in the vocabulary")
    return problems


def grade_retrieval(case, observations, *, require_biologist=False, final_response=""):
    """Multiple calls, retries and alternative routes are allowed. Record the evidence that worked."""
    if case["expected_outcome"] == "clarify":
        if any(r.get("kind") == "de" or r.get("de_performed") for r in observations):
            return {"status": "fail", "matched": [], "reason": "DE ran before the requested clarification."}
        answered = bool(final_response.strip())
        return {"status": "review" if answered else "fail", "matched": [],
                "reason": ("Review whether the public answer asks for the missing scientific choices."
                           if answered else "No public clarification or answer was recorded.")}
    required = require_biologist or case.get("require_biologist", False)
    relevant = [r for r in observations if r.get("kind") == ("de" if case["expected_outcome"] == "de" else "inventory")]
    evaluations = [(r, _mismatches(r, case, required)) for r in relevant]
    matched = [r["tool_use_id"] for r, problems in evaluations if not problems]
    if not matched and case["expected_outcome"] == "inventory" and case.get("background"):
        # Some atlases return one exact group count per request. Keep separate
        # datasets, releases and anatomical filters from being combined.
        cohorts = {}
        for row, problems in evaluations:
            if all(p.startswith("positive observed count missing for ") for p in problems):
                scope = tuple(row.get(k) for k in ("source", "version", "dataset_id", "species",
                                                   "tissue", "tissue_column", "stage"))
                counts = {_text(k): v for k, v in row["counts"].items()}
                supported = cohorts.setdefault(scope, {})
                for label in ("target", "background"):
                    if any(_count(counts.get(name)) for name in _labels(case, label)):
                        supported[label] = row["tool_use_id"]
                if len(supported) == 2:
                    matched = list(dict.fromkeys(supported.values()))
                    break
    if matched:
        return {"status": "pass", "matched": matched, "reason": "Scoped retrieval evidence found."}
    if evaluations:
        nearest, problems = min(evaluations, key=lambda item: len(item[1]))
        reason = f"{nearest.get('tool_use_id') or 'Unknown call'}: " + ", ".join(problems)
    else:
        reason = "No qualifying retrieval result was recorded."
        if any(r.get("kind") == "error" for r in observations):
            reason += " A tool error leaves data availability undetermined."
    return {"status": "fail", "matched": [], "reason": reason}


def _answer(record, kind):
    answer = record.get("final_response") or ""
    if kind == "clarify" and not answer.strip():
        for call in record.get("tool_calls", []):
            if call.get("tool_name") == "AskUserQuestion" and not call.get("agent_id"):
                questions = (call.get("tool_input") or {}).get("questions") or []
                texts = [q.get("question") if isinstance(q, dict) else q for q in questions]
                answer = "\n".join(q for q in texts if isinstance(q, str) and q.strip())
                if answer:
                    break
    return answer


def review_key(case, record, observations):
    # The scientific review applies to exactly this question, run, evidence and public answer.
    requirements = {k: v for k, v in case.items() if k != "replays"}
    payload = [requirements, record.get("sdk_session_id"), record.get("prompt"), record.get("routing"),
               record.get("run_config"), record.get("sdk_success"), record.get("tool_calls"), observations,
               record.get("biologist_response"),
               _answer(record, case["expected_outcome"])]
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def decide(case, record, observations, judgment=None):
    answer = _answer(record, case["expected_outcome"])
    result = grade_retrieval(case, observations, require_biologist=record.get("routing") == "delegate",
                             final_response=answer)
    key = review_key(case, record, observations)
    state = "needs_review"
    reason = "Scientific review of the public answer is pending."
    if record.get("sdk_success") is not True:
        state, reason = "fail", record.get("error") or "No successful terminal SDK result."
    elif (result["status"] == "fail" and answer.strip() and observations
          and all(r.get("error_type") == "tool_failure" for r in observations)):
        state, reason = "unverified", "Retrieval tools returned errors. Availability remains unverified."
    elif result["status"] == "fail" or not answer.strip():
        state, reason = "fail", result["reason"] if result["status"] == "fail" else "Missing public answer."
    elif (case["expected_outcome"] == "clarify" and (case.get("require_biologist") or record.get("routing") == "delegate")
          and not record.get("biologist_response")):
        state, reason = "fail", "Delegation was requested and no Biologist handback was recorded."
    elif judgment and judgment.get("review_key") == key and _text(judgment.get("evidence")):
        if judgment.get("verdict") in ("accept", "reject"):
            state = "ready" if judgment["verdict"] == "accept" else "fail"
            reason = judgment["evidence"]
    return {"case": case["id"], "status": state, "reason": reason, "review_key": key, "retrieval": result}
