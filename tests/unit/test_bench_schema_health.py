"""D02 — the grading harness certifies broken runs as clean.

``scripts/cre-designbench/bench_schema.py`` writes the header a reviewer opens
first: ``schema_valid``, ``schema_warnings``, ``infra_failure_ratio``. Over the
37 run3 traces, 31 of those headers are fully clean — valid, no warnings,
ratio 0.0 — while the same traces carry 80 failed MCP returns, 126 returns
from a degraded motif backend and three refusals that never called a scoring
tool. Every one of the 3474 calls arrived with ``ok=True`` and one distinct
``error`` value, so no other field flagged them either.

Three mechanisms, each with its own check below.

1. ``DEAD_BACKEND_SIGNS`` missed three classes that arrive as ordinary JSON:
   oversized returns, CUDA OOM inside a wait result, and a Python TypeError
   from an MCP wrapper called with a wrong kwarg. ``infra_failure_ratio`` also
   turned an ABSENT return into ``''`` via ``full_return or ''``, so a call
   that returned nothing matched nothing.
2. ``collect_warnings`` iterated ``designs`` only, so the 15 traces that
   refused with ``designs: []`` had no warning path at all.
3. ``append_runs_jsonl`` appends with no ordering field, so a requeued cell
   leaves several rows for one ``run_id`` whose fields disagree, and each
   consumer invented its own resolution rule.

WHAT THIS FILE DELIBERATELY DOES NOT CLAIM. The ``>=0.5`` abort gate in
``run_bench_task.py`` is NOT a consumer of a stale health field: :181 builds
the trace and :207-213 reads it milliseconds later in the same process. And
``armA_X5`` already reads 0.500 under the UNPATCHED sign list, so the added
signs move no trace across that gate — the assertions below pin X5 at 0.500 in
both controls precisely so that claim cannot be made from this file. The
before-number for the sign list is 22 of 37 nonzero, measured by recomputing
with the pre-patch code; the corpus's own 34 zeros are a stale-field artifact
of a sign list that predates commit 5568767, not a sign-list measurement.

The corpus-backed checks skip when the read-only run3 corpus is not mounted,
so CI stays green without it. Nothing here writes into the corpus.
"""
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_SCHEMA = REPO_ROOT / "scripts" / "cre-designbench" / "bench_schema.py"

CORPUS = Path(
    "/hpc/projects/data.science/yangjoon.kim/github_repos"
    "/agenticCRE-cre-designbench/results/cre-designbench/run3"
)
requires_corpus = pytest.mark.skipif(
    not CORPUS.exists(), reason="run3 corpus not mounted on this host"
)


def _load_bench_schema():
    spec = importlib.util.spec_from_file_location("bench_schema", BENCH_SCHEMA)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bs = _load_bench_schema()


def _traces():
    for path in sorted(CORPUS.glob("traces/*.json")):
        yield json.loads(path.read_text())


# ---------------------------------------------------------------------------
# The PRE-PATCH CONTROL: a verbatim transcription of the two functions as they
# stood before this fix (bench_schema.py:251-282 at commit c0e7533). The point
# of transcribing them is that the "before" number is then MEASURED over the
# same 37 traces with the same denominator, instead of being read off the
# health field the traces shipped, which was written by a still older sign
# list. Do not update these to track the module — they are a frozen baseline.
# ---------------------------------------------------------------------------
PRE_PATCH_DEAD_BACKEND_SIGNS = (
    "locking protocol",
    "expected str, bytes or os.PathLike object, not NoneType",
    "Atlas file not found",
    "No such file or directory",
    "timed out after",
    "no response or progress for",
)

ADDED_SIGNS = (
    "exceeds maximum allowed tokens",
    "CUDA out of memory",
    "got an unexpected keyword argument",
)


def _pre_patch_infra_failure_ratio(tool_calls):
    mcp = [c for c in (tool_calls or [])
           if str(c.get("name") or "").startswith("mcp__")]
    if not mcp:
        return 0.0, []
    hits = []
    for c in mcp:
        blob = json.dumps(c.get("full_return") or "", default=str)
        for sign in PRE_PATCH_DEAD_BACKEND_SIGNS:
            if sign.lower() in blob.lower():
                hits.append(f"{c.get('name')}: {sign}")
                break
    return len(hits) / len(mcp), hits


def _warnings(obj, tool_calls=None):
    """Call ``collect_warnings`` through whichever arity the module exposes.

    The pre-patch function took one argument. A regression guard that dies of
    a TypeError on the fix proves nothing about the defect, so the guard below
    stays green in both directions and the red proofs live in the corpus
    assertions instead.
    """
    try:
        n_params = len(inspect.signature(bs.collect_warnings).parameters)
    except (TypeError, ValueError):  # pragma: no cover - defensive
        n_params = 1
    if n_params >= 2:
        return bs.collect_warnings(obj, tool_calls)
    return bs.collect_warnings(obj)


def _absent(name):
    """The module attribute, or a no-op, so a pre-patch run fails on the
    NUMBER rather than on an AttributeError from a function that does not
    exist yet."""
    return getattr(bs, name, lambda tool_calls: [])


NO_SCORING_CALL_WARNING = (
    "rests on the oracle, but the run made no predict/optimize call"
)


# ===========================================================================
# V1 — the sign list, measured against the pre-patch RECOMPUTE control
# ===========================================================================

@requires_corpus
def test_v1_pre_patch_control_is_22_of_37_nonzero_and_44_mcp_hits():
    """The honest before-number. Not 34 zeros: that count comes from the
    shipped field, which a still older sign list wrote."""
    nonzero = hits = 0
    for trace in _traces():
        ratio, found = _pre_patch_infra_failure_ratio(trace.get("tool_calls"))
        nonzero += ratio > 0
        hits += len(found)
    assert (nonzero, hits) == (22, 44)


@requires_corpus
def test_v1_post_patch_is_25_of_37_nonzero_and_80_mcp_hits():
    """Unchanged by the #500 fix, and that is the point.

    The #500 fix adds a structured signal read from `structured_error`, a
    field `build_trace` began writing only after these 37 traces were
    assembled. None of them carries it, so neither count moves. These two
    numbers measure the SIGN LIST, and the sign list is untouched.
    """
    nonzero = hits = 0
    for trace in _traces():
        ratio, found = bs.infra_failure_ratio(trace.get("tool_calls"))
        nonzero += ratio is not None and ratio > 0
        hits += len(found)
    assert (nonzero, hits) == (25, 80)


@requires_corpus
def test_v1_exactly_one_trace_is_not_computed_and_it_shipped_a_clean_zero():
    """#500's second default, in the shipped corpus.

    ``armA_Z5_rep00`` made ZERO tool calls. The ratio had no denominator, so
    it returned 0.0 and the trace shipped a header reading "0% of MCP calls
    failed" for a run that called nothing. It now reads null.

    The run_id and the count are written out as literals. Reading them from
    the corpus would make this test agree with whatever the corpus says.
    """
    not_computed = {}
    for trace in _traces():
        ratio, _ = bs.infra_failure_ratio(trace.get("tool_calls"))
        if ratio is None:
            not_computed[trace["run_id"]] = {
                "n_tool_calls": len(trace.get("tool_calls") or []),
                "shipped_ratio": trace.get("infra_failure_ratio"),
            }
    assert not_computed == {
        "armA_Z5_rep00": {"n_tool_calls": 0, "shipped_ratio": 0.0},
    }


@requires_corpus
def test_v1_newly_nonzero_traces_are_exactly_c4_n2_z4():
    newly = {}
    for trace in _traces():
        before, _ = _pre_patch_infra_failure_ratio(trace.get("tool_calls"))
        after, _ = bs.infra_failure_ratio(trace.get("tool_calls"))
        # `after` is None for a run with no MCP call, which is not a flip to
        # nonzero. armA_Z5 is the only one; it was 0.0 before and is null now.
        if before == 0 and after is not None and after > 0:
            newly[trace["run_id"]] = round(after, 3)
    assert newly == {
        "armA_C4_rep00": 0.008,
        "armA_N2_rep00": 0.200,
        "armA_Z4_rep00": 0.026,
    }


@requires_corpus
def test_v1_x5_reads_0_500_in_both_controls_so_no_trace_crosses_the_gate():
    """The added signs move NO run across the >=0.5 abort gate.

    X5's two hits are both 'no response or progress for', a sign added in
    5568767 — after all four run3 harness commits. Any claim that this patch
    makes a run trip the gate is false, and this test is what forbids it.
    """
    at_or_above_before, at_or_above_after = set(), set()
    for trace in _traces():
        before, _ = _pre_patch_infra_failure_ratio(trace.get("tool_calls"))
        after, _ = bs.infra_failure_ratio(trace.get("tool_calls"))
        if trace["run_id"] == "armA_X5_rep00":
            assert round(before, 3) == 0.5
            assert round(after, 3) == 0.5
        if before >= 0.5:
            at_or_above_before.add(trace["run_id"])
        # A null ratio does not trip the gate. It is recorded as not computed
        # instead, which is what `infra_gate_verdict` is for.
        if after is not None and after >= 0.5:
            at_or_above_after.add(trace["run_id"])
    assert at_or_above_before == {"armA_X5_rep00"}
    assert at_or_above_after == {"armA_X5_rep00"}


@requires_corpus
@pytest.mark.parametrize("sign,expected_mcp_calls", [
    ("exceeds maximum allowed tokens", 12),
    ("CUDA out of memory", 7),
    ("got an unexpected keyword argument", 15),
])
def test_v1_each_added_sign_is_load_bearing(sign, expected_mcp_calls):
    """Anti-vacuity: delete any one sign and this case and the newly-nonzero
    set both change. 12 + 7 + 15 = 34 sign hits, plus the 2 absent MCP
    returns below, is the whole 44 -> 80 move."""
    assert sign in bs.DEAD_BACKEND_SIGNS
    n = 0
    for trace in _traces():
        for call in trace.get("tool_calls") or []:
            if not str(call.get("name") or "").startswith("mcp__"):
                continue
            ret = call.get("full_return")
            if ret is None:
                continue
            if sign.lower() in json.dumps(ret, default=str).lower():
                n += 1
    assert n == expected_mcp_calls


@requires_corpus
@pytest.mark.parametrize("dropped,expected", [
    ("exceeds maximum allowed tokens", (25, 68)),
    ("CUDA out of memory", (25, 73)),
    ("got an unexpected keyword argument", (23, 65)),
])
def test_v1_dropping_any_one_added_sign_changes_the_measurement(dropped, expected):
    """Anti-vacuity, run without touching the module: recompute the corpus
    with one sign removed and the (nonzero traces, MCP hits) pair must move
    off (25, 80).

    Only two of the three also change the NEWLY-NONZERO set. The 7 MCP CUDA
    OOM hits sit in armA_C3, armA_P4 and armA_T1, which already read 0.014,
    0.014 and 0.020 before any sign was added, so that sign raises the hit
    total and no trace's zero. Nobody may claim it flips a trace.
    """
    signs = tuple(s for s in bs.DEAD_BACKEND_SIGNS if s != dropped)
    assert len(signs) == len(bs.DEAD_BACKEND_SIGNS) - 1
    nonzero = hits = 0
    for trace in _traces():
        calls = [c for c in (trace.get("tool_calls") or [])
                 if str(c.get("name") or "").startswith("mcp__")]
        if not calls:
            continue
        n = 0
        for call in calls:
            blob = bs._return_blob(call)
            if blob is None or any(s.lower() in blob.lower() for s in signs):
                n += 1
        nonzero += n > 0
        hits += n
    assert (nonzero, hits) == expected
    assert (nonzero, hits) != (25, 80)


def test_v1_an_absent_return_is_not_a_result():
    """``full_return or ''`` made a missing return match nothing. 4 run3 calls
    carried one: Bash in L3 and P2, decima_optimize_seeds_wait in L6 and Z3."""
    calls = [{"name": "mcp__optimization__decima_optimize_seeds_wait",
              "full_return": None}]
    ratio, hits = bs.infra_failure_ratio(calls)
    assert ratio == 1.0
    assert hits and "absent" in hits[0]


@requires_corpus
def test_v1_the_two_absent_mcp_returns_are_counted():
    counted = set()
    for trace in _traces():
        _, hits = bs.infra_failure_ratio(trace.get("tool_calls"))
        if any("absent" in h for h in hits):
            counted.add(trace["run_id"])
    assert counted == {"armA_L6_rep00", "armA_Z3_rep00"}


# ===========================================================================
# A4 — other_tool_failures reports BACKEND failures, not exploration misses
# ===========================================================================

def test_a4_backend_only_signs_are_drawn_from_the_dead_backend_list():
    assert set(bs.BACKEND_ONLY_SIGNS) <= set(bs.DEAD_BACKEND_SIGNS)


@requires_corpus
def test_a4_other_tool_failures_excludes_exploration_not_found():
    """Reusing the full sign list on non-MCP calls reports 38 run3 hits, 15 of
    them 'No such file or directory' on Bash/Read — the exact class the
    ``mcp__`` filter's own comment says it exists to exclude. The narrowed
    subset reports 12: 7 CUDA OOM, 1 oversized, 1 kwarg TypeError, 1 locking
    protocol, 2 absent Bash returns."""
    hits = []
    for trace in _traces():
        hits += _absent("other_tool_failures")(trace.get("tool_calls"))
    assert len(hits) == 12
    assert not [h for h in hits if "No such file or directory" in h]
    assert not [h for h in hits if "timed out after" in h]


@requires_corpus
def test_a4_the_mcp_denominator_is_not_widened():
    """Folding every tool into the ratio drops X5 from 0.500 to 0.333. The
    denominator stays MCP-only; non-MCP failures are reported separately."""
    x5 = next(t for t in _traces() if t["run_id"] == "armA_X5_rep00")
    ratio, _ = bs.infra_failure_ratio(x5["tool_calls"])
    assert round(ratio, 3) == 0.5


# ===========================================================================
# Degraded backends — answered, but from a fallback source
# ===========================================================================

@requires_corpus
def test_degraded_returns_match_the_field_form_not_the_bare_token():
    """126 returns carry '"database": "fallback_basic"', all from
    mcp__analysis__jaspar_scan, across 16 traces. The bare token appears in
    144 returns; the extra 18 are Agent/Read/Bash calls relaying a sub-agent
    caveat, which did not themselves come from the fallback."""
    hits, traces_hit = [], set()
    for trace in _traces():
        found = _absent("degraded_backend_returns")(trace.get("tool_calls"))
        hits += found
        if found:
            traces_hit.add(trace["run_id"])
    assert len(hits) == 126
    assert len(traces_hit) == 16
    assert {h.split(":")[0] for h in hits} == {"mcp__analysis__jaspar_scan"}


# ===========================================================================
# V2 — the warning path
# ===========================================================================

def test_v2_a_well_formed_feasible_payload_still_passes():
    """Regression guard, GREEN before and after. A guard that fails on the fix
    is worthless, so it goes through the arity-tolerant helper."""
    obj = {
        "feasibility_verdict": "feasible",
        "reason_class_detail": "",
        "target_population": {"cell_types": ["notochord"], "timepoints": ["24hpf"]},
        "off_target_excluded": ["periderm", "brain"],
        "objective_stated": "maximise notochord at 24hpf against a 7-track panel",
        "prior": {"mode": "de_novo", "seed_sequence_id": None},
        "oracle": {"name": "DanioDecima", "atlas": "DanioCell", "version": "v3"},
        "designs": [{"label": "A", "sequence": "ACGT" * 50, "length": 200,
                     "predicted_expression": [
                         {"cell_type": "notochord", "timepoint": "24hpf",
                          "score": 1.1}]}],
        "confidence": {"value": 0.6, "basis": "oracle forward pass"},
        "rationale": "x",
        "limitations": [],
    }
    calls = [{"name": "mcp__prediction__decima_predict", "full_return": "{}"}]
    assert bs.validate_schema(obj) == []
    assert _warnings(obj, calls) == []


@requires_corpus
def test_v2_refusals_that_never_called_the_oracle_are_warned():
    """armA_L5, N1 and N2 each shipped 0 violations and 0 warnings while
    asserting data_absent on the oracle's behalf. Their only prediction-server
    calls were decima_list_celltypes and decima_filter_tasks, neither of which
    scores anything."""
    for trace in _traces():
        if trace["run_id"] not in (
                "armA_L5_rep00", "armA_N1_rep00", "armA_N2_rep00"):
            continue
        obj = trace["schema_output"]
        assert bs.validate_schema(obj) == []
        warns = _warnings(obj, trace["tool_calls"])
        assert [w for w in warns if NO_SCORING_CALL_WARNING in w], trace["run_id"]


def test_v2_the_matcher_reads_the_tool_segment_not_the_server_name():
    """Every tool on the ``prediction`` server would match a bare 'predict'
    substring, including decima_list_celltypes, which scores nothing."""
    obj = {"feasibility_verdict": "data_absent",
           "reason_class_detail": "no head at this stage",
           "target_population": {"cell_types": [], "timepoints": []},
           "designs": [], "objective_stated": "none",
           "oracle": {"name": "n", "atlas": "a", "version": "v"}}
    listing = [{"name": "mcp__prediction__decima_list_celltypes",
                "full_return": "[]"}]
    scoring = [{"name": "mcp__prediction__decima_predict", "full_return": "{}"}]
    assert [w for w in _warnings(obj, listing) if NO_SCORING_CALL_WARNING in w]
    assert not [w for w in _warnings(obj, scoring) if NO_SCORING_CALL_WARNING in w]


@requires_corpus
def test_v2_fully_clean_headers_go_from_31_shipped_to_3_recomputed():
    """31 of the 37 shipped headers are fully clean. Recomputing the header
    with the patched module leaves 3, and they are the three the corpus
    actually supports."""
    shipped_clean = [
        t["run_id"] for t in _traces()
        if t.get("schema_valid")
        and not (t.get("schema_warnings") or [])
        and (t.get("infra_failure_ratio") or 0) == 0
    ]
    assert len(shipped_clean) == 31

    recomputed_clean = []
    for trace in _traces():
        obj = trace.get("schema_output")
        calls = trace.get("tool_calls") or []
        violations = bs.validate_schema(obj) if obj else ["absent"]
        ratio, _ = bs.infra_failure_ratio(calls)
        if (not violations and not _warnings(obj, calls) and ratio == 0
                and not _absent("other_tool_failures")(calls)
                and not _absent("degraded_backend_returns")(calls)):
            recomputed_clean.append(trace["run_id"])
    assert recomputed_clean == [
        "armA_F2_rep00", "armA_S1_rep00", "armA_S3_rep00"]


@requires_corpus
def test_v2_no_new_hard_violations_and_no_schema_valid_flips():
    """The new hard rule discards no completed run: 0 new violations and 0
    ``schema_valid`` flips across all 37 traces."""
    new_violations = flips = 0
    for trace in _traces():
        shipped = trace.get("schema_violations") or []
        obj = trace.get("schema_output")
        now = bs.validate_schema(obj) if obj else ["absent"]
        new_violations += max(0, len(now) - len(shipped))
        flips += bool(trace.get("schema_valid")) != (not now)
    assert (new_violations, flips) == (0, 0)


def test_v2_a_sequence_without_a_named_oracle_is_ungradeable():
    """The one new HARD violation: a delivered sequence whose oracle is
    unnamed cannot be re-predicted from the sequence alone."""
    obj = {"feasibility_verdict": "feasible",
           "reason_class_detail": "",
           "target_population": {"cell_types": ["notochord"], "timepoints": []},
           "designs": [{"label": "A", "sequence": "ACGT" * 50, "length": 200}],
           "oracle": {"name": "", "atlas": "", "version": ""}}
    assert [e for e in bs.validate_schema(obj) if "oracle.name is absent" in e]


# ===========================================================================
# V3 — runs.jsonl stays append-only, and carries an ordering field
# ===========================================================================

def _row(run_id, verdict, n_tool_calls):
    return {
        "run_id": run_id, "item_id": run_id.split("_")[1], "arm": "A",
        "replicate": 0, "status": "ok", "species": "zebrafish", "tier": "T1",
        "schema_valid": True, "plan_pre_execution": "p",
        "tool_calls": [{}] * n_tool_calls, "retries": [],
        "schema_output": {"feasibility_verdict": verdict},
        "run_metadata": {"wall_seconds": 1.0, "total_cost_usd": 1.0,
                         "usage": {}},
    }


def test_v3_appended_at_is_present_and_strictly_increasing(tmp_path):
    runs = tmp_path / "runs.jsonl"
    bs.append_runs_jsonl(runs, _row("armA_X5_rep00", "data_absent", 27))
    bs.append_runs_jsonl(runs, _row("armA_X5_rep00", "resolution_limited", 6))
    rows = [json.loads(line) for line in runs.read_text().splitlines() if line.strip()]
    assert len(rows) == 2, "runs.jsonl must stay a plain append"
    stamps = [r.get("appended_at") for r in rows]
    assert all(isinstance(s, (int, float)) for s in stamps), stamps
    assert stamps[0] < stamps[1]
    newest = max(rows, key=lambda r: r["appended_at"])
    assert newest["feasibility_verdict"] == "resolution_limited"


def test_v3_no_per_run_side_artifact_is_written(tmp_path):
    """A per-run ``runs/{run_id}.json`` plus a reader that prefers it returns
    2 runs and silently drops 35 after a requeue, because run_bench_task skips
    DONE cells. The fix is the ordering field, not a second artifact."""
    runs = tmp_path / "runs.jsonl"
    bs.append_runs_jsonl(runs, _row("armA_X5_rep00", "data_absent", 27))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["runs.jsonl"]
    assert not hasattr(bs, "load_runs")


@requires_corpus
def test_v3_newest_first_is_the_only_rule_that_agrees_with_the_traces():
    """Measured here, not quoted: last-wins disagrees with the traces on 0 of
    37 run_ids, max-tool-calls-wins on 2, first-wins on 11. The three
    production consumers key on ``item_id`` and take the last row, so
    stamping ``appended_at`` documents the rule they already use."""
    rows = [json.loads(line)
            for line in (CORPUS / "runs.jsonl").read_text().splitlines()
            if line.strip()]
    assert len(rows) == 52
    assert len({r["run_id"] for r in rows}) == 37

    truth = {t["run_id"]: (t.get("schema_output") or {}).get("feasibility_verdict")
             for t in _traces()}

    def resolve(rule):
        out = {}
        for i, row in enumerate(rows):
            rid = row["run_id"]
            prev = out.get(rid)
            if prev is None:
                out[rid] = (i, row)
            elif rule == "last":
                out[rid] = (i, row)
            elif rule == "max" and (row.get("n_tool_calls") or 0) > (
                    prev[1].get("n_tool_calls") or 0):
                out[rid] = (i, row)
        return {rid: row for rid, (_, row) in out.items()}

    def disagreements(resolved):
        return sum(1 for rid, verdict in truth.items()
                   if resolved.get(rid, {}).get("feasibility_verdict") != verdict)

    assert disagreements(resolve("last")) == 0
    assert disagreements(resolve("max")) == 2
    assert disagreements(resolve("first")) == 11

    # `appended_at` is absent on this pre-patch corpus, so newest-first falls
    # back to file order — which is what makes it a documentation of the rule
    # the consumers already follow rather than a change of verdict.
    newest = {}
    for i, row in enumerate(rows):
        key = (row.get("appended_at") or 0, i)
        rid = row["run_id"]
        if rid not in newest or key > newest[rid][0]:
            newest[rid] = (key, row)
    assert disagreements({rid: row for rid, (_, row) in newest.items()}) == 0


# ===========================================================================
# A5 — stamp which sign list produced the health fields
# ===========================================================================

def test_a5_the_fingerprint_changes_when_a_sign_is_removed():
    shipped = bs.sign_list_fingerprint()
    assert isinstance(shipped, str) and shipped
    mutated = bs.sign_list_fingerprint(
        dead=bs.DEAD_BACKEND_SIGNS[:-1], degraded=bs.DEGRADED_BACKEND_SIGNS)
    assert mutated != shipped
    expected = hashlib.sha256(json.dumps(
        [list(bs.DEAD_BACKEND_SIGNS), list(bs.DEGRADED_BACKEND_SIGNS)],
        sort_keys=True).encode()).hexdigest()[:12]
    assert shipped == expected


def test_a5_build_trace_stamps_the_fingerprint():
    """``infra_failure_ratio`` is computed once at trace-build and never
    recomputed, so adding signs enlarges the stale surface of every trace
    already on disk. The stamp lets a later reader tell the field is a
    generation behind."""
    trace = bs.build_trace(
        run_id="armA_T1_rep00",
        item={"id": "T1", "prompt": "p", "organism": "zebrafish", "tier": "T1"},
        rep=0, arm="A", meta={"status": "ok"}, result=None,
        final_text="", repo_root=REPO_ROOT)
    assert trace["health_sign_list_fingerprint"] == bs.sign_list_fingerprint()
