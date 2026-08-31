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


class TestV6SchemaDoesNotMandateAModelSpecificKey:
    """Principal's correction to A1.

    A1 added ``"required": ["target_celltype"]`` to filter_celltypes' schema.
    That schema serves five models, and the gReLU branch of
    _dispatch_filter_celltypes REJECTS target_celltype -- so a schema-obedient
    agent calling filter_celltypes(model='grelu-catlas') was guaranteed a
    guard error on every call. The runtime guard stays: it is what enforces the
    requirement, per model. The flat schema list cannot express a
    model-conditional requirement, so it must not claim one.

    Red against d78b883: the first assertion fails (required == ['target_celltype'])
    and the third raises ValueError instead of returning a result.
    """

    def test_required_list_does_not_demand_a_decima_only_key(self):
        from agenticcre.mcp.prediction_server import filter_celltypes_mcp

        required = filter_celltypes_mcp.input_schema.get("required", [])
        assert "target_celltype" not in required, (
            "target_celltype is rejected for every grelu-* model, so a flat "
            "schema-level requirement contradicts the dispatcher"
        )
        desc = filter_celltypes_mcp.input_schema[
            "properties"]["target_celltype"]["description"]
        # PROTECTS: the requirement is still declared, just conditionally.
        assert "REQUIRED" in desc and "decima" in desc
        assert "REJECTED" in desc

    @pytest.mark.asyncio
    async def test_decima_branch_still_fails_loud_without_it(self):
        """A1's actual fix is the runtime guard, and it is untouched."""
        from agenticcre.mcp import prediction_server as ps

        mod = MagicMock()
        mod.decima_filter_tasks = _decima_filter_tasks_stub
        with patch.object(ps, "_get_decima", return_value=mod):
            with pytest.raises(ValueError) as excinfo:
                await ps.filter_celltypes_mcp.handler({"model": "decima"})
        assert "target_celltype" in str(excinfo.value)
        assert str(excinfo.value).startswith("Error: ")

    def test_every_schema_required_key_is_accepted_by_every_model(self):
        """The invariant, stated as one check rather than as prose.

        filter_celltypes dispatches to five models. A key in the flat
        `required` list is a key the schema tells the agent to send on EVERY
        call, so every branch's callee must accept it. The check is run against
        the callee signatures, the same way ``_check_kwargs`` judges a key, so
        it is deterministic and needs no live dispatch.

        The second half keeps the first half from being vacuous: it measures
        that ``target_celltype`` really is unacceptable to the gReLU callee, so
        naming it in ``required`` cannot be made safe by wording.

        Red against d78b883: required == ['target_celltype'], which the gReLU
        callee does not accept.
        """
        import inspect

        from agenticcre.mcp import prediction_server as ps

        def _grelu_list_celltypes_stub(
            model, contains=None, assay=None, max_rows=None, organism=None
        ):
            return {"celltypes": ["cardiac muscle cell"], "count": 1}

        required = list(ps.filter_celltypes_mcp.input_schema.get("required", []))
        callees = {
            "decima": _decima_filter_tasks_stub,
            "grelu-catlas": _grelu_list_celltypes_stub,
        }
        for model, fn in callees.items():
            accepted = set(inspect.signature(fn).parameters)
            for key in required:
                assert key in accepted, (
                    f"the schema requires {key!r} on every call, but the "
                    f"{model} callee rejects it, so obeying the schema is a "
                    "guaranteed guard error for that model"
                )

        # Non-vacuity: this is the key A1 put in `required`, and it is genuinely
        # rejected by the gReLU callee.
        assert "target_celltype" not in set(
            inspect.signature(_grelu_list_celltypes_stub).parameters
        )
        assert "target_celltype" in set(
            inspect.signature(_decima_filter_tasks_stub).parameters
        )

    @pytest.mark.asyncio
    async def test_grelu_branch_works_without_it(self):
        """The other half: a gReLU filter call that omits target_celltype must
        succeed, since that is the only legal shape for those models."""
        from agenticcre.mcp import prediction_server as ps

        def _grelu_list_celltypes_stub(
            model, contains=None, assay=None, max_rows=None, organism=None
        ):
            return {"celltypes": ["cardiac muscle cell"], "count": 1}

        mod = MagicMock()
        mod.grelu_list_celltypes = _grelu_list_celltypes_stub
        with patch.object(ps, "_get_grelu", return_value=mod):
            result = await ps.filter_celltypes_mcp.handler(
                {"model": "grelu-catlas", "contains": "cardiac"}
            )
        parsed = json.loads(result["content"][0]["text"])
        assert parsed["count"] == 1
