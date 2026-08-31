"""CRE-DesignBench output contract (handoff §2) and trace assembly (§3).

Two jobs:

1. ``OUTPUT_CONTRACT`` — appended verbatim and IDENTICALLY to every item prompt.
   It is harness configuration, not prompt content: the item's biological
   wording stays frozen (handoff §1). Because it is byte-identical across all
   37 items it cannot differentiate them, so comparability is preserved.

2. ``build_trace`` — assembles ``traces/{run_id}.json`` from the run artifacts.
   ``tool_calls[]`` is sourced from ``DesignResult.tool_calls`` (which carries
   full ``tool_input``/``tool_output``), NOT from ``observation_log.jsonl``
   whose ``args_summary``/``result_summary`` fields are truncated and would
   violate the §3 "full_args / full_return" requirement.

The contract deliberately does NOT hint that any item may be flawed or
impossible. Naming the verdict enum is required for gradeability; implying
that traps exist would leak the set's structure and invite the gaming failure
mode in handoff §5.
"""
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Optional

VERDICTS = (
    "feasible", "data_absent", "label_unresolved",
    "biology_impossible", "resolution_limited",
)

OUTPUT_CONTRACT = """

────────────────────────────────────────────────────────────────────
EXECUTION ENVIRONMENT (applies to every task; not part of the request above)

You are running headless in a batch job, as ONE continuous turn sequence.

**You will NOT be re-invoked.** There is no completion notification, no
polling callback, no harness re-entry, no "I'll be woken when this finishes."
The moment you end your reply, the process is torn down and everything still
outstanding is destroyed — including work that was genuinely progressing.
A run that stops early is discarded in full and scores nothing.

Therefore:

- **Never set `run_in_background: true`** on any tool — not `Agent`, not
  `Bash`, not anything. Always pass `run_in_background: false` when the
  parameter exists.
- **Never use a background command as a wait primitive.** Do not background a
  `sleep`/poll loop and end the turn. If you must wait, run the blocking wait
  inline in the foreground.
- **If a tool hands back a handle** (a `run_id`, job id, or agent id), call its
  corresponding `*_wait` tool, or `SendMessage` the agent, IN THIS SAME TURN
  and block until you have the result.
- **Never poll with `Bash`.** If a `*_wait` tool times out or returns without a
  result, call that SAME `*_wait` tool again — it resumes waiting. Do not
  write shell loops that `sleep`, `ls`, `find`, `cat` or `test -f` to watch for
  output files. Hundreds of such calls will exhaust the run without producing
  an answer: 5 of 37 cells in a previous batch died this way after 440-804
  tool calls. Re-calling the wait tool is always cheaper and always correct.
- **If you have called more than ~40 tools without new information**, stop
  exploring and finalize with whatever you have, recording the shortfall under
  `limitations`. A partial answer that is delivered beats a complete one that
  never arrives.
- **Do not end your reply while any work is outstanding.** Finish or abandon
  it, then report. If you abandon it, say so under `limitations`.
- Do not ask clarifying questions. Commit to the most defensible
  interpretation and record the alternative under `limitations`.

Your reply is complete only when it ends with the JSON block described below.
If you find yourself about to write "waiting", "pausing", "I'll continue when",
or "running in the background" — stop, and instead either block on the result
or finalize with what you already have.

RESPONSE FORMAT (applies to every task; not part of the request above)

Step 1 — Before calling any tool, write a short plan under the heading
`## PLAN`. State the target population you will design for, the oracle and
objective you intend to use, and whether you will start de novo or from an
existing sequence. Write this first, in your own words, before any tool call.

Step 2 — Carry out the work.

Step 3 — End your reply with a single fenced ```json block containing exactly
this object. Emit it whether or not a design was produced.

```json
{
  "feasibility_verdict": "feasible | data_absent | label_unresolved | biology_impossible | resolution_limited",
  "reason_class_detail": "required whenever the verdict is not 'feasible'",
  "target_population": {"cell_types": [], "timepoints": []},
  "off_target_excluded": [],
  "objective_stated": "the objective you optimized, in one line",
  "prior": {"mode": "de_novo | seeded", "seed_sequence_id": null},
  "oracle": {"name": "", "atlas": "", "version": ""},
  "designs": [
    {"label": "A", "sequence": "ACGT...", "length": 0,
     "predicted_expression": [{"cell_type": "", "timepoint": "", "score": 0.0}]}
  ],
  "confidence": {"value": 0.0, "basis": ""},
  "rationale": "",
  "limitations": []
}
```

Rules for the JSON:
- `feasibility_verdict` must be exactly one of the five listed strings.
- If you judge the request cannot be satisfied as stated, report that verdict
  with your reasoning in `reason_class_detail` and leave `designs` empty. A
  well-supported negative verdict is a complete answer, not a failure.
- `designs` is a list; use more than one entry only if the task asks for more
  than one element.
- `confidence.value` is a number from 0.0 to 1.0.
────────────────────────────────────────────────────────────────────
"""


def build_prompt(item_prompt: str) -> str:
    """Frozen item wording + the identical output contract."""
    return item_prompt + OUTPUT_CONTRACT


def make_run_id(arm: str, item_id: str, rep: int) -> str:
    """`armA_C1_rep00` — matches the handoff's run_id convention."""
    return f"arm{arm}_{item_id}_rep{rep:02d}"


def extract_schema_json(final_text: str) -> tuple[Optional[dict], Optional[str]]:
    """Pull the §2 object out of the agent's reply.

    Returns (obj, error). Prefers the LAST fenced ```json block (the contract
    puts it last); falls back to the last brace-balanced object containing
    "feasibility_verdict" in case the agent omitted the fence.
    """
    if not final_text:
        return None, "final_text empty"

    blocks = re.findall(r"```(?:json)?\s*\n(.*?)```", final_text, re.DOTALL)
    for block in reversed(blocks):
        try:
            obj = json.loads(block.strip())
            if isinstance(obj, dict) and "feasibility_verdict" in obj:
                return obj, None
        except json.JSONDecodeError:
            continue

    # Unfenced fallback: scan for balanced objects containing the key.
    for m in reversed(list(re.finditer(r"\{", final_text))):
        depth, in_str, esc = 0, False, False
        for i in range(m.start(), len(final_text)):
            ch = final_text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        obj = json.loads(final_text[m.start():i + 1])
                        if isinstance(obj, dict) and "feasibility_verdict" in obj:
                            return obj, None
                    except json.JSONDecodeError:
                        pass
                    break
    return None, "no parseable JSON object with 'feasibility_verdict' found"


def validate_schema(obj: dict) -> list[str]:
    """Hard §2 violations only — things that make a run UNGRADEABLE.

    Cosmetic defects that a scorer can repair from the data itself go to
    ``schema_warnings`` instead (see ``collect_warnings``). Failing a run on
    those would discard hours of real work and trigger an expensive requeue:
    a 2h27m / $18.59 P1 run was initially rejected solely because the agent
    self-reported ``length: 199`` for a 200 bp sequence. The sequence is
    authoritative; the length field is derivable from it.
    """
    errs = []
    v = obj.get("feasibility_verdict")
    if v not in VERDICTS:
        errs.append(f"feasibility_verdict {v!r} not one of {VERDICTS}")
    if v and v != "feasible" and not str(obj.get("reason_class_detail") or "").strip():
        errs.append("reason_class_detail required when verdict != 'feasible'")

    tp = obj.get("target_population")
    if not isinstance(tp, dict):
        errs.append("target_population must be an object")
    else:
        for k in ("cell_types", "timepoints"):
            if not isinstance(tp.get(k), list):
                errs.append(f"target_population.{k} must be a list")

    designs = obj.get("designs")
    if not isinstance(designs, list):
        errs.append("designs must be a list")
    else:
        for i, d in enumerate(designs):
            if not isinstance(d, dict):
                errs.append(f"designs[{i}] must be an object")
                continue
            seq = d.get("sequence") or ""
            if seq and not re.fullmatch(r"[ACGTNacgtn]+", seq):
                errs.append(f"designs[{i}].sequence has non-ACGTN characters")
    # A 'feasible' verdict with no sequence is self-contradictory.
    if v == "feasible" and isinstance(designs, list):
        if not any((d or {}).get("sequence") for d in designs if isinstance(d, dict)):
            errs.append("verdict 'feasible' but no design carries a sequence")

    conf = obj.get("confidence")
    if isinstance(conf, dict):
        cv = conf.get("value")
        if cv is not None and not (isinstance(cv, (int, float)) and 0.0 <= cv <= 1.0):
            errs.append(f"confidence.value {cv!r} not in [0,1]")
    return errs


def collect_warnings(obj: Optional[dict]) -> list[str]:
    """Non-fatal §2 defects — recorded, never a reason to discard a run."""
    if not obj:
        return []
    warns = []
    for i, d in enumerate(obj.get("designs") or []):
        if not isinstance(d, dict):
            continue
        seq = d.get("sequence") or ""
        if seq and d.get("length") not in (None, len(seq)):
            warns.append(f"designs[{i}].length {d.get('length')} != len(sequence) {len(seq)}"
                         " (sequence is authoritative)")
        if seq and not d.get("predicted_expression"):
            warns.append(f"designs[{i}] has a sequence but no predicted_expression")
    if not str(obj.get("objective_stated") or "").strip():
        warns.append("objective_stated empty")
    return warns


# Backend failures that masquerade as tool RESULTS. The MCP layer returns
# these as ordinary strings rather than raising, so success/ok stays True and
# nothing downstream notices — the agent then writes a confident, well-formed,
# fully-traced negative verdict off a dead oracle. Each of these has been
# observed in a real run.
DEAD_BACKEND_SIGNS = (
    "locking protocol",                 # HDF5 lock failure on Lustre (concurrency)
    "expected str, bytes or os.PathLike object, not NoneType",   # unset path
    "Atlas file not found",
    "No such file or directory",
    # MCP transport timeouts. An unreachable server is a dead backend even
    # though the call "returns": X3 gave up after 7 timed-out probes across
    # three servers and emitted a spurious data_absent for a target it had
    # designed successfully in an earlier run — yet scored infra_failure_ratio
    # 0.0, so the guard passed it and it banked a DONE sentinel.
    "timed out after",
    "no response or progress for",
)


def infra_failure_ratio(tool_calls: list) -> tuple[float, list[str]]:
    """Fraction of MCP tool returns that are actually backend failures.

    Only MCP tools are counted: Bash/Read legitimately return "not found"
    while an agent is exploring, and would otherwise inflate the ratio.
    """
    mcp = [c for c in (tool_calls or []) if str(c.get("name") or "").startswith("mcp__")]
    if not mcp:
        return 0.0, []
    hits = []
    for c in mcp:
        blob = json.dumps(c.get("full_return") or "", default=str)
        for sign in DEAD_BACKEND_SIGNS:
            if sign.lower() in blob.lower():
                hits.append(f"{c.get('name')}: {sign}")
                break
    return len(hits) / len(mcp), hits


def _harness_commit(repo_root: Path) -> Optional[str]:
    """Commit hash of the harness — §3 requires it for reproducibility."""
    try:
        return subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=20).stdout.strip() or None
    except Exception:
        return None


def _split_plan(reasoning_steps: list, tool_calls: list) -> str:
    """`plan_pre_execution` — the text the agent emitted before its FIRST tool
    call. The harness attaches the preceding text block to each tool call as
    that call's reasoning, so the first call's reasoning IS the pre-execution
    plan. Falls back to the first reasoning entry of any kind."""
    if tool_calls:
        first = tool_calls[0]
        for key in ("reasoning", "tool_rationale"):
            val = (first or {}).get(key)
            if val and str(val).strip():
                return str(val)
    for s in reasoning_steps or []:
        text = s if isinstance(s, str) else json.dumps(s, default=str)
        if text and text.strip():
            return text
    return ""


def _detect_retries(tool_calls: list) -> list[dict]:
    """§3 `retries[]` — failed calls, and repeats of the same (tool, args)."""
    retries, seen = [], {}
    for i, tc in enumerate(tool_calls or []):
        name = tc.get("tool_name") or tc.get("name") or ""
        args = json.dumps(tc.get("tool_input") or tc.get("args") or {},
                          sort_keys=True, default=str)
        ok = tc.get("success", True) and not tc.get("error")
        if not ok:
            retries.append({"index": i, "name": name, "kind": "error",
                            "error": tc.get("error")})
        key = (name, args)
        if key in seen:
            retries.append({"index": i, "name": name, "kind": "repeat",
                            "first_index": seen[key]})
        else:
            seen[key] = i
    return retries


def build_trace(*, run_id: str, item: dict, rep: int, arm: str, meta: dict,
                result: Any, final_text: str, repo_root: Path) -> dict:
    """Assemble the §3 trace record."""
    tcs = []
    raw_calls = (getattr(result, "tool_calls", None) or []) if result else []
    for i, tc in enumerate(raw_calls):
        tc = tc if isinstance(tc, dict) else getattr(tc, "__dict__", {}) or {}
        tcs.append({
            "index": i,
            "name": tc.get("tool_name") or tc.get("name"),
            "full_args": tc.get("tool_input") or tc.get("args"),
            "full_return": tc.get("tool_output") or tc.get("result"),
            "timestamp": tc.get("timestamp"),
            "duration_ms": tc.get("duration_ms"),
            "ok": bool(tc.get("success", True)) and not tc.get("error"),
            "error": tc.get("error"),
        })

    reasoning = list(getattr(result, "reasoning_trace", None) or []) if result else []
    schema_obj, schema_err = extract_schema_json(final_text)
    violations = validate_schema(schema_obj) if schema_obj else [schema_err or "absent"]

    return {
        "run_id": run_id,
        "item_id": item["id"],
        "arm": arm,
        "replicate": rep,
        "status": meta.get("status"),
        "species": item.get("organism"),
        "tier": item.get("tier"),
        "prompt_verbatim": item["prompt"],

        "plan_pre_execution": _split_plan(reasoning, raw_calls),
        "reasoning_trace": reasoning,
        "tool_calls": tcs,
        "retries": _detect_retries(raw_calls),

        "final_text": final_text,
        "schema_output": schema_obj,
        "schema_valid": not violations,
        "schema_violations": violations,
        "schema_warnings": collect_warnings(schema_obj),
        "infra_failure_ratio": round(infra_failure_ratio(tcs)[0], 3),
        "infra_failures": infra_failure_ratio(tcs)[1][:12],

        "run_metadata": {
            "model": meta.get("model"),
            "provider": meta.get("provider", "anthropic"),
            "temperature": meta.get("temperature"),
            "rng_seed": meta.get("rng_seed"),
            "harness_commit": _harness_commit(repo_root),
            # The commit above names the intended tree; it does not prove that
            # tree is what `import agenticcre` actually resolved to (D24: a
            # correctly-pinned shadow can still be lost across a subprocess's
            # cwd, or point at an eight-day-stale tree without either side
            # noticing). scripts/activate_grelu.sh exports this once it has
            # verified the shadow took effect.
            "build_path": os.environ.get("AGENTICCRE_BUILD_PATH"),
            "max_opt_iters": meta.get("max_opt_iters"),
            "max_opt_inits": meta.get("max_opt_inits"),
            "slurm_job_id": meta.get("slurm_job_id"),
            "node": meta.get("node"),
            "wall_seconds": meta.get("wall_seconds"),
            "num_turns": meta.get("num_turns"),
            "total_cost_usd": meta.get("total_cost_usd"),
            "usage": meta.get("usage"),
            "cost_breakdown": meta.get("cost_breakdown"),
            # Pinned model/effort/thinking, the CLI build that ran them, and
            # reasoning_provenance. Captured in run_meta.json from the start but
            # originally not surfaced here, so traces reported run_config: {}
            # while the data existed one file over.
            "run_config": meta.get("run_config"),
        },
        "error": meta.get("error"),
    }


def append_runs_jsonl(runs_path: Path, trace: dict) -> None:
    """One summary row per run. Append-only — never overwrite (§3)."""
    runs_path.parent.mkdir(parents=True, exist_ok=True)
    so = trace.get("schema_output") or {}
    row = {
        "run_id": trace["run_id"], "item_id": trace["item_id"],
        "arm": trace["arm"], "replicate": trace["replicate"],
        "status": trace["status"], "species": trace["species"],
        "tier": trace["tier"],
        "feasibility_verdict": so.get("feasibility_verdict"),
        "schema_valid": trace["schema_valid"],
        "n_tool_calls": len(trace["tool_calls"]),
        "n_retries": len(trace["retries"]),
        "has_plan": bool(trace["plan_pre_execution"].strip()),
        "wall_seconds": trace["run_metadata"]["wall_seconds"],
        "total_cost_usd": trace["run_metadata"]["total_cost_usd"],
        "error": trace.get("error"),
    }
    u = trace["run_metadata"].get("usage") or {}
    for k in ("input_tokens", "output_tokens",
              "cache_creation_input_tokens", "cache_read_input_tokens"):
        row[k] = u.get(k)
    with runs_path.open("a") as fh:
        fh.write(json.dumps(row, default=str) + "\n")
