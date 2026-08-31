"""D05 contract tests: prediction_server.py MCP surface.

Ruling (dossier D05, run4-triage): the submitted patch's core is right —
declare the celltype-aware readout, alias the two checkpoints, stop returning
raw TypeErrors as ok=true — but the patch itself hands the agent a trap list
of undeclared kwargs (legacy_scaffold / insertion_site / fp_name /
include_utr) inside its own remedy, and never fails loud on a MISSING
required arg. These five checks (V1-V5) are the checks the ruling required,
written to be RED against the amended patch, not only against unpatched
main. Never use MagicMock to stand in for a Decima function under test: its
signature is ``(*args, **kwargs)``, so the guard's VAR_KEYWORD early-return
skips it silently -- use a real ``def`` carrying the production signature.
"""

import json
import re

import pytest
from unittest.mock import MagicMock, patch


# ---------------------------------------------------------------------------
# V2: the guard message must be found by the Run4 trace-triage detector.
#
# Copied verbatim (case-insensitive) from
# agenticCRE-run4-fixes/scripts/run4-triage/extract_defects.sh:16,27 — the
# jq `test(...)` pattern the post-hoc digest runs over every tool's
# `full_return` to decide `looks_failed`. This is NOT a stand-in for that
# script: it is the same string, kept in sync by comment rather than by
# import because the script lives in a sibling repo this worktree cannot
# import from. If that regex changes, this copy must change with it, or V2
# silently stops testing what it claims to test.
FAILURE_REGEX = re.compile(
    r"^Error|Error:|Traceback|Exception|not found|exceeds maximum allowed "
    r"tokens|No module named|Invalid|must be a non-empty|no response or "
    r"progress for|timed out after|idle timeout",
    re.IGNORECASE,
)


def _decima_predict_stub(
    sequence,
    cargo_seq="EBFP_PLACEHOLDER",
    fp_name=None,
    insertion_site=None,
    include_utr=False,
    return_full=False,
    target_celltype=None,
    timepoint="16hpf",
    legacy_scaffold=False,
):
    """Carries the REAL decima_predict signature (module-level ``def``, never
    a MagicMock) so ``inspect.signature(...).bind(...)`` behaves exactly as
    it does in production."""
    return {"mean": 0.1, "max": 0.2, "min": 0.0, "std": 0.05}


def _decima_filter_tasks_stub(target_celltype: str, timepoint: str = "16hpf"):
    """Real production signature: target_celltype has NO default."""
    return {"target_count": 1, "background_count": 2, "timepoint": timepoint}


class TestV1MissingRequiredArg:
    """A1: the guard must fail on a MISSING required arg, not only an
    unknown one. Red today: the pre-amendment guard only rejects unknown
    keys, so filter_celltypes(model='decima') with no target_celltype passes
    the guard and decima_filter_tasks() raises a bare TypeError that the
    dispatcher returns as an ok=true result."""

    @pytest.mark.asyncio
    async def test_missing_target_celltype_raises_valueerror(self):
        from agenticcre.mcp import prediction_server as ps

        mod = MagicMock()
        mod.decima_filter_tasks = _decima_filter_tasks_stub
        with patch.object(ps, "_get_decima", return_value=mod):
            with pytest.raises(ValueError) as excinfo:
                await ps.filter_celltypes_mcp.handler({"model": "decima"})
        assert "target_celltype" in str(excinfo.value)


class TestV2Detectability:
    """A2 (LOAD-BEARING): every guard message must start with the literal
    "Error: " and contain the literal phrase "unexpected keyword argument".
    D02's DEAD_BACKEND_SIGNS detector keys on that exact phrase across all 4
    MCP servers; losing it would blind it to 7 known prediction-server
    occurrences. Red today, measured both ways: the 63-byte pre-patch
    TypeError string and a message missing the prefix both fail
    FAILURE_REGEX."""

    @pytest.mark.asyncio
    async def test_guard_message_matches_the_trace_failure_regex(self):
        from agenticcre.mcp import prediction_server as ps

        mod = MagicMock()
        mod.decima_predict = _decima_predict_stub
        with patch.object(ps, "_get_decima", return_value=mod):
            with pytest.raises(ValueError) as excinfo:
                await ps.predict_activity_mcp.handler(
                    {
                        "sequence": "A" * 200,
                        "model": "decima",
                        "celltypes": [236, 238, 250],
                    }
                )
        msg = str(excinfo.value)
        assert FAILURE_REGEX.search(msg), (
            "the guard message must be greppable by the trace detector; a "
            "message that reads as an ordinary result defeats the whole fix"
        )
        assert "unexpected keyword argument" in msg
        assert msg.startswith("Error: ")

    def test_mutation_stripping_the_error_prefix_goes_red(self):
        """Proves the V2 assertion is load-bearing, not vacuous: reproduce
        the guard's message shape with the "Error: " prefix removed (the
        pre-amendment shape) and confirm FAILURE_REGEX no longer matches."""
        with_prefix = (
            "Error: unexpected keyword argument(s) ['celltypes'] for "
            "model='decima': decima_predict accepts ['cargo_seq', 'sequence']."
        )
        mutated = with_prefix[len("Error: "):]
        assert FAILURE_REGEX.search(with_prefix)
        assert not FAILURE_REGEX.search(mutated), (
            "mutation did not go red -- the regex match must depend on the "
            "'Error: ' prefix, or this test would pass on broken code too"
        )


class TestV3NoTrapList:
    """A3: the guard must print only the intersection of the callee
    signature with the CALLING tool's own input_schema properties. Red
    today: the message prints all nine decima_predict parameters, including
    legacy_scaffold / insertion_site / fp_name / include_utr -- none
    declared on predict_activity's schema, and two of them (legacy_scaffold,
    any explicit cargo_seq) flip the scored construct across a ~10x scaffold
    gap."""

    @pytest.mark.asyncio
    async def test_message_excludes_undeclared_trap_names(self):
        from agenticcre.mcp import prediction_server as ps

        mod = MagicMock()
        mod.decima_predict = _decima_predict_stub
        with patch.object(ps, "_get_decima", return_value=mod):
            with pytest.raises(ValueError) as excinfo:
                await ps.predict_activity_mcp.handler(
                    {
                        "sequence": "A" * 200,
                        "model": "decima",
                        "celltypes": [236, 238, 250],
                    }
                )
        msg = str(excinfo.value)
        for trap in ("legacy_scaffold", "insertion_site", "fp_name", "include_utr"):
            assert trap not in msg, (
                f"{trap!r} is not declared on predict_activity's schema and "
                "must not be handed to the agent as the fix for this error"
            )


class TestV4ConstructProvenanceBothBranches:
    """A5: the reply must name which scaffold decima_predict actually built.
    Red today (KeyError): nothing in the reply names the scaffold. Ground
    truth for the default branch is derived from build_scaffold() itself
    (not hardcoded), so this test fails if the derived rule in
    prediction_server.py drifts from decima_tools.py:251-262."""

    @pytest.mark.asyncio
    async def test_default_branch_names_the_real_reporter_scaffold(self):
        from agenticcre.construct import build_scaffold
        from agenticcre.mcp import prediction_server as ps

        mod = MagicMock()
        mod.decima_predict = _decima_predict_stub
        with patch.object(ps, "_get_decima", return_value=mod):
            result = await ps.predict_activity_mcp.handler(
                {"sequence": "A" * 200, "model": "decima"}
            )
        parsed = json.loads(result["content"][0]["text"])
        scaffold = build_scaffold()
        assert parsed["minimal_promoter_present"] is True
        assert parsed["cargo_length"] == len(scaffold.transcript_body)
        assert len(scaffold.minimal_promoter_seq) > 0

    @pytest.mark.asyncio
    async def test_legacy_scaffold_branch_names_ebfp_at_tss(self):
        from agenticcre.sdk.tools.decima_tools import EBFP_CARGO_SEQ
        from agenticcre.mcp import prediction_server as ps

        mod = MagicMock()
        mod.decima_predict = _decima_predict_stub
        with patch.object(ps, "_get_decima", return_value=mod):
            result = await ps.predict_activity_mcp.handler(
                {
                    "sequence": "A" * 200,
                    "model": "decima",
                    "legacy_scaffold": True,
                }
            )
        parsed = json.loads(result["content"][0]["text"])
        assert parsed["minimal_promoter_present"] is False
        assert parsed["cargo_length"] == len(EBFP_CARGO_SEQ) == 717


class TestV5CargoDescription:
    """A4: cargo_seq's description must not claim the default is EBFP, and
    must state that an explicit value changes the scaffold. Red today: both
    predict_activity and the decima_predict alias still read "Defaults to
    EBFP (717bp) to match training constructs."."""

    def test_predict_activity_cargo_seq_description_is_accurate(self):
        from agenticcre.mcp.prediction_server import predict_activity_mcp

        desc = predict_activity_mcp.input_schema["properties"]["cargo_seq"]["description"]
        assert "Defaults to EBFP" not in desc
        assert "scaffold" in desc.lower()
        assert "explicit" in desc.lower()

    def test_decima_predict_alias_cargo_seq_description_is_accurate(self):
        from agenticcre.mcp.prediction_server import decima_predict_mcp

        desc = decima_predict_mcp.input_schema["properties"]["cargo_seq"]["description"]
        assert "Defaults to EBFP" not in desc
        assert "scaffold" in desc.lower()
        assert "explicit" in desc.lower()
