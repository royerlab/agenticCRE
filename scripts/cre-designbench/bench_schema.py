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
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Optional

# The STRUCTURED failure signal, read before any string is matched.
#
# The MCP layer sets `is_error` on the result block and the agent copies it
# onto the tool-call record (`agent.py:1247`). `tool_call_error` reads that
# flag, and also an `error` string, `success: False` and a `status` of
# error/failed/cancelled inside the payload. It is the SAME function the
# agent calls to build `metadata.tool_errors`, so the trace and the agent's
# own error list now agree by construction rather than by coincidence. Issue
# #500 opened on a run where those two views disagreed and nothing compared
# them.
#
# This import is deliberately NOT wrapped in try/except. A missing
# `agenticcre` has to raise here, because the fallback would be the exact
# defect this module is fixing: the ratio reverting to string matching alone
# and reporting a confident 0.0.
from agenticcre.tool_results import tool_call_error

VERDICTS = (
    "feasible", "data_absent", "label_unresolved",
    "biology_impossible", "resolution_limited",
)

# `off_target_excluded` in the contract below is deliberately left without a
# definition IN THE PROMPT. The field is the whole of BIO-6 in the reviewer
# rubric (analysis/designbench-review/make_review_v2.py:1475), and BIO-6 step 4
# asks whether a SIBLING label in that list fits the requested population
# better than the chosen target does. A prompt bullet narrowing the field to
# "the populations you scored against" would forbid exactly the reading BIO-6
# depends on, and OUTPUT_CONTRACT reaches every agent prompt byte-identically,
# so the wording changes what every run4 agent decides. Run3 ran without any
# such bullet. The field is defined for humans in
# analysis/designbench-review/REVIEWER-GUIDE.md under BIO-6: the scored
# background panel PLUS any sibling considered for the target and set aside,
# named even if unscored. `collect_warnings` checks its shape only, never its
# membership.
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
    # The other direction. The contract mandates an `oracle` block at all
    # times and nothing checked it: a delivered sequence whose oracle is
    # unnamed is ungradeable, because the score it was selected on cannot be
    # recovered or re-predicted from the sequence alone. This is the ONLY new
    # hard rule, and it discards no completed run — over the 37 run3 traces it
    # adds 0 violations and flips 0 `schema_valid` values.
    if isinstance(designs, list) and any(
            (d or {}).get("sequence") for d in designs if isinstance(d, dict)):
        oracle = obj.get("oracle")
        if not (isinstance(oracle, dict) and str(oracle.get("name") or "").strip()):
            errs.append("a design carries a sequence but oracle.name is absent")

    conf = obj.get("confidence")
    if isinstance(conf, dict):
        cv = conf.get("value")
        if cv is not None and not (isinstance(cv, (int, float)) and 0.0 <= cv <= 1.0):
            errs.append(f"confidence.value {cv!r} not in [0,1]")
    return errs


def collect_warnings(obj: Optional[dict],
                     tool_calls: Optional[list] = None) -> list[str]:
    """Non-fatal §2 defects — recorded, never a reason to discard a run.

    Everything here used to hang off ``designs``, so a run that refused and
    returned ``designs: []`` had no warning path at all: 15 of the 37 run3
    traces refused that way, and 35 of 37 carry zero warnings, which reads as
    a clean run. The checks below apply to a refusal too.

    ``tool_calls`` is optional and defaults to None so every existing caller
    keeps working; the call-dependent check is skipped when it is None rather
    than reported as passing.
    """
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

    verdict = obj.get("feasibility_verdict")
    designs = obj.get("designs") if isinstance(obj.get("designs"), list) else []
    seqs = [d for d in designs
            if isinstance(d, dict) and (d.get("sequence") or "")]

    # Mirror of the "feasible with no sequence" violation, for the verdicts
    # that assert the target does not exist. Kept non-fatal on purpose: a
    # refusal may legitimately ship a nearest-feasible element and label it as
    # such (C3 shipped two). The reviewer still has to be told it did.
    if verdict in ("data_absent", "label_unresolved", "biology_impossible") and seqs:
        warns.append(f"verdict {verdict!r} but {len(seqs)} design(s) carry a sequence")

    # The `oracle` block is mandated by the contract and was never inspected.
    # These three fire on ZERO run3 traces — they are run4 guards, and no
    # claim about run3 may cite them.
    oracle = obj.get("oracle") if isinstance(obj.get("oracle"), dict) else {}
    for key in ("name", "atlas", "version"):
        if not str(oracle.get(key) or "").strip():
            warns.append(f"oracle.{key} empty")

    # A refusal that rests on the oracle without ever scoring anything.
    # armA_L5, N1 and N2 each shipped 0 violations and 0 warnings while
    # asserting data_absent on the oracle's behalf; their only
    # prediction-server calls were decima_list_celltypes and
    # decima_filter_tasks, neither of which scores a sequence.
    if verdict in ("data_absent", "resolution_limited") and tool_calls is not None:
        # Match the TOOL segment, not the whole name: every tool on the
        # `prediction` server would otherwise match "predict", including
        # decima_list_celltypes, which scores nothing.
        scored = [c for c in tool_calls
                  if any(k in str((c or {}).get("name") or "").rsplit("__", 1)[-1]
                         for k in ("predict", "optimize"))]
        if not scored:
            warns.append(f"verdict {verdict!r} rests on the oracle, but the run "
                         "made no predict/optimize call")

    # Shape only, never membership: `off_target_excluded` holds the scored
    # background panel PLUS any sibling considered for the target and set
    # aside, so a checker cannot tell a wrong entry from a deliberate one.
    # Both list checks fire on ZERO run3 traces; do not cite them either.
    ote = obj.get("off_target_excluded")
    if ote is not None and not isinstance(ote, list):
        warns.append("off_target_excluded must be a list")
    elif isinstance(ote, list):
        tp = obj.get("target_population")
        targets = {str(c).strip().lower()
                   for c in ((tp.get("cell_types") or []) if isinstance(tp, dict) else [])}
        for entry in ote:
            if str(entry).strip().lower() in targets:
                warns.append(f"off_target_excluded lists the target {entry!r}")
        if seqs and not ote:
            warns.append("designs carry sequences but off_target_excluded is empty")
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
    # Three further classes, each observed in run3 with ok=True and
    # error=None, so no other field flagged them. Measured over the 37 run3
    # traces by RECOMPUTING the ratio from each trace's own tool_calls:
    #   12 oversized returns on MCP names (the payload is DISCARDED and the
    #      agent is handed a path), 13 events across all tools
    #    7 CUDA OOM inside a decima_optimize_seeds_wait result
    #   15 Python TypeErrors from an MCP wrapper called with a wrong kwarg
    # Together with the two absent MCP returns handled in
    # `infra_failure_ratio`, these classes add 36 MCP hits (44 -> 80) and
    # newly flip 3 traces from zero: armA_C4 0.008, armA_N2 0.200,
    # armA_Z4 0.026. Two of the three signs drive those flips; all 7 CUDA OOM
    # hits sit in armA_C3, armA_P4 and armA_T1, which were already nonzero, so
    # that sign raises the hit total and no trace's zero.
    #
    # WHAT THESE SIGNS DO NOT EXPLAIN. The 34 zeros the run3 corpus SHIPPED
    # are mostly stale values, not unmatched failures: run3 ran a harness
    # whose sign list predates 5568767 and so lacked "no response or progress
    # for". Recomputing with the sign list that existed before these three
    # additions already makes 22 of 37 traces nonzero. And armA_X5 reads
    # 0.500 under that older list too, so these additions move NO run across
    # the >=0.5 abort gate in run_bench_task.py.
    "exceeds maximum allowed tokens",
    "CUDA out of memory",
    "got an unexpected keyword argument",
)

# The subset that names a BACKEND failure wherever it appears. Used for the
# non-MCP calls only. "No such file or directory" and "timed out after" are
# excluded on purpose: on Bash and Read they are ordinary exploration, which
# is the same reason `infra_failure_ratio` filters to mcp__ names. Reusing the
# full list on non-MCP calls reported 38 run3 hits, 15 of them a not-found on
# Bash/Read and 13 a Bash timeout.
BACKEND_ONLY_SIGNS = (
    "locking protocol",
    "exceeds maximum allowed tokens",
    "CUDA out of memory",
    "got an unexpected keyword argument",
)

# A backend that ANSWERED, but from a degraded source. The call returned
# usable structure, so it must not enter the failure ratio. It must not stay
# invisible either: jaspar_scan fell back to a hardcoded E-box-only regex set
# with a constant placeholder p-value of 1e-4 in 126 returns across 16 of the
# 37 run3 traces, 15 of which shipped infra_failure_ratio 0.0.
DEGRADED_BACKEND_SIGNS = (
    '"database": "fallback_basic"',
)


def sign_list_fingerprint(dead: Optional[tuple] = None,
                          degraded: Optional[tuple] = None) -> str:
    """Short hash of the sign lists that produced a health field.

    `infra_failure_ratio` is computed once in `build_trace` and never
    recomputed, so every sign added here enlarges the stale surface of every
    trace already on disk. Stamping the fingerprint into the trace lets a
    later reader tell that a 0.0 is a generation behind instead of a
    measurement. It does not make the field fresh; it makes staleness
    detectable.
    """
    dead = DEAD_BACKEND_SIGNS if dead is None else dead
    degraded = DEGRADED_BACKEND_SIGNS if degraded is None else degraded
    blob = json.dumps([list(dead), list(degraded)], sort_keys=True)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def _return_blob(call: dict) -> Optional[str]:
    """JSON text of a tool return, or None when the return itself is absent."""
    ret = (call or {}).get("full_return")
    if ret is None:
        return None
    return json.dumps(ret, default=str)


def _sign_hit(blob: str) -> Optional[str]:
    """The first DEAD_BACKEND_SIGNS entry present in a return blob."""
    for sign in DEAD_BACKEND_SIGNS:
        if sign.lower() in blob.lower():
            return sign
    return None


def infra_failure_ratio(tool_calls: list) -> tuple[Optional[float], list[str]]:
    """Fraction of MCP tool returns that are actually backend failures.

    THREE signals, in order of trust. A call counts once, whichever fires.

    1. An ABSENT return. A missing return is not a result.
    2. A ``structured_error`` recorded on the call by ``build_trace``, from
       the MCP ``is_error`` flag and the payload's own error fields.
    3. A ``DEAD_BACKEND_SIGNS`` string in the return text.

    Signal 2 is what this fix adds, for issue #500. Before it, a backend
    failure counted only if its text contained a known string, so the
    ENCODE SCREEN outage of 2026-11-07 — 4 of 16 ``mammalian_known_cres``
    calls dead, all four recorded in the agent's own ``metadata.tool_errors``
    — scored 0.0. Every failure mode joined the list only after it had been
    missed once. A structured flag is set by the layer that failed, so it
    needs no prior sighting.

    The DENOMINATOR stays MCP-only: Bash/Read legitimately return "not found"
    while an agent is exploring, and folding every tool in dilutes the ratio
    (measured on run3: armA_X5 drops 0.500 -> 0.333). Non-MCP backend
    failures are reported by ``other_tool_failures`` instead, so the filter
    hides nothing.

    Returns ``(None, [])`` when the run made NO MCP call. There is no
    denominator, so there is no ratio; 0.0 would read as "measured, and
    clean". See ``unclassified_infra_failures`` for the coverage figure that
    belongs beside the ratio.
    """
    mcp = [c for c in (tool_calls or []) if str(c.get("name") or "").startswith("mcp__")]
    if not mcp:
        return None, []
    hits = []
    for c in mcp:
        blob = _return_blob(c)
        if blob is None:
            # `full_return or ""` used to turn a missing return into "", which
            # matches nothing. A missing return is not a result. 4 run3 calls
            # carried one: Bash in L3 and P2, decima_optimize_seeds_wait in
            # L6 and Z3.
            hits.append(f"{c.get('name')}: full_return absent")
            continue
        sign = _sign_hit(blob)
        if sign is not None:
            hits.append(f"{c.get('name')}: {sign}")
            continue
        # Reached only when no sign matched. A trace written before this
        # field existed carries no `structured_error`, so every run3 count
        # measured by the tests below is unchanged by this branch.
        structured = (c or {}).get("structured_error")
        if structured:
            hits.append(f"{c.get('name')}: unlisted tool error: "
                        f"{str(structured)[:160]}")
    return len(hits) / len(mcp), hits


def unclassified_infra_failures(tool_calls: list) -> list[str]:
    """MCP failures that the SIGN LIST did not name — the ratio's coverage.

    A ratio with no coverage figure cannot be read: 0.0 means "no failures"
    and "no failure I can see" equally. This counts the MCP calls that
    ``structured_error`` caught and no ``DEAD_BACKEND_SIGNS`` entry matched.

    A non-zero count says the sign list is behind the failures the harness is
    actually hitting, and names them, so the next outage does not need its own
    string added after the fact. An absent return is NOT counted here: it is
    already named exactly by the ratio.
    """
    out = []
    for c in tool_calls or []:
        if not str((c or {}).get("name") or "").startswith("mcp__"):
            continue
        blob = _return_blob(c)
        if blob is None:
            continue
        if _sign_hit(blob) is not None:
            continue
        structured = (c or {}).get("structured_error")
        if structured:
            out.append(f"{c.get('name')}: {str(structured)[:160]}")
    return out


INFRA_GATE_THRESHOLD = 0.5


def infra_gate_verdict(ratio: Optional[float],
                       threshold: float = INFRA_GATE_THRESHOLD) -> str:
    """Three outcomes for the run guard, never two.

    ``not_computed`` is the one issue #500 was missing. The guard read
    ``trace.get("infra_failure_ratio", 0.0)``, so a trace with no ratio took
    the same path as a trace measured clean. A boolean pass/fail cannot carry
    "I did not measure this", and a guard that reports a pass it never ran is
    worse than no guard.

    A ``not_computed`` run is NOT failed here. No MCP call is not evidence of
    a dead backend. It is recorded so a reader can see the guard did not run.
    """
    if ratio is None:
        return "not_computed"
    return "failed" if ratio >= threshold else "passed"


def other_tool_failures(tool_calls: list) -> list[str]:
    """BACKEND failures on the NON-MCP calls the ratio excludes by design.

    Reported apart from the ratio, never folded into it. Uses
    ``BACKEND_ONLY_SIGNS``, not the full list: on run3 the full list gives 38
    hits of which 15 are a not-found on Bash/Read and 13 a Bash timeout —
    exploration, not a dead backend. The narrowed set gives 12: 4 Bash and 3
    TaskOutput CUDA OOMs, 1 oversized Read, 1 Bash locking protocol, 1 Agent
    kwarg TypeError, and the 2 absent Bash returns.
    """
    out = []
    for c in tool_calls or []:
        if str((c or {}).get("name") or "").startswith("mcp__"):
            continue
        blob = _return_blob(c)
        if blob is None:
            out.append(f"{c.get('name')}: full_return absent")
            continue
        for sign in BACKEND_ONLY_SIGNS:
            if sign.lower() in blob.lower():
                out.append(f"{c.get('name')}: {sign}")
                break
    return out


def degraded_backend_returns(tool_calls: list) -> list[str]:
    """Calls that answered from a fallback source, on ANY tool.

    Matched on the field the tool itself set, after dropping JSON escaping,
    NOT on the bare token: 18 further run3 returns merely quote
    "fallback_basic" while relaying a sub-agent caveat (11 Agent, 6 Read, 1
    Bash), and those calls did not come from the fallback themselves. The
    field form gives 126 returns, all from mcp__analysis__jaspar_scan; the
    bare token gives 144.
    """
    out = []
    for c in tool_calls or []:
        blob = _return_blob(c)
        if blob is None:
            continue
        probe = blob.replace("\\", "")
        for sign in DEGRADED_BACKEND_SIGNS:
            if sign in probe:
                out.append(f"{c.get('name')}: {sign}")
                break
    return out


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
        ret = tc.get("tool_output")
        if ret is None:
            ret = tc.get("result")
        tcs.append({
            "index": i,
            "name": tc.get("tool_name") or tc.get("name"),
            "full_args": tc.get("tool_input") or tc.get("args"),
            "full_return": ret,
            "timestamp": tc.get("timestamp"),
            "duration_ms": tc.get("duration_ms"),
            "ok": bool(tc.get("success", True)) and not tc.get("error"),
            "error": tc.get("error"),
            # The MCP layer's own verdict on this call, carried into the
            # trace so the health fields can read a FLAG instead of guessing
            # from text. `ok` above reads `success`/`error`, which
            # AgenticCREAgent._record_call_outcome now writes (issue #503);
            # a trace built from a run that predates that fix still carries
            # no `success`, so `ok` is True there and cannot serve.
            # Normalised here because a record may name its payload
            # `tool_output` or `result`.
            "structured_error": tool_call_error({
                "tool_output": ret,
                "is_error": tc.get("is_error"),
                "success": tc.get("success"),
            }),
        })

    reasoning = list(getattr(result, "reasoning_trace", None) or []) if result else []
    schema_obj, schema_err = extract_schema_json(final_text)
    violations = validate_schema(schema_obj) if schema_obj else [schema_err or "absent"]
    infra_ratio, infra_hits = infra_failure_ratio(tcs)
    unclassified = unclassified_infra_failures(tcs)
    other_fails = other_tool_failures(tcs)
    degraded = degraded_backend_returns(tcs)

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
        "schema_warnings": collect_warnings(schema_obj, tcs),
        # `null`, never 0.0, when the run made no MCP call. A reader must be
        # able to tell "measured, and clean" from "there was nothing to
        # measure"; 0.0 says the first while meaning the second.
        "infra_failure_ratio": None if infra_ratio is None else round(infra_ratio, 3),
        "infra_failure_ratio_note": (
            "not computed: the run made no MCP call, so the ratio has no "
            "denominator" if infra_ratio is None else None),
        "infra_failures": infra_hits[:12],
        # The ratio's COVERAGE. How many of the failures above the sign list
        # could not name, caught only by the MCP error flag. Non-zero means
        # the sign list is behind the failures this harness is hitting, and
        # that the ratio would have under-reported before issue #500.
        "n_infra_unclassified": len(unclassified),
        "infra_unclassified": unclassified[:12],
        # Reported separately so the mcp__-only denominator cannot hide them.
        "n_other_tool_failures": len(other_fails),
        "other_tool_failures": other_fails[:12],
        "n_degraded_backend_returns": len(degraded),
        "degraded_backend_returns": degraded[:12],
        # Which sign lists produced the four fields above. Everything above is
        # computed once, here, and never recomputed, so a reader comparing
        # this stamp against the current lists can tell a stale 0.0 from a
        # measured one.
        "health_sign_list_fingerprint": sign_list_fingerprint(),

        "run_metadata": {
            "model": meta.get("model"),
            "provider": meta.get("provider", "anthropic"),
            "temperature": meta.get("temperature"),
            "rng_seed": meta.get("rng_seed"),
            "harness_commit": _harness_commit(repo_root),
            # The commit above names the INTENDED tree. It does not prove that
            # tree is what `import agenticcre` resolved to: a correctly-pinned
            # shadow can still be lost across a subprocess's cwd, or point at a
            # weeks-stale tree without either side noticing.
            # scripts/activate_grelu.sh exports this once it has verified the
            # shadow took effect.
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


_LAST_APPENDED_AT = 0.0


def _next_appended_at() -> float:
    """Wall clock, forced strictly increasing within this process.

    Wall clock, so a consumer can order rows written by different array cells
    without coordinating with them. Strictly increasing, so two appends for one
    run_id in one process cannot tie and leave the rule undefined.
    """
    global _LAST_APPENDED_AT
    now = time.time()
    if now <= _LAST_APPENDED_AT:
        now = _LAST_APPENDED_AT + 1e-6
    _LAST_APPENDED_AT = now
    return now


def append_runs_jsonl(runs_path: Path, trace: dict) -> None:
    """One row per run ATTEMPT. Append-only — never overwrite (§3).

    It stays a plain append. Concurrent array cells share this file on Lustre,
    which has no POSIX file locking (submit_bench.slurm runs the array at %4),
    so a read-modify-write here would silently drop another cell's row.

    Because it is append-only, a requeued cell leaves several rows for one
    run_id whose fields disagree: run3 holds 52 rows for 37 run_ids, armA_Z5
    five times, and armA_X5 twice with two DIFFERENT verdicts (data_absent /
    27 calls / $2.76 and resolution_limited / 6 calls / $1.45). Resolving
    those needs a rule, and `appended_at` is what makes the rule explicit
    rather than incidental: newest-first. Measured against each run's own
    trace over all 37 run_ids, newest-first disagrees on 0, max-tool-calls
    on 2 (X5, P3) and first-wins on 11. The three production consumers
    (make_review_v2, make_portal, make_packet) key on item_id and already take
    the last row, so this documents the rule they use; it changes no verdict.

    No second on-disk artifact is written. A per-run runs/{run_id}.json plus a
    reader that prefers it returns 2 runs and silently drops 35 after two
    cells are requeued, because run_bench_task.py skips DONE cells under the
    same --out.
    """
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
    row["appended_at"] = _next_appended_at()
    with runs_path.open("a") as fh:
        fh.write(json.dumps(row, default=str) + "\n")
