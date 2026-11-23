"""Issue #500 — ``infra_failure_ratio`` counted only known error strings.

In the CRE-DesignBench dry-run of 2026-11-07 (task X1, human beta cells), 4 of
16 ``mammalian_known_cres`` calls died: both ENCODE SCREEN endpoints were
unreachable. The agent recorded all four in ``metadata.tool_errors``. The
benchmark recorded ``infra_failure_ratio: 0.0`` and an empty failure list.

The cause is that the ratio asked one question — does this return contain one
of six known strings — and read "no" as "healthy". Every failure mode joined
that list only after it had been missed once, so the list is always one outage
behind.

WHAT THESE TESTS PIN, and why each would have been green on the broken code if
written carelessly. A test that asserts ``ratio == 0.0`` passes on the defect,
because the defect IS 0.0. So every test here asserts a NON-zero ratio, or a
``None``, on input whose text matches no sign at all.

1. The ENCODE outage scores 0.25, not 0.0, and no sign in the list names it.
   The second half is the load-bearing half: it proves the fix is structural
   rather than a tenth string. The issue asked for the string stopgap to be
   labelled so nobody closes #500 with it, so ``test_the_fix_is_not_a_string
   _stopgap`` fails if the ENCODE text is ever added to the sign list.
2. A run with no MCP call reports ``None``. 0.0 claims a measurement that had
   no denominator.
3. The gate has three outcomes. ``trace.get("infra_failure_ratio", 0.0)``
   turned an absent field into a pass.
4. Coverage: the count of failures the sign list could not name is reported
   beside the ratio, so a reader can tell how far behind the list is.

The sign list is pinned as a LITERAL below. It is not read from the module, so
editing ``DEAD_BACKEND_SIGNS`` cannot also edit this file's expectation.
"""
import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCH_SCHEMA = REPO_ROOT / "scripts" / "cre-designbench" / "bench_schema.py"


def _load_bench_schema():
    spec = importlib.util.spec_from_file_location("bench_schema", BENCH_SCHEMA)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


bs = _load_bench_schema()


# The nine signs the module is expected to carry, written out here so that a
# tenth one added to close this issue by string-matching changes a LITERAL and
# fails loudly. Never replace this with `bs.DEAD_BACKEND_SIGNS`: a test that
# reads the constant under test cannot fail when the constant changes.
EXPECTED_DEAD_BACKEND_SIGNS = (
    "locking protocol",
    "expected str, bytes or os.PathLike object, not NoneType",
    "Atlas file not found",
    "No such file or directory",
    "timed out after",
    "no response or progress for",
    "exceeds maximum allowed tokens",
    "CUDA out of memory",
    "got an unexpected keyword argument",
)

# Verbatim shape of the 2026-11-07 failure. Both endpoints were down:
# screen-v13.api.wenglab.org exceeded its connection retries and
# screen.encodeproject.org answered "Not Allowed". `encode_screen.py:100`
# raises, the MCP layer turns the exception into a result block with
# is_error=True, and `agent.py:1247` copies that flag onto the call record.
ENCODE_ERROR_TEXT = (
    "ENCODE SCREEN lookup failed for all endpoints: "
    "screen-v13.api.wenglab.org exceeded connection retries; "
    "screen.encodeproject.org returned Not Allowed"
)


class _Result:
    """Minimal stand-in for DesignResult — build_trace reads `tool_calls`."""

    def __init__(self, tool_calls):
        self.tool_calls = tool_calls
        self.reasoning_trace = []


def _known_cres_call(ok: bool) -> dict:
    """One raw agent tool-call record, in the shape `agent.py` writes."""
    if ok:
        return {
            "tool_name": "mcp__mammalian__mammalian_known_cres",
            "tool_input": {"gene_symbol": "INS", "species": "human"},
            "tool_output": {"records": [{"start": 1, "end": 2}],
                            "assembly": "hg38"},
            "is_error": False,
        }
    return {
        "tool_name": "mcp__mammalian__mammalian_known_cres",
        "tool_input": {"gene_symbol": "INS", "species": "human"},
        "tool_output": ENCODE_ERROR_TEXT,
        "is_error": True,
    }


def _x1_calls() -> list:
    """The X1 call sequence: 16 lookups, 4 of them dead."""
    return [_known_cres_call(ok=i >= 4) for i in range(16)]


def _build(calls):
    return bs.build_trace(
        run_id="armA_X1_rep00",
        item={"id": "X1", "prompt": "design a beta-cell CRE",
              "organism": "human", "tier": "X"},
        rep=0, arm="A", meta={"status": "ok"},
        result=_Result(calls), final_text="", repo_root=REPO_ROOT)


# ---------------------------------------------------------------------------
# 1. The outage is counted, and NOT by a new string
# ---------------------------------------------------------------------------

def test_the_encode_outage_scores_a_quarter_not_zero():
    ratio, hits = bs.infra_failure_ratio(_build(_x1_calls())["tool_calls"])
    assert ratio == 0.25, (
        "4 of 16 MCP calls died at both endpoints. The broken ratio read 0.0 "
        f"because no sign matched the text; got {ratio!r}")
    assert len(hits) == 4
    assert all("mammalian_known_cres" in h for h in hits)


def test_the_fix_is_not_a_string_stopgap():
    """The decisive test. The ENCODE text must still match NO sign.

    The issue asked for the string fix to be labelled a stopgap so nobody
    closes #500 with it. If a later edit adds an ENCODE string to the sign
    list, this fails and says why: the ratio would again be measuring only
    the outages someone already wrote down.
    """
    assert tuple(bs.DEAD_BACKEND_SIGNS) == EXPECTED_DEAD_BACKEND_SIGNS, (
        "DEAD_BACKEND_SIGNS changed. If a sign was added to make the ENCODE "
        "outage count, revert it: #500 is about the ratio not seeing failures "
        "outside its list, and a tenth string restores that defect for the "
        "eleventh outage.")
    for sign in EXPECTED_DEAD_BACKEND_SIGNS:
        assert sign.lower() not in ENCODE_ERROR_TEXT.lower(), (
            f"{sign!r} matches the ENCODE text, so the previous test no "
            "longer proves the structured signal did the work")


def test_the_structured_signal_alone_carries_it():
    """Strip the flag and the call becomes invisible again.

    This is the anti-vacuity control: it shows the 0.25 above comes from
    `is_error`, not from something incidental in the payload.
    """
    calls = _x1_calls()
    for call in calls:
        call["is_error"] = False
    ratio, hits = bs.infra_failure_ratio(_build(calls)["tool_calls"])
    assert ratio == 0.0 and hits == [], (
        "With no structured flag and no matching sign the ratio is 0.0 — "
        "this is the defect reproduced, and it confirms the flag is what "
        "the fix reads")


# ---------------------------------------------------------------------------
# 2. Coverage reported beside the ratio
# ---------------------------------------------------------------------------

def test_coverage_names_the_failures_the_sign_list_could_not():
    trace = _build(_x1_calls())
    assert trace["n_infra_unclassified"] == 4, (
        "All four failures are outside the sign list, so all four are "
        "unclassified. A zero here would say the list already covered them")
    assert len(trace["infra_unclassified"]) == 4
    assert all("ENCODE SCREEN lookup failed" in entry
               for entry in trace["infra_unclassified"])


def test_a_sign_matched_failure_is_not_also_counted_as_unclassified():
    """Coverage measures the list's blind spot, so a sign hit must not
    inflate it. Otherwise the number stops meaning anything."""
    calls = _x1_calls()
    for call in calls[:4]:
        call["tool_output"] = "RuntimeError: CUDA out of memory"
    trace = _build(calls)
    ratio, hits = bs.infra_failure_ratio(trace["tool_calls"])
    assert ratio == 0.25 and len(hits) == 4
    assert trace["n_infra_unclassified"] == 0
    assert all("CUDA out of memory" in h for h in hits)


def test_a_call_is_counted_once_when_both_signals_fire():
    calls = _x1_calls()
    for call in calls[:4]:
        call["tool_output"] = "CUDA out of memory"
        call["is_error"] = True
    ratio, hits = bs.infra_failure_ratio(_build(calls)["tool_calls"])
    assert ratio == 0.25, f"double counting would exceed 0.25; got {ratio!r}"
    assert len(hits) == 4


# ---------------------------------------------------------------------------
# 3. Absent is not zero
# ---------------------------------------------------------------------------

def test_a_run_with_no_mcp_call_reports_not_computed():
    ratio, hits = bs.infra_failure_ratio([])
    assert ratio is None, (
        "0.0 here claims a measurement with no denominator, which is the "
        f"second default #500 names; got {ratio!r}")
    assert hits == []


def test_the_trace_carries_null_and_says_why():
    trace = _build([{"tool_name": "Bash", "tool_output": "ls", "is_error": False}])
    assert trace["infra_failure_ratio"] is None
    assert "not computed" in (trace["infra_failure_ratio_note"] or "")


def test_a_measured_ratio_carries_no_not_computed_note():
    trace = _build(_x1_calls())
    assert trace["infra_failure_ratio"] == 0.25
    assert trace["infra_failure_ratio_note"] is None


# ---------------------------------------------------------------------------
# 4. The gate has three outcomes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("ratio,expected", [
    (None, "not_computed"),
    (0.0, "passed"),
    (0.25, "passed"),
    (0.49, "passed"),
    (0.5, "failed"),
    (1.0, "failed"),
])
def test_the_gate_separates_not_measured_from_measured_clean(ratio, expected):
    assert bs.infra_gate_verdict(ratio) == expected


def test_an_absent_ratio_never_reads_as_a_pass():
    """`trace.get("infra_failure_ratio", 0.0)` gave a missing field the same
    verdict as a clean measurement. These two must differ."""
    assert bs.infra_gate_verdict(None) != bs.infra_gate_verdict(0.0)
