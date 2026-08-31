"""D01 — tool-call records must carry their own outcome.

``AgenticCREAgent`` appends a record to ``DesignResult.tool_calls`` for every
``ToolUseBlock`` it sees, then binds the payload back when the matching
``ToolResultBlock`` arrives. The record carried no outcome field, and
``is_error`` — which all four result handlers already bind — reached only
``tool_calls.jsonl`` via ``_direct_log``. The bench consumer
(``scripts/cre-designbench/bench_schema.py``) computes

    ok = bool(tc.get("success", True)) and not tc.get("error")

so every call defaulted to ok. Over the 37 run3 bench traces that is 3474
calls, 3474 ok=true, 0 ok=false — including 39 hard 1800 s MCP aborts and 15
Python tracebacks.

The corpus-backed checks are skipped when the read-only run3 corpus is not
mounted, so CI stays green without it.
"""
import importlib.util
import json
from pathlib import Path

import pytest

from agenticcre.agent import AgenticCREAgent

try:
    from claude_agent_sdk import (
        AssistantMessage,
        ToolResultBlock,
        ToolUseBlock,
        UserMessage,
    )
except ImportError:  # pragma: no cover - SDK is a hard dependency in CI
    AssistantMessage = ToolResultBlock = ToolUseBlock = UserMessage = None

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_SCHEMA = REPO_ROOT / "scripts" / "cre-designbench" / "bench_schema.py"

# Read-only run3 corpus. Never written to by these tests.
CORPUS = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos"
    "/agenticCRE-cre-designbench/results/cre-designbench/run3"
)
# C1's tool_calls.jsonl holds the single is_error=true event of that session:
# a 1800 s MCP idle-timeout abort of mcp__optimization__decima_optimize.
C1_TOOL_CALLS = (
    CORPUS / "C1" / "rep0" / "session_20260802_013150_f34f4fe8" / "tool_calls.jsonl"
)
C1_ABORTED_ID = "toolu_014gKGwXHWFia2Vc8TcWbYFV"

requires_corpus = pytest.mark.skipif(
    not CORPUS.exists(), reason="run3 corpus not mounted on this host"
)


def _load_bench_schema():
    spec = importlib.util.spec_from_file_location("bench_schema", BENCH_SCHEMA)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _agent():
    """A real agent. No log_dir, so ``_hooks`` is ReasoningCaptureHooks and
    ``_direct_log`` / ``write_observation`` never touch the filesystem."""
    return AgenticCREAgent(verbose=False)


def _issue(agent, tool_use_id, tool_name="mcp__optimization__decima_optimize"):
    """Drive one tool_use through the real append site."""
    agent._process_message(
        AssistantMessage(
            content=[ToolUseBlock(id=tool_use_id, name=tool_name, input={})],
            model="test",
        )
    )


def _deliver(agent, tool_use_id, content, is_error, *, via_fallback=False):
    """Drive one tool result through the real result handler.

    ``via_fallback`` uses ``UserMessage.tool_use_result`` — the legacy
    dict-shaped delivery, which is the second delivery a tool_use_id receives.
    """
    if via_fallback:
        msg = UserMessage(
            content=[],
            tool_use_result={
                "tool_use_id": tool_use_id,
                "content": content,
                "is_error": is_error,
            },
        )
    else:
        msg = UserMessage(
            content=[
                ToolResultBlock(
                    tool_use_id=tool_use_id, content=content, is_error=is_error
                )
            ]
        )
    agent._process_message(msg)


def _bench_ok(tc):
    """The exact expression bench_schema.build_trace uses for a call's ok."""
    return bool(tc.get("success", True)) and not tc.get("error")


# =====================================================================
# Check 1 — telemetry end to end, through bench_schema.build_trace
# =====================================================================
@requires_corpus
def test_c1_abort_reaches_the_bench_trace_as_a_failure():
    """Replay C1's real tool_calls.jsonl and build the bench trace from it.

    Asserts on BOTH sides of the outcome, which is what makes the check
    mutation-proof: the aborted call must read ok=false with error text and a
    kind="error" retry, AND every call that did return must read ok=true.
    Deleting ``call["success"] = not is_error`` leaves ``success`` at its
    initial None, so ``bool(None)`` turns the healthy calls ok=false and this
    test goes red again on that mutation alone.
    """
    events = [json.loads(ln) for ln in C1_TOOL_CALLS.read_text().splitlines() if ln.strip()]
    starts, ends, err_text = [], [], {}
    seen = set()
    for ev in events:
        tid = ev.get("tool_use_id")
        if ev.get("event") == "tool_start" and tid not in seen:
            seen.add(tid)
            starts.append(ev)
        elif ev.get("event") == "tool_end":
            ends.append(ev)
        elif ev.get("event") == "tool_failure" and ev.get("error"):
            err_text[tid] = ev["error"]

    assert C1_ABORTED_ID in err_text, "corpus changed: C1 no longer holds the abort"
    assert any(
        ev.get("tool_use_id") == C1_ABORTED_ID and ev.get("is_error") is True
        for ev in ends
    ), "corpus changed: C1's abort no longer carries is_error=true"

    agent = _agent()
    for ev in starts:
        _issue(agent, ev["tool_use_id"], ev.get("tool_name") or "Bash")
    for ev in ends:
        tid = ev["tool_use_id"]
        is_error = bool(ev.get("is_error"))
        _deliver(
            agent,
            tid,
            err_text.get(tid) if is_error else '{"ok": true}',
            is_error,
        )

    bench = _load_bench_schema()
    trace = bench.build_trace(
        run_id="armA_C1_rep00",
        item={"id": "C1", "prompt": "replay", "organism": "zebrafish", "tier": 1},
        rep=0,
        arm="armA",
        meta={"status": "ok"},
        result=agent._result,
        final_text="",
        repo_root=REPO_ROOT,
    )

    by_index = {c["index"]: c for c in trace["tool_calls"]}
    aborted = [
        c
        for i, c in by_index.items()
        if agent._result.tool_calls[i]["tool_use_id"] == C1_ABORTED_ID
    ]
    assert len(aborted) == 1
    call = aborted[0]

    assert call["ok"] is False, "the 1800s abort must not reach the trace as ok"
    assert call["error"], "the abort text must reach the trace"
    assert "1800s" in call["error"]
    assert call["timestamp"], "the call must carry when it was issued"
    assert call["duration_ms"] is not None, "the call must carry how long it took"

    assert any(r.get("kind") == "error" for r in trace["retries"]), (
        "a failed call must be classified kind='error' in retries[]"
    )

    # The other side of the mutation guard: calls that returned stay ok.
    healthy = [c for i, c in by_index.items() if c is not call]
    assert healthy, "replay produced no healthy calls to compare against"
    assert all(c["ok"] is True for c in healthy), (
        "a call that returned normally must still read ok=true"
    )


# =====================================================================
# Check 2 — a second delivery must not bury a recorded failure
# =====================================================================
def test_repeat_delivery_does_not_clobber_a_recorded_failure():
    """3331 of run3's 4596 non-null tool_use_ids get a second delivery whose
    is_error is None. ``not None`` is True, so an unguarded outcome write on
    that second bind flips a recorded failure back to success. The outcome
    fields must sit inside the same ``overwrite or "tool_output" not in call``
    guard that already protects the payload.
    """
    agent = _agent()
    abort = (
        'MCP server "optimization" tool "decima_optimize" sent no response or '
        "progress for 1800s; aborting."
    )
    _issue(agent, "toolu_dup")
    _deliver(agent, "toolu_dup", abort, True)
    _deliver(agent, "toolu_dup", abort, None, via_fallback=True)

    call = agent._result.tool_calls[0]
    assert _bench_ok(call) is False, (
        "a second delivery with is_error=None must not make the call read ok"
    )
    assert call["success"] is False
    assert call["error"] and "1800s" in call["error"]


def test_single_delivery_records_the_outcome_both_ways():
    """The plain cases: one error result, one clean result."""
    agent = _agent()
    _issue(agent, "toolu_bad")
    _deliver(agent, "toolu_bad", "Traceback (most recent call last): TypeError", True)
    _issue(agent, "toolu_good", tool_name="mcp__discovery__list_celltypes")
    _deliver(agent, "toolu_good", '{"celltypes": ["MHB"]}', False)

    bad, good = agent._result.tool_calls
    assert bad["success"] is False and bad["error"]
    assert _bench_ok(bad) is False
    assert good["success"] is True and good["error"] is None
    assert _bench_ok(good) is True
    for call in (bad, good):
        assert call["timestamp"]
        assert call["duration_ms"] is not None


def test_call_that_never_returns_is_not_graded_as_clean():
    """``success`` starts as None, not True, so a call that never receives a
    result stays visibly unfinished instead of reading as a success. 4 of
    run3's 3474 calls are in that state and none of them returned."""
    agent = _agent()
    _issue(agent, "toolu_orphan")
    call = agent._result.tool_calls[0]
    assert call["success"] is None
    assert _bench_ok(call) is False


def test_observation_log_agrees_with_the_trace_on_a_failed_call(tmp_path):
    """The rebuild path must not contradict the trace.

    ``FileLoggingHooks.rebuild_observation_log_from_tool_calls`` derived
    ``success`` a second, independent way — ``tool_output is not None`` — which
    reads True for a FAILED call, because a failed call also carries a payload:
    its error text. So observation_log.jsonl said ok and trace.json said
    failed, for the same call, by construction. cli/review.py:283 renders a
    tick from the observation log and make_review_v2.py:1363 computes
    ``ok = o.get("success") is not False`` from it, so both reviewer-facing
    artifacts graded the 1800 s abort as clean.

    The record now prefers the authoritative field written by
    ``_record_call_outcome``, and carries the duration the call recorded.
    """
    from agenticcre.hooks import FileLoggingHooks

    agent = _agent()
    _issue(agent, "toolu_bad", tool_name="mcp__optimization__decima_optimize")
    _deliver(agent, "toolu_bad",
             "MCP tool decima_optimize: no response or progress for 1800s",
             is_error=True)
    _issue(agent, "toolu_good", tool_name="mcp__prediction__decima_predict")
    _deliver(agent, "toolu_good", '{"target_mean": 0.9}', is_error=False)
    calls = agent._result.tool_calls

    log = tmp_path / "observation_log.jsonl"
    hooks = FileLoggingHooks()
    hooks.observation_log_file = log
    hooks.rebuild_observation_log_from_tool_calls(calls)

    recs = [json.loads(ln) for ln in log.read_text().splitlines() if ln.strip()]
    assert len(recs) == 2
    by_tool = {r["tool"]: r for r in recs}
    bad = by_tool["decima_optimize"]
    good = by_tool["decima_predict"]

    # The whole point: the two artifacts must not disagree.
    assert bad["success"] is False, (
        "the observation log must not grade the 1800s abort as a success while "
        "the trace grades it a failure"
    )
    assert good["success"] is True, "a call that returned must still read ok"
    # make_review_v2.py:1363 and cli/review.py:283 read exactly this field.
    assert (bad["success"] is not False) is False
    assert bad["duration_s"] is not None, "the recorded duration must survive"


# =====================================================================
# D01 mechanism 2 — report assembly must not drop the only copy of a
# designed sequence, and must not move a pick while repairing it.
#
# _build_candidate_union early-returned the comp-biologist interpretation
# per_sequence stream whenever it held scored rows. When that stream carries
# no ``sequence`` key the ML report holds the only copy of the DNA, and
# _write_final_sequences skips every row (``if not seq: continue``), so a
# 0-byte final_sequences.fasta ships.
#
# The union feeds rank_pareto, final_picks, ranked_candidates.csv and
# final_sequences.fasta, so the repair must copy the DNA across WITHOUT
# taking the ML scores with it. In X4 the ML background_mean for the same
# molecule is 11.4x lower than the interpretation's (0.0007990 against
# 0.0090890), and ranking on it moves max_log_gap from the seed-7 design to
# the seed-42 design: a different molecule, not a relabel.
# =====================================================================
from types import SimpleNamespace  # noqa: E402  (grouped with its own block)

from agenticcre.sdk.tools.pareto_tools import rank_pareto  # noqa: E402

# The three sessions whose union changes. L4/013402 never wrote a FASTA.
P2_SESSION = "P2/rep0/session_20260802_053331_bdbf2170"
X4_SESSION = "X4/rep0/session_20260802_053248_f35c8dc3"
L4_SESSION = "L4/rep0/session_20260802_013402_45ea5650"
# 0-byte FASTA sessions the join cannot repair: the ai-ml-scientist and
# comp-biologist reports disagree on which rows carry DNA and which carry
# scores, so no single row holds both. A separate report-schema defect.
STILL_EMPTY = [
    "C3/rep0/session_20260802_053333_30f64928",
    "F3/rep0/session_20260802_035209_3152d81a",
    "L4/rep0/session_20260802_183904_735c0e39",
    "P3/rep0/session_20260802_093333_f0e30bed",
    "P4/rep0/session_20260802_045102_8510fc64",
    "S5/rep0/session_20260802_033231_1aa23300",
    "T1/rep0/session_20260802_020506_9e892df8",
    "Z2/rep0/session_20260802_055708_7a10859f",
    "Z3/rep0/session_20260802_063355_dbeadb70",
]


def _base_union(ml, interp):
    """The pre-change ``_build_candidate_union``, verbatim.

    Kept here so the corpus replay can compare both arms rather than a
    recorded snapshot. This is the arm that shipped run3.
    """
    def _pick(d, *keys):
        for k in keys:
            v = d.get(k)
            if v is not None:
                return v
        return None

    union = []
    per_seq = getattr(interp, "per_sequence", None) if interp is not None else None
    if per_seq:
        for r in per_seq:
            t = _pick(r, "target_mean", "best_target_mean")
            b = _pick(r, "background_mean", "best_background_mean")
            if t is None or b is None:
                continue
            union.append({
                "seq_id": _pick(r, "sequence_id", "seq_id", "id") or f"seq_{len(union)}",
                "sequence": _pick(r, "sequence", "final_sequence") or "",
                "target_mean": float(t),
                "background_mean": float(b),
                "source": _pick(r, "source") or "unknown",
                "objective": _pick(r, "objective", "objective_mode"),
            })
        if union:
            return union
    if ml is None:
        return union
    for src, rows in (("endogenous", getattr(ml, "candidate_predictions", []) or []),
                      ("ism", getattr(ml, "ism_designs", []) or [])):
        for r in rows:
            t = _pick(r, "target_mean", "best_target_mean")
            b = _pick(r, "background_mean", "best_background_mean")
            if t is None or b is None:
                continue
            union.append({
                "seq_id": _pick(r, "sequence_id", "seq_id", "id",
                                "candidate_id") or f"{src}_{len(union)}",
                "sequence": _pick(r, "sequence", "final_sequence") or "",
                "target_mean": float(t),
                "background_mean": float(b),
                "source": _pick(r, "source") or src,
                "objective": _pick(r, "objective", "objective_mode"),
            })
    return union


def _reports(session_dir):
    ml = interp = None
    p = session_dir / "ml_prediction_report.json"
    if p.exists():
        d = json.loads(p.read_text())
        ml = SimpleNamespace(
            candidate_predictions=d.get("candidate_predictions") or [],
            ism_designs=d.get("ism_designs") or [],
        )
    p = session_dir / "interpretation_report.json"
    if p.exists():
        d = json.loads(p.read_text())
        interp = SimpleNamespace(per_sequence=d.get("per_sequence") or [])
    return ml, interp


def _fasta_ids(session_dir, out_dir, union):
    """Run the real ranking and the real FASTA writer; return the ids written."""
    if not union:
        return []
    res = rank_pareto(union)
    picks = [{"seq_id": sid, "role": role} for role, sid in res["picks"].items() if sid]
    AgenticCREAgent._write_final_sequences(out_dir, res["ranked"], picks)
    text = (out_dir / "final_sequences.fasta").read_text()
    return [ln[1:].split()[0] for ln in text.splitlines() if ln.startswith(">")]


# ---------------------------------------------------------------------
# Check 3 — pick invariance, on the real X4 numbers
# ---------------------------------------------------------------------
def test_x4_join_keeps_the_interpretation_scores_and_the_pick():
    """X4's two streams score the same two molecules, but the ML background
    is 11.4x lower. The join must copy the DNA and nothing else.

    Ranking on the ML background moves max_log_gap and max_simple_gap from
    seq_B_seed7 to the seed-42 molecule, which is the reason the submitted
    stream swap was rejected.
    """
    interp = SimpleNamespace(per_sequence=[
        {"sequence_id": "seq_A_seed42", "source": "ism",
         "target_mean": 0.9991275, "background_mean": 0.009089},
        {"sequence_id": "seq_B_seed7", "source": "ism",
         "target_mean": 0.9990633, "background_mean": 0.007925},
    ])
    ml = SimpleNamespace(candidate_predictions=[], ism_designs=[
        {"seed_index_or_id": 42, "final_sequence": "A" * 200,
         "target_mean": 0.9991274476051331,
         "background_mean": 0.0007989822188392282, "objective": "log_gap"},
        {"seed_index_or_id": 7, "final_sequence": "T" * 200,
         "target_mean": 0.9990639090538025,
         "background_mean": 0.0009798764949664474, "objective": "log_gap"},
    ])

    union = AgenticCREAgent._build_candidate_union(ml, interp)
    by_id = {u["seq_id"]: u for u in union}

    assert [u["seq_id"] for u in union] == ["seq_A_seed42", "seq_B_seed7"], (
        "the union must keep the agent-authored interpretation ids"
    )
    assert by_id["seq_A_seed42"]["sequence"] == "A" * 200
    assert by_id["seq_B_seed7"]["sequence"] == "T" * 200
    # Scores stay the interpretation's, to 7 decimals. An ML background would
    # read 0.0007990 here.
    assert by_id["seq_A_seed42"]["background_mean"] == 0.009089
    assert by_id["seq_B_seed7"]["background_mean"] == 0.007925
    assert by_id["seq_A_seed42"]["target_mean"] == 0.9991275
    assert by_id["seq_B_seed7"]["target_mean"] == 0.9990633

    picks = rank_pareto(union)["picks"]
    assert picks["max_log_gap"] == "seq_B_seed7"
    assert picks["max_simple_gap"] == "seq_B_seed7"
    assert picks["max_activity"] == "seq_A_seed42"


def test_join_refuses_an_ambiguous_target_mean_match():
    """The fall-back join is score-keyed, so it must refuse when a second ML
    row is nearly as close. Refusing leaves the row without DNA, which is the
    pre-existing behaviour; attaching the wrong 200bp to a wet-lab-bound
    candidate would be worse than an empty file."""
    interp = SimpleNamespace(per_sequence=[
        {"sequence_id": "only_row", "source": "ism",
         "target_mean": 1.0, "background_mean": 0.1},
    ])
    ml = SimpleNamespace(candidate_predictions=[], ism_designs=[
        {"seed_index_or_id": "x", "final_sequence": "A" * 200,
         "target_mean": 1.00002, "background_mean": 0.1},
        {"seed_index_or_id": "y", "final_sequence": "T" * 200,
         "target_mean": 1.00003, "background_mean": 0.1},
    ])
    union = AgenticCREAgent._build_candidate_union(ml, interp)
    assert [u["seq_id"] for u in union] == ["only_row"]
    assert union[0]["sequence"] == "", "an ambiguous match must not be joined"


def test_join_refuses_when_no_ml_row_is_close_enough():
    """No plausible partner means no join, even though one row is 10x nearer
    than the next."""
    interp = SimpleNamespace(per_sequence=[
        {"sequence_id": "only_row", "source": "ism",
         "target_mean": 0.12, "background_mean": 0.01},
    ])
    ml = SimpleNamespace(candidate_predictions=[], ism_designs=[
        {"seed_index_or_id": "x", "final_sequence": "A" * 200,
         "target_mean": 0.10, "background_mean": 0.01},
        {"seed_index_or_id": "y", "final_sequence": "T" * 200,
         "target_mean": 0.50, "background_mean": 0.01},
    ])
    union = AgenticCREAgent._build_candidate_union(ml, interp)
    assert union[0]["sequence"] == ""


def test_join_prefers_an_exact_label_match_over_the_score_fallback():
    """P2's 7 ISM rows join on the ML ``label``, which is the interpretation
    sequence_id verbatim. The id join runs first so a score coincidence
    cannot outrank an exact id."""
    interp = SimpleNamespace(per_sequence=[
        {"sequence_id": "round0_mafaa_c11", "source": "ism",
         "target_mean": 2.5643815994262695,
         "background_mean": 0.36026063561439514},
    ])
    ml = SimpleNamespace(candidate_predictions=[
        {"gene": "decoy", "coords": "1:1-200", "sequence": "G" * 200,
         "target_mean": 2.5643815994262695, "background_mean": 0.99},
    ], ism_designs=[
        {"label": "round0_mafaa_c11", "seed_index_or_id": "mafaa_c11",
         "final_sequence": "C" * 200, "target_mean": 2.5643815994262695,
         "background_mean": 0.36026063561439514},
    ])
    union = AgenticCREAgent._build_candidate_union(ml, interp)
    assert union[0]["sequence"] == "C" * 200
    assert union[0]["background_mean"] == 0.36026063561439514


def test_interp_with_sequences_is_untouched():
    """No regression: when the re-score carries its own DNA it stays
    authoritative and the ML stream is not consulted."""
    interp = SimpleNamespace(per_sequence=[
        {"sequence_id": "rescored", "source": "ism", "target_mean": 7.0,
         "background_mean": 1.0, "sequence": "A" * 200},
    ])
    ml = SimpleNamespace(candidate_predictions=[], ism_designs=[
        {"seed_index_or_id": "ml_row", "final_sequence": "T" * 200,
         "target_mean": 7.0, "background_mean": 1.0},
    ])
    union = AgenticCREAgent._build_candidate_union(ml, interp)
    assert [u["seq_id"] for u in union] == ["rescored"]
    assert union[0]["sequence"] == "A" * 200


def test_ml_branch_uses_the_agent_authored_label_before_a_positional_id():
    """When only the ML report exists, an ISM row's ``label`` names the design.
    Falling through to f"{src}_{len(union)}" shipped >ism_0 headers. No run3
    ML-branch session carries a label, so this changes nothing there."""
    ml = SimpleNamespace(candidate_predictions=[], ism_designs=[
        {"label": "round0_her5_c1", "final_sequence": "C" * 200,
         "target_mean": 2.0, "background_mean": 0.2},
    ])
    union = AgenticCREAgent._build_candidate_union(ml, None)
    assert union[0]["seq_id"] == "round0_her5_c1"


def test_union_row_carries_gene_and_coords():
    """Endogenous ids must stay reconstructible: the interpretation id names
    the gene and the start coordinate, and the ML row holds both fields."""
    interp = SimpleNamespace(per_sequence=[
        {"sequence_id": "cand0_myog_11:22595585", "source": "endogenous",
         "target_mean": 0.07784810662269592,
         "background_mean": 0.07201158255338669},
    ])
    ml = SimpleNamespace(candidate_predictions=[
        {"candidate_index": 0, "gene": "myog", "coords": "11:22595585-22595784",
         "sequence": "G" * 200, "target_mean": 0.07784810662269592,
         "background_mean": 0.07201158255338669},
    ], ism_designs=[])
    union = AgenticCREAgent._build_candidate_union(ml, interp)
    assert union[0]["sequence"] == "G" * 200
    assert union[0]["gene"] == "myog"
    assert union[0]["coords"] == "11:22595585-22595784"


# ---------------------------------------------------------------------
# Check 4 — full-corpus replay gate, both arms
# ---------------------------------------------------------------------
@requires_corpus
def test_corpus_replay_repairs_two_fastas_and_moves_no_pick(tmp_path):
    """Replay both arms of _build_candidate_union over every run3 session that
    holds a role report, then run the real ranking and the real FASTA writer.

    The gate: rank_pareto picks identical in every session; P2 goes 0 -> 23
    records and X4 goes 0 -> 2; the repaired headers carry the agent-authored
    ids; the nine other 0-byte sessions still produce 0 records.
    """
    sessions = sorted(
        {p.parent for p in CORPUS.glob("*/rep*/session_*/ml_prediction_report.json")}
        | {p.parent for p in CORPUS.glob("*/rep*/session_*/interpretation_report.json")}
    )
    assert len(sessions) == 22, f"expected 22 role-report sessions, found {len(sessions)}"

    counts, ids = {}, {}
    for i, sdir in enumerate(sessions):
        key = "/".join(sdir.parts[-3:])
        ml, interp = _reports(sdir)
        base = _base_union(ml, interp)
        patched = AgenticCREAgent._build_candidate_union(ml, interp)

        # The union must be the same population with the same scores. Only
        # the sequence (and the new gene/coords provenance) may differ.
        assert [(u["seq_id"], u["target_mean"], u["background_mean"])
                for u in patched] == \
               [(u["seq_id"], u["target_mean"], u["background_mean"])
                for u in base], f"{key}: the ranked population changed"

        base_picks = rank_pareto(base)["picks"] if base else {}
        patched_picks = rank_pareto(patched)["picks"] if patched else {}
        assert patched_picks == base_picks, f"{key}: rank_pareto picks moved"

        base_dir = tmp_path / f"base{i}"
        new_dir = tmp_path / f"new{i}"
        base_dir.mkdir()
        new_dir.mkdir()
        counts[key] = (len(_fasta_ids(sdir, base_dir, base)),
                       len(_fasta_ids(sdir, new_dir, patched)))
        ids[key] = _fasta_ids(sdir, new_dir, patched)

    assert counts[P2_SESSION] == (0, 23), counts[P2_SESSION]
    assert counts[X4_SESSION] == (0, 2), counts[X4_SESSION]
    assert counts[L4_SESSION] == (0, 23), counts[L4_SESSION]
    for key in STILL_EMPTY:
        assert counts[key] == (0, 0), f"{key} should still write no records"

    # Agent-authored ids, not positional placeholders.
    assert "cand0_myog_11:22595585" in ids[P2_SESSION]
    assert "round0_mafaa_c11" in ids[P2_SESSION]
    assert sorted(ids[X4_SESSION]) == ["seq_A_seed42", "seq_B_seed7"]
    assert "endog_12_dla" in ids[L4_SESSION]
    for key in (P2_SESSION, X4_SESSION, L4_SESSION):
        for sid in ids[key]:
            assert not sid.startswith(("endogenous_", "ism_1", "ism_0")), (
                f"{key}: {sid} is a positional placeholder"
            )

    # Every other session's FASTA is byte-for-byte the same size it shipped.
    changed = {k for k, v in counts.items() if v[0] != v[1]}
    assert changed == {P2_SESSION, X4_SESSION, L4_SESSION}, changed
